"""T085 S1-S3: autorun and ghproject read docs/backlog.md through the shared wf.table() parser (escaped `\\|` in a goal)."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUTORUN = ROOT / "tools" / "autorun.py"
GHPROJECT = ROOT / "tools" / "ghproject.py"
HEADER = ("| Id | Slug | Goal (one line) | Epic | Depends on | Est. lines | Layers | Status |\n"
          "| --- | --- | --- | --- | --- | --- | --- | --- |\n")

FAKE_CLAUDE = r'''#!/usr/bin/env python3
import json, os, subprocess, sys
from pathlib import Path
a = sys.argv[1:]
fx = Path(os.environ["FAKE_DIR"])
repo = Path(os.environ["FAKE_REPO"])
tid = next(x for x in a if x.startswith("/workflow:ticket")).split()[-1]
with (fx / "calls.log").open("a") as f:
    f.write(json.dumps({"tid": tid}) + "\n")
p = repo / "docs" / "backlog.md"
out = []
for line in p.read_text().splitlines():
    if line.startswith(f"| {tid} |"):
        line = line.rstrip().rstrip("|").rsplit("|", 1)[0] + "| done |"
    out.append(line)
p.write_text("\n".join(out) + "\n")
tk = next((repo / "docs" / "tickets").glob(f"{tid}*.md"))
tk.write_text(tk.read_text() + "\nshipped\n")
g = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
subprocess.run([*g, "add", "-A"], cwd=repo, check=True, capture_output=True)
subprocess.run([*g, "commit", "-m", f"work {tid}"], cwd=repo, check=True, capture_output=True)
'''

FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
a = sys.argv[1:]
log = Path(os.environ["FAKE_GH_LOG"])
with log.open("a") as f:
    f.write(json.dumps(a) + "\n")
if a[:2] == ["issue", "create"]:
    n = sum(1 for l in log.read_text().splitlines() if '"create"' in l and '"issue"' in l)
    print(f"https://github.com/o/r/issues/{n}")
elif a[:2] == ["project", "item-add"]:
    print(json.dumps({"id": "PVTI_" + a[-3].rsplit("/", 1)[1]}))
elif a[:2] == ["issue", "view"]:
    print(json.dumps({"state": "OPEN"}))
'''


def row(tid, goal, deps="-", status="planned"):
    return f"| {tid} | s{tid[1:]} | {goal} | - | {deps} | 10 | x | {status} |\n"


class AutorunEscapedPipe(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        (self.base / "bin").mkdir()
        (self.base / "bin" / "claude").write_text(FAKE_CLAUDE)
        (self.base / "bin" / "claude").chmod(0o755)
        (self.base / "fx").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def make_repo(self, rows):
        repo = self.base / "repo"
        (repo / "docs" / "tickets").mkdir(parents=True)
        (repo / "docs" / "backlog.md").write_text("# Backlog\n" + HEADER + "".join(rows))
        for r in rows:
            tid = r.split("|")[1].strip()
            (repo / "docs" / "tickets" / f"{tid}-x.md").write_text(f"---\nid: {tid}\nstatus: ready\n---\n## Goal\nDo it.\n")
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
        g = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run([*g, "add", "-A"], cwd=repo, check=True)
        subprocess.run([*g, "commit", "-q", "-m", "init"], cwd=repo, check=True)
        return repo

    def run_tool(self, repo):
        env = {**os.environ, "PATH": f"{self.base / 'bin'}:{os.environ['PATH']}",
               "FAKE_DIR": str(self.base / "fx"), "FAKE_REPO": str(repo)}
        env.pop("WF_AUTORUN", None)
        r = subprocess.run(["python3", str(AUTORUN), str(repo)], env=env, capture_output=True, text=True,
                           check=False, timeout=120)
        log = self.base / "fx" / "calls.log"
        calls = [json.loads(x)["tid"] for x in log.read_text().splitlines()] if log.exists() else []
        return calls, r

    def test_s1_picks_planned_row_with_escaped_pipe_goal(self):
        repo = self.make_repo([row("T101", r"a \| b \| c")])
        calls, r = self.run_tool(repo)
        self.assertEqual(calls, ["T101"], (r.stdout, r.stderr))
        self.assertIn("SHIPPED T101", r.stdout)

    def test_s3_dependency_status_read_through_escaped_pipes(self):
        repo = self.make_repo([row("T201", r"p \| q", status="done"), row("T202", "plain goal", deps="T201")])
        calls, r = self.run_tool(repo)
        self.assertEqual(calls, ["T202"], (r.stdout, r.stderr))
        self.assertIn("SHIPPED T202", r.stdout)


class GhprojectEscapedPipe(unittest.TestCase):
    def test_s2_status_and_goal_of_escaped_pipe_row(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            (root / "docs" / "tickets").mkdir(parents=True)
            (root / ".claude").mkdir()
            (root / "docs" / "backlog.md").write_text("# Backlog\n" + HEADER + row("T101", r"x \| y \| z"))
            (root / ".claude" / "github-project.json").write_text(json.dumps({
                "owner": "o", "repo": "o/r", "number": 7, "id": "PVT_1", "status_field": "SF",
                "options": {n: f"opt-{n}" for n in ("Backlog", "Ticketing", "Ready", "Building", "Verifying", "Done", "Stuck")},
                "items": {}}))
            (root / "bin").mkdir()
            (root / "bin" / "gh").write_text(FAKE_GH)
            (root / "bin" / "gh").chmod(0o755)
            log = root / "gh.log"
            env = {**os.environ, "PATH": f"{root / 'bin'}:{os.environ['PATH']}", "FAKE_GH_LOG": str(log)}
            env.pop("WF_NO_GITHUB", None)
            r = subprocess.run(["python3", str(GHPROJECT), str(root)], env=env, capture_output=True, text=True,
                               check=False)
            self.assertEqual(r.returncode, 0, r.stderr)
            calls = [json.loads(x) for x in log.read_text().splitlines()]
            titles = [c[c.index("--title") + 1] for c in calls if c[:2] == ["issue", "create"]]
            self.assertEqual(titles, [r"T101: x \| y \| z"])
            self.assertEqual([c[-1] for c in calls if "item-edit" in c], ["opt-Backlog"])


if __name__ == "__main__":
    unittest.main()

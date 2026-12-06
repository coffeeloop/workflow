"""T088 S1-S2: a duplicate backlog id takes the position of its last row; autorun warns once per duplicated id."""
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "autorun.py"
HEADER = ("| Id | Slug | Goal (one line) | Epic | Depends on | Est. lines | Layers | Status |\n"
          "| --- | --- | --- | --- | --- | --- | --- | --- |\n")

# Fake `claude`: logs argv/env, then behaves per fx/<id>.json (default: ship the named row).
FAKE_CLAUDE = r'''#!/usr/bin/env python3
import json, os, re, subprocess, sys
from pathlib import Path
a = sys.argv[1:]
fx = Path(os.environ["FAKE_DIR"])
repo = Path(os.environ["FAKE_REPO"])
slash = next(x for x in a if x.startswith("/workflow:ticket"))
tid = slash.split()[-1]
with (fx / "calls.log").open("a") as f:
    f.write(json.dumps({"argv": a, "wf": os.environ.get("WF_AUTORUN"), "tid": tid}) + "\n")
cfg = {}
if (fx / f"{tid}.json").exists():
    cfg = json.loads((fx / f"{tid}.json").read_text())


def git(*g):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *g], cwd=repo, check=True,
                   capture_output=True)


def set_status(status):
    p = repo / "docs" / "backlog.md"
    out = []
    for line in p.read_text().splitlines():
        if line.startswith(f"| {tid} |"):
            cells = line.strip().strip("|").split("|")
            cells[-1] = f" {status} "
            line = "|" + "|".join(cells) + "|"
        out.append(line)
    p.write_text("\n".join(out) + "\n")


if cfg.get("branch"):
    git("checkout", "-b", cfg["branch"])
set_status(cfg.get("status", "done"))
tk = next((repo / "docs" / "tickets").glob(f"{tid}*.md"))
text = tk.read_text()
if cfg.get("stuck"):
    text = text.replace("status: ready", "status: stuck")
text += cfg.get("append", "")
tk.write_text(text)
git("add", "-A")
git("commit", "-m", f"work {tid}")
if cfg.get("untracked"):
    (repo / "leftover.txt").write_text("x")
sys.exit(cfg.get("exit", 0))
'''


def row(tid, deps="-", status="planned"):
    return f"| {tid} | s{tid[1:]} | Goal {tid} | - | {deps} | 10 | x | {status} |\n"


class DuplicateIds(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        bindir = self.base / "bin"
        bindir.mkdir()
        (bindir / "claude").write_text(FAKE_CLAUDE)
        (bindir / "claude").chmod(0o755)
        self.fx = self.base / "fx"
        self.fx.mkdir()
        self.bindir = bindir

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, repo, *a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=repo, check=True,
                       capture_output=True)

    def make_repo(self):
        # rows on file lines 5 (T101 done), 6 (T102 planned), 7 (T101 planned)
        rows = [row("T101", status="done"), row("T102"), row("T101")]
        repo = self.base / "repo"
        (repo / "docs" / "tickets").mkdir(parents=True)
        (repo / "docs" / "backlog.md").write_text("# Backlog\n\n" + HEADER + "".join(rows))
        for tid in ("T101", "T102"):
            (repo / "docs" / "tickets" / f"{tid}-x.md").write_text(
                f"---\nid: {tid}\nstatus: ready\n---\n## Goal\nDo it.\n")
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-q", "-m", "init")
        return repo

    def run_tool(self, repo, *extra):
        env = {**os.environ, "PATH": f"{self.bindir}:{os.environ['PATH']}",
               "FAKE_DIR": str(self.fx), "FAKE_REPO": str(repo)}
        env.pop("WF_AUTORUN", None)
        r = subprocess.run(["python3", str(TOOL), str(repo), *extra], env=env, capture_output=True,
                           text=True, check=False, timeout=120)
        log = self.fx / "calls.log"
        calls = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
        return [c["tid"] for c in calls], r

    def test_s1_last_row_position_wins(self):
        repo = self.make_repo()
        ids, r = self.run_tool(repo, "--max", "1")
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertEqual(ids, ["T102"], (r.stdout, r.stderr))

    def test_s2_warns_once_per_duplicated_id(self):
        repo = self.make_repo()
        ids, r = self.run_tool(repo)
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertEqual(len(ids), 2, (ids, r.stdout, r.stderr))
        warn = "WARN backlog: duplicate id T101, using line 7 (ignoring line 5)"
        got = [x.strip() for x in r.stderr.splitlines() if x.strip() == warn]
        self.assertEqual(got, [warn], r.stderr)


if __name__ == "__main__":
    unittest.main()

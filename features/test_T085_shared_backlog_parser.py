"""T085 S1-S3 (amended by T126): autorun and ghproject read docs/backlog.md through the shared wf.table() parser (escaped `\\|` in a goal)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t126_fixture import REPO as ROOT
from t126_fixture import World, spec

GHPROJECT = ROOT / "tools" / "ghproject.py"
HEADER = ("| Id | Slug | Goal (one line) | Epic | Depends on | Est. lines | Layers | Status |\n"
          "| --- | --- | --- | --- | --- | --- | --- | --- |\n")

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


class AutorunEscapedPipe(World):
    def test_s1_picks_queued_row_with_escaped_pipe_goal(self):
        self.build([spec("T101", goal=r"a \| b \| c. Tail.")])
        r = self.autorun()
        self.assertEqual(self.started(), ["T101"], (r.stdout, r.stderr))
        self.assertIn("SHIPPED T101", r.stdout)

    def test_s3_dependency_status_read_through_escaped_pipes(self):
        self.build([spec("T201", row="done", goal=r"p \| q"), spec("T202", goal="plain goal. Tail.", deps=["T201"])])
        r = self.autorun()
        self.assertEqual(self.started(), ["T202"], (r.stdout, r.stderr))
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

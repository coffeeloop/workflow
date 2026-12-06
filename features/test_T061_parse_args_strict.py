"""T061 S1-S4: ghproject.py accepts only the command forms its callers use."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
TOOL = PLUGIN / "tools" / "ghproject.py"
FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
with Path(os.environ["FAKE_GH_LOG"]).open("a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\n")
if sys.argv[1:3] == ["issue", "create"]:
    print("https://github.com/o/r/issues/1")
elif sys.argv[1:3] == ["project", "item-add"]:
    print(json.dumps({"id": "PVTI_1"}))
elif sys.argv[1:3] == ["issue", "view"]:
    print(json.dumps({"state": "OPEN", "body": ""}))
'''
BACKLOG = """# Backlog
| Id | Slug | Goal (one line) | Epic | Depends on | Est. lines | Layers | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T001 | login | Log in with email | E01 | - | 200 | auth | ticketed |
"""
CFG = {"owner": "o", "repo": "o/r", "number": 7, "id": "PVT_1", "status_field": "SF",
       "options": {n: f"opt-{n}" for n in ("Backlog", "Ticketing", "Ready", "Building", "Verifying", "Done", "Stuck")},
       "items": {}}


class StrictArgs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs" / "tickets").mkdir(parents=True)
        (self.root / ".claude").mkdir()
        (self.root / "docs" / "backlog.md").write_text(BACKLOG)
        (self.root / "docs" / "tickets" / "T001-x.md").write_text("---\nid: T001\nstatus: ready\n---\n## Goal\nx.\n")
        (self.root / ".claude" / "github-project.json").write_text(json.dumps(CFG))
        bindir = self.root / "bin"
        bindir.mkdir()
        (bindir / "gh").write_text(FAKE_GH)
        (bindir / "gh").chmod(0o755)
        self.log = self.root / "gh.log"
        self.env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", "FAKE_GH_LOG": str(self.log),
                    "CLAUDE_PROJECT_DIR": str(self.root)}
        self.env.pop("WF_NO_GITHUB", None)

    def tearDown(self):
        self.tmp.cleanup()

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def assert_refused(self, args, named=None):
        if self.log.exists():
            self.log.unlink()
        r = subprocess.run(["python3", str(TOOL), str(self.root), *args], env=self.env, capture_output=True,
                           text=True, check=False, cwd=self.root)
        self.assertEqual(r.returncode, 2, (args, r.stdout, r.stderr))
        lines = [x for x in r.stderr.splitlines() if x.startswith("ERROR args:")]
        self.assertTrue(lines, (args, r.stderr))
        if named is not None:
            self.assertTrue(any(named in x for x in lines), (args, named, r.stderr))
        self.assertEqual(self.calls(), [], args)

    def test_s1_flag_equals_value_is_refused(self):
        self.assert_refused(["--pull=T001"], "--pull=T001")

    def test_s2_unknown_flags_are_refused(self):
        for flag in ("--dry-run", "--Pull", "-p", "--"):
            with self.subTest(flag=flag):
                self.assert_refused([flag], flag)

    def test_s3_non_ascii_digit_ids_are_refused(self):
        for tid in ("T١٢", "T0１"):
            with self.subTest(tid=tid):
                self.assert_refused(["--pull", tid], tid)

    def test_s4_conflicting_or_repeated_flags_are_refused(self):
        for args in (["--active"], ["--pull", "--init"], ["--pull", "--pull"], ["--pull", "--active", "T001"]):
            with self.subTest(args=args):
                self.assert_refused(args)


if __name__ == "__main__":
    unittest.main()

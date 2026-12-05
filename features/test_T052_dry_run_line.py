"""T052 S1-S4: only a one-line `BASE <sha>: NOT RUN` is a dry run; lookalikes keep the ready checks and the lock."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "hooks" / "post_tool.py"
ORIG = "def test_x():\n    assert True\n"
EDIT = "def test_x():\n    pass  # weakened\n"

TICKET = """---
id: T901
epic: E01
status: {status}
depends_on: []
---
## Goal
Log in.
## Out of scope
SSO.
## Assumptions
- [x] A1 ok
## Dependencies
none
## Scenarios
Scenario: S1 first
## Base validation
{bv}
"""


class Repo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.sh("git init -q -b feat && git config user.email t@t && git config user.name t")
        (self.root / "features").mkdir()
        (self.root / "features" / "test_x.py").write_text(ORIG)
        (self.root / "docs" / "tickets").mkdir(parents=True)
        self.sh("git add -A && git commit -qm A")
        self.sha = self.sh("git rev-parse --short HEAD").strip()

    def tearDown(self):
        self.tmp.cleanup()

    def sh(self, cmd):
        return subprocess.run(cmd, shell=True, cwd=self.root, capture_output=True, text=True, check=True).stdout

    def ticket(self, status, bv, name="T901-x.md"):
        p = self.root / "docs" / "tickets" / name
        p.write_text(TICKET.format(status=status, bv=bv))
        return p

    def run_hook(self, tool, tool_input):
        inp = {"session_id": "s", "cwd": str(self.root), "tool_name": tool, "tool_input": tool_input,
               "tool_response": {"stdout": "", "stderr": ""}}
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root), "WF_NO_NOTIFY": "1"}
        r = subprocess.run(["python3", str(HOOK)], input=json.dumps(inp), capture_output=True, text=True,
                           env=env, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else None

    def edit_ready(self, bv, name="T901-x.md"):
        p = self.ticket("ready", bv, name)
        out = self.run_hook("Edit", {"file_path": str(p)})
        return p, out

    def assert_reset(self, bv):
        p, out = self.edit_ready(bv)
        self.assertIn("status: draft", p.read_text(), "ticket stayed ready")
        self.assertIsNotNone(out, "hook emitted nothing")
        self.assertEqual(out["decision"], "block")
        self.assertIn("TEST SHA:", out["reason"])


class DryRunLine(Repo):
    def test_s1_not_running_is_not_dry_run(self):
        self.assert_reset("BASE abc1234: NOT RUNNING on CI")
        for name, bv in (("T902-a.md", "BASE abc1234: NOT RUN (dry run)"), ("T903-b.md", "BASE abc1234: NOT RUN")):
            p, _ = self.edit_ready(bv, name)
            self.assertIn("status: ready", p.read_text(), f"genuine dry run reset: {bv}")

    def test_s2_not_runnable_is_not_dry_run(self):
        self.assert_reset("BASE abc1234: NOT RUNNABLE")

    def test_s3_split_across_lines_is_not_dry_run(self):
        self.assert_reset("BASE\nabc1234: NOT RUN")

    def test_s4_lookalike_keeps_lock(self):
        self.ticket("building", f"TEST SHA: {self.sha}\nTESTS: features/test_x.py\n"
                                "BASE abc1234: NOT RUNNABLE\n")
        (self.root / "features" / "test_x.py").write_text(EDIT)
        out = self.run_hook("Bash", {"command": "true"})
        self.assertEqual((self.root / "features" / "test_x.py").read_text(), ORIG, "edit was not restored")
        self.assertIsNotNone(out, "hook emitted nothing")
        self.assertEqual(out["decision"], "block")


if __name__ == "__main__":
    unittest.main()

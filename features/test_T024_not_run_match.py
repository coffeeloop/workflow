"""T024 S1-S4: only a `BASE <sha>: NOT RUN` line is a dry run; other NOT RUN text keeps the ready checks and the lock."""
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
Scenario: S2 second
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

    def ticket(self, status, bv):
        p = self.root / "docs" / "tickets" / "T901-x.md"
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

    def ready(self, results, tests=True):
        bv = f"TEST SHA: {self.sha}\n" + ("TESTS: features/test_x.py\n" if tests else "") + results
        p = self.ticket("ready", bv)
        out = self.run_hook("Edit", {"file_path": str(p)})
        self.assertIn("status: draft", p.read_text(), "ticket stayed ready")
        self.assertIsNotNone(out, "hook emitted nothing")
        self.assertEqual(out["decision"], "block")
        return out["reason"]


class NotRunMatch(Repo):
    def test_s1_not_run_in_result_note(self):
        reason = self.ready("RESULT S1: fail\nRESULT S2: pass (NOT RUN on CI)")
        self.assertIn("S2", reason)

    def test_s2_uppercase_not_run_result(self):
        reason = self.ready("RESULT S1: fail\nRESULT S2: NOT RUN")
        self.assertIn("S2", reason)

    def test_s3_prose_not_run_keeps_tests_check(self):
        reason = self.ready("RESULT S1: fail\nRESULT S2: fail\ne2e NOT RUN locally", tests=False)
        self.assertIn("TESTS:", reason)

    def test_s4_locked_ticket_with_not_run_note(self):
        self.ticket("building", f"TEST SHA: {self.sha}\nTESTS: features/test_x.py\n"
                                "RESULT S1: fail\nnote: e2e NOT RUN locally\n")
        (self.root / "features" / "test_x.py").write_text(EDIT)
        out = self.run_hook("Bash", {"command": "true"})
        self.assertEqual((self.root / "features" / "test_x.py").read_text(), ORIG, "edit was not restored")
        self.assertIsNotNone(out, "hook emitted nothing")
        self.assertEqual(out["decision"], "block")
        self.assertIn("features/test_x.py", out["reason"])


if __name__ == "__main__":
    unittest.main()

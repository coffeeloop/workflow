"""T030 S1-S4: ready hook ticks-not-asks, enforces failing base RESULTs; no product text asks for approval."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / "hooks" / "post_tool.py"

TICKET = """---
id: {id}
epic: E01
status: ready
depends_on: []
---
## Goal
Log in.
## Out of scope
SSO.
## Assumptions
{assumptions}
## Dependencies
none
## Scenarios
Scenario: S1 first
Scenario: S2 second
## Base validation
{bv}
"""


class ReadyHook(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "docs" / "tickets").mkdir(parents=True)
        (self.root / "features").mkdir()
        (self.root / "features" / "test_x.py").write_text("x")
        sh = "git init -q -b feat && git add -A && git -c user.email=t@t -c user.name=t commit -q -m t"
        subprocess.run(sh, shell=True, cwd=self.root, check=True)
        self.sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=self.root, capture_output=True,
                                  text=True, check=True).stdout.strip()

    def tearDown(self):
        self.tmp.cleanup()

    def run_ticket(self, results, assumptions="- [x] A1 ok", tid="T001"):
        bv = f"TEST SHA: {self.sha}\nTESTS: features/test_x.py\n" + results
        p = self.root / "docs" / "tickets" / f"{tid}-x.md"
        p.write_text(TICKET.format(id=tid, assumptions=assumptions, bv=bv))
        inp = {"session_id": "s", "cwd": str(self.root), "tool_name": "Edit", "tool_input": {"file_path": str(p)}}
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root), "WF_NO_NOTIFY": "1"}
        r = subprocess.run(["python3", str(HOOK)], input=json.dumps(inp), capture_output=True, text=True,
                           env=env, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout) if r.stdout.strip() else None
        return p, out

    def assert_reset(self, p, out):
        self.assertIsNotNone(out, "hook did not block")
        self.assertEqual(out["decision"], "block")
        self.assertIn("status: draft", p.read_text())
        return out["reason"]

    def test_s1_unticked_assumption_does_not_ask_user(self):
        p, out = self.run_ticket("RESULT S1: fail\nRESULT S2: fail", assumptions="- [ ] A1 open")
        reason = self.assert_reset(p, out).lower()
        self.assertNotIn("ask the user", reason)
        self.assertNotIn("approve", reason)
        self.assertIn("tick", reason)

    def test_s2_pass_on_base_stops_for_user(self):
        p, out = self.run_ticket("RESULT S1: fail\nRESULT S2: pass")
        reason = self.assert_reset(p, out)
        self.assertIn("S2", reason)
        self.assertIn("ask the user", reason.lower())

    def test_s2_last_result_wins(self):
        results = "RESULT S1: fail\nRESULT S2: fail\nTEST SHA: " + self.sha + "\nTESTS: features/test_x.py\nRESULT S1: pass"
        p, out = self.run_ticket(results, tid="T002")
        reason = self.assert_reset(p, out)
        self.assertIn("S1", reason)
        self.assertIn("ask the user", reason.lower())

    def test_s3_missing_result_refused(self):
        p, out = self.run_ticket("RESULT S1: fail")
        self.assertIn("S2", self.assert_reset(p, out))

    def test_s3_not_run_refused(self):
        p, out = self.run_ticket("RESULT S1: fail\nRESULT S2: not run")
        self.assertIn("S2", self.assert_reset(p, out))


class NoApprovalText(unittest.TestCase):
    FILES = ["skills/ticket/SKILL.md", "skills/build/SKILL.md", "skills/ship/SKILL.md", "templates/ticket.md",
             "README.md", "CLAUDE.md"]
    PHRASES = ["ask the user to tick", "ask the user to approve", "user approves assumptions", "user ticks each box",
               "user must approve every unchecked assumption", "approving a ticket", "ticket approval",
               "approve a ticket", "you approve a ticket", "automatically on approval"]

    def test_s4_no_phrase_asks_for_approval(self):
        found = []
        for f in self.FILES:
            text = (REPO / f).read_text().lower()
            found += [f"{f}: {ph}" for ph in self.PHRASES if ph in text]
        self.assertEqual(found, [])

    def test_s4_ticket_skill_starts_build_without_asking(self):
        text = (REPO / "skills/ticket/SKILL.md").read_text().lower()
        self.assertIn("/build", text)
        self.assertTrue("without asking" in text or "no question" in text)


if __name__ == "__main__":
    unittest.main()

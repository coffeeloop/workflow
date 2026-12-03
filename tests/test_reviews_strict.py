"""T001 S8 acceptance tests: strict parsing of review replies and the done gate's own-id REVIEW line.
Run: python3 -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_reviews import TICKET, TICKET_REL, Repo  # noqa: E402

OK_REVIEWED = "REVIEWED quality-reviewer: 0 findings\n"


class Strict(Repo):
    def merge(self, *expect):
        return self.tool("reviews.py", "merge", TICKET_REL, str(self.rdir), "--expect", *expect)

    def qr(self, text):
        (self.rdir / "quality-reviewer.txt").write_text(text)

    def assert_malformed_fail(self, r, name):
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertTrue(any(ln.startswith(f"MALFORMED {name}: ") for ln in lines), r.stdout)
        self.assertIn("REVIEW T001: fail", lines)
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def test_S8_bulleted_finding_is_malformed(self):
        self.qr("- FINDING P1 a.py:1 x\n" + OK_REVIEWED)
        self.assert_malformed_fail(self.merge("quality-reviewer"), "quality-reviewer")

    def test_S8_bold_finding_is_malformed(self):
        self.qr("**FINDING P1 a.py:1 x**\n" + OK_REVIEWED)
        self.assert_malformed_fail(self.merge("quality-reviewer"), "quality-reviewer")

    def test_S8_lowercase_finding_is_malformed(self):
        self.qr("finding P1 a.py:1 x\n" + OK_REVIEWED)
        self.assert_malformed_fail(self.merge("quality-reviewer"), "quality-reviewer")

    def test_S8_breaker_colon_break_is_malformed(self):
        (self.rdir / "breaker.txt").write_text("BREAK: empty -> x vs y\nHELD 1\n")
        self.assert_malformed_fail(self.merge("breaker"), "breaker")

    def test_S8_breaker_capitalized_break_is_malformed(self):
        (self.rdir / "breaker.txt").write_text("Break empty\nHELD 1\n")
        self.assert_malformed_fail(self.merge("breaker"), "breaker")

    def test_S8_undecodable_bytes_are_malformed_not_a_crash(self):
        (self.rdir / "quality-reviewer.txt").write_bytes(b"\xff\xfe\n" + OK_REVIEWED.encode())
        self.assert_malformed_fail(self.merge("quality-reviewer"), "quality-reviewer")

    def test_S8_prose_mentioning_break_is_ignored(self):
        self.qr("This could break callers.\n" + OK_REVIEWED)
        r = self.merge("quality-reviewer")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("MALFORMED", r.stdout)
        self.assertIn("REVIEW T001: pass", r.stdout.splitlines())

    def test_S8_gate_refuses_another_tickets_review_line(self):
        self.assertEqual(self.tool("run_verb.py", "test", "--ticket", "T001").returncode, 0)
        (self.root / TICKET_REL).write_text(TICKET.format(sha=self.sha, verify="REVIEW T999: pass"))
        r = self.tool("gate.py", TICKET_REL)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("REASON", r.stdout)
        self.assertIn("REVIEW", r.stdout)
        self.assertNotIn("no evidence run", r.stdout)
        self.assertIn("GATE T001: fail", r.stdout)


if __name__ == "__main__":
    unittest.main()

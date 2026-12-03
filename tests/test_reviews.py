"""T001 acceptance tests: review fan-out plumbing (tools/reviews.py), the done gate's REVIEW line, ledger step `review`.
Run: python3 -m unittest discover tests"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
TICKET_REL = "docs/tickets/T001-map.md"

TICKET = """---
id: T001
status: verifying
ui: false
---
## Goal
Show the map.
## Scenarios
Scenario: S1 map renders
## Base validation
TEST SHA: {sha}
TESTS: tests/e2e/map.spec.ts
## Verify 2026-11-28
RESULT S1: pass
RUN test: pass
{verify}
## Review
- src/map.ts:1 - fine
"""


def git(root, *a):
    return subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *a], cwd=root, check=True,
                          capture_output=True, text=True).stdout.strip()


class Repo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "docs/tickets").mkdir(parents=True)
        (self.root / ".claude").mkdir()
        (self.root / "src").mkdir()
        (self.root / "tests/e2e").mkdir(parents=True)
        (self.root / "src/map.ts").write_text("export const x = 1\n")
        (self.root / "tests/e2e/map.spec.ts").write_text("// spec\n")
        (self.root / "docs/backlog.md").write_text("| id | title |\n")
        (self.root / ".claude/verify-harness.yaml").write_text("verbs:\n  test: echo ok\n")
        git(self.root, "init", "-q", "-b", "feat")
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "base")
        self.sha = git(self.root, "rev-parse", "HEAD")
        self.rdir = self.root / ".claude/workflow-state/reviews/T001"
        self.rdir.mkdir(parents=True)
        (self.root / TICKET_REL).write_text(TICKET.format(sha=self.sha, verify=""))

    def tearDown(self):
        self.tmp.cleanup()

    def tool(self, name, *args):
        return subprocess.run([sys.executable, str(TOOLS / name), *args, "--root", str(self.root)],
                              capture_output=True, text=True, check=False, env={**os.environ, "WF_NO_GITHUB": "1"})


class Reviews(Repo):
    def reply(self, agent, text):
        (self.rdir / f"{agent}.txt").write_text(text)

    def validations(self, text):
        (self.rdir / "validations.txt").write_text(text)

    def merge(self, *expect):
        return self.tool("reviews.py", "merge", TICKET_REL, str(self.rdir), "--expect", *expect)

    # S1
    def test_S1_select_lists_both_always_on_reviewers(self):
        r = self.tool("reviews.py", "select", TICKET_REL, "--changed", "src/map.ts", "src/a.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("REVIEWERS T001: breaker quality-reviewer", r.stdout.splitlines())

    def test_S1_select_with_no_changes_is_none(self):
        r = self.tool("reviews.py", "select", TICKET_REL, "--changed")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("REVIEWERS T001: none", r.stdout.splitlines())

    # S2
    def test_S2_merge_dedupes_and_orders_by_priority(self):
        self.reply("quality-reviewer", "FINDING P2 a.py:10 reuse the helper\nFINDING P3 b.py:5 nit\n"
                   "REVIEWED quality-reviewer: 2 findings\n")
        self.reply("other-reviewer", "FINDING P1 a.py:10 breaks the rule\nREVIEWED other-reviewer: 1 findings\n")
        self.validations("CONFIRMED a.py:10\n")
        r = self.merge("quality-reviewer", "other-reviewer")
        lines = [ln for ln in r.stdout.splitlines() if ln.startswith("FINDING")]
        self.assertEqual(len(lines), 2, r.stdout)
        self.assertEqual(sum("a.py:10" in ln for ln in lines), 1, r.stdout)
        self.assertTrue(lines[0].startswith("FINDING P1 a.py:10"), lines)
        self.assertIn("quality-reviewer", lines[0])
        self.assertIn("other-reviewer", lines[0])
        self.assertTrue(lines[1].startswith("FINDING P3 b.py:5"), lines)

    # S3
    def p1(self):
        self.reply("quality-reviewer", "FINDING P1 a.py:10 violates rule X\nREVIEWED quality-reviewer: 1 findings\n")

    def test_S3_unvalidated_p1_asks_for_validation(self):
        self.p1()
        r = self.merge("quality-reviewer")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertTrue(any(ln.startswith("VALIDATE P1 a.py:10") for ln in r.stdout.splitlines()), r.stdout)
        self.assertIn("REVIEW T001: validate", r.stdout.splitlines())

    def test_S3_confirmed_p1_fails(self):
        self.p1()
        self.validations("CONFIRMED a.py:10\n")
        r = self.merge("quality-reviewer")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertTrue(any(ln.startswith("FINDING P1 a.py:10") for ln in r.stdout.splitlines()), r.stdout)
        self.assertIn("REVIEW T001: fail", r.stdout.splitlines())

    def test_S3_rejected_p1_is_dropped_and_passes(self):
        self.p1()
        self.validations("REJECTED a.py:10 pre-existing code\n")
        r = self.merge("quality-reviewer")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("a.py:10", r.stdout)
        self.assertIn("REVIEW T001: pass", r.stdout.splitlines())

    def test_S3_validation_for_unknown_key_changes_nothing(self):
        self.p1()
        self.validations("CONFIRMED z.py:99\nREJECTED y.py:1 nope\n")
        r = self.merge("quality-reviewer")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("REVIEW T001: validate", r.stdout.splitlines())
        self.assertNotIn("z.py:99", r.stdout)

    # S4
    def test_S4_break_is_confirmed_p1_without_validation(self):
        self.reply("breaker", 'BREAK empty name: "" -> error vs crash\nHELD 3\n')
        r = self.merge("breaker")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertNotIn("VALIDATE", r.stdout)
        brk = [ln for ln in r.stdout.splitlines() if ln.startswith("FINDING P1") and "breaker" in ln]
        self.assertEqual(len(brk), 1, r.stdout)
        self.assertIn('empty name: "" -> error vs crash', brk[0])
        self.assertIn("REVIEW T001: fail", r.stdout.splitlines())

    def test_S4_out_lines_add_no_finding(self):
        self.reply("breaker", "OUT whitespace name: same as empty\nOUT unicode: fine\nHELD 2\n")
        r = self.merge("breaker")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("FINDING", r.stdout)
        self.assertIn("REVIEW T001: pass", r.stdout.splitlines())

    # S5
    def assert_fails(self, r, marker):
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertTrue(any(ln.startswith(marker) for ln in r.stdout.splitlines()), r.stdout)
        self.assertIn("REVIEW T001: fail", r.stdout.splitlines())
        self.assertNotIn("REVIEW T001: pass", r.stdout)

    def test_S5_missing_reply_file(self):
        self.reply("breaker", "HELD 1\n")
        self.assert_fails(self.merge("breaker", "quality-reviewer"), "MISSING quality-reviewer")

    def test_S5_reply_without_terminator(self):
        self.reply("breaker", "HELD 1\n")
        self.reply("quality-reviewer", "FINDING P3 a.py:1 nit\n")
        self.assert_fails(self.merge("breaker", "quality-reviewer"), "MISSING quality-reviewer")

    def test_S5_breaker_without_held_terminator(self):
        self.reply("quality-reviewer", "REVIEWED quality-reviewer: 0 findings\n")
        self.reply("breaker", "OUT nothing\n")
        self.assert_fails(self.merge("breaker", "quality-reviewer"), "MISSING breaker")

    def test_S5_malformed_finding(self):
        self.reply("breaker", "HELD 1\n")
        self.reply("quality-reviewer", "FINDING P7 a.py bad\nREVIEWED quality-reviewer: 1 findings\n")
        r = self.merge("breaker", "quality-reviewer")
        self.assert_fails(r, "MALFORMED quality-reviewer: ")
        self.assertIn("FINDING P7 a.py bad", r.stdout)


class Gate(Repo):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.tool("run_verb.py", "test", "--ticket", "T001").returncode, 0)

    def gate(self, verify):
        (self.root / TICKET_REL).write_text(TICKET.format(sha=self.sha, verify=verify))
        return self.tool("gate.py", TICKET_REL)

    # S6
    def test_S6_no_review_line_refused(self):
        r = self.gate("")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("REASON", r.stdout)
        self.assertIn("GATE T001: fail", r.stdout)

    def test_S6_p1_finding_refused(self):
        r = self.gate("FINDING P1 a.py:1 (quality-reviewer) violates rule X\nREVIEW T001: pass")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("REASON", r.stdout)

    def test_S6_p2_p3_lines_with_review_pass_give_gate_pass(self):
        r = self.gate("FINDING P2 a.py:1 (quality-reviewer) make sure the helper is reused\n"
                      "FINDING P3 b.py:2 (quality-reviewer) verify that naming matches\nREVIEW T001: pass")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("GATE T001: pass", r.stdout)


def asst(mid, ts, text):
    return {"type": "assistant", "timestamp": ts, "gitBranch": "feat/T001-login",
            "message": {"id": mid, "model": "claude-sonnet-5-5", "content": [{"type": "text", "text": text}],
                        "usage": {"input_tokens": 2, "output_tokens": 100, "cache_creation_input_tokens": 1000,
                                  "cache_read_input_tokens": 0}}}


class LedgerReview(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root, self.tx = base / "repo", base / "transcripts"
        (self.root / "docs/tickets").mkdir(parents=True)
        (self.root / "docs/tickets/T001-login.md").write_text(
            "---\nid: T001\nstatus: done\n---\n## Goal\nLog in.\n## Scenarios\nScenario: S1 ok\n")
        sub = self.tx / "s1/subagents"
        sub.mkdir(parents=True)
        (self.tx / "s1.jsonl").write_text("")
        for aid, kind, reply in (("a1", "quality-reviewer", "FINDING P3 a.py:1 nit\nREVIEWED quality-reviewer: 2 findings"),
                                 ("a2", "finding-validator", "CONFIRMED a.py:10")):
            (sub / f"agent-{aid}.jsonl").write_text(json.dumps(asst(aid, "2026-11-28T10:01:00Z", reply)) + "\n")
            (sub / f"agent-{aid}.meta.json").write_text(
                json.dumps({"agentType": f"workflow:{kind}", "description": f"Review T001 ({kind})"}))
        env = {**os.environ, "WF_TRANSCRIPTS": str(self.tx)}
        r = subprocess.run([sys.executable, str(TOOLS / "ledger.py"), str(self.root)], env=env,
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = [json.loads(x) for x in (self.root / "docs/ledger.jsonl").read_text().splitlines()]
        self.runs = {r["agent"]: r for r in rows if r["kind"] == "run" and r.get("agent_id")}

    def tearDown(self):
        self.tmp.cleanup()

    # S7
    def test_S7_review_agents_are_step_review(self):
        for name in ("quality-reviewer", "finding-validator"):
            self.assertEqual(self.runs[name]["step"], "review", name)
            self.assertEqual(self.runs[name]["ticket"], "T001")

    def test_S7_reviewed_reply_records_result_review(self):
        self.assertEqual(self.runs["quality-reviewer"].get("result"), "review")


if __name__ == "__main__":
    unittest.main()

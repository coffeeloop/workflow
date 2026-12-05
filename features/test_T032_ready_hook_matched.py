"""T032 S1-S4: the ready check reads tickets the way authors write them."""
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / "hooks" / "post_tool.py"
_spec = importlib.util.spec_from_file_location("wflib_t032", REPO / "tools" / "wflib.py")
wflib = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(wflib)

TICKET = """---
id: T001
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
{scenarios}
## Base validation
TEST SHA: {sha}
TESTS: features/test_x.py
{results}
"""


class Base(unittest.TestCase):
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

    def run_ticket(self, results, assumptions="- [x] A1 ok", scenarios="Scenario: S1 first"):
        p = self.root / "docs" / "tickets" / "T001-x.md"
        p.write_text(TICKET.format(assumptions=assumptions, scenarios=scenarios, sha=self.sha, results=results))
        inp = {"session_id": "s", "cwd": str(self.root), "tool_name": "Edit", "tool_input": {"file_path": str(p)}}
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root), "WF_NO_NOTIFY": "1"}
        r = subprocess.run(["python3", str(HOOK)], input=json.dumps(inp), capture_output=True, text=True,
                           env=env, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        return p, (json.loads(r.stdout) if r.stdout.strip() else None)

    def assert_ready(self, p, out):
        self.assertIsNone(out, f"hook blocked: {out}")
        self.assertIn("status: ready", p.read_text())

    def assert_reset(self, p, out):
        self.assertIsNotNone(out, "hook did not block")
        self.assertIn("status: draft", p.read_text())
        return out["reason"]


class S1QuotedCheckbox(Base):
    def test_s1_quoted_checkbox_does_not_reset(self):
        a = "- [x] A1 the literal `- [ ]` is quoted here"
        p, out = self.run_ticket("RESULT S1: fail", assumptions=a)
        self.assert_ready(p, out)

    def test_s1_indented_unticked_still_resets(self):
        a = "- [x] A1 the literal `- [ ]` is quoted here\n  - [ ] A2 open"
        p, out = self.run_ticket("RESULT S1: fail", assumptions=a)
        self.assertIn("unticked", self.assert_reset(p, out))


class S2Outline(Base):
    SC = "Scenario: S1 real\nScenario Outline: foo"

    def test_s2_outline_is_not_a_scenario(self):
        p, out = self.run_ticket("RESULT S1: fail", scenarios=self.SC)
        self.assert_ready(p, out)

    def test_s2_parse_lists_only_s1(self):
        p, _ = self.run_ticket("RESULT S1: fail", scenarios=self.SC)
        self.assertEqual(list(wflib.parse(p)["scenarios"]), ["S1"])
        self.assertEqual(wflib.base_not_failing(p.read_text()), [])


class S3BulletedResult(Base):
    def test_s3_bulleted_result_counts(self):
        p, out = self.run_ticket("- RESULT S1: fail")
        self.assert_ready(p, out)

    def test_s3_parse_reports_fail(self):
        p, _ = self.run_ticket("- RESULT S1: fail")
        self.assertEqual(wflib.parse(p)["scenarios"]["S1"][1], "fail")

    def test_s3_star_bullet_counts(self):
        p, out = self.run_ticket("  * RESULT S1: fail")
        self.assert_ready(p, out)


class S4ExactValue(Base):
    SC = "Scenario: S1 first\nScenario: S2 second"
    RES = "RESULT S1: fail   (base; expected X)\nRESULT S2: failed to run"

    def test_s4_hook_names_s2_not_s1(self):
        p, out = self.run_ticket(self.RES, scenarios=self.SC)
        reason = self.assert_reset(p, out)
        self.assertIn("S2", reason)
        self.assertNotIn("S1", reason)

    def test_s4_base_not_failing_exactly_s2(self):
        p, _ = self.run_ticket(self.RES, scenarios=self.SC)
        self.assertEqual(wflib.base_not_failing(p.read_text()), ["S2"])

    def test_s4_annotated_and_punctuated_fail_count(self):
        res = "RESULT S1: fail.\nRESULT S2: `fail`"
        p, out = self.run_ticket(res, scenarios=self.SC)
        self.assert_ready(p, out)


if __name__ == "__main__":
    unittest.main()

"""T071 S1-S5: /ticket separates design input from assumptions; the ready hook enforces it when the harness opts in."""
import importlib.util
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / "hooks" / "post_tool.py"
_spec = importlib.util.spec_from_file_location("wflib_t071", REPO / "tools" / "wflib.py")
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
{design}## Assumptions
{assumptions}
## Dependencies
none
## Scenarios
Scenario: S1 first
## Base validation
TEST SHA: {sha}
TESTS: features/test_x.py
RESULT S1: fail
"""

ITEM = "- D{n} question: answer (user 2026-12-05)"


class Base(unittest.TestCase):
    def make_repo(self, harness):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name).resolve()
        (root / "docs" / "tickets").mkdir(parents=True)
        (root / "features").mkdir()
        (root / "features" / "test_x.py").write_text("x")
        if harness is not None:
            (root / ".claude").mkdir()
            (root / ".claude" / "verify-harness.yaml").write_text(harness)
        sh = "git init -q -b feat && git add -A && git -c user.email=t@t -c user.name=t commit -q -m t"
        subprocess.run(sh, shell=True, cwd=root, check=True)
        self.sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=root, capture_output=True,
                                  text=True, check=True).stdout.strip()
        return root

    def run_ticket(self, root, design, assumptions="- [x] A1 ok"):
        """design: body of the section (None = no section) or a (heading, body) tuple."""
        if design is None:
            sec = ""
        else:
            heading, body = design if isinstance(design, tuple) else ("## Design input", design)
            sec = f"{heading}\n{body}\n"
        p = root / "docs" / "tickets" / "T001-x.md"
        p.write_text(TICKET.format(design=sec, assumptions=assumptions, sha=self.sha))
        inp = {"session_id": "s", "cwd": str(root), "tool_name": "Edit", "tool_input": {"file_path": str(p)}}
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(root), "WF_NO_NOTIFY": "1"}
        r = subprocess.run(["python3", str(HOOK)], input=json.dumps(inp), capture_output=True, text=True,
                           env=env, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        return p, (json.loads(r.stdout) if r.stdout.strip() else None)

    def assert_ready(self, p, out):
        self.assertIsNone(out, f"hook blocked: {out}")
        self.assertIn("status: ready", p.read_text())

    def assert_reset_design(self, p, out):
        self.assertIsNotNone(out, "hook did not block")
        self.assertEqual(out["decision"], "block")
        self.assertIn("status: draft", p.read_text())
        self.assertIn("## Design input", out["reason"])
        return out["reason"]


class Required(Base):
    def setUp(self):
        self.root = self.make_repo("design_input: required\n")

    def test_s1_missing_section_refused(self):
        p, out = self.run_ticket(self.root, None)
        reason = self.assert_reset_design(p, out)
        self.assertIn("ask the user", reason.lower())

    def test_s2_invalid_variants_refused(self):
        variants = {
            "empty": "",
            "none-empty-reason": "DESIGN INPUT: none ()",
            "none-no-reason": "DESIGN INPUT: none",
            "item-unmarked": "DESIGN INPUT: D1 asked\n- D1 question: [CLARIFICATION NEEDED]",
            "none-plus-item": "DESIGN INPUT: none (r)\n" + ITEM.format(n=1),
            "malformed-date": "DESIGN INPUT: D1 asked\n- D1 question: answer (user 2026-12)",
            "marker-in-comment": "DESIGN INPUT: D1 asked\n- D1 question: answer <!-- (user 2026-12-05) -->",
            "marker-in-fence": "DESIGN INPUT: D1 asked\n- D1 question: answer\n```\n(user 2026-12-05)\n```",
        }
        for name, body in variants.items():
            with self.subTest(name):
                p, out = self.run_ticket(self.root, body)
                self.assert_reset_design(p, out)

    def test_s2_valid_sections_pass(self):
        variants = {
            "none": "DESIGN INPUT: none (no undefined terms)",
            "items": "DESIGN INPUT: D1, D2 asked\n" + ITEM.format(n=1) + "\n" + ITEM.format(n=2),
        }
        for name, body in variants.items():
            with self.subTest(name):
                self.assert_ready(*self.run_ticket(self.root, body))
        with self.subTest("dated heading"):
            self.assert_ready(*self.run_ticket(
                self.root, ("## Design input 2026-12-05", "DESIGN INPUT: none (no undefined terms)")))

    def test_s3_assumption_only_problem_does_not_ask_user(self):
        body = "DESIGN INPUT: none (no undefined terms)"
        p, out = self.run_ticket(self.root, body, assumptions="- [ ] A1 open")
        self.assertIsNotNone(out, "hook did not block")
        self.assertIn("status: draft", p.read_text())
        reason = out["reason"].lower()
        self.assertIn("tick", reason)
        self.assertNotIn("ask the user", reason)
        self.assertNotIn("design input", reason)


    def test_s3_design_input_problem_asks_user_even_with_assumption_problem(self):
        p, out = self.run_ticket(self.root, None, assumptions="- [ ] A1 open")
        reason = self.assert_reset_design(p, out).lower()
        self.assertIn("ask the user", reason)

class NoOptIn(Base):
    def test_s1_no_harness_no_check(self):
        root = self.make_repo(None)
        self.assert_ready(*self.run_ticket(root, None))

    def test_s1_optional_no_check(self):
        root = self.make_repo("design_input: optional\n")
        self.assert_ready(*self.run_ticket(root, None))


class Templates(unittest.TestCase):
    def test_s4_ticket_template_heading_before_assumptions(self):
        text = (REPO / "templates" / "ticket.md").read_text()
        m = re.search(r"^## Design input", text, re.MULTILINE)
        a = re.search(r"^## Assumptions", text, re.MULTILINE)
        self.assertIsNotNone(m, "no ## Design input heading")
        self.assertIsNotNone(a)
        self.assertLess(m.start(), a.start())
        self.assertIn("DESIGN INPUT:", text)

    def test_s4_harnesses_require_it(self):
        for rel in ("templates/.claude/verify-harness.yaml", ".claude/verify-harness.yaml"):
            with self.subTest(rel):
                root = REPO if rel.startswith(".claude") else REPO / "templates"
                h = wflib.harness(root)
                self.assertEqual(h.get("design_input"), "required")


class Skill(unittest.TestCase):
    def setUp(self):
        self.text = (REPO / "skills" / "ticket" / "SKILL.md").read_text()
        self.low = self.text.lower()

    def test_s5_design_input_line_and_categories(self):
        self.assertIn("DESIGN INPUT: <items asked>", self.text)
        self.assertIn("DESIGN INPUT: none (<reason>)", self.text)
        for word in ("rubric", "thresholds", "policy", "user-facing wording", "automatic vs asks"):
            self.assertIn(word, self.low)

    def test_s5_rule_of_thumb_and_recording(self):
        self.assertIn("two reasonable people", self.low)
        self.assertIn("one question at a time", self.low)
        self.assertIn("(user <date>)", self.text)
        self.assertIn("## Design input", self.text)

    def test_s5_assumptions_self_ticked(self):
        self.assertTrue("resolve each yourself" in self.low or "resolve and tick" in self.low)
        self.assertNotIn("ask the user to tick", self.low)

    def test_s5_headless_clarification(self):
        m = re.search(r"headless[\s\S]{0,800}", self.low)
        self.assertIsNotNone(m, "no Headless paragraph")
        para = m.group(0)
        self.assertIn("[clarification needed]", para)
        self.assertIn("design input", para)
        self.assertIn("never self-resolved", self.low)


if __name__ == "__main__":
    unittest.main()

"""T066 S1-S6: backlog.py add --source/--first, /audit skill, README."""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "tools" / "backlog.py"
HEAD = (
    "# Backlog\n\n| Id | Slug | Goal (one line) | Epic | Depends on | Est. lines | Layers | Status |\n"
    "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
)
SRC = "audit 2026-12-05"


def row(tid, goal, status="planned"):
    return f"| {tid} | s-{tid.lower()} | {goal} | - | - | 10 | tools | {status} |"


class Case(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "docs").mkdir()
        self.bl = self.root / "docs" / "backlog.md"

    def backlog(self, rows):
        self.bl.write_text(HEAD + "\n".join(rows) + "\n", encoding="utf-8")

    def run_tool(self, *args):
        p = subprocess.run([sys.executable, str(TOOL), "add", *args, "--root", str(self.root)],
                           check=False, capture_output=True, text=True)
        return p.returncode, p.stdout.strip(), p.stderr.strip()

    def lines(self):
        return [ln for ln in self.bl.read_text(encoding="utf-8").splitlines()
                if re.match(r"^\|\s*T\d{3,}\s*\|", ln)]


class Add(Case):
    def test_S1_add_audit_row(self):
        self.backlog([row("T001", "old", "done"), row("T002", "next")])
        code, out, err = self.run_tool("--source", SRC, "P2 tools/x.py:10 split parse()")
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "BACKLOG T003: P2 tools/x.py:10 split parse()")
        self.assertEqual(
            self.lines()[-1],
            "| T003 | p2-tools-x-py | P2 tools/x.py:10 split parse() (audit 2026-12-05) | - | - | - | - | planned |")

    def test_S2_same_finding_twice(self):
        self.backlog([row("T001", "old", "done"), row("T002", "next")])
        args = ("--source", SRC, "P2 tools/x.py:10 split parse()")
        self.assertEqual(self.run_tool(*args)[0], 0)
        code, out, err = self.run_tool(*args)
        self.assertEqual(code, 0, err)
        self.assertTrue(out.startswith("BACKLOG T003:"), out)
        self.assertEqual(len(self.lines()), 3)
        self.assertEqual(self.bl.read_text(encoding="utf-8").count("split parse()"), 1)

    def test_S3_first_goes_above_first_planned(self):
        self.backlog([row("T001", "a", "done"), row("T002", "b"), row("T003", "c"), row("T004", "d", "done")])
        code, out, err = self.run_tool("--source", SRC, "--first", "P1 tools/y.py:5 fix layer breach")
        self.assertEqual(code, 0, err)
        self.assertTrue(out.startswith("BACKLOG T005:"), out)
        ids = [ln.split("|")[1].strip() for ln in self.lines()]
        self.assertEqual(ids, ["T001", "T005", "T002", "T003", "T004"])
        self.assertIn("(audit 2026-12-05)", self.lines()[1])

    def test_S3_first_without_planned_appends(self):
        self.backlog([row("T001", "a", "done"), row("T002", "b", "dropped")])
        code, _out, err = self.run_tool("--source", SRC, "--first", "P1 tools/y.py:5 fix layer breach")
        self.assertEqual(code, 0, err)
        ids = [ln.split("|")[1].strip() for ln in self.lines()]
        self.assertEqual(ids, ["T001", "T002", "T003"])

    def test_S4_malformed_source(self):
        self.backlog([row("T001", "a")])
        before = self.bl.read_bytes()
        reason = "REASON source must be non-blank text without |"
        for src in ("  ", "a|b"):
            code, out, _ = self.run_tool("--source", src, "P2 tools/x.py:1 thing")
            self.assertEqual((code, out), (1, reason), src)
            self.assertEqual(self.bl.read_bytes(), before, src)
        code, _, err = self.run_tool("--source", SRC, "T001", "P2 tools/x.py:1 thing")
        self.assertEqual(code, 2)
        self.assertIn("usage", err.lower())
        self.assertEqual(self.bl.read_bytes(), before)


class Skill(unittest.TestCase):
    def test_S5_skill_is_opus_user_only(self):
        p = REPO / "skills" / "audit" / "SKILL.md"
        self.assertTrue(p.is_file(), "skills/audit/SKILL.md missing")
        text = p.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
        self.assertTrue(m, "no frontmatter")
        fm = m.group(1)
        self.assertRegex(fm, r"(?m)^name:\s*audit\s*$")
        self.assertRegex(fm, r"(?m)^model:\s*opus\s*$")
        self.assertRegex(fm, r"(?m)^disable-model-invocation:\s*true\s*$")
        body = text[m.end():]
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/bin/wf audit", body)
        self.assertIn("explore", body)
        for lvl in ("P0", "P1", "P2", "P3"):
            self.assertIn(lvl, body)
        self.assertIn('bin/wf backlog add --source "audit', body)
        self.assertIn("--first", body)

    def test_S5_nothing_else_invokes_audit(self):
        hits = []
        for d in ("hooks", "agents", "skills"):
            for f in (REPO / d).rglob("*"):
                if not f.is_file() or f.suffix == ".pyc" or f.relative_to(REPO).parts[:2] == ("skills", "audit"):
                    continue
                try:
                    t = f.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    continue
                if "audit.py" in t or "/audit" in t:
                    hits.append(str(f.relative_to(REPO)))
        self.assertEqual(hits, [])


class Readme(unittest.TestCase):
    def test_S6_readme_documents_audit(self):
        text = (REPO / "README.md").read_text(encoding="utf-8")
        m = re.search(r"^#+ .*`?/audit`?.*?(?=^#+ |\Z)", text, re.DOTALL | re.MULTILINE)
        self.assertTrue(m, "no /audit section")
        self.assertRegex(m.group(0), r"(?i)on demand|on-demand")
        self.assertRegex(text, r"(?m)^\|\s*`tools/audit\.py`\s*\|")


if __name__ == "__main__":
    unittest.main()

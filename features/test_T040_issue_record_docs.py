"""T040 acceptance: docs name the GitHub issue as the ticket record."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def has(text, pattern):
    return re.search(pattern, text, re.IGNORECASE | re.DOTALL) is not None


OLD_RULE = [
    r"files\s+are\s+the\s+source\s+of\s+truth",
    r"edits\s+(made\s+)?on\s+the\s+board\s+are\s+overwritten",
]


def docstring(rel):
    text = read(rel)
    m = re.search(r'"""(.*?)"""', text, re.DOTALL)
    return m.group(1) if m else ""


def readme_board_section():
    text = read("README.md")
    marker = re.search(r"tools/ghproject\.py`?\s+syncs the board", text)
    assert marker, "README has no ghproject.py board paragraph"
    start = text.rfind("\n#", 0, marker.start()) + 1
    nxt = re.search(r"^#{1,6} ", text[marker.end():], re.MULTILINE)
    end = marker.end() + nxt.start() if nxt else len(text)
    return text[start:end]


def issue_is_record(text):
    return has(text, r"issue[^.\n]{0,80}\brecord\b|\brecord\b[^.\n]{0,80}issue")


class IssueRecordDocs(unittest.TestCase):
    def test_s1_ghproject_docstring(self):
        doc = docstring("tools/ghproject.py")
        self.assertTrue(issue_is_record(doc), "docstring does not name the issue as the record")
        self.assertTrue(has(doc, r"local\s+copy"), "docstring lacks 'local copy'")
        self.assertIn("WF_NO_GITHUB=1", doc)
        for pat in OLD_RULE:
            self.assertFalse(has(doc, pat), pat)

    def test_s2_readme_board_section(self):
        sec = readme_board_section()
        self.assertTrue(issue_is_record(sec), "README board section does not name the issue as the record")
        self.assertTrue(has(sec, r"pull(ed)?\b[^.\n]{0,80}docs/tickets|docs/tickets[^.\n]{0,80}pull"),
                        "no mention of GitHub edits pulled back into docs/tickets/")
        self.assertTrue(has(sec, r"refus"), "refused fields not mentioned")
        self.assertTrue(has(sec, r"`?status:?`?"), "status field not mentioned")
        self.assertTrue(has(sec, r"TEST SHA"), "TEST SHA not mentioned")
        self.assertTrue(has(sec, r"TESTS"), "TESTS not mentioned")
        self.assertIn("WF_NO_GITHUB=1", sec)
        for pat in OLD_RULE:
            self.assertFalse(has(sec, pat), pat)

    def test_s3_claude_md_project_memory(self):
        text = read("CLAUDE.md")
        m = re.search(r"^#+ Project memory\n(.*?)(?=^#+ |\Z)", text, re.DOTALL | re.MULTILINE)
        self.assertTrue(m, "no Project memory section")
        sec = m.group(1)
        self.assertTrue(has(sec, r"github\s+issue"), "no GitHub issue mention")
        self.assertTrue(issue_is_record(sec), "issue not named as record")
        self.assertTrue(has(sec, r"local\s+copy"), "no 'local copy'")
        self.assertIn("docs/backlog.md", sec)
        self.assertFalse(has(sec, r"source of truth:[^\n]*docs/tickets/\*\.md"),
                         "tickets still listed as source of truth")

    def test_s4_decision_0004_accepted(self):
        lines = read("docs/decisions/0004-github-issue-record.md").splitlines()
        status = next((ln for ln in lines if ln.lower().startswith("status:")), "")
        self.assertTrue(status, "no status line")
        self.assertTrue(has(status, r"^status:\s*accepted\b"), status)
        self.assertFalse(has(status, r"proposed"), status)
        self.assertTrue(has(status, r"\(.+\d{4}-\d{2}-\d{2}.*\)"), "no who/when: " + status)

    def test_s5_no_shipped_doc_keeps_old_rule(self):
        files = [ROOT / "README.md", ROOT / "CLAUDE.md"]
        for d in ("tools", "skills", "agents", "hooks", "templates"):
            files += [p for p in (ROOT / d).rglob("*") if p.is_file() and "__pycache__" not in p.parts]
        hits = []
        for p in files:
            try:
                text = p.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for pat in OLD_RULE:
                if has(text, pat):
                    hits.append(f"{p.relative_to(ROOT)}: {pat}")
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()

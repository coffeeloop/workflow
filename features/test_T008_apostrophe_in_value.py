"""T008 acceptance: apostrophes in values and trailing comments. Run: python3 -m unittest discover features"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import wflib as wf


class ApostropheInValue(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "docs" / "tickets").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", "-b", "feat"], cwd=self.root, check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, fm):
        p = self.root / "docs" / "t.md"
        p.write_text(f"---\n{fm}\n---\n## Goal\nx\n")
        return p

    def test_s1_apostrophe_in_scalar(self):
        p = self.write("note: it's fine   # c")
        meta, _ = wf.read(p)
        self.assertEqual(meta["note"], "it's fine")

    def test_s2_apostrophe_in_list_item(self):
        p = self.write("tags: [don't, ok]   # c")
        meta, _ = wf.read(p)
        self.assertEqual(meta["tags"], ["don't", "ok"])

    def test_s3_set_field_keeps_comment(self):
        p = self.write("note: it's draft   # it's a hint")
        wf.set_field(p, "note", "done")
        self.assertIn("note: done   # it's a hint\n", p.read_text())
        meta, _ = wf.read(p)
        self.assertEqual(meta["note"], "done")

    def test_s4_unterminated_quote_strips_and_real_quotes_protect(self):
        p = self.write("note: 'abc   # c\nquoted: \"x # y\"   # c")
        meta, _ = wf.read(p)
        self.assertEqual(meta["note"], "'abc")
        self.assertEqual(meta["quoted"], '"x # y"')

    def test_s5_apostrophe_in_parse_yaml(self):
        data = wf.parse_yaml("verbs:\n  test: echo it's   # c\n")
        self.assertEqual(data["verbs"]["test"], "echo it's")


if __name__ == "__main__":
    unittest.main()

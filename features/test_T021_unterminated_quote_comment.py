"""T021 acceptance: unterminated token-start quote with in-word quote in comment. Run: python3 -m unittest discover features"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import wflib as wf


class UnterminatedQuoteComment(unittest.TestCase):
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

    def test_s1_single_quote_apostrophe_in_comment(self):
        p = self.write("note: 'abc   # it's")
        meta, _ = wf.read(p)
        self.assertEqual(meta["note"], "'abc")

    def test_s2_parse_yaml(self):
        data = wf.parse_yaml("verbs:\n  test: echo 'abc   # it's\n")
        self.assertEqual(data["verbs"]["test"], "echo 'abc")

    def test_s3_set_field_keeps_comment(self):
        p = self.write("note: 'abc   # it's a hint")
        wf.set_field(p, "note", "done")
        self.assertIn("note: done   # it's a hint\n", p.read_text())
        meta, _ = wf.read(p)
        self.assertEqual(meta["note"], "done")

    def test_s4_double_quote_variant(self):
        p = self.write('note: "abc   # 5"x')
        meta, _ = wf.read(p)
        self.assertEqual(meta["note"], '"abc')


if __name__ == "__main__":
    unittest.main()

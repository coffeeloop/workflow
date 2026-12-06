"""T105: backlog.py add refuses a BREAK whose via source is a placeholder."""
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "tools" / "backlog.py"
HEAD = "# Backlog\n\n| Id | Slug | Goal | Epic | Depends on | Est. lines | Layers | Status |\n| --- | --- | --- | --- | --- | --- | --- | --- |\n"
ROW = "| T004 | a | b | - | - | 1 | x | done |\n"

PLACEHOLDERS = [
    "BREAK x via builder -> y: a -> b vs c",
    "BREAK x via real caller - : a -> b vs c",
    "BREAK x via user command ? : a -> b vs c",
    "BREAK x via GitHub edit | body: a -> b vs c",
    "BREAK x via builder ...: a -> b vs c",
    "BREAK x via real caller -: a -> b vs c",
]
CONCRETE = [
    "BREAK c1 via user command /ship: a -> b vs c",
    "BREAK c2 via builder `features/test_x.py`: a -> b vs c",
    "BREAK c3 via builder ./tools/x.py: a -> b vs c",
    "BREAK c4 via real caller tools/ship.py:12: a -> b vs c",
    "BREAK c5 via GitHub edit T104 body: a -> b vs c",
]


class PlaceholderSource(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs/tickets").mkdir(parents=True)
        (self.root / "docs/tickets/T009-x.md").write_text("---\nid: T009\nstatus: building\n---\n")
        self.bl = self.root / "docs/backlog.md"
        self.bl.write_text(HEAD + ROW)

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, text):
        return subprocess.run(["python3", str(TOOL), "add", "docs/tickets/T009-x.md", text, "--root", str(self.root)],
                              check=False, capture_output=True, text=True)

    def rows(self):
        return [ln for ln in self.bl.read_text().splitlines() if ln.startswith("| T")]

    def test_S1_placeholder_refused_concrete_accepted(self):
        before = self.bl.read_bytes()
        for line in PLACEHOLDERS:
            with self.subTest(placeholder=line):
                r = self.add(line)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                out = r.stdout.strip().splitlines()
                self.assertEqual(len(out), 1, out)
                self.assertTrue(out[0].startswith("REASON") and "via" in out[0], out)
                self.assertEqual(self.bl.read_bytes(), before)
                self.bl.write_bytes(before)
        for line in CONCRETE:
            with self.subTest(concrete=line):
                n = len(self.rows())
                r = self.add(line)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertTrue(r.stdout.startswith("BACKLOG T"), r.stdout)
                self.assertTrue(r.stdout.strip().endswith(": " + line), r.stdout)
                self.assertEqual(len(self.rows()), n + 1)
                self.assertIn(line.split(" vs ")[0], self.rows()[-1])


if __name__ == "__main__":
    unittest.main()

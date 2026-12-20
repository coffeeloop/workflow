"""backlog.py: advisory findings become backlog rows (decision 0002 V2)."""
import subprocess
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "tools" / "backlog.py"
HEAD = "# Backlog\n\n| Id | Slug | Goal | Epic | Depends on | Est. lines | Layers | Status |\n| --- | --- | --- | --- | --- | --- | --- | --- |\n"


class Backlog(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs/tickets").mkdir(parents=True)
        (self.root / "docs/tickets/T009-x.md").write_text("---\nid: T009\nstatus: building\n---\n")
        self.bl = self.root / "docs/backlog.md"

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, text):
        return subprocess.run(["python3", str(TOOL), "add", "docs/tickets/T009-x.md", text, "--root", str(self.root)],
                              check=False, capture_output=True, text=True)

    def rows(self):
        return [ln for ln in self.bl.read_text().splitlines() if ln.startswith("| T")]

    def test_adds_row_after_table_with_next_id(self):
        self.bl.write_text(HEAD + "| T004 | a | b | - | - | 1 | x | planned |\n\nNotes after the table.\n")
        r = self.add("empty name | crashes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), "BACKLOG T010: empty name | crashes")  # T009 is a ticket file
        rows = self.rows()
        self.assertEqual(rows[-1], r"| T010 | empty-name-crashes | empty name \| crashes (from T009) | - | - | - | - | planned |")
        self.assertTrue(self.bl.read_text().rstrip().endswith("Notes after the table."))

    def test_next_id_ignores_ids_in_goal_text(self):
        self.bl.write_text(HEAD + "| T004 | a | mentions T999 and T1000 in its goal | - | - | 1 | x | planned |\n")
        r = self.add("new finding")
        self.assertEqual(r.stdout.strip(), "BACKLOG T010: new finding", r.stdout + r.stderr)

    def test_same_finding_twice_reuses_row(self):
        self.bl.write_text(HEAD + "| T001 | a | b | - | - | 1 | x | done |\n")
        r1, r2 = self.add("off by one"), self.add("off  by one")
        self.assertEqual(r1.stdout, r2.stdout)
        self.assertEqual(len(self.rows()), 2)

    def test_no_backlog_refuses(self):
        r = self.add("anything")
        self.assertEqual(r.returncode, 1)
        self.assertIn("REASON no backlog table", r.stdout)
        self.assertFalse(self.bl.exists())


if __name__ == "__main__":
    unittest.main()

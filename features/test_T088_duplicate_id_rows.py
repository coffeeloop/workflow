"""T088 (amended by T126): a duplicate backlog id takes the position of its last row; autorun warns once per duplicated id."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t126_fixture import World, spec


class DuplicateIds(World):
    def make(self):
        # rows on file lines 5 (T101 done), 6 (T102 queued), 7 (T101 queued)
        return self.build([spec("T101", row="done", ticket=None), spec("T102"), spec("T101")])

    def test_s1_last_row_position_wins(self):
        self.make()
        r = self.autorun("--max", "1")
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertEqual(self.started(), ["T102"], (r.stdout, r.stderr))

    def test_s2_warns_once_per_duplicated_id(self):
        self.make()
        r = self.autorun()
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertEqual(self.started(), ["T102", "T101"], (r.stdout, r.stderr))
        warn = "WARN backlog: duplicate id T101, using line 7 (ignoring line 5)"
        got = [x.strip() for x in r.stderr.splitlines() if x.strip() == warn]
        self.assertEqual(got, [warn], r.stderr)


if __name__ == "__main__":
    unittest.main()

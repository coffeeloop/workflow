"""T059 S1-S3: sync closes the issue of a `dropped` backlog row as not planned, like `obsolete`."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))
from test_ghproject import Sync as Base


class DroppedSync(Base):
    def status(self, word):
        p = self.root / "docs" / "backlog.md"
        lines = p.read_text().splitlines()
        lines = [ln.rsplit("|", 2)[0] + f"| {word} |" if ln.startswith("| T002") else ln for ln in lines]
        p.write_text("\n".join(lines) + "\n")

    def test_S1_dropped_closes_open_issue_as_not_planned(self):
        self.sync()
        self.status("dropped")
        calls, _ = self.sync()
        closes = self.has(calls, "issue", "close", "2")
        self.assertEqual(len(closes), 1, calls)
        self.assertEqual(closes[0][closes[0].index("--reason") + 1], "not planned")
        self.assertFalse(self.has(calls, "item-edit"), calls)
        self.assertFalse(self.has(calls, "issue", "edit", "--title"), calls)

    def test_S2_never_synced_dropped_row_creates_no_issue(self):
        self.status("dropped")
        calls, _ = self.sync()
        titles = [c[c.index("--title") + 1] for c in self.has(calls, "issue", "create")]
        self.assertFalse([t for t in titles if t.startswith("T002:")], titles)
        self.assertNotIn("T002", json.loads(self.cfg.read_text())["items"])

    def test_S3_reviving_dropped_row_reopens_issue(self):
        self.sync()
        self.status("dropped")
        self.sync()
        self.status("planned")
        calls, _ = self.sync()
        self.assertTrue(self.has(calls, "issue", "reopen", "2"), calls)


del Base

if __name__ == "__main__":
    unittest.main()

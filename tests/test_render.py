"""render_status.py smoke test: board shows stuck tickets and flags."""
import subprocess
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "tools" / "render_status.py"


class Render(unittest.TestCase):
    def test_board_lists_stuck_and_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs/tickets").mkdir(parents=True)
            (root / "docs/STATUS.md").write_text("# Status\nnote\n\n<!-- BOARD:START -->\n<!-- BOARD:END -->\n")
            (root / "docs/tickets/T001-a.md").write_text("---\nid: T001\nstatus: stuck\n---\n## Blocked\n[BLOCKED] fp=abc\n")
            (root / "docs/tickets/T002-b.md").write_text("---\nid: T002\nstatus: done\n---\nScenario: S1 x\nRESULT S1: pass\n")
            r = subprocess.run(["python3", str(TOOL), str(root)], check=False, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            board = (root / "docs/STATUS.md").read_text()
            self.assertIn("**stuck**: T001 ⚠", board)
            self.assertIn("1/2 tickets done, 1/1 scenarios passing", board)
            self.assertTrue((root / "docs/site/status.html").exists())


if __name__ == "__main__":
    unittest.main()

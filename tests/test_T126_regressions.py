"""T126 regressions found in verify: enqueue only takes `ready`, autorun works in a linked worktree and stops when
the ticket branch can't be checked out."""
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "features"))
from t126_fixture import World, spec


class Regressions(World):
    def test_enqueue_refuses_building_and_verifying(self):
        for status in ("building", "verifying"):
            with self.subTest(status):
                self.build([spec("T901", row="planned", ticket=status)])
                self.git("switch", "-q", "feat/T901-x")
                before = self.git("rev-parse", "main").stdout
                r = subprocess.run([sys.executable, str(REPO / "tools/enqueue.py"), "T901", "--root", str(self.root)],
                                   check=False, capture_output=True, text=True, env=self.env)
                self.assertEqual(r.stdout.strip().splitlines()[-1], "QUEUE T901: refused not ready", r.stdout + r.stderr)
                self.assertEqual(r.returncode, 1)
                self.assertEqual(self.git("rev-parse", "main").stdout, before)

    def test_autorun_in_linked_worktree(self):
        self.build([spec("T901")])
        self.git("switch", "-q", "-c", "side")
        wt = self.tmp / "wt"
        self.git("worktree", "add", "-q", str(wt), "main")
        r = self.autorun(root=wt)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertIn("T901", r.stdout)

    def test_autorun_stops_when_branch_checked_out_elsewhere(self):
        self.build([spec("T901")])
        self.git("worktree", "add", "-q", str(self.tmp / "other"), "feat/T901-x")
        r = self.autorun()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertRegex(self.lines(r)[-2], r"^STOP T901: can't check out feat/T901-x")
        self.assertNotIn("unknown ticket", r.stdout)
        self.assertEqual(self.git("branch", "--show-current").stdout.strip(), "main")
        self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main()

"""T022 S1-S2: restoring a locked acceptance test never writes through a hard link to another file."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_T004_post_hoc_lock import EDIT, ORIG, LockCase


class HardlinkAtTest(LockCase):
    def setUp(self):
        super().setUp()
        # sibling of the repo in the same parent dir, so os.link works (same filesystem)
        self.outdir = Path(tempfile.mkdtemp(dir=self.root.parent)).resolve()
        self.test = self.root / "features" / "test_x.py"

    def tearDown(self):
        shutil.rmtree(self.outdir, ignore_errors=True)
        super().tearDown()

    def link_test_to(self, other):
        self.test.unlink()
        try:
            os.link(other, self.test)
        except OSError as e:
            self.skipTest(f"hard links unavailable here: {e}")

    def test_s1_hardlink_to_outside_file_replaced(self):
        self.ticket()
        target = self.outdir / "victim.txt"
        target.write_text(EDIT)
        self.link_test_to(target)
        out = self.hook()
        self.assertEqual(target.read_text(), EDIT)
        self.assertEqual(self.test.read_text(), ORIG)
        self.assertNotEqual(os.stat(self.test).st_ino, os.stat(target).st_ino)
        self.assertBlocked(out, "features/test_x.py", "T900")

    def test_s2_hardlink_to_repo_file_replaced(self):
        self.ticket()
        self.write("src/x.py", "src content\n")
        self.sh("git add -A && git commit -qm src")
        src = self.root / "src" / "x.py"
        self.link_test_to(src)
        self.hook()
        self.assertEqual(src.read_text(), "src content\n")
        self.assertEqual(self.test.read_text(), ORIG)
        self.assertNotEqual(os.stat(self.test).st_ino, os.stat(src).st_ino)


if __name__ == "__main__":
    unittest.main()

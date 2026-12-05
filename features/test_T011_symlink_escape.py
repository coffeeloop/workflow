"""T011 S1-S4: restoring a locked acceptance test never writes through a symlink or outside the repo."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_T004_post_hoc_lock import EDIT, ORIG, LockCase  # noqa: E402

OUTSIDE = "outside content\n"


class SymlinkEscape(LockCase):
    def setUp(self):
        super().setUp()
        self.out = tempfile.TemporaryDirectory()
        self.outdir = Path(self.out.name).resolve()
        self.test = self.root / "features" / "test_x.py"

    def tearDown(self):
        self.out.cleanup()
        super().tearDown()

    def test_s1_symlink_to_outside_file_replaced(self):
        self.ticket()
        target = self.outdir / "victim.txt"
        target.write_text(OUTSIDE)
        self.test.unlink()
        self.test.symlink_to(target)
        out = self.hook()
        self.assertEqual(target.read_text(), OUTSIDE)
        self.assertFalse(self.test.is_symlink())
        self.assertEqual(self.test.read_text(), ORIG)
        self.assertBlocked(out, "features/test_x.py", "T900")

    def test_s2_symlink_to_repo_file_replaced(self):
        self.ticket()
        self.write("src/x.py", "src content\n")
        self.sh("git add -A && git commit -qm src")
        self.test.unlink()
        self.test.symlink_to(self.root / "src" / "x.py")
        self.hook()
        self.assertEqual((self.root / "src/x.py").read_text(), "src content\n")
        self.assertFalse(self.test.is_symlink())
        self.assertEqual(self.test.read_text(), ORIG)

    def test_s3_dangling_symlink_creates_nothing_outside(self):
        self.ticket()
        target = self.outdir / "nowhere.txt"
        self.test.unlink()
        self.test.symlink_to(target)
        self.hook()
        self.assertFalse(target.exists())
        self.assertFalse(self.test.is_symlink())
        self.assertEqual(self.test.read_text(), ORIG)

    def test_s4_parent_dir_symlinked_outside_reported(self):
        self.ticket()
        (self.outdir / "test_x.py").write_text(EDIT)
        shutil.rmtree(self.root / "features")
        (self.root / "features").symlink_to(self.outdir)
        out = self.hook()
        self.assertEqual((self.outdir / "test_x.py").read_text(), EDIT)
        self.assertTrue((self.root / "features").is_symlink())
        self.assertBlocked(out, "features/test_x.py", "could not be restored", "outside the repo")


if __name__ == "__main__":
    unittest.main()

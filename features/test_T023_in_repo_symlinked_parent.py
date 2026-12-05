"""T023 S1-S2: restoring a locked test never writes through a features/ symlink that points inside the repo."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_T004_post_hoc_lock import EDIT, LockCase


class InRepoSymlinkedParent(LockCase):
    def swap(self, with_test):
        self.ticket()
        src = self.root / "src"
        src.mkdir()
        if with_test:
            (src / "test_x.py").write_text(EDIT)
        self.test = src / "test_x.py"
        feats = self.root / "features"
        (feats / "test_x.py").unlink()
        feats.rmdir()
        feats.symlink_to(src)
        return feats

    def test_s1_target_file_untouched_and_reported(self):
        feats = self.swap(with_test=True)
        out = self.hook()
        self.assertEqual(self.test.read_text(), EDIT)
        self.assertTrue(feats.is_symlink())
        self.assertBlocked(out, "features/test_x.py", "could not be restored")

    def test_s2_nothing_created_in_target_dir(self):
        feats = self.swap(with_test=False)
        out = self.hook()
        self.assertFalse(self.test.exists())
        self.assertTrue(feats.is_symlink())
        self.assertBlocked(out, "features/test_x.py", "could not be restored")


if __name__ == "__main__":
    unittest.main()

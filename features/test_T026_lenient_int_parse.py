"""T026 S1-S4: ledger.py --window rejects lenient integer spellings and abbreviated flags."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

LEDGER = Path(__file__).resolve().parent.parent / "tools" / "ledger.py"


class LenientIntParse(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root = base / "repo"
        (self.root / "docs" / "tickets").mkdir(parents=True)
        self.env = {**os.environ, "WF_TRANSCRIPTS": str(base / "none")}

    def tearDown(self):
        self.tmp.cleanup()

    def assert_rejected(self, flag, value):
        r = subprocess.run(["python3", str(LEDGER), str(self.root), flag, value], env=self.env,
                           capture_output=True, text=True, check=False)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(flag, r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertFalse((self.root / "docs/ledger.jsonl").exists())
        self.assertFalse((self.root / "docs/RETRO.md").exists())

    def test_s1_underscore_rejected(self):
        self.assert_rejected("--window", "1_0")

    def test_s2_non_ascii_digit_rejected(self):
        self.assert_rejected("--window", "٣")

    def test_s3_plus_sign_rejected(self):
        self.assert_rejected("--window", "+3")

    def test_s4_abbreviated_flag_rejected(self):
        self.assert_rejected("--win", "3")


if __name__ == "__main__":
    unittest.main()

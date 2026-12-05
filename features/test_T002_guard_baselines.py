"""T002 S1-S3: guard_diff checks each acceptance test against the TEST SHA it was committed under."""
import subprocess
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "tools" / "guard_diff.py"
PASS = "def test_x():\n    assert True\n"


class TwoPairTicket(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.sh("git init -q -b feat && git config user.email t@t && git config user.name t")
        self.write("src/app.py", "def f():\n    return 1\n")
        self.write("features/test_a.py", PASS)
        self.sh("git add -A && git commit -qm A")
        self.a = self.sh("git rev-parse --short HEAD").strip()
        self.write("src/app.py", "def f():\n    return 2\n")
        self.write("features/test_b.py", PASS)
        self.sh("git add -A && git commit -qm B")
        self.b = self.sh("git rev-parse --short HEAD").strip()
        self.ticket(f"TEST SHA: {self.a}\nTESTS: features/test_a.py\nTEST SHA: {self.b}\nTESTS: features/test_b.py\n")

    def tearDown(self):
        self.tmp.cleanup()

    def sh(self, cmd):
        return subprocess.run(cmd, shell=True, cwd=self.root, capture_output=True, text=True, check=True).stdout

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def ticket(self, bv):
        self.write("docs/tickets/T001-x.md",
                   f"---\nid: T001\nstatus: verifying\n---\n## Files\nbudget: 20\n- src/app.py\n## Base validation\n{bv}")

    def guard(self):
        r = subprocess.run(["python3", str(TOOL), "docs/tickets/T001-x.md", "--root", str(self.root)],
                           check=False, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_s1_revision_test_checked_against_own_sha(self):
        code, out = self.guard()
        self.assertEqual(code, 0, out)
        self.assertNotIn("FAIL", out)

    def test_s1_tests_line_before_any_sha_binds_to_first(self):
        self.ticket(f"TESTS: features/test_a.py\nTEST SHA: {self.a}\nTEST SHA: {self.b}\nTESTS: features/test_b.py\n")
        code, out = self.guard()
        self.assertEqual(code, 0, out)

    def test_s2_edit_of_revision_test_fails_naming_file_and_own_sha(self):
        self.write("features/test_b.py", "def test_x():\n    pass\n")
        code, out = self.guard()
        self.assertEqual(code, 1, out)
        line = next(x for x in out.splitlines() if "features/test_b.py" in x and "FAIL" in x)
        self.assertIn(f"since {self.b}", line)

    def test_s2_edit_of_first_group_test_fails_against_first_sha(self):
        self.write("features/test_a.py", "def test_x():\n    pass\n")
        code, out = self.guard()
        self.assertEqual(code, 1, out)
        line = next(x for x in out.splitlines() if "features/test_a.py" in x and "FAIL" in x)
        self.assertIn(f"since {self.a}", line)

    def test_s2_committed_edit_of_first_group_test_after_b_fails(self):
        self.write("features/test_a.py", "def test_x():\n    pass\n")
        self.sh("git add -A && git commit -qm edit")
        code, out = self.guard()
        self.assertEqual(code, 1, out)
        self.assertIn("features/test_a.py", out)

    def test_s3_unknown_sha_fails_loudly(self):
        self.ticket(f"TEST SHA: {self.a}\nTESTS: features/test_a.py\nTEST SHA: deadbeef0\nTESTS: features/test_b.py\n")
        code, out = self.guard()
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL deadbeef0: unknown TEST SHA", out)
        self.assertNotIn("Traceback", out)


if __name__ == "__main__":
    unittest.main()

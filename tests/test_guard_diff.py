"""guard_diff.py against a throwaway git repo."""
import subprocess
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "tools" / "guard_diff.py"

TEST = """from app import price
def test_total():
    assert price(2) == 4
    assert price(0) == 0
def test_neg():
    assert price(-1) == 0
"""


class GuardDiff(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.sh("git init -q -b feat && git config user.email t@t && git config user.name t")
        self.write("src/app.py", "def price(n):\n    return n * 2\n")
        self.write("tests/test_app.py", TEST)
        self.write("features/test_accept.py", "def test_s1():\n    assert True\n")
        self.sh("git add -A && git commit -qm base")
        sha = self.sh("git rev-parse --short HEAD").strip()
        self.write("docs/tickets/T001-x.md", f"---\nid: T001\nstatus: verifying\n---\n## Files\nbudget: 20\n- src/app.py\n"
                   f"## Base validation\nTEST SHA: {sha}\nTESTS: features/test_accept.py\n")

    def tearDown(self):
        self.tmp.cleanup()

    def sh(self, cmd):
        return subprocess.run(cmd, shell=True, cwd=self.root, capture_output=True, text=True, check=True).stdout

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def run_guard(self):
        r = subprocess.run(["python3", str(TOOL), "docs/tickets/T001-x.md", "--root", str(self.root)],
                           check=False, capture_output=True, text=True)
        return r.returncode, r.stdout

    def test_clean_change_passes(self):
        self.write("src/app.py", "def price(n):\n    return max(n, 0) * 2\n")
        self.write("tests/test_app.py", TEST + "    assert price(-5) == 0\n")
        code, out = self.run_guard()
        self.assertEqual(code, 0, out)
        self.assertIn("CHANGED: src/app.py", out)

    def test_acceptance_test_edit_fails(self):
        self.write("features/test_accept.py", "def test_s1():\n    pass\n")
        self.assertEqual(self.run_guard()[0], 1)

    def test_removed_assertion_fails(self):
        self.write("tests/test_app.py", TEST.replace("    assert price(0) == 0\n", ""))
        code, out = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("assertions removed", out)

    def test_skip_marker_fails(self):
        self.write("tests/test_app.py", TEST.replace("def test_neg", "import pytest\n@pytest.mark.skip\ndef test_neg"))
        self.assertIn("skip", self.run_guard()[1])

    def test_mocking_code_under_test_fails(self):
        self.write("src/app.py", "def price(n):\n    return 0\n")
        self.write("tests/test_app.py", TEST + "    with patch('app.price', return_value=4): assert True\n")
        self.assertIn("mocking the code under test", self.run_guard()[1])

    def test_deleted_test_file_fails(self):
        (self.root / "tests/test_app.py").unlink()
        self.assertIn("test file deleted", self.run_guard()[1])

    def test_scope_and_budget_warn_only(self):
        self.write("src/other.py", "\n".join(f"x{i} = {i}" for i in range(30)) + "\n")
        code, out = self.run_guard()
        self.assertEqual(code, 0, out)
        self.assertIn("WARN src/other.py: not in ## Files", out)
        self.assertIn("budget 20", out)


if __name__ == "__main__":
    unittest.main()

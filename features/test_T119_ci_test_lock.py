"""T119 S1-S8: guard_diff --base runs the test lock for tickets built in a PR; ci_gen wires it into CI."""
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GUARD = REPO / "tools" / "guard_diff.py"
CI_GEN = REPO / "tools" / "ci_gen.py"
TEST_A = "def test_a():\n    assert 1 == 1\n"
TEST_OTHER = "def test_o():\n    assert 1 == 1\n    assert 2 == 2\n"


class Repo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.sh("git init -q -b main && git config user.email t@t && git config user.name t")
        self.write("README.md", "x\n")
        self.commit("B")
        self.base = self.sh("git rev-parse HEAD").strip()
        self.sh("git checkout -q -b feat")

    def sh(self, cmd):
        return subprocess.run(cmd, shell=True, cwd=self.root, capture_output=True, text=True, check=True).stdout

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self, msg):
        self.sh(f"git add -A && git commit -qm '{msg}'")
        return self.sh("git rev-parse --short HEAD").strip()

    def ticket(self, tid, status, sha=None, tests="tests/test_a.py"):
        bv = f"## Base validation\nTEST SHA: {sha}\nTESTS: {tests}\n" if sha else ""
        self.write(f"docs/tickets/{tid}-x.md",
                   f"---\nid: {tid}\nstatus: {status}\n---\n## Files\nbudget: 50\n- src/a.py\n{bv}")

    def built_branch(self):
        """T900 base-validated on the branch: tests committed, then the ticket records that SHA."""
        self.write("tests/test_a.py", TEST_A)
        self.write("tests/test_other.py", TEST_OTHER)
        sha = self.commit("tests")
        self.ticket("T900", "verifying", sha)
        self.commit("ticket")
        return sha

    def guard(self, *args, root=None, tool=GUARD):
        r = subprocess.run(["python3", str(tool), *args, "--root", str(root or self.root)],
                           capture_output=True, text=True, check=False)
        return r.returncode, r.stdout + r.stderr


class Lock(Repo):
    def test_S1_changed_acceptance_test_fails(self):
        sha = self.built_branch()
        self.write("tests/test_a.py", "def test_a():\n    pass\n")
        self.commit("edit")
        code, out = self.guard("--base", self.base)
        self.assertIn("LOCK T900: fail", out)
        self.assertTrue(any("FAIL" in x and "tests/test_a.py" in x and f"since {sha}" in x
                            for x in out.splitlines()), out)
        self.assertEqual(code, 1, out)

    def test_S2_source_only_changes_pass(self):
        self.built_branch()
        self.write("src/a.py", "x = 1\n")
        self.commit("src")
        code, out = self.guard("--base", self.base)
        self.assertIn("LOCK T900: ok", out)
        self.assertIn("GUARD: 0 fail", out)
        self.assertEqual(code, 0, out)

    def test_S3_old_ticket_skipped_and_none(self):
        self.sh("git checkout -q main")
        self.write("tests/test_old.py", TEST_A)
        sha = self.commit("old tests")
        self.ticket("T800", "done", sha, "tests/test_old.py")
        self.commit("old ticket")
        self.base = self.sh("git rev-parse HEAD").strip()
        self.sh("git checkout -q -b feat2")
        code, out = self.guard("--base", self.base)
        self.assertIn("LOCK: none", out)
        self.assertEqual(code, 0, out)
        self.write("docs/tickets/T800-x.md", (self.root / "docs/tickets/T800-x.md").read_text() + "note\n")
        self.write("features/test_new.py", TEST_A)
        self.commit("note and new feature test")
        code, out = self.guard("--base", self.base)
        self.assertIn("LOCK T800: skipped", out)
        self.assertIn("REASON", out)
        self.assertNotIn("FAIL", out)
        self.assertEqual(code, 0, out)

    def test_S4_built_without_sha_fails_draft_skipped(self):
        self.ticket("T901", "done")
        self.ticket("T902", "draft")
        self.commit("tickets")
        code, out = self.guard("--base", self.base)
        self.assertIn("LOCK T901: fail", out)
        self.assertIn("LOCK T902: skipped", out)
        lines = out.splitlines()
        for tid in ("T901", "T902"):
            i = next(n for n, x in enumerate(lines) if x.startswith(f"LOCK {tid}:"))
            self.assertTrue(lines[i + 1].startswith("REASON"), out)
        self.assertEqual(code, 1, out)

    def test_S5_full_guard_assertions_removed(self):
        self.built_branch()
        self.write("tests/test_other.py", "def test_o():\n    assert 1 == 1\n")
        self.commit("weaken")
        code, out = self.guard("--base", self.base)
        self.assertIn("LOCK T900: fail", out)
        self.assertTrue(any("FAIL" in x and "tests/test_other.py" in x and "assertions removed" in x
                            for x in out.splitlines()), out)
        self.assertEqual(code, 1, out)

    def test_S6_unknown_base_is_config_error(self):
        code, out = self.guard("--base", "no-such-ref")
        self.assertEqual(code, 2, out)
        self.assertIn("REASON", out)
        self.assertNotIn("Traceback", out)


class CiWiring(unittest.TestCase):
    def make(self, vendor=False):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        (root / ".claude").mkdir()
        (root / ".claude" / "verify-harness.yaml").write_text(
            "verbs:\n  test: echo t\n  lint: echo l\nfixtures: {}\n")
        args = ["python3", str(CI_GEN), "--root", str(root)] + (["--vendor"] if vendor else [])
        r = subprocess.run(args, capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return root, (root / ".github/workflows/ci.yml").read_text()

    def lock_step(self, text, tools):
        self.assertIn("name: test-lock", text)
        i = text.index("name: test-lock")
        self.assertLess(i, text.index("name: test\n"))
        self.assertLess(i, text.index("name: lint\n"))
        block = text[i:].split("      - ")[0]
        self.assertIn("if: github.event_name == 'pull_request'", block)
        self.assertIn(f"run: python3 {tools}/guard_diff.py --base ${{{{ github.event.pull_request.base.sha }}}}",
                      block)

    def test_S7_ci_yml_step_and_repo_current(self):
        _, text = self.make()
        self.lock_step(text, "tools")
        r = subprocess.run(["python3", str(CI_GEN), "--root", str(REPO), "--check"],
                           capture_output=True, text=True, check=False)
        self.assertIn("CI ci.yml: current", r.stdout + r.stderr)

    def test_S8_vendored_guard(self):
        root, text = self.make(vendor=True)
        self.lock_step(text, ".claude/wf")
        self.assertTrue((root / ".claude/wf/guard_diff.py").is_file())
        r = subprocess.run(["python3", str(CI_GEN), "--root", str(root), "--check"],
                           capture_output=True, text=True, check=False)
        self.assertIn("CI vendor: current", r.stdout + r.stderr)
        helper = Lock("test_S1_changed_acceptance_test_fails")
        helper.setUp()
        helper.built_branch()
        helper.write("tests/test_a.py", "def test_a():\n    pass\n")
        helper.commit("edit")
        code, out = helper.guard("--base", helper.base, tool=root / ".claude/wf/guard_diff.py")
        self.assertIn("LOCK T900: fail", out)
        self.assertEqual(code, 1, out)
        helper.doCleanups()


if __name__ == "__main__":
    unittest.main()

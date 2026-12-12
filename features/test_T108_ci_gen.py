"""T108 S1-S8: tools/ci_gen.py turns committed harness verbs into .github/workflows/ci.yml."""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "tools" / "ci_gen.py"
CI = Path(".github") / "workflows" / "ci.yml"
RUN = "python3 tools/run_verb.py {} --ticket ci"


class Base(unittest.TestCase):
    def make_repo(self, verbs=None, harness=None, local=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        (root / ".claude").mkdir()
        if harness is None and verbs is not None:
            harness = "verbs:\n" + "".join(f"  {k}: {v}\n" for k, v in verbs.items()) + "fixtures: {}\n"
        if harness is not None:
            (root / ".claude" / "verify-harness.yaml").write_text(harness)
        if local is not None:
            (root / ".claude" / "verify-harness.local.yaml").write_text(local)
        return root

    def gen(self, root, *args):
        r = subprocess.run(["python3", str(TOOL), "--root", str(root), *args], capture_output=True,
                           text=True, check=False)
        return r.returncode, r.stdout + r.stderr

    def text(self, root):
        return (root / CI).read_text()


class CiGen(Base):
    def test_S1_generate_workflow(self):
        """S1 Generate a workflow from harness verbs."""
        root = self.make_repo({"test": "python3 -m unittest", "lint": "echo lint"})
        code, out = self.gen(root)
        self.assertIn("CI ci.yml: written", out)
        self.assertEqual(code, 0, out)
        t = self.text(root)
        self.assertRegex(t, r"(?m)^\s*pull_request:")
        self.assertRegex(t, r"(?m)^\s*push:")
        self.assertIn("main", t)
        self.assertRegex(t, r"(?m)^  ci:\s*$")
        self.assertIn("fetch-depth: 0", t)
        a, b = t.find(RUN.format("test")), t.find(RUN.format("lint"))
        self.assertTrue(0 <= a < b, "verb steps missing or out of order")
        self.assertIn("if: always()", t)
        self.assertIn(".claude/workflow-state/logs/", t)
        self.assertGreater(t.find("if: always()"), b)

    def test_S2_same_bytes_and_check_current(self):
        """S2 Same harness, same bytes; check says current."""
        root = self.make_repo({"test": "python3 -m unittest", "lint": "echo lint"})
        self.assertEqual(self.gen(root)[0], 0)
        first = (root / CI).read_bytes()
        code, out = self.gen(root)
        self.assertEqual(code, 0, out)
        self.assertEqual((root / CI).read_bytes(), first)
        self.assertTrue(first.endswith(b"\n") and not first.endswith(b"\n\n"))
        code, out = self.gen(root, "--check")
        self.assertIn("CI ci.yml: current", out)
        self.assertEqual(code, 0, out)

    def test_S3_drift_fails_and_check_does_not_write(self):
        """S3 Drift is a failure and check does not write."""
        root = self.make_repo({"test": "python3 -m unittest", "lint": "echo lint"})
        self.assertEqual(self.gen(root)[0], 0)
        before = (root / CI).read_bytes()
        h = root / ".claude" / "verify-harness.yaml"
        h.write_text(h.read_text().replace("  lint:", "  style:"))
        code, out = self.gen(root, "--check")
        self.assertIn("CI ci.yml: drift", out)
        self.assertEqual(code, 1, out)
        self.assertEqual((root / CI).read_bytes(), before)

    def test_S4_missing_workflow_fails_check(self):
        """S4 Missing workflow is a failure under check."""
        root = self.make_repo({"test": "python3 -m unittest"})
        code, out = self.gen(root, "--check")
        self.assertIn("CI ci.yml: missing", out)
        self.assertEqual(code, 1, out)
        self.assertFalse((root / CI).exists())

    def test_S5_no_verbs_is_config_error(self):
        """S5 No verbs is a config error."""
        for root in (self.make_repo(), self.make_repo(harness="fixtures: {}\ncleanup: []\n")):
            code, out = self.gen(root)
            self.assertRegex(out, r"(?m)^REASON ")
            self.assertEqual(code, 2, out)
            self.assertFalse((root / CI).exists())

    def test_S6_setup_steps_and_sha_pins(self):
        """S6 Setup steps follow command words; actions are SHA-pinned."""
        root = self.make_repo({"test": "python3 -m unittest", "lint": "uvx ruff check .",
                               "e2e": "npx playwright test"})
        self.assertEqual(self.gen(root)[0], 0)
        t = self.text(root)
        for action in ("actions/setup-python", "astral-sh/setup-uv", "actions/setup-node"):
            self.assertIn(action + "@", t)
        uses = re.findall(r"(?m)^\s*(?:-\s*)?uses:\s*(\S+)", t)
        self.assertTrue(uses)
        for u in uses:
            self.assertRegex(u, r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
        root = self.make_repo({"test": "python3 -m unittest"})
        self.assertEqual(self.gen(root)[0], 0)
        t = self.text(root)
        self.assertIn("actions/setup-python@", t)
        self.assertNotIn("setup-uv", t)
        self.assertNotIn("setup-node", t)

    def test_S7_local_only_verbs_never_reach_ci(self):
        """S7 Local-only verbs never reach CI."""
        root = self.make_repo({"test": "python3 -m unittest"},
                              local="verbs:\n  secret_local: echo hi\n")
        code, out = self.gen(root)
        self.assertEqual(code, 0, out)
        self.assertNotIn("secret_local", self.text(root))
        code, out = self.gen(root, "--check")
        self.assertIn("CI ci.yml: current", out)
        self.assertEqual(code, 0, out)

    def test_S8_this_repo_ci_is_current(self):
        """S8 This repo's committed ci.yml is current and runs the feature suite."""
        code, out = self.gen(REPO, "--check")
        self.assertIn("CI ci.yml: current", out)
        self.assertEqual(code, 0, out)
        harness = (REPO / ".claude" / "verify-harness.yaml").read_text()
        self.assertRegex(harness, r"(?m)^  features:\s*\S")
        t = (REPO / CI).read_text()
        for v in ("test", "lint", "features"):
            self.assertIn(RUN.format(v), t)


if __name__ == "__main__":
    unittest.main()

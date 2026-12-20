"""T157: one working-agreement source (prompts/agreement.md) renders to CLAUDE.md and AGENTS.md."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEN = ROOT / "tools" / "gen.py"


class Agreement(unittest.TestCase):
    def gen(self, root, host, *extra):
        flag = ["--host", host] if host == "claude" else ["--agreement", host]
        return subprocess.run([sys.executable, str(GEN), *flag, "--root", str(root), *extra],
                              capture_output=True, text=True, check=False)

    def project(self):
        root = Path(tempfile.mkdtemp())
        (root / "prompts" / "roles").mkdir(parents=True)
        (root / "prompts" / "agreement.md").write_text("---\nname: agreement\ndescription: d\n---\n# Rules\n- a\n")
        return root

    def test_each_host_gets_its_file_and_check_passes(self):
        root = self.project()
        for host, name in (("claude", "CLAUDE.md"), ("codex", "AGENTS.md"), ("opencode", "AGENTS.md")):
            self.assertEqual(self.gen(root, host).returncode, 0)
            self.assertTrue((root / name).read_text().endswith("# Rules\n- a\n"))
            self.assertEqual(self.gen(root, host, "--check").returncode, 0)

    def test_drift_and_hand_written(self):
        root = self.project()
        self.gen(root, "codex")
        (root / "AGENTS.md").write_text((root / "AGENTS.md").read_text() + "x\n")
        self.assertEqual(self.gen(root, "codex", "--check").returncode, 1)
        (root / "AGENTS.md").write_text("mine\n")
        self.assertEqual(self.gen(root, "codex").returncode, 2)
        self.assertEqual((root / "AGENTS.md").read_text(), "mine\n")

    def test_repo_files_are_current_and_short(self):
        for host in ("claude", "codex"):
            self.assertEqual(self.gen(ROOT, host, "--check").returncode, 0)
        self.assertLessEqual(len((ROOT / "CLAUDE.md").read_text().splitlines()), 40)


if __name__ == "__main__":
    unittest.main()

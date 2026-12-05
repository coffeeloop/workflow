"""T010 acceptance: gate.py reads RESULT lines anywhere in the latest ## Verify. Run: python3 -m unittest discover features"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"

TICKET = """---
id: T001
status: verifying
ui: false
---
## Goal
Show the map.
## Scenarios
Scenario: S1 map renders
## Base validation
TEST SHA: {sha}
TESTS: tests/e2e/map.spec.ts
## Verify 2026-11-28
{verify}
## Review
- src/map.ts:1 - fine
"""


def git(root, *a):
    return subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *a], cwd=root, check=True,
                          capture_output=True, text=True).stdout.strip()


class GateResultLines(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "docs/tickets").mkdir(parents=True)
        (self.root / ".claude").mkdir()
        (self.root / "src").mkdir()
        (self.root / "src/map.ts").write_text("export const x = 1\n")
        (self.root / "docs/backlog.md").write_text("| id | title |\n")
        (self.root / ".claude/verify-harness.yaml").write_text("verbs:\n  test: echo ok\n")
        git(self.root, "init", "-q", "-b", "feat")
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "base")
        self.sha = git(self.root, "rev-parse", "HEAD")

    def tearDown(self):
        self.tmp.cleanup()

    def tool(self, name, *args):
        return subprocess.run([sys.executable, str(TOOLS / name), *args, "--root", str(self.root)],
                              capture_output=True, text=True, check=False, env={**os.environ, "WF_NO_GITHUB": "1"})

    def gate(self, verify):
        (self.root / "docs/tickets/T001-map.md").write_text(TICKET.format(sha=self.sha, verify=verify))
        self.assertEqual(self.tool("run_verb.py", "test", "--ticket", "T001").returncode, 0)
        return self.tool("gate.py", "docs/tickets/T001-map.md")

    def test_s1_result_after_guard_line_is_seen(self):
        r = self.gate("GUARD: 0 fail, 0 warn\nRESULT S1: pass")
        self.assertNotIn("has no RESULT lines", r.stdout)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_s2_later_failing_result_blocks_done(self):
        r = self.gate("RESULT S1: pass\nRESULT S2: fail\nRESULT S3: not run")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("RESULT S2: fail", r.stdout)
        self.assertIn("RESULT S3: not run", r.stdout)


if __name__ == "__main__":
    unittest.main()

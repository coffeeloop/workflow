"""T118 S1-S3: gate.py treats untracked code as a change since the evidence ran."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATE = REPO / "tools" / "gate.py"
sys.path.insert(0, str(REPO / "tools"))
import wflib as wf

TICKET = """---
id: T001
status: verifying
ui: false
---
## Goal
x
## Scenarios
Scenario: S1 x
## Base validation
TEST SHA: {sha}
TESTS: tests/test_x.py
## Verify 2026-12-13
RESULT S1: pass
RUN test: pass
## Review
- src/a.py:1 - fine
"""


def git(root, *a):
    return subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *a], cwd=root, check=True,
                          capture_output=True, text=True).stdout.strip()


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for d in ("docs/tickets", ".claude", "src"):
            (self.root / d).mkdir(parents=True)
        (self.root / "src/a.py").write_text("x = 1\n")
        (self.root / ".gitignore").write_text("build/\n")
        self.harness("verbs:\n  test: echo ok\n")
        git(self.root, "init", "-q", "-b", "feat")
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "base")
        sha = git(self.root, "rev-parse", "HEAD")
        (self.root / "docs/tickets/T001-x.md").write_text(TICKET.format(sha=sha))
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "ticket")

    def harness(self, text):
        (self.root / ".claude/verify-harness.yaml").write_text(text)

    def gate(self):
        return subprocess.run([sys.executable, str(GATE), "docs/tickets/T001-x.md", "--root", str(self.root)],
                              capture_output=True, text=True, check=False)

    def evidence(self, verb="test"):
        if verb == "smoke":
            head = git(self.root, "rev-parse", "HEAD")
            wf.write_run(self.root, "T001", "smoke", {"result": "pass", "errors": [], "allowed": [], "shots": [],
                                                      "head": head})
            return
        r = subprocess.run([sys.executable, str(REPO / "tools" / "run_verb.py"), "test", "--ticket", "T001",
                            "--root", str(self.root)], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def write(self, rel, text="x = 2\n"):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p


class T118(Base):
    def test_s1_untracked_code_after_evidence_is_stale(self):
        self.evidence()
        self.assertEqual(self.gate().returncode, 0, self.gate().stdout)
        self.write("docs/notes.md", "n\n")
        self.write(".claude/scratch.txt", "n\n")
        self.write("build/out.js", "n\n")
        r = self.gate()
        self.assertEqual(r.returncode, 0, r.stdout)
        new = self.write("src/new.py")
        r = self.gate()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("REASON `test` evidence is stale", r.stdout)
        self.assertIn("GATE T001: fail", r.stdout)
        new.unlink()
        r = self.gate()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("GATE T001: pass", r.stdout)

    def test_s2_untracked_code_makes_smoke_stale(self):
        self.harness("verbs:\n  test: echo ok\nsmoke:\n  build: echo built\n  preview: echo serve\n")
        self.evidence()
        self.evidence("smoke")
        r = self.gate()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.write("src/new.py")
        r = self.gate()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("REASON smoke evidence is stale", r.stdout)

    def test_s3_untracked_code_present_at_evidence_time_is_stale(self):
        self.write("src/new.py")
        self.evidence()
        r = self.gate()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("REASON `test` evidence is stale", r.stdout)


if __name__ == "__main__":
    unittest.main()

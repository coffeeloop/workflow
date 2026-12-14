"""T120 S1-S8: gate.py --base runs the done gate for tickets a PR marks done, on CI's own evidence."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATE = REPO / "tools" / "gate.py"
CI_GEN = REPO / "tools" / "ci_gen.py"
HARNESS = "verbs:\n  test: echo ok\ngate_verbs: [test]\n"
SMOKE = "smoke:\n  build: echo built\n  preview: echo serve\n"


def ticket(tid, status, result="pass"):
    return (f"---\nid: {tid}\nstatus: {status}\nui: false\n---\n## Goal\nx\n## Scenarios\nScenario: S1 x\n"
            f"## Verify 2026-12-13\nRESULT S1: {result}\n## Review\n- src/a.py:1 - fine\n")


class Repo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.sh("git init -q -b main && git config user.email t@t && git config user.name t")
        self.write("src/a.py", "x = 1\n")
        self.write(".claude/verify-harness.yaml", HARNESS)
        self.write(".gitignore", ".claude/workflow-state/\n")

    def sh(self, cmd):
        return subprocess.run(cmd, shell=True, cwd=self.root, capture_output=True, text=True, check=True).stdout

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self, msg="c"):
        self.sh(f"git add -A && git commit -qm '{msg}'")

    def head(self):
        return self.sh("git rev-parse HEAD").strip()

    def branch(self, tickets, base_tickets=()):
        """main holds base_tickets; branch adds/edits `tickets` ({id: (status, result)}). Returns the base sha."""
        for tid, status, result in base_tickets:
            self.write(f"docs/tickets/{tid}-x.md", ticket(tid, status, result))
        self.commit("B")
        base = self.head()
        self.sh("git checkout -q -b feat")
        for tid, status, result in tickets:
            self.write(f"docs/tickets/{tid}-x.md", ticket(tid, status, result))
        self.commit("pr")
        return base

    def evidence(self, verb="test", result="pass"):
        d = self.root / ".claude/workflow-state/logs"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"ci-{verb}.json").write_text(json.dumps({"ticket": "ci", "verb": verb, "result": result,
                                                       "errors": [] if result == "pass" else ["boom"],
                                                       "head": self.head()}))

    def gate(self, base):
        r = subprocess.run(["python3", str(GATE), "--base", base, "--root", str(self.root)],
                           capture_output=True, text=True, check=False)
        return r.returncode, r.stdout + r.stderr


class Gate(Repo):
    def test_S1_failing_gate_fails_ci(self):
        base = self.branch([("T900", "done", "fail"), ("T901", "done", "pass")], [("T900", "building", "pass")])
        self.evidence()
        code, out = self.gate(base)
        self.assertIn("REASON RESULT S1: fail", out)
        self.assertIn("GATE T900: fail", out)
        self.assertIn("GATE T901: pass", out)
        self.assertEqual(code, 1, out)

    def test_S2_passing_gate_on_ci_evidence(self):
        base = self.branch([("T900", "done", "pass")], [("T900", "building", "pass")])
        self.evidence()
        self.assertFalse((self.root / ".claude/workflow-state/logs/T900-test.json").exists())
        code, out = self.gate(base)
        self.assertIn("GATE T900: pass", out)
        self.assertNotIn("run_verb.py test --ticket T900", out)
        self.assertEqual(code, 0, out)

    def test_S3_only_newly_done_tickets_gated(self):
        base = self.branch([("T800", "done", "fail"), ("T901", "building", "pass")], [("T800", "done", "fail")])
        self.write("docs/tickets/T800-x.md", ticket("T800", "done", "fail") + "note\n")
        self.commit("note")
        code, out = self.gate(base)
        self.assertIn("GATE: none", out)
        self.assertNotIn("GATE T800", out)
        self.assertNotIn("GATE T901", out)
        self.assertEqual(code, 0, out)

    def test_S4_missing_or_failed_ci_evidence(self):
        base = self.branch([("T900", "done", "pass")], [("T900", "building", "pass")])
        code, out = self.gate(base)
        self.assertTrue(any(x.startswith("REASON") and "test" in x for x in out.splitlines()), out)
        self.assertIn("GATE T900: fail", out)
        self.assertEqual(code, 1, out)
        self.evidence(result="fail")
        code, out = self.gate(base)
        self.assertTrue(any(x.startswith("REASON") and "test" in x for x in out.splitlines()), out)
        self.assertIn("GATE T900: fail", out)
        self.assertEqual(code, 1, out)

    def test_S5_smoke_skipped_in_ci(self):
        self.write(".claude/verify-harness.yaml", HARNESS + SMOKE)
        base = self.branch([("T900", "done", "pass")], [("T900", "building", "pass")])
        self.evidence()
        code, out = self.gate(base)
        self.assertIn("SKIP T900: smoke (local gate only)", out)
        self.assertIn("GATE T900: pass", out)
        self.assertEqual(code, 0, out)

    def test_S6_unknown_base_is_usage_error(self):
        self.branch([("T900", "done", "pass")])
        code, out = self.gate("nosuchref")
        self.assertIn("REASON", out)
        self.assertNotIn("Traceback", out)
        self.assertEqual(code, 2, out)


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

    def gate_step(self, text, tools):
        self.assertIn("name: gate", text)
        i = text.index("name: gate")
        self.assertGreater(i, text.index("name: test\n"))
        self.assertGreater(i, text.index("name: lint\n"))
        self.assertLess(i, text.index("actions/upload-artifact"))
        block = text[i:].split("      - ")[0]
        self.assertIn("if: github.event_name == 'pull_request'", block)
        self.assertIn(f"run: python3 {tools}/gate.py --base ${{{{ github.event.pull_request.base.sha }}}}", block)

    def test_S7_ci_yml_step_and_repo_current(self):
        _, text = self.make()
        self.gate_step(text, "tools")
        r = subprocess.run(["python3", str(CI_GEN), "--root", str(REPO), "--check"],
                           capture_output=True, text=True, check=False)
        self.assertIn("CI ci.yml: current", r.stdout + r.stderr)

    def test_S8_vendored_gate(self):
        root, text = self.make(vendor=True)
        self.gate_step(text, ".claude/wf")
        self.assertTrue((root / ".claude/wf/gate.py").is_file())
        self.assertTrue((root / ".claude/wf/ci_gen.py").is_file())
        r = subprocess.run(["python3", str(CI_GEN), "--root", str(root), "--check"],
                           capture_output=True, text=True, check=False)
        self.assertIn("CI vendor: current", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()

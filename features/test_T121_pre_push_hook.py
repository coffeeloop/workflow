"""T121 S1-S7: a git pre-push hook runs the test lock and the done gate and refuses a failing push."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PREPUSH = REPO / "tools" / "prepush.py"
CI_GEN = REPO / "tools" / "ci_gen.py"
HARNESS = "verbs:\n  test: echo ok\ngate_verbs: [test]\n"


def ticket(status, result="pass", sha=None):
    base = f"## Base validation\nTEST SHA: {sha}\nTESTS: features/test_x.py\n" if sha else ""
    return (f"---\nid: T900\nstatus: {status}\nui: false\n---\n## Goal\nx\n## Scenarios\nScenario: S1 x\n{base}"
            f"## Verify 2026-12-13\nRESULT S1: {result}\n## Review\n- src/a.py:1 - fine\n")


class Repo(unittest.TestCase):
    vendored = False

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "work"
        self.remote = self.tmp / "origin.git"
        self.root.mkdir()
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.remote)], check=True)
        self.sh("git init -q -b main && git config user.email t@t && git config user.name t")
        self.sh(f"git remote add origin {self.remote}")
        self.write("src/a.py", "x = 1\n")
        self.write(".claude/verify-harness.yaml", HARNESS)
        self.write(".gitignore", ".claude/workflow-state/\ntools/\n")
        if self.vendored:
            self.run_tool(CI_GEN, "--vendor")
        else:
            shutil.copytree(REPO / "tools", self.root / "tools", ignore=shutil.ignore_patterns("__pycache__"))

    def sh(self, cmd, check=True):
        return subprocess.run(cmd, shell=True, cwd=self.root, capture_output=True, text=True, check=check)

    def run_tool(self, tool, *args):
        r = subprocess.run(["python3", str(tool), *args, "--root", str(self.root)],
                           capture_output=True, text=True, check=False)
        return r.returncode, r.stdout + r.stderr

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self, msg="c"):
        self.sh(f"git add -A && git commit -qm '{msg}'")

    def head(self):
        return self.sh("git rev-parse HEAD").stdout.strip()

    def install(self):
        return self.run_tool(PREPUSH, "--install")

    def push(self, ref="HEAD"):
        r = self.sh(f"git push origin {ref}", check=False)
        return r.returncode, r.stdout + r.stderr

    def on_remote(self, branch="feat"):
        r = subprocess.run(["git", "--git-dir", str(self.remote), "rev-parse", "--verify", "-q", f"refs/heads/{branch}"],
                           capture_output=True, text=True, check=False)
        return r.stdout.strip() if r.returncode == 0 else None

    def record(self, name, result="pass"):
        d = self.root / ".claude/workflow-state/logs"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{name}.json").write_text(json.dumps({"ticket": name.split("-")[0], "verb": name.split("-")[1],
                                                    "result": result, "errors": [], "head": self.head()}))

    def push_main(self):
        self.commit("base")
        self.sh("git push -q origin main")

    def done_branch(self, result):
        """main holds T900 building with a TEST SHA and is on origin; branch `feat` marks it done."""
        self.write("features/test_x.py", "x = 1\n")
        self.commit("tests")
        sha = self.head()
        self.write("docs/tickets/T900-x.md", ticket("building", "pass", sha))
        self.push_main()
        self.sh("git checkout -q -b feat")
        self.write("docs/tickets/T900-x.md", ticket("done", result, sha))
        self.commit("done")
        self.install()

    def locked_branch(self):
        """origin has main; branch `feat` adds a ticket with a TEST SHA, then edits the locked test."""
        self.push_main()
        self.sh("git checkout -q -b feat")
        self.write("features/test_x.py", "x = 1\n")
        self.commit("tests")
        self.write("docs/tickets/T900-x.md", ticket("building", "pass", self.head()))
        self.commit("ticket")
        self.write("features/test_x.py", "x = 2\n")
        self.commit("tamper")
        self.install()


class Push(Repo):
    def test_S1_locked_test_change_refused(self):
        self.locked_branch()
        code, out = self.push()
        self.assertNotEqual(code, 0, out)
        self.assertRegex(out, r"(?m)^FAIL features/test_x\.py")
        self.assertIn("PREPUSH: fail", out)
        self.assertIsNone(self.on_remote())

    def test_S2_failing_gate_refused(self):
        self.done_branch("fail")
        self.record("T900-test")
        code, out = self.push()
        self.assertNotEqual(code, 0, out)
        self.assertIn("REASON RESULT S1: fail", out)
        self.assertIn("GATE T900: fail", out)
        self.assertIn("PREPUSH: fail", out)
        self.assertIsNone(self.on_remote())

    def test_S3_clean_push_on_local_records(self):
        self.done_branch("pass")
        self.record("T900-test")
        self.assertFalse((self.root / ".claude/workflow-state/logs/ci-test.json").exists())
        code, out = self.push()
        self.assertEqual(code, 0, out)
        self.assertNotIn("ci-test.json", out)
        self.assertIn("GATE T900: pass", out)
        self.assertIn("PREPUSH: pass", out)
        self.assertEqual(self.on_remote(), self.head())

    def test_S4_ci_record_does_not_count(self):
        self.done_branch("pass")
        self.record("ci-test")
        code, out = self.push()
        self.assertNotEqual(code, 0, out)
        self.assertTrue(any(x.startswith("REASON") and "test" in x for x in out.splitlines()), out)
        self.assertIn("GATE T900: fail", out)
        self.assertIn("PREPUSH: fail", out)
        self.assertIsNone(self.on_remote())

    def test_S5a_no_remote_main(self):
        self.commit("base")
        self.sh("git checkout -q -b feat")
        self.write("src/b.py", "y = 1\n")
        self.commit("b")
        self.install()
        code, out = self.push()
        self.assertEqual(code, 0, out)
        self.assertIn("SKIP pre-push: no origin/main to compare against", out)
        self.assertEqual(self.on_remote(), self.head())

    def test_S5b_delete_and_not_checked_out(self):
        self.push_main()
        self.sh("git branch somebranch && git push -q origin somebranch")
        self.sh("git checkout -q -b feat")
        self.write("src/b.py", "y = 1\n")
        self.commit("b")
        self.install()
        code, out = self.push(":somebranch")
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"SKIP pre-push: \S+ deleted")
        self.assertIsNone(self.on_remote("somebranch"))
        self.sh("git branch other HEAD~1")
        code, out = self.push("other")
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"SKIP pre-push: \S+ is not checked out")
        self.assertIsNotNone(self.on_remote("other"))


class Install(Repo):
    def hook(self):
        return self.root / ".git/hooks/pre-push"

    def test_S6_install_idempotent_and_keeps_foreign(self):
        code, out = self.install()
        self.assertEqual(code, 0, out)
        self.assertIn("PREPUSH hook: installed", out)
        self.assertTrue(self.hook().is_file())
        self.assertTrue(self.hook().stat().st_mode & 0o111, "hook not executable")
        first = self.hook().read_bytes()
        code, out = self.install()
        self.assertEqual(code, 0, out)
        self.assertIn("PREPUSH hook: current", out)
        self.assertNotIn("installed", out)
        self.assertEqual(self.hook().read_bytes(), first)
        foreign = b"#!/bin/sh\necho mine\n"
        self.hook().write_bytes(foreign)
        code, out = self.install()
        self.assertEqual(code, 0, out)
        self.assertIn("PREPUSH hook: kept (existing pre-push hook)", out)
        self.assertEqual(self.hook().read_bytes(), foreign)


class Vendored(Repo):
    vendored = True

    def test_S7_vendored_hook(self):
        self.assertTrue((self.root / ".claude/wf/prepush.py").is_file())
        code, out = self.run_tool(CI_GEN, "--check")
        self.assertIn("CI vendor: current", out)
        r = subprocess.run(["python3", str(self.root / ".claude/wf/prepush.py"), "--install", "--root", str(self.root)],
                           capture_output=True, text=True, check=False)
        self.assertIn("PREPUSH hook: installed", r.stdout + r.stderr)
        text = (self.root / ".git/hooks/pre-push").read_text()
        self.assertIn(".claude/wf/prepush.py", text)
        self.assertNotIn("tools/prepush.py", text.replace(".claude/wf/prepush.py", ""))
        self.push_main()
        self.sh("git checkout -q -b feat")
        self.write("features/test_x.py", "x = 1\n")
        self.commit("tests")
        self.write("docs/tickets/T900-x.md", ticket("building", "pass", self.head()))
        self.commit("ticket")
        self.write("features/test_x.py", "x = 2\n")
        self.commit("tamper")
        code, out = self.push()
        self.assertNotEqual(code, 0, out)
        self.assertIn("PREPUSH: fail", out)
        self.assertIsNone(self.on_remote())

    def test_S7_skill_installs_hook(self):
        self.assertIn("prepush.py --install", (REPO / "skills/init-project/SKILL.md").read_text())


if __name__ == "__main__":
    unittest.main()

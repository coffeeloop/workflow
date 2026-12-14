"""T110 S1-S8: /init-project generates a vendored-runner ci.yml; the done gate fails on drift."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "tools" / "ci_gen.py"
GATE = REPO / "tools" / "gate.py"
CI = Path(".github") / "workflows" / "ci.yml"
SHA_USE = r"[\w.-]+/[\w./-]+@[0-9a-f]{40}"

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


def vendor_set(base):
    """Relative paths of the vendor set under a tools-like directory."""
    names = {"run_verb.py", "wflib.py"}
    names |= {f"wfcore/{p.name}" for p in (base / "wfcore").glob("*.py")}
    return names


class Base(unittest.TestCase):
    def make_repo(self, verbs, files=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        (root / ".claude").mkdir()
        (root / ".claude" / "verify-harness.yaml").write_text(
            "verbs:\n" + "".join(f"  {k}: {v}\n" for k, v in verbs.items()) + "fixtures: {}\n")
        for rel, text in (files or {}).items():
            (root / rel).write_text(text)
        return root

    def gen(self, root, *args, tool=TOOL):
        r = subprocess.run([sys.executable, str(tool), "--root", str(root), *args], capture_output=True,
                           text=True, check=False)
        return r.returncode, r.stdout + r.stderr

    def text(self, root):
        return (root / CI).read_text()

    def first_verb(self, t, verb="test"):
        i = re.search(rf"run:\s*python3 \S*run_verb\.py {verb} --ticket ci", t)
        self.assertTrue(i, "verb step missing")
        return i.start()

    def before_verb(self, t, pattern, verb="test"):
        m = re.search(pattern, t)
        self.assertTrue(m, f"missing {pattern!r} in:\n{t}")
        self.assertLess(m.start(), self.first_verb(t, verb), f"{pattern!r} comes after the first verb step")


class Node(Base):
    PLAIN: ClassVar[dict] = {"test": "python3 -m unittest"}

    def node_repo(self, lock=None, pkg='{"name": "x"}', extra=None):
        files = {"package.json": pkg}
        for lk in ([lock] if isinstance(lock, str) else lock or []):
            files[lk] = ""
        files.update(extra or {})
        return self.make_repo(self.PLAIN, files)

    def test_S1_node_manifests(self):
        """S1 Node manifests add setup-node and the lockfile's install."""
        cases = [
            ("package-lock.json", r"run:\s*npm ci\s*$", False),
            ("pnpm-lock.yaml", r"run:\s*pnpm install --frozen-lockfile\s*$", True),
            ("yarn.lock", r"run:\s*yarn install --frozen-lockfile\s*$", False),
            (None, r"run:\s*npm install\s*$", False),
            (["package-lock.json", "pnpm-lock.yaml", "yarn.lock"], r"run:\s*npm ci\s*$", False),
        ]
        for lock, install, pnpm in cases:
            with self.subTest(lock=lock):
                root = self.node_repo(lock)
                code, out = self.gen(root)
                self.assertEqual(code, 0, out)
                t = self.text(root)
                self.before_verb(t, r"uses:\s*actions/setup-node@")
                self.before_verb(t, "(?m)" + install.replace(r"\s*$", r"[ \t]*$"))
                if pnpm:
                    self.before_verb(t, r"uses:\s*pnpm/action-setup@[0-9a-f]{40}")
                else:
                    self.assertNotIn("pnpm/action-setup", t)
                if lock is None or lock == "package-lock.json" or isinstance(lock, list):
                    self.assertNotIn("yarn install", t)
                if lock == "yarn.lock" or lock is None:
                    self.assertNotIn("npm ci", t)
                self.assertNotIn("playwright install", t)

    def test_S1_playwright_browsers_installed_after_install(self):
        """S1 Playwright in package.json installs browsers after the dependency install."""
        for dep in ("dependencies", "devDependencies"):
            for name in ("@playwright/test", "playwright"):
                with self.subTest(dep=dep, name=name):
                    root = self.node_repo("package-lock.json", json.dumps({"name": "x", dep: {name: "^1.0.0"}}))
                    code, out = self.gen(root)
                    self.assertEqual(code, 0, out)
                    t = self.text(root)
                    ci, pw = t.find("npm ci"), t.find("npx playwright install --with-deps")
                    self.assertTrue(0 <= ci < pw, f"install order wrong:\n{t}")
                    self.before_verb(t, r"npx playwright install --with-deps")

    def test_S1_malformed_package_json_refuses(self):
        """S1 Malformed package.json: REASON, exit 2, nothing written."""
        root = self.node_repo("package-lock.json", pkg="{not json")
        code, out = self.gen(root)
        self.assertIn("REASON package.json is not valid JSON", out)
        self.assertEqual(code, 2, out)
        self.assertFalse((root / CI).exists())


class Python(Base):
    PLAIN: ClassVar[dict] = {"test": "python3 -m unittest"}

    def test_S2_python_manifests(self):
        """S2 Python manifests add the matching install, before the first verb."""
        proj = "[project]\nname = 'x'\n"
        cfg = "[tool.ruff]\nline-length = 100\n"
        cases = [
            ("uv.lock", {"uv.lock": ""}, r"run:\s*uv sync[ \t]*$", True),
            ("requirements", {"requirements.txt": "requests\n"}, r"run:\s*pip install -r requirements\.txt[ \t]*$",
             False),
            ("pyproject", {"pyproject.toml": proj}, r"run:\s*pip install -e \.[ \t]*$", False),
        ]
        for label, files, install, uv in cases:
            with self.subTest(label):
                root = self.make_repo(self.PLAIN, files)
                code, out = self.gen(root)
                self.assertEqual(code, 0, out)
                t = self.text(root)
                self.before_verb(t, "(?m)" + install)
                if uv:
                    self.before_verb(t, r"uses:\s*astral-sh/setup-uv@")
                else:
                    self.assertNotIn("setup-uv", t)
        with self.subTest("config-only pyproject"):
            root = self.make_repo(self.PLAIN, {"pyproject.toml": cfg})
            self.assertEqual(self.gen(root)[0], 0)
            self.assertNotIn("pip install", self.text(root))
            self.assertNotIn("uv sync", self.text(root))
        with self.subTest("uv.lock and requirements.txt"):
            root = self.make_repo(self.PLAIN, {"uv.lock": "", "requirements.txt": "requests\n"})
            self.assertEqual(self.gen(root)[0], 0)
            t = self.text(root)
            self.before_verb(t, r"(?m)run:\s*uv sync[ \t]*$")
            self.assertNotIn("pip install", t)


class CommandWords(Base):
    def test_S3_env_prefixed_commands(self):
        """S3 Env-prefixed verb commands still get their setup."""
        for verb, cmd, word in (("t", "CI=1 npm test", "setup-node"),
                                ("l", "env X=1 uvx ruff check .", "setup-uv"),
                                ("s", "(npm run build)", "setup-node"),
                                ("u", "sudo npm ci", "setup-node")):
            with self.subTest(cmd=cmd):
                root = self.make_repo({verb: cmd})
                self.assertEqual(self.gen(root)[0], 0)
                self.assertIn(word + "@", self.text(root))
        root = self.make_repo({"t": "CI=1 npm test", "l": "env X=1 uvx ruff check .", "s": "(npm run build)",
                               "u": "sudo npm ci"})
        self.assertEqual(self.gen(root)[0], 0)
        t = self.text(root)
        self.assertIn("setup-node@", t)
        self.assertIn("setup-uv@", t)


class Vendor(Base):
    def vendored(self):
        root = self.make_repo({"test": 'python3 -c "print(\'ok\')"'})
        code, out = self.gen(root, "--vendor")
        self.assertEqual(code, 0, out)
        return root

    def test_S4_vendor_copies_and_ci_runs_copy(self):
        """S4 --vendor copies run_verb and CI runs the copy."""
        root = self.make_repo({"test": 'python3 -c "print(\'ok\')"'})
        code, out = self.gen(root, "--vendor")
        self.assertIn("CI ci.yml: written", out)
        self.assertIn("CI vendor: written", out)
        self.assertEqual(code, 0, out)
        wf = root / ".claude" / "wf"
        self.assertEqual(vendor_set(wf), vendor_set(REPO / "tools"))
        for rel in vendor_set(REPO / "tools"):
            self.assertEqual((wf / rel).read_bytes(), (REPO / "tools" / rel).read_bytes(), rel)
        self.assertFalse((wf / "wfcore" / "__pycache__").exists() and
                         any((wf / "wfcore" / "__pycache__").iterdir()))
        t = self.text(root)
        self.assertIn("python3 .claude/wf/run_verb.py test --ticket ci", t)
        self.assertNotIn("tools/run_verb.py", t)
        # run the vendored copy where the plugin is unreachable
        git(root, "init", "-q", "-b", "main")
        git(root, "add", ".")
        git(root, "commit", "-qm", "base")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        copy = Path(tmp.name).resolve() / "proj"
        shutil.copytree(root, copy)
        self.assertFalse((copy / "tools").exists())
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "CLAUDE_PLUGIN_ROOT")}
        r = subprocess.run(["python3", ".claude/wf/run_verb.py", "test", "--ticket", "ci"], cwd=copy, env=env,
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # plain --check detects vendored mode
        code, out = self.gen(root, "--check")
        self.assertIn("CI ci.yml: current", out)
        self.assertIn("CI vendor: current", out)
        self.assertEqual(code, 0, out)
        code, out = self.gen(root, "--vendor", "--runner", "x")
        self.assertEqual(code, 2, out)

    def test_S4_vendor_with_runner_is_usage_error(self):
        """S4 --vendor with --runner is refused and writes nothing."""
        root = self.make_repo({"test": "echo ok"})
        code, out = self.gen(root, "--vendor", "--runner", "x")
        self.assertEqual(code, 2, out)
        self.assertFalse((root / CI).exists())
        self.assertFalse((root / ".claude" / "wf").exists())
        # a usage error from our own check, not an unknown-flag error from argparse
        self.assertNotIn("unrecognized arguments", out)

    def test_S5_vendor_drift(self):
        """S5 Vendor drift fails --check until regenerated."""
        root = self.vendored()
        wf = root / ".claude" / "wf"
        code, out = self.gen(root, "--check")
        self.assertEqual(code, 0, out)
        self.assertIn("CI vendor: current", out)

        (wf / "run_verb.py").write_text((wf / "run_verb.py").read_text() + "# edited\n")
        code, out = self.gen(root, "--check")
        self.assertIn("CI vendor: drift", out)
        self.assertEqual(code, 1, out)
        self.assertTrue((wf / "run_verb.py").read_text().endswith("# edited\n"), "--check wrote files")

        (wf / "wflib.py").unlink()
        code, out = self.gen(root, "--check")
        self.assertRegex(out, r"CI vendor: (drift|missing)")
        self.assertEqual(code, 1, out)
        self.assertFalse((wf / "wflib.py").exists(), "--check wrote files")

        (wf / "wfcore" / "old.py").write_text("x = 1\n")
        code, out = self.gen(root, "--check")
        self.assertIn("CI vendor: drift", out)
        self.assertEqual(code, 1, out)
        self.assertTrue((wf / "wfcore" / "old.py").exists(), "--check wrote files")

        code, out = self.gen(root)
        self.assertIn("CI vendor: written", out)
        self.assertEqual(code, 0, out)
        self.assertFalse((wf / "wfcore" / "old.py").exists())
        self.assertEqual(vendor_set(wf), vendor_set(REPO / "tools"))
        for rel in vendor_set(REPO / "tools"):
            self.assertEqual((wf / rel).read_bytes(), (REPO / "tools" / rel).read_bytes(), rel)
        code, out = self.gen(root, "--check")
        self.assertIn("CI vendor: current", out)
        self.assertEqual(code, 0, out)


class HandWritten(Base):
    def test_S6_hand_written_is_never_silently_replaced(self):
        """S6 A hand-written ci.yml is never silently replaced."""
        for label, content, wf_sentinel in (("no header", "name: mine\non: push\n", True), ("empty", "", False)):
            with self.subTest(label):
                root = self.make_repo({"test": "echo ok"})
                (root / CI).parent.mkdir(parents=True)
                (root / CI).write_text(content)
                if wf_sentinel:
                    (root / ".claude" / "wf").mkdir()
                    (root / ".claude" / "wf" / "run_verb.py").write_text("# mine\n")
                code, out = self.gen(root)
                self.assertIn("CI ci.yml: hand-written", out)
                self.assertRegex(out, r"(?m)^REASON .*--force")
                self.assertEqual(code, 2, out)
                self.assertEqual((root / CI).read_text(), content)
                if wf_sentinel:
                    self.assertEqual((root / ".claude" / "wf" / "run_verb.py").read_text(), "# mine\n")
                    self.assertEqual([p.name for p in (root / ".claude" / "wf").iterdir()], ["run_verb.py"])
                code, out = self.gen(root, "--check")
                self.assertIn("CI ci.yml: drift", out)
                self.assertEqual(code, 1, out)
                self.assertEqual((root / CI).read_text(), content)
                code, out = self.gen(root, "--force")
                self.assertEqual(code, 0, out)
                self.assertTrue(self.text(root).startswith("# Generated by tools/ci_gen.py"))


class Gate(Base):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for d in ("docs/tickets", ".claude", "src"):
            (self.root / d).mkdir(parents=True)
        (self.root / "src/a.py").write_text("x = 1\n")
        (self.root / ".gitignore").write_text(".claude/workflow-state/\n")
        (self.root / ".claude/verify-harness.yaml").write_text("verbs:\n  test: echo ok\n")
        code, out = self.gen(self.root, "--vendor")
        if code != 0:  # base: no --vendor; fall back to a plain workflow so the gate sees a ci.yml
            code, out = self.gen(self.root)
            self.assertEqual(code, 0, out)
        git(self.root, "init", "-q", "-b", "feat")
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "base")
        sha = git(self.root, "rev-parse", "HEAD")
        (self.root / "docs/tickets/T001-x.md").write_text(TICKET.format(sha=sha))
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "ticket")

    def gate(self):
        git(self.root, "add", "-A")
        subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "state"],
                       cwd=self.root, capture_output=True, check=False)
        r = subprocess.run([sys.executable, str(REPO / "tools" / "run_verb.py"), "test", "--ticket", "T001",
                            "--root", str(self.root)], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return subprocess.run([sys.executable, str(GATE), "docs/tickets/T001-x.md", "--root", str(self.root)],
                              capture_output=True, text=True, check=False)

    def assert_drift(self, r):
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertRegex(r.stdout, r"(?m)^REASON .*ci_gen\.py")
        self.assertIn("GATE T001: fail", r.stdout)

    def test_S7_gate_fails_while_ci_or_vendor_drifts(self):
        """S7 Gate fails while ci.yml or the vendor copy drifts."""
        ci = self.root / CI
        good = ci.read_bytes()
        r = self.gate()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("GATE T001: pass", r.stdout)

        ci.write_bytes(good + b"# edited\n")
        self.assert_drift(self.gate())
        ci.write_bytes(good)
        r = self.gate()
        self.assertEqual(r.returncode, 0, r.stdout)

        wfdir = self.root / ".claude" / "wf"
        target = wfdir / "run_verb.py"
        if not wfdir.exists():  # base never vendors; give the drift check something to see
            wfdir.mkdir()
            target.write_text("# stand-in\n")
        orig = target.read_bytes()
        target.write_bytes(orig + b"# edited\n")
        self.assert_drift(self.gate())
        target.write_bytes(orig)
        r = self.gate()
        self.assertEqual(r.returncode, 0, r.stdout)

        shutil.rmtree(self.root / ".github")
        r = self.gate()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("GATE T001: pass", r.stdout)
        self.assertNotIn("ci_gen", r.stdout)


class Skill(unittest.TestCase):
    def test_S8_init_project_generates_ci(self):
        """S8 /init-project runs ci_gen.py --vendor after the harness verbs step."""
        lines = (REPO / "skills" / "init-project" / "SKILL.md").read_text().splitlines()
        call = [i for i, ln in enumerate(lines) if "ci_gen.py --vendor" in ln]
        self.assertTrue(call, "init-project never calls ci_gen.py --vendor")
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/tools/ci_gen.py --vendor", lines[call[0]])
        verbs = [i for i, ln in enumerate(lines) if re.search(r"harness `verbs`", ln)]
        self.assertTrue(verbs)
        self.assertGreater(call[0], verbs[0], "ci_gen is called before the verbs are filled")
        block = "\n".join(lines[call[0]:call[0] + 4])
        self.assertIn("--force", block)
        self.assertRegex(block, r"(?i)hand-written")
        self.assertRegex(block, r"(?i)\bask\b")


if __name__ == "__main__":
    unittest.main()

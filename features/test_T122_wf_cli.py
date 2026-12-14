"""T122 S1-S6: `wf <verb>` runs tools/<verb>.py from its clone, anywhere, with no Claude Code."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
WF = [sys.executable, str(REPO / "bin" / "wf")]
STEMS = sorted(p.stem for p in (REPO / "tools").glob("*.py") if p.stem != "wflib")
VERBS = sorted([s.replace("_", "-") for s in STEMS] + ["install"])
LISTING = "\n".join(f"VERB {v}" for v in VERBS)


def clean_env(**extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_")}
    env.update(extra)
    return env


def run(cmd, cwd, env=None, stdin=""):
    try:
        return subprocess.run(cmd, cwd=cwd, env=env or clean_env(), input=stdin, capture_output=True, text=True,
                              check=False)
    except OSError as e:
        return subprocess.CompletedProcess(cmd, 127, "", f"OSError: {e}")


class Tmp(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()


class GitRepo(Tmp):
    def setUp(self):
        super().setUp()
        self.remote = self.tmp / "origin.git"
        self.root = self.tmp / "work"
        self.root.mkdir()
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.remote)], check=True)
        self.sh("git init -q -b main && git config user.email t@t && git config user.name t")
        self.sh(f"git remote add origin {self.remote}")
        (self.root / "a.txt").write_text("x\n")
        (self.root / ".claude").mkdir()
        (self.root / ".claude" / "verify-harness.yaml").write_text("verbs:\n  test: echo ok\ngate_verbs: [test]\n")
        self.sh("git add -A && git commit -qm base && git push -q origin main")

    def sh(self, cmd):
        return subprocess.run(cmd, shell=True, cwd=self.root, capture_output=True, text=True, check=True)


class S1AllTools(Tmp):
    def test_every_tool_matches_direct_call(self):
        self.assertTrue(STEMS)
        for stem in STEMS:
            with self.subTest(tool=stem):
                via = run([*WF, stem.replace("_", "-"), "--help"], self.tmp)
                direct = run([sys.executable, str(REPO / "tools" / f"{stem}.py"), "--help"], self.tmp)
                self.assertNotIn("unknown verb", via.stdout + via.stderr)
                self.assertEqual((via.returncode, via.stdout, via.stderr),
                                 (direct.returncode, direct.stdout, direct.stderr))


class S2Passthrough(GitRepo):
    def test_prepush_passes_through_cwd_and_stdin(self):
        r = run([*WF, "prepush", "origin"], self.root, stdin="")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PREPUSH: pass", r.stdout)

    def test_gate_exit_and_output_match_direct(self):
        via = run([*WF, "gate", "T999"], self.root)
        direct = run([sys.executable, str(REPO / "tools" / "gate.py"), "T999"], self.root)
        self.assertNotEqual(direct.returncode, 0)
        self.assertNotIn("unknown verb", via.stdout + via.stderr)
        self.assertEqual((via.returncode, via.stdout, via.stderr),
                         (direct.returncode, direct.stdout, direct.stderr))


class S3Alias(Tmp):
    def test_underscore_alias(self):
        a = run([*WF, "guard_diff", "--help"], self.tmp)
        b = run([*WF, "guard-diff", "--help"], self.tmp)
        self.assertEqual((a.returncode, b.returncode), (0, 0), a.stderr + b.stderr)
        self.assertTrue(a.stdout)
        self.assertEqual(a.stdout, b.stdout)


class S4Listing(Tmp):
    def check_unknown(self, arg):
        r = run([*WF, arg], self.tmp)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), f"REASON unknown verb: {arg}\n{LISTING}")

    def test_bare_lists_verbs_exit_2(self):
        r = run(WF, self.tmp)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), LISTING)

    def test_help_lists_verbs_exit_0(self):
        r = run([*WF, "--help"], self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), LISTING)

    def test_unknown_verb(self):
        self.check_unknown("nope")

    def test_library_is_not_a_verb(self):
        self.assertNotIn("VERB wflib", LISTING)
        self.check_unknown("wflib")

    def test_path_like_verb_runs_nothing(self):
        self.check_unknown("../tools/gate")


class S5Install(Tmp):
    def install(self, prefix, env=None, args=None):
        args = ["--prefix", str(prefix)] if args is None else args
        return run([*WF, "install", *args], self.tmp, env=env)

    def test_install_states(self):
        prefix = self.tmp / "p" / "bin"
        target = prefix / "wf"
        r = self.install(prefix)
        self.assertEqual((r.returncode, r.stdout.splitlines()[:1]), (0, [f"WF install: installed {target}"]),
                         r.stdout + r.stderr)
        self.assertTrue(target.is_symlink())
        self.assertEqual(target.resolve(), (REPO / "bin" / "wf").resolve())
        link = os.readlink(target)
        r = self.install(prefix)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines()[:1], [f"WF install: current {target}"])
        self.assertEqual(os.readlink(target), link)

    def test_regular_file_kept(self):
        prefix = self.tmp / "f"
        prefix.mkdir()
        (prefix / "wf").write_bytes(b"mine\n")
        r = self.install(prefix)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines()[:1], [f"WF install: kept (existing {prefix / 'wf'})"])
        self.assertEqual((prefix / "wf").read_bytes(), b"mine\n")
        self.assertFalse((prefix / "wf").is_symlink())

    def test_dangling_symlink_kept(self):
        prefix = self.tmp / "d"
        prefix.mkdir()
        gone = self.tmp / "gone"
        (prefix / "wf").symlink_to(gone)
        r = self.install(prefix)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines()[:1], [f"WF install: kept (existing {prefix / 'wf'})"])
        self.assertEqual(os.readlink(prefix / "wf"), str(gone))
        self.assertFalse(os.path.lexists(gone))

    def test_default_prefix_is_home_local_bin(self):
        home = self.tmp / "home"
        home.mkdir()
        r = self.install(None, env=clean_env(HOME=str(home)), args=[])
        target = home / ".local" / "bin" / "wf"
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(target.is_symlink())
        self.assertEqual(target.resolve(), (REPO / "bin" / "wf").resolve())


class S6InstalledLink(GitRepo):
    def test_wf_by_name_via_path(self):
        prefix = self.tmp / "prefix"
        r = run([*WF, "install", "--prefix", str(prefix)], self.root)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        git = shutil.which("git")
        path = os.pathsep.join([str(prefix), str(Path(sys.executable).parent), str(Path(git).parent)])
        env = {k: v for k, v in clean_env().items() if k != "PATH"}
        env["PATH"] = path
        via = run(["wf", "gate", "--help"], self.root, env=env)
        direct = run([sys.executable, str(REPO / "tools" / "gate.py"), "--help"], self.root)
        self.assertEqual(via.returncode, 0, via.stdout + via.stderr)
        self.assertEqual(via.stdout, direct.stdout)
        self.assertTrue(os.access(prefix / "wf", os.X_OK))


if __name__ == "__main__":
    unittest.main()

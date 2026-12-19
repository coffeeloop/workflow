"""T127 S1-S5: `wf host-run <role>` runs a role headless through `codex exec`."""
import json
import os
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / "bin" / "wf"

# Fake `codex`/`claude`: record argv/stdin/cwd/env to $FAKE_DIR/<NAME>.log, then behave per $FAKE_DIR/mode.
# codex writes its last message to the file after `-o`; its stdout is progress noise.
FAKE = r'''#!/usr/bin/env python3
import json, os, subprocess, sys, time
from pathlib import Path
name = "NAME"
fx = Path(os.environ["FAKE_DIR"])
stdin = sys.stdin.read()
a = sys.argv[1:]
out = a[a.index("-o") + 1] if "-o" in a else None
with (fx / (name + ".log")).open("a") as f:
    f.write(json.dumps({"argv": a, "stdin": stdin, "cwd": os.getcwd(), "wf": os.environ.get("WF_AUTORUN"),
                        "out": out}) + "\n")
mode = (fx / "mode").read_text().strip() if (fx / "mode").exists() else "ok"
def last(text):
    if out:
        Path(out).write_text(text)
    else:  # claude -p: the reply is stdout
        sys.stdout.write(text)
if mode == "noisy":
    print("FAIL progress")
    print("RESULT S9: fake")
    last("some prose\n  INDENTED CAPS\nnote: lower\nRESULT S1: pass\nHELD 3\nREASON done\n")
elif mode == "fail3":
    last("RESULT S1: fail\n")
    sys.exit(3)
elif mode == "nofile":
    print("RESULT S1: pass")
    if out and Path(out).exists():
        Path(out).unlink()
elif mode == "prose":
    print("RESULT S1: pass")
    last("just prose, nothing to see\n")
elif mode == "hang":
    child = subprocess.Popen(["sleep", "57"])
    (fx / "child.pid").write_text(str(child.pid))
    time.sleep(60)
else:
    last("RESULT S1: pass\n")
'''


class CodexRun(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.bindir = self.base / "bin"
        self.bindir.mkdir()
        for n in ("codex", "claude"):
            (self.bindir / n).write_text(FAKE.replace('"NAME"', f'"{n}"'))
            (self.bindir / n).chmod(0o755)
        self.fx = self.base / "fx"
        self.fx.mkdir()
        self.repo = self.base / "repo"
        (self.repo / ".claude").mkdir(parents=True)
        self.work = self.base / "work"
        self.work.mkdir()
        self.addCleanup(self._reap)

    def _reap(self):
        pid = self.fx / "child.pid"
        if pid.exists():
            try:
                os.kill(int(pid.read_text()), signal.SIGKILL)
            except (ProcessLookupError, ValueError):
                pass

    def harness(self, text):
        (self.repo / ".claude" / "verify-harness.yaml").write_text(text)

    def mode(self, m):
        (self.fx / "mode").write_text(m)

    def calls(self, name="codex"):
        p = self.fx / f"{name}.log"
        return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []

    def run_wf(self, *args, path=None, timeout=60):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PLUGIN_ROOT"}
        env["PATH"] = path if path is not None else f"{self.bindir}{os.pathsep}{env.get('PATH', '')}"
        env["FAKE_DIR"] = str(self.fx)
        return subprocess.run([sys.executable, str(WF), "host-run", *args], capture_output=True, text=True,
                              env=env, cwd=self.work, timeout=timeout, check=False)

    def assert_clean_out(self, out):
        self.assertIsNotNone(out)
        self.assertFalse(os.path.exists(out), "-o file left behind")
        rel = os.path.relpath(os.path.realpath(out), os.path.realpath(self.repo))
        self.assertTrue(rel.startswith(".."), "-o file lies inside the repo")

    def test_s1_prompt_reaches_codex_exec(self):
        self.harness("host: codex\n")
        r = self.run_wf("builder", "--task", "Ticket: docs/tickets/T999-x.md", "--root", str(self.repo))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.calls("claude"), [])
        (call,) = self.calls()
        a = call["argv"]
        self.assertEqual(a[0], "exec")
        self.assertIn("--dangerously-bypass-approvals-and-sandbox", a)
        self.assertEqual(a[-1], "-")
        self.assertIn("-o", a)
        for bad in ("-m", "--model", "--permission-mode"):
            self.assertNotIn(bad, a)
        self.assertNotIn("Ticket: docs/tickets/T999-x.md", " ".join(a))
        body = (ROOT / "agents" / "builder.md").read_text().split("\n---\n", 1)[1].lstrip("\n")
        self.assertNotIn("name: builder", call["stdin"])
        self.assertTrue(call["stdin"].startswith(body.strip()[:200]))
        self.assertTrue(call["stdin"].rstrip().endswith("Ticket: docs/tickets/T999-x.md"))
        self.assertEqual(os.path.realpath(call["cwd"]), os.path.realpath(self.repo))
        self.assertEqual(call["wf"], "1")

    def test_s2_only_result_lines_of_last_message(self):
        self.mode("noisy")
        r = self.run_wf("builder", "--host", "codex")
        self.assertEqual(r.stdout.splitlines(), ["RESULT S1: pass", "HELD 3", "REASON done"], r.stderr)
        self.assertEqual(r.returncode, 0)

    def test_s3_failures_become_stop_line(self):
        empty = self.base / "empty"
        empty.mkdir()
        r = self.run_wf("builder", "--host", "codex", "--root", str(self.repo), path=str(empty))
        self.assertEqual(r.stdout.splitlines(), ["STOP builder: no codex binary"], r.stderr)
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)
        cases = [
            ("fail3", ["RESULT S1: fail", "STOP builder: exit 3"]),
            ("nofile", ["STOP builder: no result lines"]),
            ("prose", ["STOP builder: no result lines"]),
        ]
        for i, (mode, want) in enumerate(cases, 1):
            self.mode(mode)
            r = self.run_wf("builder", "--host", "codex", "--root", str(self.repo))
            self.assertEqual(r.stdout.splitlines(), want, f"{mode}: {r.stderr}")
            self.assertEqual(r.returncode, 1, mode)
            self.assertNotIn("Traceback", r.stderr)
            self.assert_clean_out(self.calls()[i - 1]["out"])

    def test_s4_hung_codex_killed(self):
        self.mode("hang")
        r = self.run_wf("builder", "--host", "codex", "--timeout", "1", "--root", str(self.repo), timeout=10)
        self.assertEqual(r.stdout.splitlines()[-1:], ["STOP builder: timeout (1s)"], r.stderr)
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)
        pid = int((self.fx / "child.pid").read_text())
        gone = False
        for _ in range(20):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                gone = True
                break
            subprocess.run(["sleep", "0.1"], check=False)
        self.assertTrue(gone, "child sleep outlived the call")
        self.assert_clean_out(self.calls()[0]["out"])

    def test_s5_host_choice(self):
        self.harness("host: codex\n")
        r = self.run_wf("builder", "--root", str(self.repo))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((len(self.calls()), len(self.calls("claude"))), (1, 0))
        r = self.run_wf("builder", "--root", str(self.repo), "--host", "claude")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((len(self.calls()), len(self.calls("claude"))), (1, 1))
        self.harness("verbs: {}\n")
        r = self.run_wf("builder", "--root", str(self.repo), "--host", "codex")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((len(self.calls()), len(self.calls("claude"))), (2, 1))
        r = self.run_wf("builder", "--root", str(self.repo), "--host", "gemini")
        self.assertEqual(r.stdout.strip(), "STOP builder: unknown host gemini")
        self.assertEqual(r.returncode, 2)
        self.assertEqual((len(self.calls()), len(self.calls("claude"))), (2, 1))


if __name__ == "__main__":
    unittest.main()

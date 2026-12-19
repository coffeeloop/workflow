"""T124 S1-S6: `wf host-run <role>` runs one role prompt headless on the configured host."""
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / "bin" / "wf"

# Fake `claude`: records argv/stdin/cwd/env, then behaves per $FAKE_DIR/mode.
FAKE_CLAUDE = r'''#!/usr/bin/env python3
import json, os, subprocess, sys, time
from pathlib import Path
fx = Path(os.environ["FAKE_DIR"])
stdin = sys.stdin.read()
with (fx / "calls.log").open("a") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "stdin": stdin, "cwd": os.getcwd(),
                        "wf": os.environ.get("WF_AUTORUN")}) + "\n")
mode = (fx / "mode").read_text().strip() if (fx / "mode").exists() else "result"
if mode == "noisy":
    print("Some prose first")
    print("  INDENTED CAPS")
    print("note: lower")
    print("RESULT S1: pass")
    print("plain words RESULT not first")
    print("HELD 3")
    print("REASON done")
elif mode == "fail3":
    print("RESULT S1: fail")
    sys.exit(3)
elif mode == "prose":
    print("just prose, nothing to see")
elif mode == "hang":
    child = subprocess.Popen(["sleep", "57"])
    (fx / "child.pid").write_text(str(child.pid))
    time.sleep(60)
else:
    print("RESULT S1: pass")
'''


class HostRun(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.bindir = self.base / "bin"
        self.bindir.mkdir()
        (self.bindir / "claude").write_text(FAKE_CLAUDE)
        (self.bindir / "claude").chmod(0o755)
        self.fx = self.base / "fx"
        self.fx.mkdir()
        self.repo = self.base / "repo"
        (self.repo / ".claude").mkdir(parents=True)
        self.addCleanup(self._reap)

    def _reap(self):
        pid = self.fx / "child.pid"
        if pid.exists():
            try:
                os.kill(int(pid.read_text()), signal.SIGKILL)
            except (ProcessLookupError, ValueError):
                pass

    def mode(self, m):
        (self.fx / "mode").write_text(m)

    def calls(self):
        p = self.fx / "calls.log"
        return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []

    def run_wf(self, *args, path=None, timeout=60):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PLUGIN_ROOT"}
        env["PATH"] = path if path is not None else f"{self.bindir}{os.pathsep}{env.get('PATH', '')}"
        env["FAKE_DIR"] = str(self.fx)
        return subprocess.run([sys.executable, str(WF), "host-run", *args], capture_output=True, text=True,
                              env=env, cwd=self.repo, timeout=timeout, check=False)

    def test_s1_only_result_lines(self):
        self.mode("noisy")
        r = self.run_wf("builder", "--task", "T999")
        self.assertEqual(r.stdout.splitlines(), ["RESULT S1: pass", "HELD 3", "REASON done"], r.stderr)
        self.assertEqual(r.returncode, 0)

    def test_s2_prompt_reaches_host(self):
        r = self.run_wf("builder", "--task", "Ticket: docs/tickets/T999-x.md", "--root", str(self.repo))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        (call,) = self.calls()
        body = (ROOT / "agents" / "builder.md").read_text().split("\n---\n", 1)[1].lstrip("\n")
        self.assertNotIn("name: builder", call["stdin"])
        self.assertTrue(call["stdin"].startswith(body.strip()[:200]))
        self.assertTrue(call["stdin"].rstrip().endswith("Ticket: docs/tickets/T999-x.md"))
        a = call["argv"]
        self.assertIn("-p", a)
        self.assertEqual(a[a.index("--permission-mode") + 1], "auto")
        self.assertEqual(a[a.index("--model") + 1], "sonnet")
        self.assertNotIn("Ticket: docs/tickets/T999-x.md", " ".join(a))
        self.assertEqual(os.path.realpath(call["cwd"]), os.path.realpath(self.repo))
        self.assertEqual(call["wf"], "1")

    def test_s3_hung_agent_killed(self):
        self.mode("hang")
        h = subprocess.run([sys.executable, str(WF), "host-run", "--help"], capture_output=True, text=True, check=False)
        self.assertIn("1800", h.stdout)
        r = self.run_wf("builder", "--timeout", "1", timeout=10)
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

    def test_s4_host_from_harness_flag_wins(self):
        hy = self.repo / ".claude" / "verify-harness.yaml"
        hy.write_text("host: gemini\n")
        r = self.run_wf("builder", "--root", str(self.repo))
        self.assertEqual(r.stdout.strip(), "STOP builder: unknown host gemini")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.calls(), [])
        r = self.run_wf("builder", "--root", str(self.repo), "--host", "claude")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(self.calls()), 1)
        hy.write_text("verbs: {}\n")
        r = self.run_wf("builder", "--root", str(self.repo))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(self.calls()), 2)

    def test_s5_failures_become_stop_line(self):
        empty = self.base / "empty"
        empty.mkdir()
        r = self.run_wf("builder", path=str(empty))
        self.assertEqual(r.stdout.strip(), "STOP builder: no claude binary")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)
        self.mode("fail3")
        r = self.run_wf("builder")
        self.assertEqual(r.stdout.splitlines(), ["RESULT S1: fail", "STOP builder: exit 3"])
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)
        self.mode("prose")
        r = self.run_wf("builder")
        self.assertEqual(r.stdout.strip(), "STOP builder: no result lines")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)

    def test_s6_unknown_roles_never_spawn(self):
        for role in ("nosuch", "../agents/builder"):
            r = self.run_wf(role)
            self.assertEqual(r.stdout.strip(), f"STOP {role}: unknown role", r.stderr)
            self.assertEqual(r.returncode, 2)
            self.assertNotRegex(r.stderr, re.compile("Traceback"))
        self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main()

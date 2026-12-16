"""T144 S1-S3: a host-run STOP after a step's result line stops `wf run`; it never counts as pass or a fix round."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / "bin" / "wf"

# Fake `claude`: tells the role from the prompt on stdin, logs it, answers from $FAKE_DIR/script.json
# ({role: [response, ...]}; response = {"out": [lines], "exit": n}; the last response repeats).
FAKE_CLAUDE = r'''#!/usr/bin/env python3
import json, os, subprocess, sys
from pathlib import Path
fx = Path(os.environ["FAKE_DIR"])
stdin = sys.stdin.read()
role = ("builder" if "You receive a ticket path, the security checklist path" in stdin else
        "verifier" if "You did not build this" in stdin else
        "breaker" if "find inputs where the change is wrong" in stdin else "unknown")
branch = subprocess.run(["git", "branch", "--show-current"], capture_output=True, text=True).stdout.strip()
log = fx / "calls.log"
n = sum(1 for x in log.read_text().splitlines() if json.loads(x)["role"] == role) if log.exists() else 0
with log.open("a") as f:
    f.write(json.dumps({"role": role, "stdin": stdin, "pid": os.getppid(), "branch": branch}) + "\n")
script = json.loads((fx / "script.json").read_text())
seq = script.get(role) or [{"out": []}]
resp = seq[min(n, len(seq) - 1)]
for line in resp.get("out", []):
    print(line)
sys.exit(resp.get("exit", 0))
'''

OK = {
    "builder": [{"out": ["BUILD T999: done"]}],
    "verifier": [{"out": ["VERIFY T999: pass", "CHANGED: tools/x.py"]}],
    "breaker": [{"out": ["HELD 2"]}],
}

BACKLOG = """# Backlog

| Id | Slug | Goal (one line) | Epic | Depends on | Est. lines | Layers | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T998 | dep | a dependency | - | - | 10 | tools | ready |
| T999 | x | the ticket | - | - | 10 | tools | ready |
"""


def ticket(status="ready", deps="[]", tid="T999", slug="x"):
    return (f"---\nid: {tid}\nstatus: {status}\ndepends_on: {deps}\nui: false\nrisk: []\n---\n"
            f"## Goal\nthing\n\n## Verify\nverify 1\n")


class WfRunStopAfter(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.bindir = base / "bin"
        self.bindir.mkdir()
        (self.bindir / "claude").write_text(FAKE_CLAUDE)
        (self.bindir / "claude").chmod(0o755)
        self.fx = base / "fx"
        self.fx.mkdir()
        self.repo = base / "repo"
        (self.repo / "docs/tickets").mkdir(parents=True)
        (self.repo / ".claude").mkdir()
        (self.repo / "docs/backlog.md").write_text(BACKLOG)
        (self.repo / ".claude/verify-harness.yaml").write_text("max_fix_rounds: 3\n")
        self.t = self.repo / "docs/tickets/T999-x.md"
        self.t.write_text(ticket())
        self.script(OK)
        self.git("init", "-q", "-b", "feat/T999-x")

    def git(self, *a):
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@t")
        return subprocess.run(["git", *a], cwd=self.repo, capture_output=True, text=True, env=env, check=True).stdout

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "init")

    def script(self, over):
        (self.fx / "script.json").write_text(json.dumps({**OK, **over}))

    def calls(self):
        p = self.fx / "calls.log"
        return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []

    def roles(self):
        return [c["role"] for c in self.calls()]

    def run_wf(self, *args):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PLUGIN_ROOT"}
        env["PATH"] = f"{self.bindir}{os.pathsep}{env.get('PATH', '')}"
        env["FAKE_DIR"] = str(self.fx)
        return subprocess.run([sys.executable, str(WF), "run", *args], capture_output=True, text=True, env=env,
                              cwd=self.repo, timeout=120, check=False)

    def go(self, *extra, tid="T999"):
        self.commit()
        return self.run_wf(tid, "--root", str(self.repo), *extra)

    def last(self, r):
        return r.stdout.splitlines()[-1] if r.stdout.strip() else ""

    def clean(self, r):
        self.assertNotIn("Traceback", r.stderr + r.stdout)

    def test_s1_verifier_pass_then_stop(self):
        self.script({"verifier": [{"out": ["VERIFY T999: pass", "CHANGED: tools/x.py"], "exit": 3}]})
        r = self.go()
        self.assertEqual(self.last(r), "TICKET T999: stopped verifier exit 3", r.stdout + r.stderr)
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("breaker", self.roles())
        self.clean(r)

    def test_s2_builder_done_then_stop(self):
        self.script({"builder": [{"out": ["BUILD T999: done"], "exit": 3}]})
        r = self.go()
        self.assertEqual(self.last(r), "TICKET T999: stopped builder exit 3", r.stdout + r.stderr)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.roles(), ["builder"])
        self.clean(r)

    def test_s3_verifier_fail_then_stop_no_fix_round(self):
        self.script({"verifier": [{"out": ["VERIFY T999: fail", "FAIL S1 x.py:1 boom"], "exit": 3}]})
        r = self.go()
        self.assertEqual(self.last(r), "TICKET T999: stopped verifier exit 3", r.stdout + r.stderr)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.roles().count("builder"), 1, self.roles())
        text = self.t.read_text()
        self.assertNotIn("fix round", text)
        self.assertNotRegex(text, r"(?m)^status: building")
        self.clean(r)


if __name__ == "__main__":
    unittest.main()

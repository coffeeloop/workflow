"""T125 S1-S7: `wf run T<nnn>` drives build -> verify -> break, one `wf host-run` process per step."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar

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


class WfRun(unittest.TestCase):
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

    def test_s1_pipeline_order_and_verdict(self):
        r = self.go()
        self.assertEqual(self.roles(), ["builder", "verifier", "breaker"], r.stdout + r.stderr)
        self.assertEqual(len({c["pid"] for c in self.calls()}), 3)
        self.assertEqual(self.last(r), "TICKET T999: pass", r.stderr)
        self.assertEqual(r.returncode, 0)
        self.assertEqual([x for x in r.stdout.splitlines() if x.startswith("TICKET")], ["TICKET T999: pass"])

    def test_s2_steps_get_paths_and_result_lines_only(self):
        self.script({"builder": [{"out": ["BUILD T999: done", "I edited x carefully"]}],
                     "verifier": [{"out": ["VERIFY T999: pass", "CHANGED: tools/x.py", "verifier prose here"]}],
                     "breaker": [{"out": ["HELD 1", "breaker prose here"]}]})
        r = self.go()
        self.assertEqual(self.last(r), "TICKET T999: pass", r.stdout + r.stderr)
        b, v, k = self.calls()
        for c in (b, v, k):
            self.assertIn("docs/tickets/T999-x.md", c["stdin"])
            for prose in ("I edited x carefully", "verifier prose here", "breaker prose here"):
                self.assertNotIn(prose, c["stdin"])
        self.assertIn("skills/build/security.md", b["stdin"])
        self.assertIn("bin/wf guard-diff", v["stdin"])
        self.assertIn("bin/wf run-verb", v["stdin"])
        self.assertIn("bin/wf smoke --ticket T999", v["stdin"])
        self.assertIn("CHANGED: tools/x.py", k["stdin"])
        self.assertNotIn("VERIFY T999: pass", k["stdin"])

    FAIL1: ClassVar[dict] = {"out": ["VERIFY T999: fail", "FAIL S1 failed tools/x.py:3", "CHANGED: tools/x.py"]}

    def test_s3a_fail_then_pass(self):
        self.script({"verifier": [self.FAIL1, OK["verifier"][0]]})
        r = self.go()
        self.assertEqual(self.roles(), ["builder", "verifier", "builder", "verifier", "breaker"], r.stdout)
        self.assertIn("S1 failed tools/x.py:3", self.calls()[2]["stdin"])
        self.assertNotIn("S1 failed tools/x.py:3", self.calls()[0]["stdin"])
        self.assertNotIn("CHANGED:", self.calls()[2]["stdin"].split("Verify findings:", 1)[-1])
        text = self.t.read_text()
        self.assertIn("fix round 1", text.split("## Verify", 1)[1])
        self.assertEqual(self.last(r), "TICKET T999: pass")
        self.assertEqual(r.returncode, 0)

    def test_s3b_always_fails_default_limit(self):
        self.script({"verifier": [self.FAIL1]})
        r = self.go()
        self.assertEqual(self.roles().count("builder"), 3, r.stdout)
        self.assertNotIn("breaker", self.roles())
        self.assertEqual(self.last(r), "TICKET T999: fail (3 rounds)")
        self.assertEqual(r.returncode, 1)

    def test_s3c_harness_limit_one(self):
        (self.repo / ".claude/verify-harness.yaml").write_text("max_fix_rounds: 1\n")
        self.script({"verifier": [self.FAIL1]})
        r = self.go()
        self.assertEqual(self.roles(), ["builder", "verifier"], r.stdout)
        self.assertEqual(self.last(r), "TICKET T999: fail (1 rounds)")
        self.assertEqual(r.returncode, 1)

    def test_s4_stops(self):
        cases = [
            ("builder", [{"out": ["BUILD T999: clarification S2"]}], "stopped clarification", ["builder"]),
            ("builder", [{"out": ["BUILD T999: blocked"]}], "stopped blocked", ["builder"]),
            ("builder", [{"out": ["BUILD T999: stuck"]}], "stopped stuck", ["builder"]),
            ("builder", [{"out": [], "exit": 3}], "stopped builder exit 3", ["builder"]),
            ("verifier", [{"out": ["VERIFY T999: clarification"]}], "stopped clarification", ["builder", "verifier"]),
        ]
        for role, resp, reason, expect in cases:
            with self.subTest(reason=reason, role=role):
                (self.fx / "calls.log").unlink(missing_ok=True)
                self.t.write_text(ticket())
                self.script({role: resp})
                r = self.go()
                self.assertEqual(self.last(r), f"TICKET T999: {reason}", r.stdout + r.stderr)
                self.assertEqual(r.returncode, 1)
                self.assertEqual(self.roles(), expect)
                self.clean(r)

    def test_s5_breaker_findings_filed(self):
        brk = 'BREAK empty id via user command wf run: "" -> usage vs traceback'
        self.script({"breaker": [{"out": [brk, "HELD 1"]}]})
        r = self.go()
        self.assertIn(brk, r.stdout.splitlines())
        self.assertEqual(self.last(r), "TICKET T999: pass", r.stdout + r.stderr)
        self.assertEqual(r.returncode, 0)
        rows = [x for x in (self.repo / "docs/backlog.md").read_text().splitlines()
                if "empty id" in x and x.rstrip().endswith("planned |")]
        self.assertEqual(len(rows), 1, (self.repo / "docs/backlog.md").read_text())
        new = re.match(r"\|\s*(T\d{3,})", rows[0]).group(1)
        verify = self.t.read_text().split("## Verify", 1)[1]
        self.assertIn(f"traceback -> {new}", verify)

    def test_s5_breaker_crash_is_advisory(self):
        self.script({"breaker": [{"out": [], "exit": 3}]})
        r = self.go()
        self.assertIn("WARN breaker: exit 3", r.stdout.splitlines())
        self.assertEqual(self.last(r), "TICKET T999: pass")
        self.assertEqual(r.returncode, 0)
        self.clean(r)

    def test_s6_refused_before_spawn(self):
        cases = [("draft", "[]", "stopped draft", 1), ("stuck", "[]", "stopped stuck", 1),
                 ("ready", "[T998]", "stopped unmet deps (T998)", 1)]
        for status, deps, reason, code in cases:
            with self.subTest(reason=reason):
                self.t.write_text(ticket(status, deps))
                (self.repo / "docs/tickets/T998-dep.md").write_text(ticket("ready", tid="T998"))
                r = self.go()
                self.assertEqual(self.last(r), f"TICKET T999: {reason}", r.stdout + r.stderr)
                self.assertEqual(r.returncode, code)
                self.clean(r)
        r = self.go(tid="T997")
        self.assertEqual(self.last(r), "TICKET T997: stopped unknown ticket", r.stdout + r.stderr)
        self.assertEqual(r.returncode, 2)
        r = self.go(tid="x1")
        self.assertEqual(r.returncode, 2)
        self.clean(r)
        self.assertEqual(self.calls(), [])

    def test_s6f_on_main_switches_to_feature_branch(self):
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.t.write_text(ticket())
        r = self.go()
        self.assertEqual(self.last(r), "TICKET T999: pass", r.stdout + r.stderr)
        self.assertEqual({c["branch"] for c in self.calls()}, {"feat/T999-x"})

    def test_s7a_resume_verifying(self):
        self.t.write_text(ticket("verifying"))
        r = self.go()
        self.assertEqual(self.roles()[:1], ["verifier"], r.stdout + r.stderr)
        self.assertNotIn("builder", self.roles())
        self.assertEqual(self.last(r), "TICKET T999: pass")

    def test_s7b_done_spawns_nothing(self):
        self.t.write_text(ticket("done"))
        r = self.go()
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.last(r), "TICKET T999: pass", r.stdout + r.stderr)
        self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()

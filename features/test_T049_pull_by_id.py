"""T049 S1-S5: --pull <id> pulls only the named ticket whatever its id looks like; fallback issue body follows decision 0004."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
TOOL = PLUGIN / "tools" / "ghproject.py"
GATE = PLUGIN / "tools" / "gate.py"
HOOK = PLUGIN / "hooks" / "session_start.py"
START = "<!-- workflow:ticket:start -->\n"
END = "\n<!-- workflow:ticket:end -->"
FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
a = sys.argv[1:]
log = Path(os.environ["FAKE_GH_LOG"])
fx = Path(os.environ["FAKE_GH_DIR"])
with log.open("a") as f:
    f.write(json.dumps(a) + "\n")
if os.environ.get("FAKE_GH_FAIL_ALL"):
    sys.stderr.write("network unreachable\n")
    sys.exit(1)


def body_arg():
    return a[a.index("--body") + 1].encode("utf-8")


if a[:2] == ["issue", "create"]:
    n = sum(1 for l in log.read_text().splitlines() if '"create"' in l and '"issue"' in l)
    (fx / f"issue-{n}.body").write_bytes(body_arg())
    print(f"https://github.com/o/r/issues/{n}")
elif a[:2] == ["project", "item-add"]:
    print(json.dumps({"id": "PVTI_" + a[-3].rsplit("/", 1)[1]}))
elif a[:2] == ["issue", "edit"] and "--body" in a:
    (fx / f"issue-{a[2]}.body").write_bytes(body_arg())
elif a[:2] == ["issue", "view"]:
    n = a[2]
    if (fx / f"issue-{n}.fail").exists():
        sys.stderr.write(f"no such issue {n} (deleted)\n")
        sys.exit(1)
    if "body" in a[-1]:
        print(json.dumps({"body": (fx / f"issue-{n}.body").read_bytes().decode("utf-8")}))
    else:
        print(json.dumps({"state": "OPEN"}))
'''
BACKLOG = """# Backlog
| Id | Slug | Goal (one line) | Epic | Depends on | Est. lines | Layers | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T001 | login | Log in with email | E01 | - | 200 | auth | ticketed |
| T002 | logout | Log out everywhere | E01 | T001 | 100 | auth | planned |
| T003 | signup | Sign up | - | - | 100 | auth | ticketed |
"""
CFG = {"owner": "o", "repo": "o/r", "number": 7, "id": "PVT_1", "status_field": "SF",
       "options": {n: f"opt-{n}" for n in ("Backlog", "Ticketing", "Ready", "Building", "Verifying", "Done", "Stuck")},
       "items": {}}
ISSUE = {"T001": 1, "T002": 2, "T003": 3}


def head(tid, status="ready"):
    return f"---\nid: {tid}\nstatus: {status}\n---\n"


def extract(body):
    inner = body.split(START, 1)[1]
    return inner[:inner.rindex(END)]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs" / "tickets").mkdir(parents=True)
        (self.root / ".claude").mkdir()
        (self.root / "docs" / "backlog.md").write_text(BACKLOG)
        (self.root / "docs" / "STATUS.md").write_text("STATUS-MARKER resume here\n")
        (self.root / ".claude" / "github-project.json").write_text(json.dumps(CFG))
        bindir = self.root / "bin"
        bindir.mkdir()
        (bindir / "gh").write_text(FAKE_GH)
        (bindir / "gh").chmod(0o755)
        self.fx = self.root / "fx"
        self.fx.mkdir()
        self.log = self.root / "gh.log"
        self.env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", "FAKE_GH_LOG": str(self.log),
                    "FAKE_GH_DIR": str(self.fx), "CLAUDE_PROJECT_DIR": str(self.root)}
        self.env.pop("WF_NO_GITHUB", None)
        self.env.pop("FAKE_GH_FAIL_ALL", None)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, tid, text, status="ready"):
        p = self.root / "docs" / "tickets" / f"{tid}-x.md"
        p.write_text(head(tid, status) + text)
        return p

    def calls(self):
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    def clear_log(self):
        if self.log.exists():
            self.log.unlink()

    def run_cmd(self, cmd, env=None, stdin=None):
        self.clear_log()
        r = subprocess.run(cmd, env=env or self.env, input=stdin, capture_output=True, text=True,
                           check=False, cwd=self.root)
        return self.calls(), r

    def sync(self):
        _, r = self.run_cmd(["python3", str(TOOL), str(self.root)])
        self.assertEqual(r.returncode, 0, r.stderr)

    def set_remote(self, tid, fn):
        n = ISSUE[tid]
        f = self.fx / f"issue-{n}.body"
        body = f.read_bytes().decode("utf-8")
        old = extract(body)
        f.write_bytes(body.replace(START + old + END, START + fn(old) + END, 1).encode("utf-8"))

    def hook(self, env=None):
        calls, r = self.run_cmd(["python3", str(HOOK)], env=env,
                                stdin=json.dumps({"source": "startup", "cwd": str(self.root)}))
        ctx = ""
        if r.stdout.strip():
            ctx = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
        return calls, r, ctx

    def gate(self, p, env=None):
        return self.run_cmd(["python3", str(GATE), str(p.relative_to(self.root)), "--root", str(self.root)],
                            env=env)



class PullById(Base):
    def setUp(self):
        super().setUp()
        self.p1 = self.put("T001a", "## Goal\nOne.\n")
        self.p2 = self.put("T002", "## Goal\nTwo.\n")
        self.sync()
        items = json.loads((self.root / ".claude" / "github-project.json").read_text())["items"]
        self.n1, self.n2 = str(items["T001a"]["issue"]), str(items["T002"]["issue"])
        self.assertNotEqual(self.n1, self.n2)

    def views(self, calls):
        return {c[2] for c in calls if c[:2] == ["issue", "view"]}

    def pull(self, *args, cwd=None):
        self.clear_log()
        r = subprocess.run(["python3", str(TOOL), *args], env=self.env, capture_output=True, text=True,
                           check=False, cwd=cwd or self.root)
        return self.calls(), r

    def test_s1_suffix_id_pulls_only_that_ticket(self):
        calls, r = self.pull(str(self.root), "--pull", "T001a")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.views(calls), {self.n1}, calls)

    def test_s2_gate_on_suffix_ticket_pulls_only_it(self):
        calls, _ = self.gate(self.p1)
        self.assertEqual(self.views(calls), {self.n1}, calls)

    def test_s3_existing_forms_keep_working(self):
        self.put("T003", "## Goal\nDone one.\n", status="done")
        self.sync()
        n3 = str(json.loads((self.root / ".claude" / "github-project.json").read_text())["items"]["T003"]["issue"])
        calls, _ = self.pull(str(self.root), "--pull", "T002")
        self.assertEqual(self.views(calls), {self.n2}, calls)
        calls, _ = self.pull(str(self.root), "--pull")
        self.assertEqual(self.views(calls), {self.n1, self.n2, n3}, calls)
        calls, _ = self.pull(str(self.root), "--pull", "--active")
        self.assertEqual(self.views(calls), {self.n1, self.n2}, calls)
        calls, _ = self.pull("--pull", "T002")
        self.assertEqual(self.views(calls), {self.n2}, calls)
        calls, _ = self.pull("--pull", "T001a")
        self.assertEqual(self.views(calls), {self.n1}, calls)

    def test_s4_unknown_id_pulls_nothing(self):
        before = (self.p1.read_bytes(), self.p2.read_bytes())
        calls, r = self.pull(str(self.root), "--pull", "T999a")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(calls, [])
        self.assertEqual((self.p1.read_bytes(), self.p2.read_bytes()), before)


class FallbackBody(Base):
    def test_s5_fallback_body_follows_decision_0004(self):
        _, r = self.run_cmd(["python3", str(TOOL), str(self.root)])
        self.assertEqual(r.returncode, 0, r.stderr)
        bodies = [f.read_text() for f in self.fx.glob("issue-*.body")]
        self.assertTrue(bodies)
        for b in bodies:
            self.assertNotIn("overwritten", b)
            self.assertIn("docs/backlog.md", b)
            self.assertIn("record", b)


if __name__ == "__main__":
    unittest.main()

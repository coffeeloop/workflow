"""T057 S1-S4: ghproject.py --pull parses root and ticket id by what they are, not by position."""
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



class PullArgOrder(Base):
    def setUp(self):
        super().setUp()
        self.put("T001", "## Goal\nOne.\n")
        self.put("T002", "## Goal\nTwo.\n")
        self.sync()
        items = json.loads((self.root / ".claude" / "github-project.json").read_text())["items"]
        self.n1, self.n2 = str(items["T001"]["issue"]), str(items["T002"]["issue"])
        self.other = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.other.cleanup()
        super().tearDown()

    def views(self, calls):
        return {c[2] for c in calls if c[:2] == ["issue", "view"]}

    def run_tool(self, *args, cwd=None):
        self.clear_log()
        r = subprocess.run(["python3", str(TOOL), *args], env=self.env, capture_output=True, text=True,
                           check=False, cwd=cwd or self.root)
        return self.calls(), r

    def test_s1_root_after_pull_pulls_that_root(self):
        calls, r = self.run_tool("--pull", str(self.root), cwd=self.other.name)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.views(calls), {self.n1, self.n2}, calls)

    def test_s2_flag_between_pull_and_id(self):
        calls, r = self.run_tool("--pull", "--active", "T001")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.views(calls), {self.n1}, calls)

    def test_s3_id_before_root_root_last(self):
        calls, r = self.run_tool("--pull", "T002", str(self.root), cwd=self.other.name)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.views(calls), {self.n2}, calls)
        calls, r = self.run_tool("--pull", "--active", "T002", str(self.root), cwd=self.other.name)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.views(calls), {self.n2}, calls)

    def test_s4_ambiguous_arguments_are_refused(self):
        for args in (("--pull", "T001", "T002"), ("/no/such/dir",)):
            calls, r = self.run_tool(*args)
            self.assertEqual(r.returncode, 2, (args, r.stdout, r.stderr))
            self.assertRegex(r.stdout + r.stderr, r"(?m)^ERROR args:")
            self.assertEqual(calls, [], args)


if __name__ == "__main__":
    unittest.main()

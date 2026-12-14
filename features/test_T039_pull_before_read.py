"""T039 S1-S6: tickets are pulled from GitHub before the pipeline reads them (session start, gate, /build, /ticket)."""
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


class PullBeforeRead(Base):
    def test_s1_session_start_pulls_open_tickets(self):
        p1 = self.put("T001", "## Goal\nOld one.\n")
        p2 = self.put("T002", "## Goal\nOld two.\n", status="done")
        self.sync()
        self.set_remote("T001", lambda t: t.replace("Old one.", "New one."))
        self.set_remote("T002", lambda t: t.replace("Old two.", "New two."))
        before2 = p2.read_bytes()
        calls, r, ctx = self.hook()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("New one.", p1.read_text())
        self.assertEqual(p2.read_bytes(), before2)
        self.assertFalse([c for c in calls if c[:2] == ["issue", "view"] and c[2] == "2"], calls)
        self.assertIn("PULLED T001: goal", ctx)
        self.assertIn("STATUS-MARKER", ctx)

    def test_s2_session_start_offline(self):
        p1 = self.put("T001", "## Goal\nOne.\n")
        p2 = self.put("T002", "## Goal\nTwo.\n")
        self.sync()
        b1, b2 = p1.read_bytes(), p2.read_bytes()
        env = {**self.env, "FAKE_GH_FAIL_ALL": "1"}
        _, r, ctx = self.hook(env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((p1.read_bytes(), p2.read_bytes()), (b1, b2))
        self.assertIn("STATUS-MARKER", ctx)
        self.assertRegex(ctx, r"WARN pull: using the local copy for T001")

    def test_s3_gate_checks_github_version(self):
        p1 = self.put("T001", "## Review\nLooks fine.\n\n## Verify\nRESULT S1: pass\n")
        p3 = self.put("T003", "## Goal\nThree.\n")
        self.sync()
        self.set_remote("T001", lambda t: t.replace("Looks fine.\n", "Looks fine.\n- check the README wording\n"))
        self.set_remote("T003", lambda t: t.replace("Three.", "Three remote."))
        calls, r = self.gate(p1)
        self.assertIn("- check the README wording", p1.read_text())
        self.assertIn("Three.", p3.read_text())
        self.assertNotIn("Three remote.", p3.read_text())
        lines = r.stdout.splitlines()
        i = next((k for k, x in enumerate(lines) if x.startswith("PULLED T001: review")), None)
        j = next((k for k, x in enumerate(lines) if x.startswith("REASON") and "check the README wording" in x), None)
        self.assertIsNotNone(i, r.stdout)
        self.assertIsNotNone(j, r.stdout)
        self.assertLess(i, j)
        self.assertNotIn("PULLED T003", r.stdout)
        views = {c[2] for c in calls if c[:2] == ["issue", "view"]}
        self.assertEqual(views, {"1"}, calls)

    def test_s4_gate_offline_same_verdict(self):
        p1 = self.put("T001", "## Verify\nRESULT S1: fail\n")
        self.sync()
        before = p1.read_bytes()
        _, off = self.gate(p1, {**self.env, "FAKE_GH_FAIL_ALL": "1"})
        _, none = self.gate(p1, {**self.env, "WF_NO_GITHUB": "1"})
        self.assertEqual(off.returncode, 1, off.stdout)
        self.assertEqual(none.returncode, 1, none.stdout)

        def reasons(r):
            return [x for x in r.stdout.splitlines() if x.startswith("REASON")]
        self.assertTrue(reasons(none))
        self.assertEqual(reasons(off), reasons(none))
        self.assertIn("WARN pull: using the local copy for T001", off.stdout)
        self.assertEqual(p1.read_bytes(), before)

    def test_s5_no_github_env_with_and_without_board(self):
        self.put("T001", "## Goal\nOne.\n")
        self.sync()
        env = {**self.env, "WF_NO_GITHUB": "1"}
        calls, r = self.run_cmd(["python3", str(TOOL), str(self.root), "--pull"], env)
        self.assertEqual(calls, [])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "WARN pull: WF_NO_GITHUB=1, using the local copy\n")
        (self.root / ".claude" / "github-project.json").unlink()
        calls, r = self.run_cmd(["python3", str(TOOL), str(self.root), "--pull"], env)
        self.assertEqual(calls, [])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "")

    def test_s6_skills_pull_first(self):
        build = (PLUGIN / "skills" / "build" / "SKILL.md").read_text()
        start = next((x for x in build.splitlines() if x.startswith("1. **Start**")), "")
        cmd = "${CLAUDE_PLUGIN_ROOT}/bin/wf ghproject . --pull $ARGUMENTS"
        self.assertIn(cmd, start)
        self.assertLess(start.index(cmd), start.index("refuse"))
        ticket = (PLUGIN / "skills" / "ticket" / "SKILL.md").read_text()
        sec = ticket.split("## Revising", 1)[1].split("\n## ", 1)[0]
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/bin/wf ghproject . --pull T<nnn>", sec)


if __name__ == "__main__":
    unittest.main()

"""T038 S1-S8: ghproject.py --pull merges GitHub edits of the ticket text back into docs/tickets/*.md."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "tools" / "ghproject.py"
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


def head(tid, nl="\n"):
    return f"---{nl}id: {tid}{nl}status: ready{nl}---{nl}"


def extract(body):
    inner = body.split(START, 1)[1]
    return inner[:inner.rindex(END)]


class Pull(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs" / "tickets").mkdir(parents=True)
        (self.root / ".claude").mkdir()
        (self.root / "docs" / "backlog.md").write_text(BACKLOG)
        (self.root / ".claude" / "github-project.json").write_text(json.dumps(CFG))
        bindir = self.root / "bin"
        bindir.mkdir()
        (bindir / "gh").write_text(FAKE_GH)
        (bindir / "gh").chmod(0o755)
        self.fx = self.root / "fx"
        self.fx.mkdir()
        self.log = self.root / "gh.log"
        self.env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", "FAKE_GH_LOG": str(self.log),
                    "FAKE_GH_DIR": str(self.fx)}
        self.env.pop("WF_NO_GITHUB", None)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, tid, data):
        p = self.root / "docs" / "tickets" / f"{tid}-x.md"
        p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
        return p

    def run_tool(self, *extra):
        if self.log.exists():
            self.log.unlink()
        r = subprocess.run(["python3", str(TOOL), str(self.root), *extra], env=self.env,
                           capture_output=True, text=True, check=False)
        calls = [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []
        return calls, r

    def sync(self):
        calls, r = self.run_tool()
        self.assertEqual(r.returncode, 0, r.stderr)
        return calls

    def pull(self, *extra):
        return self.run_tool("--pull", *extra)

    def remote_body(self, tid):
        return (self.fx / f"issue-{ISSUE[tid]}.body").read_bytes().decode("utf-8")

    def remote_text(self, tid):
        return extract(self.remote_body(tid))

    def set_remote(self, tid, fn):
        """Apply fn to the ticket text between the markers of the issue body held on 'GitHub'."""
        body = self.remote_body(tid)
        new = fn(extract(body))
        out = body.replace(START + extract(body) + END, START + new + END, 1)
        (self.fx / f"issue-{ISSUE[tid]}.body").write_bytes(out.encode("utf-8"))
        return new

    @staticmethod
    def edits(calls, n):
        return [c for c in calls if c[:3] == ["issue", "edit", str(n)] and "--body" in c]

    @staticmethod
    def pushed(call):
        return call[call.index("--body") + 1]

    def test_s1_github_only_edit(self):
        old = head("T001") + "## Goal\nLog in.\n\n## Out of scope\nNothing.\n\n## Scenarios\nS1\n"
        p = self.put("T001", old)
        self.sync()
        self.set_remote("T001", lambda t: t.replace("Log in.", "Log in via GitHub."))
        calls, r = self.pull()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(p.read_text(), old.replace("Log in.", "Log in via GitHub."))
        self.assertIn("PULLED T001: goal", r.stdout)
        self.assertEqual([c for c in calls if c[:2] == ["issue", "edit"]], [], calls)
        self.assertEqual(self.sync(), [])

    def test_s2_edits_in_different_sections_both_kept(self):
        fenced = "Intro.\n```\n## not a heading\n```\nOutro.\n"
        old = head("T001") + f"## Goal\nLog in.\n\n## Out of scope\nNothing.\n\n## Notes\n{fenced}"
        p = self.put("T001", old)
        notes = head("T003") + "## Notes\nLine A.\n```\n## not a heading\n```\nLine B.\n"
        p3 = self.put("T003", notes)
        self.sync()
        self.set_remote("T001", lambda t: t.replace("Log in.", "Log in via GitHub."))
        p.write_text(old.replace("Nothing.", "Local scope."))
        remote3 = self.set_remote("T003", lambda t: t.replace("Line A.", "Line A remote."))
        p3.write_text(notes.replace("Line B.", "Line B local."))
        calls, r = self.pull()
        self.assertEqual(r.returncode, 0, r.stderr)
        merged = old.replace("Log in.", "Log in via GitHub.").replace("Nothing.", "Local scope.")
        self.assertEqual(p.read_text(), merged)
        e = self.edits(calls, 1)
        self.assertEqual(len(e), 1, calls)
        self.assertEqual(extract(self.pushed(e[0])), merged)
        # the fenced line is not a section: the whole Notes section is one unit, GitHub's copy wins
        self.assertEqual(p3.read_text(), remote3)
        self.assertIn("Line B.", p3.read_text())

    def test_s3_github_wins_conflict_and_no_base(self):
        old1 = head("T001") + "## Goal\nLog in.\n\n## Scenarios\nS1\n"
        old3 = head("T003") + "## Goal\nSign up.\n\n## Assumptions\nA1 local\n"
        p1, p3 = self.put("T001", old1), self.put("T003", old3)
        self.sync()
        self.set_remote("T001", lambda t: t.replace("Log in.", "Remote goal."))
        p1.write_text(old1.replace("Log in.", "Local goal."))
        self.set_remote("T003", lambda t: t.replace("A1 local", "A1 remote"))
        sf = self.root / ".claude" / "workflow-state" / "github-sync.json"
        data = json.loads(sf.read_text())
        del data["T003"]
        sf.write_text(json.dumps(data))
        _, r = self.pull()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(p1.read_text(), old1.replace("Log in.", "Remote goal."))
        self.assertEqual(p3.read_text(), old3.replace("A1 local", "A1 remote"))

    def test_s4_base_validation_pairs_protected(self):
        bv = "## Base validation\nTEST SHA: abc123\nTESTS: features/a.py\nRESULT S1: fail\n"
        old = head("T001") + "## Goal\nLog in.\n\n" + bv
        p = self.put("T001", old)
        self.sync()
        self.set_remote("T001", lambda t: t.replace("Log in.", "Remote goal.").replace("abc123", "deadbeef"))
        calls, r = self.pull()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("REFUSED T001: ## Base validation TEST SHA/TESTS pairs are append-only, kept local", r.stdout)
        text = p.read_text()
        self.assertIn(bv, text)
        self.assertNotIn("deadbeef", text)
        self.assertIn("Remote goal.", text)
        e = self.edits(calls, 1)
        self.assertEqual(len(e), 1, calls)
        self.assertIn("TEST SHA: abc123", self.pushed(e[0]))
        self.assertNotIn("deadbeef", self.pushed(e[0]))

    def test_s5_status_protected(self):
        old = head("T001") + "## Goal\nLog in.\n"
        p = self.put("T001", old)
        self.sync()
        self.set_remote("T001", lambda t: t.replace("status: ready\n", "status: done\nrisk: [io]\n"))
        calls, r = self.pull()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("REFUSED T001: status is set by the pipeline, kept ready", r.stdout)
        text = p.read_text()
        self.assertIn("status: ready\n", text)
        self.assertNotIn("status: done", text)
        self.assertIn("risk: [io]\n", text)
        e = self.edits(calls, 1)
        self.assertEqual(len(e), 1, calls)
        self.assertIn("status: ready", self.pushed(e[0]))
        self.assertNotIn("status: done", self.pushed(e[0]))

    def test_s6_pull_single_ticket(self):
        old1 = head("T001") + "## Goal\nLog in.\n"
        old3 = head("T003") + "## Goal\nSign up.\n"
        p1, p3 = self.put("T001", old1), self.put("T003", old3)
        self.sync()
        self.set_remote("T001", lambda t: t.replace("Log in.", "R1."))
        self.set_remote("T003", lambda t: t.replace("Sign up.", "R3."))
        calls, r = self.pull("T003")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(p1.read_text(), old1)
        self.assertEqual(p3.read_text(), old3.replace("Sign up.", "R3."))
        self.assertTrue(calls, "gh was never called for T003")
        self.assertTrue(all(c[:2] == ["issue", "view"] and c[2] == "3" or c[:3] == ["issue", "edit", "3"]
                            for c in calls), calls)
        calls, r = self.pull("T999")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(calls, [])
        self.assertEqual(r.stdout.strip(), "")

    def test_s7_bytes_preserved(self):
        def crlf(tid):
            return (head(tid, "\r\n") + "## Goal\r\nLog in.   \r\n\r\n## Scenarios\r\nlast line no newline").encode()
        b1, b3 = crlf("T001"), crlf("T003")
        p1, p3 = self.put("T001", b1), self.put("T003", b3)
        self.sync()
        os.utime(p1, ns=(10**18, 10**18))
        mtime = p1.stat().st_mtime_ns
        self.set_remote("T003", lambda t: t.replace("Log in.   \r\n", "Remote goal.  \r\n"))
        calls, r = self.pull()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(p1.read_bytes(), b1)
        self.assertEqual(p1.stat().st_mtime_ns, mtime)
        self.assertNotIn("PULLED T001", r.stdout)
        self.assertEqual(self.edits(calls, 1), [])
        self.assertEqual(p3.read_bytes(), b3.replace(b"Log in.   \r\n", b"Remote goal.  \r\n"))
        self.assertIn("PULLED T003: goal", r.stdout)

    def test_s8_unreadable_issue(self):
        old1 = head("T001") + "## Goal\nLog in.\n"
        old3 = head("T003") + "## Goal\nSign up.\n"
        p1, p3 = self.put("T001", old1), self.put("T003", old3)
        self.sync()
        (self.fx / "issue-1.body").write_text("Log in\n\nTicket: `docs/tickets/T001-x.md`\n")
        (self.fx / "issue-3.fail").write_text("")
        calls, r = self.pull()
        self.assertEqual(r.returncode, 1, (r.stdout, r.stderr))
        self.assertIn("WARN T001: issue body has no ticket markers, kept local", r.stdout)
        self.assertRegex(r.stdout, r"WARN T003: pull failed: .*no such issue 3")
        self.assertEqual(p1.read_text(), old1)
        self.assertEqual(p3.read_text(), old3)
        self.assertEqual([c for c in calls if c[:2] == ["issue", "edit"]], [], calls)


if __name__ == "__main__":
    unittest.main()

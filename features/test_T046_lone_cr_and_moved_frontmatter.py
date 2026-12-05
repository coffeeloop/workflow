"""T046 S1-S5: --pull joins a bare-CR unit with one line break and lifts a moved frontmatter back to the top."""
import json
import os
import re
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


class LoneCrAndMovedFrontmatter(unittest.TestCase):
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

    def second_pull_noop(self, p, want):
        calls, r = self.pull()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("PULLED", r.stdout)
        self.assertEqual(self.edits(calls, 1), [], calls)
        self.assertEqual(p.read_bytes(), want)

    def test_s1_remote_bare_cr_section_then_local_section(self):
        old = (head("T001", "\r\n") + "## Goal\r\nLog in.\r\n\r\n## Notes\r\nbase\r\n").encode()
        p = self.put("T001", old)
        self.sync()
        self.set_remote("T001", lambda t: t.replace("base\r\n", "remote\r"))
        p.write_bytes(old + b"## Extra\r\nlocal\r\n")
        calls, r = self.pull()
        self.assertEqual(r.returncode, 0, r.stderr)
        data = p.read_bytes()
        self.assertIn(b"remote\r\n## Extra\r\n", data)
        self.assertNotIn(b"\r\r", data)
        e = self.edits(calls, 1)
        self.assertEqual(len(e), 1, calls)
        self.assertEqual(extract(self.pushed(e[0])).encode(), data)
        self.second_pull_noop(p, data)

    def test_s2_kept_local_bare_cr_section_then_remote_section(self):
        p = self.put("T001", (head("T001", "\r\n") + "## Notes\r\nbase\r\n").encode())
        self.sync()
        p.write_bytes((head("T001", "\r\n") + "## Notes\r\nlocal\r").encode())
        self.set_remote("T001", lambda t: t + "## Added\r\nnew\r\n")
        _, r = self.pull()
        self.assertEqual(r.returncode, 0, r.stderr)
        data = p.read_bytes()
        self.assertIn(b"local\r\n## Added\r\nnew\r\n", data)
        self.assertNotIn(b"\r\r", data)

    BV = "## Base validation\nTEST SHA: abc123\nTESTS: features/x.py\n"

    def moved_setup(self, remote_fix=lambda t: t):
        old = head("T001") + "## Goal\nLog in.\n\n" + self.BV
        p = self.put("T001", old)
        self.sync()
        self.set_remote("T001", lambda t: remote_fix(self.BV + head("T001") + "## Goal\nLog in.\n\n"))
        return p, old

    def test_s3_moved_frontmatter_is_lifted(self):
        p, _old = self.moved_setup()
        calls, r = self.pull()
        self.assertEqual(r.returncode, 0, r.stderr)
        text = p.read_text()
        self.assertTrue(text.startswith(head("T001")), text)
        self.assertEqual(len(re.findall(r"^status:", text, re.MULTILINE)), 1, text)
        self.assertEqual(len(re.findall(r"^id: T001$", text, re.MULTILINE)), 1, text)
        bv = text[text.index("## Base validation"):]
        self.assertNotIn("\n---\n", "\n" + bv)
        self.assertNotIn("REFUSED", r.stdout + r.stderr)
        e = self.edits(calls, 1)
        self.assertEqual(len(e), 1, calls)
        self.assertTrue(extract(self.pushed(e[0])).startswith(head("T001")))
        self.second_pull_noop(p, text.encode())

    def test_s4_moved_frontmatter_changed_status_keeps_local(self):
        p, _old = self.moved_setup(lambda t: t.replace("status: ready", "status: done"))
        _, r = self.pull()
        self.assertEqual(r.returncode, 0, r.stderr)
        out = (r.stdout + r.stderr).splitlines()
        self.assertEqual([l for l in out if l.startswith("REFUSED")],
                         ["REFUSED T001: status is set by the pipeline, kept ready"], out)
        text = p.read_text()
        self.assertTrue(text.startswith("---\n"), text)
        self.assertEqual(re.findall(r"^status:.*$", text, re.MULTILINE), ["status: ready"], text)
        self.assertNotIn("status: done", text)

    def test_s5_horizontal_rule_before_moved_frontmatter(self):
        old = head("T001") + "## Goal\nLog in.\n\n## Notes\na\n---\nb\n"
        p = self.put("T001", old)
        self.sync()
        self.set_remote("T001", lambda t: "## Goal\nLog in.\n\n## Notes\na\n---\nb\n" + head("T001"))
        _, r = self.pull()
        self.assertEqual(r.returncode, 0, r.stderr)
        text = p.read_text()
        self.assertTrue(text.startswith(head("T001")), text)
        self.assertEqual(len(re.findall(r"^id: T001$", text, re.MULTILINE)), 1, text)
        self.assertTrue(text.endswith("## Notes\na\n---\nb\n"), text)
        self.assertNotIn("REFUSED", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()

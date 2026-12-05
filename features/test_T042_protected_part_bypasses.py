"""T042 S1-S7: ghproject.py --pull never lets a GitHub edit change status or Base validation pairs."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import wflib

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


def head(tid, extra=""):
    return f"---\nid: {tid}\nstatus: ready\n{extra}---\n"


def extract(body):
    inner = body.split(START, 1)[1]
    return inner[:inner.rindex(END)]


class ProtectedParts(unittest.TestCase):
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

    STATUS_MSG = "REFUSED T001: status is set by the pipeline, kept ready"
    PAIRS_MSG = "REFUSED T001: ## Base validation TEST SHA/TESTS pairs are append-only, kept local"

    def pulled(self, p):
        calls, r = self.pull()
        self.assertEqual(r.returncode, 0, r.stderr)
        return p.read_text(), r.stdout, calls

    def test_s1_status_line_deleted(self):
        p = self.put("T001", head("T001", "depends_on: []\n") + "## Goal\nx\n")
        self.sync()
        self.set_remote("T001", lambda t: t.replace("status: ready\n", "").replace("depends_on: []", "depends_on: [T002]"))
        _text, out, _ = self.pulled(p)
        self.assertIn(self.STATUS_MSG, out)
        self.assertEqual(wflib.read(p)[0].get("status"), "ready")
        self.assertEqual(wflib.read(p)[0].get("depends_on"), ["T002"])
        self.assertIn("status: ready", self.remote_text("T001"))

    def test_s2_status_line_duplicated(self):
        p = self.put("T001", head("T001") + "## Goal\nx\n")
        self.sync()
        self.set_remote("T001", lambda t: t.replace("status: ready\n---", "status: ready\nstatus: done\n---", 1))
        text, out, _ = self.pulled(p)
        self.assertIn(self.STATUS_MSG, out)
        self.assertNotIn("status: done", text)
        self.assertEqual(len(re.findall(r"^status:", text, re.MULTILINE)), 1)
        self.assertEqual(wflib.read(p)[0].get("status"), "ready")

    def test_s3_frontmatter_deleted(self):
        local = head("T001") + "## Goal\nx\n"
        p = self.put("T001", local)
        self.sync()
        self.set_remote("T001", lambda t: t[t.index("## Goal"):])
        text, out, _ = self.pulled(p)
        self.assertIn(self.STATUS_MSG, out)
        self.assertTrue(text.startswith(head("T001")), text)
        self.assertEqual(wflib.read(p)[0].get("status"), "ready")

    def test_s4_base_validation_deleted(self):
        sec = "## Base validation\nTEST SHA: abc\nTESTS: features/test_x.py\n"
        p = self.put("T001", head("T001") + "## Goal\nx\n\n" + sec)
        self.sync()
        self.set_remote("T001", lambda t: t.replace(sec, ""))
        text, out, _ = self.pulled(p)
        self.assertIn(self.PAIRS_MSG, out)
        self.assertIn(sec, text)
        self.assertIn(sec, self.remote_text("T001"))

    def test_s5_heading_recased_with_changed_pairs(self):
        sec = "## Base validation\nTEST SHA: abc\n"
        p = self.put("T001", head("T001") + "## Goal\nx\n\n" + sec)
        self.sync()
        self.set_remote("T001", lambda t: t.replace(sec, "## Base Validation\nTEST SHA: evil\n"))
        text, out, _ = self.pulled(p)
        self.assertIn(self.PAIRS_MSG, out)
        self.assertIn(sec, text)
        self.assertNotIn("## Base Validation", text)
        self.assertNotIn("TEST SHA: evil", text)
        self.assertNotIn("TEST SHA: evil", self.remote_body("T001"))

    def test_s6_base_validation_added_remotely(self):
        p = self.put("T001", head("T001") + "## Goal\nx\n")
        self.sync()
        self.set_remote("T001", lambda t: t + "## Base validation\nTEST SHA: evil\nTESTS: features/test_x.py\n")
        text, out, _ = self.pulled(p)
        self.assertIn(self.PAIRS_MSG, out)
        self.assertNotIn("## Base validation", text)
        self.assertNotIn("## Base validation", self.remote_body("T001"))

    def test_s7_second_base_validation_section_added(self):
        sec = "## Base validation\nTEST SHA: abc\n"
        p = self.put("T001", head("T001") + "## Goal\nx\n\n" + sec)
        self.sync()
        self.set_remote("T001", lambda t: t + sec.replace("abc", "evil"))
        text, out, _ = self.pulled(p)
        self.assertIn(self.PAIRS_MSG, out)
        self.assertEqual(len(re.findall(r"^## Base validation", text, re.MULTILINE)), 1)
        self.assertNotIn("TEST SHA: evil", text)
        self.assertNotIn("TEST SHA: evil", self.remote_body("T001"))


if __name__ == "__main__":
    unittest.main()

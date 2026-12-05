"""T037 S1-S5: ghproject.py sync pushes the full ticket text between markers as the issue body."""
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
with log.open("a") as f:
    f.write(json.dumps(a) + "\n")
if a[:2] == ["issue", "create"]:
    n = sum(1 for l in log.read_text().splitlines() if '"create"' in l and '"issue"' in l)
    print(f"https://github.com/o/r/issues/{n}")
elif a[:2] == ["project", "item-add"]:
    print(json.dumps({"id": "PVTI_" + a[-3].rsplit("/", 1)[1]}))
elif a[:2] == ["issue", "view"]:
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
HEAD = "---\nid: {id}\nstatus: ready\n---\n"


def head(tid):
    return HEAD.format(id=tid)


class FullBody(unittest.TestCase):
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
        self.log = self.root / "gh.log"
        self.env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", "FAKE_GH_LOG": str(self.log)}
        self.env.pop("WF_NO_GITHUB", None)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, name, data):
        p = self.root / "docs" / "tickets" / name
        p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
        return p

    def sync(self):
        if self.log.exists():
            self.log.unlink()
        r = subprocess.run(["python3", str(TOOL), str(self.root)], env=self.env,
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        calls = [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []
        return calls, r

    @staticmethod
    def bodies(calls, verb, title_or_num=None):
        out = []
        for c in calls:
            if c[:2] == ["issue", verb] and "--body" in c and (
                    title_or_num is None or any(x.startswith(title_or_num) for x in c)):
                out.append(c[c.index("--body") + 1])
        return out

    def test_s1_ticket_text_between_markers(self):
        t1 = head("T001") + "## Goal\nLog in.\nüñí ✓\n"
        t9 = head("T009") + "## Goal\nOrphan.\n"
        self.put("T001-login.md", t1)
        self.put("T009-orphan.md", t9)
        calls, _ = self.sync()
        b1 = self.bodies(calls, "create", "T001")
        b9 = self.bodies(calls, "create", "T009")
        self.assertEqual(len(b1), 1)
        self.assertEqual(len(b9), 1)
        self.assertIn(START + t1 + END, b1[0])
        self.assertIn(START + t9 + END, b9[0])

    def test_s2_row_without_ticket_keeps_goal_link(self):
        self.put("T001-login.md", head("T001") + "## Goal\nx\n")
        calls, _ = self.sync()
        (b2,) = self.bodies(calls, "create", "T002: Log out everywhere")
        self.assertTrue(b2.startswith("Log out everywhere"), b2)
        self.assertIn("docs/backlog.md", b2)
        self.assertNotIn("workflow:ticket", b2)

    def test_s3_edit_updates_once(self):
        p = self.put("T001-login.md", head("T001") + "## Goal\nLog in.\n")
        self.sync()
        new = head("T001") + "## Goal\nLog in.\nAdded line.\n"
        p.write_bytes(new.encode())
        calls, _ = self.sync()
        edits = [c for c in calls if c[:3] == ["issue", "edit", "1"] and "--body" in c]
        self.assertEqual(len(edits), 1, calls)
        self.assertIn(START + new + END, edits[0][edits[0].index("--body") + 1])
        calls, _ = self.sync()
        self.assertEqual(calls, [])

    def test_s4_crlf_trailing_space_no_final_newline(self):
        text = head("T001") + "## Goal\r\nLog in.   \r\nlast line no newline"
        self.put("T001-login.md", text.encode("utf-8"))
        calls, _ = self.sync()
        (body,) = self.bodies(calls, "create", "T001")
        self.assertIn(START + text + END, body)
        inner = body.split(START, 1)[1].split(END, 1)[0]
        self.assertEqual(inner, text)
        self.assertIn("\r\n", inner)
        self.assertIn("Log in.   \r\n", inner)

    def test_s5_oversized_falls_back_with_warning(self):
        big = head("T001") + "## Goal\n" + "x" * 70000 + "\n"
        normal = head("T003") + "## Goal\nSign up.\n"
        self.put("T001-login.md", big)
        self.put("T003-signup.md", normal)
        calls, r = self.sync()
        (b1,) = self.bodies(calls, "create", "T001: Log in with email")
        self.assertTrue(b1.startswith("Log in with email"), b1[:80])
        self.assertNotIn("workflow:ticket", b1)
        self.assertLess(len(b1), 65536)
        self.assertRegex(r.stdout, r"WARN T001: ticket too large for issue body \(\d+ chars\)")
        (b3,) = self.bodies(calls, "create", "T003")
        self.assertIn(START + normal + END, b3)
        self.assertTrue(all(len(c[c.index("--body") + 1]) <= 65536 for c in calls if "--body" in c))


if __name__ == "__main__":
    unittest.main()

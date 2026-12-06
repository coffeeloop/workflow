"""T087 S1-S2: ghproject.py refuses a --pull id that is not a ticket id."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
TOOL = PLUGIN / "tools" / "ghproject.py"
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

    def calls(self):
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    def sync(self):
        r = subprocess.run(["python3", str(TOOL), str(self.root)], env=self.env, capture_output=True,
                           text=True, check=False, cwd=self.root)
        self.assertEqual(r.returncode, 0, r.stderr)

    def snapshot(self):
        return {str(p.relative_to(self.root)): p.read_bytes()
                for p in sorted(self.root.rglob("*")) if p.is_file() and p != self.log}


class PullIdFormat(Base):
    def setUp(self):
        super().setUp()
        for t in ("T001", "T002"):
            p = self.root / "docs" / "tickets" / f"{t}-x.md"
            p.write_text(f"---\nid: {t}\nstatus: ready\n---\n## Goal\n{t}.\n")
        self.sync()
        for n in (1, 2):
            f = self.fx / f"issue-{n}.body"
            f.write_bytes(f.read_bytes().replace(b"## Goal", b"## Goal\nREMOTE-EDIT\n", 1))

    def run_tool(self, *args):
        if self.log.exists():
            self.log.unlink()
        return subprocess.run(["python3", str(TOOL), *args], env=self.env, capture_output=True, text=True,
                              check=False, cwd=self.root)

    def assert_refused(self, *args):
        before = self.snapshot()
        r = self.run_tool(*args)
        self.assertEqual(r.returncode, 2, (args, r.stdout, r.stderr))
        self.assertRegex(r.stderr, r"(?m)^ERROR args:", args)
        self.assertEqual(self.calls(), [], args)
        self.assertEqual(self.snapshot(), before, args)

    def test_s1_invisible_character_id_is_refused(self):
        self.assert_refused("--pull", "\u200b")

    def test_s2_malformed_refused_wellformed_still_pulls(self):
        for bad in ("foo", "t001", " T001", "T001 ", "./missing"):
            with self.subTest(bad=bad):
                self.assert_refused(str(self.root), "--pull", bad)
        r = self.run_tool(str(self.root), "--pull", "T999a")
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertEqual(self.calls(), [])
        r = self.run_tool(str(self.root), "--pull", "T002")
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        t1 = (self.root / "docs" / "tickets" / "T001-x.md").read_text()
        t2 = (self.root / "docs" / "tickets" / "T002-x.md").read_text()
        self.assertNotIn("REMOTE-EDIT", t1)
        self.assertIn("REMOTE-EDIT", t2)


if __name__ == "__main__":
    unittest.main()

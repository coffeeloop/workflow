"""ghproject.py sync tests against a fake `gh` on PATH (no network). Run: python3 -m unittest discover tests"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "tools" / "ghproject.py"
FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
a = sys.argv[1:]
log = Path(os.environ["FAKE_GH_LOG"])
with log.open("a") as f:
    f.write(json.dumps(a) + "\n")
if os.environ.get("FAKE_GH_FAIL") and os.environ["FAKE_GH_FAIL"] in " ".join(a):
    sys.exit("boom")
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
"""
CFG = {"owner": "o", "repo": "o/r", "number": 7, "id": "PVT_1", "status_field": "SF",
       "options": {n: f"opt-{n}" for n in ("Backlog", "Ticketing", "Ready", "Building", "Verifying", "Done", "Stuck")},
       "items": {}}


class Sync(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs" / "tickets").mkdir(parents=True)
        (self.root / ".claude").mkdir()
        (self.root / "docs" / "backlog.md").write_text(BACKLOG)
        self.cfg = self.root / ".claude" / "github-project.json"
        self.cfg.write_text(json.dumps(CFG))
        bindir = self.root / "bin"
        bindir.mkdir()
        (bindir / "gh").write_text(FAKE_GH)
        (bindir / "gh").chmod(0o755)
        self.log = self.root / "gh.log"
        self.env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", "FAKE_GH_LOG": str(self.log)}
        self.env.pop("WF_NO_GITHUB", None)

    def tearDown(self):
        self.tmp.cleanup()

    def ticket(self, status, extra=""):
        (self.root / "docs/tickets/T001-login.md").write_text(
            f"---\nid: T001\nstatus: {status}\n---\n## Goal\nLog in with email.\n{extra}")

    def sync(self, **env):
        if self.log.exists():
            self.log.unlink()
        r = subprocess.run(["python3", str(TOOL), str(self.root)], env={**self.env, **env},
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        calls = [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []
        return calls, r

    @staticmethod
    def has(calls, *words):
        return [c for c in calls if all(w in c for w in words)]

    def test_first_sync_creates_issues_and_sets_columns(self):
        self.ticket("building", "[CLARIFICATION NEEDED] S1 which email?")
        calls, _ = self.sync()
        self.assertEqual(len(self.has(calls, "issue", "create")), 2)
        titles = [c[c.index("--title") + 1] for c in self.has(calls, "issue", "create")]
        self.assertEqual(titles, ["T001: Log in with email", "T002: Log out everywhere"])
        stages = [c[-1] for c in self.has(calls, "item-edit")]
        self.assertEqual(stages, ["opt-Building", "opt-Backlog"])
        self.assertEqual(len(self.has(calls, "--add-label", "needs-you")), 1)
        items = json.loads(self.cfg.read_text())["items"]
        self.assertEqual(items["T001"], {"issue": 1, "item": "PVTI_1"})

    def test_second_sync_without_changes_calls_nothing(self):
        self.ticket("building")
        self.sync()
        calls, _ = self.sync()
        self.assertEqual(calls, [])

    def test_status_change_moves_card_and_done_closes_issue(self):
        self.ticket("building", "[BLOCKED] fp=abc")
        self.sync()
        self.ticket("done")
        calls, _ = self.sync()
        self.assertEqual([c[-1] for c in self.has(calls, "item-edit")], ["opt-Done"])
        self.assertTrue(self.has(calls, "issue", "close", "1"))
        self.assertTrue(self.has(calls, "--remove-label", "needs-you"))
        self.assertFalse(self.has(calls, "issue", "create"))

    def test_gh_failure_never_fails_and_retries(self):
        self.ticket("ready")
        calls, r = self.sync(FAKE_GH_FAIL="item-edit")
        self.assertIn("github sync incomplete", r.stderr)
        calls, _ = self.sync()
        self.assertEqual([c[-1] for c in self.has(calls, "item-edit")], ["opt-Ready", "opt-Backlog"])
        self.assertFalse(self.has(calls, "issue", "create", "T001: Log in with email"))

    def test_no_config_or_disabled_means_no_calls(self):
        self.ticket("ready")
        self.assertEqual(self.sync(WF_NO_GITHUB="1")[0], [])
        self.cfg.unlink()
        self.assertEqual(self.sync()[0], [])


if __name__ == "__main__":
    unittest.main()

"""T178: unattended runs stop cleanly instead of hanging or misreporting.

ship.py: a hung git/gh call stops with `timed out`; a merge GitHub completed before a failed local cleanup is merged.
backlog.py: the next id ignores ticket ids quoted in goal text. run.py: a failed `git switch -c` stops the run.
"""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_T147_wf_ship import Ship  # base harness only; its tests are not re-collected

WF = Path(__file__).resolve().parent.parent / "bin" / "wf"
WRAP = '''#!/usr/bin/env python3
import os, pathlib, subprocess, sys, time
st = pathlib.Path(os.environ["FAKE_GH_STATE"])
a = sys.argv[1:]
hang = (st / "hang").read_text().split() if (st / "hang").exists() else []
if a[:1] == ["pr"] and len(a) > 1 and a[1] in hang:
    time.sleep(60)
r = subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name("gh-real")), *a])
if a[:2] == ["pr", "merge"] and r.returncode == 0 and (st / "cleanup-fails").exists():
    sys.stderr.write("failed to delete local branch feat/T999-x\\n")
    sys.exit(1)
sys.exit(r.returncode)
'''


class ShipRobust(Ship):
    def make(self, **kw):
        super().make(**kw)
        (self.stub / "gh").rename(self.stub / "gh-real")
        (self.stub / "gh").write_text(WRAP)
        (self.stub / "gh").chmod(0o755)
        self.env["WF_CMD_TIMEOUT"] = "2"
        return self

    def stopped(self, r, reason):
        self.assertEnds(r, f"SHIP T999: stopped {reason}", 1)
        self.assertEqual(self.remote_ref("main"), self.main_before)

    def test_merge_then_cleanup_failure_is_merged(self):
        self.make()
        self.set_gh("cleanup-fails", "1")
        r = self.ship()
        self.assertMerged(r)
        self.assertIn("WARN gh pr merge exited 1 after PR #7 merged", r.stdout)
        self.assertIn("CHANGELOG.md", self.main_files())

    def test_hung_pr_create_times_out(self):
        self.make()
        self.set_gh("hang", "create")
        t = time.monotonic()
        r = self.ship()
        self.stopped(r, "pr")
        self.assertIn("timed out after 2s", r.stdout)
        self.assertLess(time.monotonic() - t, 50)

    def test_hung_merge_times_out(self):
        self.make()
        self.set_gh("hang", "merge")
        r = self.ship()
        self.stopped(r, "merge")
        self.assertIn("REASON gh pr merge: timed out after 2s", r.stdout)


class RunBranch(unittest.TestCase):
    def test_failed_branch_create_stops_the_run(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
            git = lambda *a: subprocess.run(["git", *a], cwd=root, env=env, capture_output=True, check=True)
            git("init", "-q", "-b", "main")
            git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "init")
            git("branch", "feat")  # refs/heads/feat blocks refs/heads/feat/T999-x
            (root / "docs/tickets").mkdir(parents=True)
            (root / "docs/tickets/T999-x.md").write_text("---\nid: T999\nstatus: ready\ndepends_on: []\n---\n")
            r = subprocess.run([sys.executable, str(WF), "run", "T999", "--root", str(root)], env=env,
                               capture_output=True, text=True, timeout=60, check=False)
            lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
            self.assertEqual(lines[-1], "TICKET T999: stopped branch", r.stdout + r.stderr)
            self.assertEqual(r.returncode, 1)
            self.assertTrue(any(ln.startswith("REASON branch feat/T999-x: ") for ln in lines), r.stdout)
            self.assertNotIn("Traceback", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()

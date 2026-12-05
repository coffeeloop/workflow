"""T055 S1-S4: autorun stops cleanly without a runnable claude, and on planned rows that can never run."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "autorun.py"
SKILL = ROOT / "skills" / "autorun" / "SKILL.md"
HEADER = ("| Id | Slug | Goal (one line) | Epic | Depends on | Est. lines | Layers | Status |\n"
          "| --- | --- | --- | --- | --- | --- | --- | --- |\n")

# Fake `claude`: logs argv/env, then behaves per fx/<id>.json (default: ship the named row).
FAKE_CLAUDE = r'''#!/usr/bin/env python3
import json, os, re, subprocess, sys
from pathlib import Path
a = sys.argv[1:]
fx = Path(os.environ["FAKE_DIR"])
repo = Path(os.environ["FAKE_REPO"])
slash = next(x for x in a if x.startswith("/workflow:ticket"))
tid = slash.split()[-1]
with (fx / "calls.log").open("a") as f:
    f.write(json.dumps({"argv": a, "wf": os.environ.get("WF_AUTORUN"), "tid": tid}) + "\n")
cfg = {}
if (fx / f"{tid}.json").exists():
    cfg = json.loads((fx / f"{tid}.json").read_text())


def git(*g):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *g], cwd=repo, check=True,
                   capture_output=True)


def set_status(status):
    p = repo / "docs" / "backlog.md"
    out = []
    for line in p.read_text().splitlines():
        if line.startswith(f"| {tid} |"):
            cells = line.strip().strip("|").split("|")
            cells[-1] = f" {status} "
            line = "|" + "|".join(cells) + "|"
        out.append(line)
    p.write_text("\n".join(out) + "\n")


if cfg.get("branch"):
    git("checkout", "-b", cfg["branch"])
set_status(cfg.get("status", "done"))
tk = next((repo / "docs" / "tickets").glob(f"{tid}*.md"))
text = tk.read_text()
if cfg.get("stuck"):
    text = text.replace("status: ready", "status: stuck")
text += cfg.get("append", "")
tk.write_text(text)
git("add", "-A")
git("commit", "-m", f"work {tid}")
if cfg.get("untracked"):
    (repo / "leftover.txt").write_text("x")
sys.exit(cfg.get("exit", 0))
'''


def row(tid, deps="-", status="planned"):
    return f"| {tid} | s{tid[1:]} | Goal {tid} | - | {deps} | 10 | x | {status} |\n"


class CleanStops(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.bindir = self.base / "bin"
        self.bindir.mkdir()
        (self.bindir / "claude").write_text(FAKE_CLAUDE)
        (self.bindir / "claude").chmod(0o755)
        self.fx = self.base / "fx"
        self.fx.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, repo, *a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=repo, check=True,
                       capture_output=True)

    def make_repo(self, rows, name="repo"):
        repo = self.base / name
        (repo / "docs" / "tickets").mkdir(parents=True)
        (repo / "docs" / "backlog.md").write_text("# Backlog\n" + HEADER + "".join(rows))
        for r in rows:
            tid = r.split("|")[1].strip()
            (repo / "docs" / "tickets" / f"{tid}-x.md").write_text(
                f"---\nid: {tid}\nstatus: ready\n---\n## Goal\nDo it.\n")
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-q", "-m", "init")
        return repo

    def run_tool(self, repo, path):
        log = self.fx / "calls.log"
        if log.exists():
            log.unlink()
        env = {**os.environ, "PATH": path, "FAKE_DIR": str(self.fx), "FAKE_REPO": str(repo)}
        env.pop("WF_AUTORUN", None)
        r = subprocess.run([sys.executable, str(TOOL), str(repo)], env=env, capture_output=True,
                           text=True, check=False, timeout=120)
        calls = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
        return calls, r

    def fake_path(self):
        return f"{self.bindir}:{os.environ['PATH']}"

    def no_claude_path(self, first=None):
        """PATH holding only git and python3 symlinks (plus `first`, if given): no real claude."""
        d = self.base / "nobin"
        d.mkdir(exist_ok=True)
        for name in ("git", "python3"):
            link = d / name
            if not link.exists():
                link.symlink_to(shutil.which(name))
        return f"{first}:{d}" if first else str(d)

    def assert_stdout(self, r, *needles):
        for n in needles:
            self.assertIn(n, r.stdout, (r.stdout, r.stderr))

    def test_s1_no_claude_on_path(self):
        repo = self.make_repo([row("T101")])
        _, r = self.run_tool(repo, self.no_claude_path())
        self.assertNotIn("Traceback", r.stderr)
        self.assertNotIn("Traceback", r.stdout)
        self.assert_stdout(r, "STOP T101: no claude binary", "SUMMARY: shipped 0 (); stopped: no claude binary")
        self.assertEqual(r.returncode, 1, (r.stdout, r.stderr))

    def test_s1_claude_not_executable(self):
        repo = self.make_repo([row("T101")])
        bad = self.base / "bad"
        bad.mkdir()
        (bad / "claude").write_text("#!/bin/sh\nexit 0\n")
        (bad / "claude").chmod(0o644)
        _, r = self.run_tool(repo, self.no_claude_path(first=bad))
        self.assertNotIn("Traceback", r.stderr)
        self.assertNotIn("Traceback", r.stdout)
        self.assert_stdout(r, "STOP T101: no claude binary", "SUMMARY: shipped 0 (); stopped: no claude binary")
        self.assertEqual(r.returncode, 1, (r.stdout, r.stderr))

    def check_unmet(self, rows, listed):
        repo = self.make_repo(rows)
        calls, r = self.run_tool(repo, self.fake_path())
        self.assertEqual(calls, [])
        self.assertNotIn("no planned rows", r.stdout)
        self.assert_stdout(r, f"STOP: unmet deps ({listed})")
        self.assertRegex(r.stdout, r"SUMMARY: .*stopped: unmet deps\s*$")
        self.assertEqual(r.returncode, 1, (r.stdout, r.stderr))

    def test_s2_missing_dep(self):
        self.check_unmet([row("T201", deps="T999")], "T201")

    def test_s2_cycle_and_self_dep(self):
        self.check_unmet([row("T201", deps="T202"), row("T202", deps="T201"), row("T203", deps="T203")],
                         "T201 T202 T203")

    def test_s2_dep_on_ticketed_row(self):
        self.check_unmet([row("T200", status="ticketed"), row("T201", deps="T200")], "T201")

    def test_s3_unmet_after_shipping(self):
        repo = self.make_repo([row("T301"), row("T302", deps="T999")])
        calls, r = self.run_tool(repo, self.fake_path())
        self.assertEqual([c["tid"] for c in calls], ["T301"])
        self.assert_stdout(r, "SHIPPED T301", "STOP: unmet deps (T302)",
                           "SUMMARY: shipped 1 (T301); stopped: unmet deps")
        self.assertEqual(r.returncode, 1, (r.stdout, r.stderr))

    def test_s3_zero_planned_rows_stays_clean(self):
        repo = self.make_repo([row("T301", status="done"), row("T302", status="dropped")])
        calls, r = self.run_tool(repo, self.fake_path())
        self.assertEqual(calls, [])
        self.assert_stdout(r, "STOP: no planned rows", "SUMMARY: shipped 0 (); stopped: no planned rows")
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))

    def test_s4_skill_maps_new_reasons(self):
        text = SKILL.read_text()
        m = re.search(r"no claude binary[^\n]*", text)
        self.assertTrue(m, "no `no claude binary` in skill")
        self.assertIn("PATH", m.group(0))
        m = re.search(r"unmet deps[^\n]*", text)
        self.assertTrue(m, "no `unmet deps` in skill")
        self.assertIn("Depends on", m.group(0))
        self.assertIn("docs/backlog.md", m.group(0))


if __name__ == "__main__":
    unittest.main()

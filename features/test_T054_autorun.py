"""T054 S1-S8: tools/autorun.py runs one headless `claude -p "/workflow:ticket T<nnn>"` per eligible planned row."""
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "autorun.py"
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


class Autorun(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        bindir = self.base / "bin"
        bindir.mkdir()
        (bindir / "claude").write_text(FAKE_CLAUDE)
        (bindir / "claude").chmod(0o755)
        self.fx = self.base / "fx"
        self.fx.mkdir()
        self.bindir = bindir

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

    def behave(self, tid, **cfg):
        (self.fx / f"{tid}.json").write_text(json.dumps(cfg))

    def run_tool(self, repo, *extra):
        log = self.fx / "calls.log"
        if log.exists():
            log.unlink()
        env = {**os.environ, "PATH": f"{self.bindir}:{os.environ['PATH']}",
               "FAKE_DIR": str(self.fx), "FAKE_REPO": str(repo)}
        env.pop("WF_AUTORUN", None)
        r = subprocess.run(["python3", str(TOOL), str(repo), *extra], env=env, capture_output=True,
                           text=True, check=False, timeout=120)
        calls = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
        return calls, r

    @staticmethod
    def lines(r):
        return [x.strip() for x in r.stdout.splitlines() if x.strip()]

    @staticmethod
    def ids(calls):
        return [c["tid"] for c in calls]

    def test_s1_ships_in_order_then_stops(self):
        repo = self.make_repo([row("T101"), row("T102")])
        calls, r = self.run_tool(repo)
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertEqual(self.ids(calls), ["T101", "T102"])
        for c in calls:
            a = c["argv"]
            self.assertEqual(a[a.index("-p") + 1], f"/workflow:ticket {c['tid']}")
        out = self.lines(r)
        i1, i2 = out.index("SHIPPED T101"), out.index("SHIPPED T102")
        stop = out.index("STOP: no planned rows")
        self.assertTrue(i1 < i2 < stop, out)
        self.assertEqual(out[-1], "SUMMARY: shipped 2 (T101 T102); stopped: no planned rows")
        # nothing planned any more: no session at all
        calls, r = self.run_tool(repo)
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertEqual(calls, [])
        self.assertIn("STOP: no planned rows", self.lines(r))

    def test_s2_skips_unmet_dependencies(self):
        repo = self.make_repo([row("T200", status="done"), row("T201", deps="T203"), row("T202"),
                               row("T203", deps="T200")])
        calls, r = self.run_tool(repo)
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertEqual(self.ids(calls), ["T202", "T203", "T201"])
        self.assertEqual(self.lines(r)[-1],
                         "SUMMARY: shipped 3 (T202 T203 T201); stopped: no planned rows")

    def _stop_case(self, append, stuck, reason):
        repo = self.make_repo([row("T301"), row("T302")])
        self.behave("T301", status="building", append=append, stuck=stuck)
        calls, r = self.run_tool(repo)
        self.assertEqual(r.returncode, 1, (r.stdout, r.stderr))
        self.assertEqual(self.ids(calls), ["T301"])
        out = self.lines(r)
        self.assertIn(f"STOP T301: {reason}", next(x for x in out if x.startswith("STOP T301")))
        self.assertNotIn("SHIPPED T301", out)
        self.assertTrue(out[-1].startswith("SUMMARY: shipped 0"), out)
        self.assertIn(reason, out[-1])

    def test_s3a_blocked(self):
        self._stop_case("\n[BLOCKED] fp=abc\n", False, "blocked")

    def test_s3b_clarification(self):
        self._stop_case("\n[CLARIFICATION NEEDED] which?\n", False, "clarification")

    def test_s3c_stuck_wins_over_blocked(self):
        self._stop_case("\n[BLOCKED] fp=abc\n", True, "stuck")

    def test_s4_ship_failed(self):
        repo = self.make_repo([row("T401"), row("T402")])
        self.behave("T401", status="building", branch="feat/T401-x", exit=3)
        calls, r = self.run_tool(repo)
        self.assertEqual(r.returncode, 1, (r.stdout, r.stderr))
        self.assertEqual(self.ids(calls), ["T401"])
        line = next(x for x in self.lines(r) if x.startswith("STOP T401: ship failed"))
        for needle in ("3", "building", "feat/T401-x"):
            self.assertIn(needle, line)
        self.assertNotIn("SHIPPED T401", self.lines(r))

    def test_s4_done_but_off_main(self):
        repo = self.make_repo([row("T401"), row("T402")])
        self.behave("T401", status="done", branch="feat/T401-x", exit=0)
        calls, r = self.run_tool(repo)
        self.assertEqual(r.returncode, 1, (r.stdout, r.stderr))
        self.assertEqual(self.ids(calls), ["T401"])
        self.assertTrue(any(x.startswith("STOP T401: ship failed") for x in self.lines(r)), r.stdout)
        self.assertNotIn("SHIPPED T401", self.lines(r))

    def test_s5_flags_and_env(self):
        repo = self.make_repo([row("T501")], "r1")
        calls, r = self.run_tool(repo)
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertEqual(len(calls), 1)
        a = calls[0]["argv"]
        self.assertEqual(a[a.index("-p") + 1], "/workflow:ticket T501")
        self.assertEqual(a[a.index("--permission-mode") + 1], "auto")
        self.assertEqual(calls[0]["wf"], "1")
        self.assertNotIn("--max-budget-usd", a)
        repo = self.make_repo([row("T501")], "r2")
        calls, r = self.run_tool(repo, "--permission-mode", "dontAsk", "--max-budget-usd", "4")
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertEqual(len(calls), 1)
        a = calls[0]["argv"]
        self.assertEqual(a[a.index("--permission-mode") + 1], "dontAsk")
        self.assertEqual(a[a.index("--max-budget-usd") + 1], "4")
        self.assertEqual(calls[0]["wf"], "1")

    def test_s6_max_caps_sessions(self):
        repo = self.make_repo([row("T601"), row("T602"), row("T603")])
        calls, r = self.run_tool(repo, "--max", "2")
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertEqual(self.ids(calls), ["T601", "T602"])
        self.assertIn("STOP: max 2 reached", self.lines(r))
        self.assertEqual(self.lines(r)[-1], "SUMMARY: shipped 2 (T601 T602); stopped: max 2 reached")

    def test_s6_bad_max_refused(self):
        repo = self.make_repo([row("T601")])
        for bad in ("0", "abc"):
            calls, r = self.run_tool(repo, "--max", bad)
            self.assertEqual(r.returncode, 2, (bad, r.stderr))
            self.assertIn("--max", r.stderr, bad)
            self.assertEqual(calls, [], bad)

    def test_s7_dirty_tree_before_start(self):
        repo = self.make_repo([row("T701"), row("T702")])
        (repo / "docs" / "tickets" / "T701-x.md").write_text("changed\n")
        calls, r = self.run_tool(repo)
        self.assertEqual(r.returncode, 1, (r.stdout, r.stderr))
        self.assertEqual(calls, [])
        self.assertIn("STOP: dirty tree", self.lines(r))

    def test_s7_dirty_tree_after_ship(self):
        repo = self.make_repo([row("T701"), row("T702")])
        self.behave("T701", untracked=True)
        calls, r = self.run_tool(repo)
        self.assertEqual(r.returncode, 1, (r.stdout, r.stderr))
        self.assertEqual(self.ids(calls), ["T701"])
        out = self.lines(r)
        self.assertLess(out.index("SHIPPED T701"), out.index("STOP: dirty tree"))

    def test_s8_skills_wired(self):
        auto = ROOT / "skills" / "autorun" / "SKILL.md"
        self.assertTrue(auto.exists(), "skills/autorun/SKILL.md missing")
        text = auto.read_text()
        fm = text.split("---")[1]
        self.assertRegex(fm, r"(?m)^disable-model-invocation:\s*true\s*$")
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/tools/autorun.py", text)
        for name in ("ticket", "build"):
            body = (ROOT / "skills" / name / "SKILL.md").read_text()
            hits = [m.start() for m in re.finditer("WF_AUTORUN", body)]
            self.assertTrue(hits, f"skills/{name} does not mention WF_AUTORUN")
            self.assertTrue(any("[CLARIFICATION NEEDED]" in body[h:h + 500] for h in hits),
                            f"skills/{name}: WF_AUTORUN rule lacks [CLARIFICATION NEEDED]")


if __name__ == "__main__":
    unittest.main()

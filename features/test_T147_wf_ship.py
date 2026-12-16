"""T147 S1-S8: `wf ship T<nnn>` takes a verified ticket from the done gate to merged on main, by script.

Every run is `bin/wf ship` from this clone against a temp repo with a bare origin. `gh` is a stub that only
ever touches that bare origin; PATH holds the stub plus symlinks to git and python3, never the real gh.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
WF = REPO / "bin" / "wf"

GH_STUB = r'''#!/usr/bin/env python3
import json, os, subprocess, sys
from pathlib import Path
st = Path(os.environ["FAKE_GH_STATE"])
a = sys.argv[1:]
with (st / "calls.log").open("a") as f:
    f.write(json.dumps({"args": a, "cwd": os.getcwd()}) + "\n")


def mode(name, default):
    p = st / name
    return p.read_text().strip() if p.exists() else default


origin = mode("origin", "")


def git(*x):
    return subprocess.run(["git", "--git-dir", origin, *x], capture_output=True, text=True)


def flag(name):
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else None


pr_file = st / "pr.json"
pr = json.loads(pr_file.read_text()) if pr_file.exists() else None


def body(p):
    sha = git("rev-parse", "--verify", "-q", "refs/heads/" + p["branch"]).stdout.strip()
    return {"number": p["number"], "url": p["url"], "state": p["state"], "title": p["title"],
            "headRefName": p["branch"], "baseRefName": "main", "headRefOid": sha, "mergeable": "MERGEABLE"}


if a[:1] == ["auth"]:
    sys.exit(0)
if a[:2] == ["pr", "list"]:
    head = flag("--head")
    ok = pr and pr["state"] == "OPEN" and head in (None, pr["branch"])
    print(json.dumps([body(pr)] if ok else []))
    sys.exit(0)
if a[:2] == ["pr", "view"]:
    if not pr:
        sys.stderr.write("no pull requests found for branch\n")
        sys.exit(1)
    print(json.dumps(body(pr)))
    sys.exit(0)
if a[:2] == ["pr", "create"]:
    branch = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip()
    new = {"number": 7, "url": "https://github.com/o/r/pull/7", "state": "OPEN", "title": flag("--title") or "",
           "branch": branch}
    pr_file.write_text(json.dumps(new))
    print(new["url"])
    sys.exit(0)
if a[:2] == ["pr", "checks"]:
    bucket = mode("checks", "pass")
    print(json.dumps([{"name": "ci", "bucket": bucket, "link": "https://x/run/ci"}]))
    sys.exit({"pass": 0, "fail": 1, "pending": 8}[bucket])
if a[:2] == ["pr", "merge"]:
    if mode("merge", "ok") == "fail":
        sys.stderr.write("merge failed: stub\n")
        sys.exit(1)
    sha = git("rev-parse", "--verify", "-q", "refs/heads/" + pr["branch"]).stdout.strip()
    if git("merge-base", "--is-ancestor", "refs/heads/main", sha).returncode != 0:
        sys.stderr.write("not mergeable\n")
        sys.exit(1)
    git("update-ref", "refs/heads/main", sha)
    git("update-ref", "-d", "refs/heads/" + pr["branch"])
    pr["state"] = "MERGED"
    pr_file.write_text(json.dumps(pr))
    sys.exit(0)
sys.stderr.write("fake gh: unsupported " + " ".join(a) + "\n")
sys.exit(1)
'''

PLUGIN = json.dumps({"name": "demo", "version": "0.2.9", "description": "A demo", "keywords": ["a", "b"]},
                    indent=2) + "\n"
OLD_NOTE = "OLD NOTE: stale resume text\nstill old\n"
BELOW = "\n## Auto-backstop\n- 2026-12-01 backstop entry stays untouched\n"
GOAL = "Ship the widget. More text here."
GOOD_VERIFY = "## Verify 2026-12-15\nRESULT S1: pass\nfix round 1\n"


def ticket_text(status="verifying", ui=False, goal=GOAL, verify=GOOD_VERIFY):
    return (f"---\nid: T999\nepic: E03\nstatus: {status}\ndepends_on: []\nui: {'true' if ui else 'false'}\n---\n"
            f"## Goal\n{goal}\n\n## Scenarios\nScenario: S1 It works\n  Given a\n  When b\n  Then c\n\n{verify}")


BACKLOG = ("# Backlog\n\n| Id | Slug | Goal (one line) | Epic | Depends on | Est. lines | Layers | Status |\n"
           "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
           "| T001 | old | Old thing | - | - | 10 | tools | done |\n"
           "| T999 | x | Ship the widget | E03 | - | 50 | tools | verifying |\n"
           "| T1001 | brk | BREAK edge case in widget (from T999) | - | - | - | - | todo |\n")
STATUS = f"# Status\n{OLD_NOTE}\n<!-- BOARD:START -->\nold board\n<!-- BOARD:END -->\n{BELOW}"


class Ship(unittest.TestCase):
    def make(self, plugin=None, status="verifying", ui=False, goal=GOAL, verify=GOOD_VERIFY, branch="feat/T999-x",
             flags=("test", "lint"), plugin_branch_version=None):
        """Repo with bare origin; ticket on main; branch with one change and fresh `test` evidence. -> self"""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "work"
        self.origin = self.tmp / "origin.git"
        self.state = self.tmp / "gh-state"
        self.stub = self.tmp / "stub"
        self.nogh = self.tmp / "nogh"
        self.cwd = self.tmp / "cwd"
        self.flags = self.tmp / "flags"
        for d in (self.root, self.state, self.stub, self.nogh, self.cwd, self.flags):
            d.mkdir()
        (self.stub / "gh").write_text(GH_STUB)
        (self.stub / "gh").chmod(0o755)
        (self.state / "origin").write_text(str(self.origin))
        for name, exe in (("git", shutil.which("git")), ("python3", os.path.realpath(sys.executable))):
            (self.nogh / name).symlink_to(exe)
            (self.stub / name).symlink_to(exe)
        for f in flags:
            (self.flags / f).write_text("ok")
        self.env = {"PATH": f"{self.stub}{os.pathsep}{self.nogh}", "FAKE_GH_STATE": str(self.state),
                    "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "PYTHONDONTWRITEBYTECODE": "1",
                    "HOME": str(self.tmp)}
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.origin)], check=True, env=self.env)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@t")
        self.git("config", "user.name", "t")
        self.git("remote", "add", "origin", str(self.origin))
        self.write("README.md", "readme\n")
        self.write("src/app.py", "x = 1\n")
        self.write(".gitignore", ".claude/workflow-state/\n")
        self.write(".claude/verify-harness.yaml",
                   f"verbs:\n  test: test -e {self.flags}/test\n  lint: test -e {self.flags}/lint\n"
                   "gate_verbs: [test]\n")
        self.write("CHANGELOG.md", "# Changelog\n\n- 2026-01-01 T001: old thing\n")
        self.write("docs/backlog.md", BACKLOG)
        self.write("docs/STATUS.md", STATUS)
        self.write("docs/tickets/T999-x.md", ticket_text(status, ui, goal, verify))
        if plugin:
            self.write(".claude-plugin/plugin.json", PLUGIN)
        self.git("add", "-A")
        self.git("commit", "-qm", "base")
        self.git("push", "-q", "-u", "origin", "main")
        self.git("switch", "-q", "-c", branch)
        if plugin == "tools":
            self.write("tools/helper.py", "y = 2\n")
        else:
            self.write("src/app.py", "x = 2\n")
        if plugin_branch_version:
            self.write(".claude-plugin/plugin.json", PLUGIN.replace("0.2.9", plugin_branch_version))
        self.git("add", "-A")
        self.git("commit", "-qm", "work")
        self.record("test")
        self.main_before = self.remote_ref("main")
        return self

    # ---- helpers
    def git(self, *a, check=True):
        return subprocess.run(["git", *a], cwd=self.root, capture_output=True, text=True, check=check, env=self.env)

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def record(self, verb, result="pass"):
        d = self.root / ".claude/workflow-state/logs"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"T999-{verb}.json").write_text(json.dumps(
            {"ticket": "T999", "verb": verb, "result": result, "errors": [], "head": self.git("rev-parse", "HEAD").stdout.strip()}))

    def remote_ref(self, ref):
        r = subprocess.run(["git", "--git-dir", str(self.origin), "rev-parse", "--verify", "-q", f"refs/heads/{ref}"],
                           capture_output=True, text=True, check=False, env=self.env)
        return r.stdout.strip() or None

    def on_main(self, path):
        r = subprocess.run(["git", "--git-dir", str(self.origin), "show", f"refs/heads/main:{path}"],
                           capture_output=True, text=True, check=False, env=self.env)
        return r.stdout if r.returncode == 0 else None

    def main_files(self):
        r = subprocess.run(["git", "--git-dir", str(self.origin), "ls-tree", "-r", "--name-only", "refs/heads/main"],
                           capture_output=True, text=True, check=True, env=self.env)
        return r.stdout.split()

    def set_gh(self, name, value):
        (self.state / name).write_text(value)

    def gh_calls(self):
        f = self.state / "calls.log"
        return [json.loads(ln)["args"] for ln in f.read_text().splitlines()] if f.exists() else []

    def creates(self):
        return [c for c in self.gh_calls() if c[:2] == ["pr", "create"]]

    def ship(self, *args, tid="T999", nogh=False):
        env = dict(self.env)
        if nogh:
            env["PATH"] = str(self.nogh)
        r = subprocess.run([str(WF), "ship", tid, "--root", str(self.root), *args], cwd=self.cwd,
                           capture_output=True, text=True, check=False, env=env, timeout=240)
        return r

    def snapshot(self):
        return (self.git("rev-parse", "HEAD").stdout, self.git("status", "--porcelain").stdout,
                (self.root / "docs/tickets/T999-x.md").read_text(), self.remote_ref("main"),
                self.git("branch", "--show-current").stdout)

    def last(self, r):
        lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
        return lines[-1] if lines else ""

    def assertEnds(self, r, line, code):
        self.assertEqual(self.last(r), line, r.stdout + r.stderr)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        self.assertEqual(len([ln for ln in r.stdout.splitlines() if ln.startswith("SHIP ")]), 1, r.stdout)
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def assertMerged(self, r):
        self.assertEnds(r, "SHIP T999: merged (PR #7)", 0)

    def changelog_lines(self):
        return [ln for ln in (self.on_main("CHANGELOG.md") or "").splitlines() if "T999:" in ln]


class S1HappyPath(Ship):
    def test_s1_verified_ticket_is_merged_by_script(self):
        self.make()
        r = self.ship()
        self.assertMerged(r)
        ticket = self.on_main("docs/tickets/T999-x.md")
        self.assertRegex(ticket, r"(?m)^status:\s*done\s*$")
        backlog = self.on_main("docs/backlog.md").splitlines()
        row = next(ln for ln in backlog if ln.startswith("| T999 "))
        self.assertRegex(row, r"\|\s*done\s*\|\s*$")
        self.assertRegex(next(ln for ln in backlog if ln.startswith("| T1001 ")), r"\|\s*todo\s*\|\s*$")
        lines = self.changelog_lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertRegex(lines[0], r"Ship the widget")
        status = self.on_main("docs/STATUS.md")
        note = status.split("<!-- BOARD:START -->")[0]
        self.assertTrue(note.startswith("# Status"), note)
        self.assertNotIn("OLD NOTE", note)
        self.assertIn("T999", note)
        self.assertIn("pull/7", note)
        self.assertIn("T1001", note)
        self.assertIn("/ticket", note)
        self.assertRegex(note, r"(?i)1 fix round|fix rounds?:?\s*1\b")
        self.assertEqual(status.split("<!-- BOARD:END -->", 1)[1], STATUS.split("<!-- BOARD:END -->", 1)[1])
        self.assertNotIn(".claude-plugin/plugin.json", self.main_files())
        self.assertEqual(self.git("branch", "--show-current").stdout.strip(), "main")
        self.assertEqual(self.git("rev-parse", "HEAD").stdout.strip(), self.remote_ref("main"))
        self.assertEqual(self.git("status", "--porcelain").stdout, "")


class S2Version(Ship):
    def test_s2_plugin_version_bump_once_or_never(self):
        cases = (("a changed tools file", "tools", None, "0.2.10"),
                 ("version already raised", "tools", "0.3.0", "0.3.0"),
                 ("only non-plugin files", "src", None, "0.2.9"))
        for name, plugin, branch_version, want in cases:
            with self.subTest(name):
                self.make(plugin=plugin, plugin_branch_version=branch_version)
                self.assertMerged(self.ship())
                self.assertEqual(self.on_main(".claude-plugin/plugin.json"), PLUGIN.replace("0.2.9", want))


class S3Gate(Ship):
    def test_s3_the_done_gate_decides(self):
        cases = (("no RESULT lines", {"verify": "## Verify 2026-12-15\nfix round 1\n"}, "no RESULT lines"),
                 ("failing RESULT", {"verify": "## Verify 2026-12-15\nRESULT S1: fail\n"}, "RESULT S1: fail"),
                 ("ui without LOOKED", {"ui": True}, "LOOKED"))
        for name, kw, reason in cases:
            with self.subTest(name):
                self.make(**kw)
                before = self.snapshot()
                r = self.ship()
                self.assertEnds(r, "SHIP T999: stopped gate", 1)
                self.assertTrue(any(ln.startswith("REASON") and reason in ln for ln in r.stdout.splitlines()), r.stdout)
                self.assertEqual(self.snapshot(), before)
                self.assertIsNone(self.remote_ref("feat/T999-x"))
                self.assertEqual([c for c in self.gh_calls() if c[:2] in (["pr", "create"], ["pr", "merge"])], [])
                self.assertNotRegex((self.root / "docs/tickets/T999-x.md").read_text(), r"(?m)^status:\s*done")


class S4Checks(Ship):
    def test_s4_checks_run_again_on_what_is_shipped(self):
        for verb in ("test", "lint"):
            with self.subTest(verb):
                self.make()
                (self.flags / verb).unlink()
                r = self.ship()
                self.assertEnds(r, f"SHIP T999: stopped checks {verb}", 1)
                self.assertNotRegex((self.root / "docs/tickets/T999-x.md").read_text(), r"(?m)^status:\s*done")
                self.assertIsNone(self.remote_ref("feat/T999-x"))
                self.assertEqual(self.remote_ref("main"), self.main_before)
                self.assertEqual(self.gh_calls(), [])


class S5NothingMergesUnlessAgreed(Ship):
    def stopped(self, r, reason):
        self.assertEnds(r, f"SHIP T999: stopped {reason}", 1)
        self.assertEqual(self.remote_ref("main"), self.main_before)

    def test_s5a_failing_check(self):
        self.make()
        self.set_gh("checks", "fail")
        self.stopped(self.ship(), "ci fail")

    def test_s5b_pending_checks_time_out(self):
        self.make()
        self.set_gh("checks", "pending")
        self.stopped(self.ship("--timeout", "1"), "ci timeout")

    def test_s5c_origin_refuses_the_push(self):
        self.make()
        hook = self.origin / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\necho refused >&2\nexit 1\n")
        hook.chmod(0o755)
        self.stopped(self.ship(), "push")
        self.assertEqual([c for c in self.gh_calls() if c[:2] == ["pr", "merge"]], [])

    def test_s5d_merge_fails(self):
        self.make()
        self.set_gh("merge", "fail")
        self.stopped(self.ship(), "merge")

    def test_s5e_gh_missing(self):
        self.make()
        self.stopped(self.ship(nogh=True), "no gh")


class S6Rerun(Ship):
    def assertShippedOnce(self, r):
        self.assertMerged(r)
        self.assertEqual(len(self.changelog_lines()), 1, self.changelog_lines())
        self.assertEqual(json.loads(self.on_main(".claude-plugin/plugin.json"))["version"], "0.2.10")
        self.assertEqual(len(self.creates()), 1, self.gh_calls())

    def test_s6_after_ci_fail(self):
        self.make(plugin="tools")
        self.set_gh("checks", "fail")
        self.assertEnds(self.ship(), "SHIP T999: stopped ci fail", 1)
        self.set_gh("checks", "pass")
        self.assertShippedOnce(self.ship())

    def test_s6_after_failing_checks(self):
        self.make(plugin="tools")
        (self.flags / "test").unlink()
        self.assertEnds(self.ship(), "SHIP T999: stopped checks test", 1)
        (self.flags / "test").write_text("ok")
        self.assertShippedOnce(self.ship())


class S7Refusals(Ship):
    def refused(self, line, code, tid="T999"):
        before = self.snapshot()
        r = self.ship(tid=tid)
        self.assertEnds(r, line, code)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.gh_calls(), [])

    def test_s7a_draft(self):
        self.make(status="draft")
        self.refused("SHIP T999: stopped draft", 1)

    def test_s7b_stuck(self):
        self.make(status="stuck")
        self.refused("SHIP T999: stopped stuck", 1)

    def test_s7c_on_main(self):
        self.make()
        self.git("switch", "-q", "main")
        self.refused("SHIP T999: stopped not on ticket branch", 1)

    def test_s7d_branch_of_another_ticket(self):
        self.make(branch="feat/T9990-x")
        self.refused("SHIP T999: stopped not on ticket branch", 1)

    def test_s7e_untracked_source_file(self):
        self.make()
        self.write("src/new.py", "z = 3\n")
        self.refused("SHIP T999: stopped dirty tree", 1)

    def test_s7f_no_origin(self):
        self.make()
        self.git("remote", "remove", "origin")
        self.refused("SHIP T999: stopped no origin", 1)

    def test_s7g_unknown_ticket(self):
        self.make()
        self.refused("SHIP T888: stopped unknown ticket", 2, tid="T888")

    def test_s7h_malformed_ids(self):
        self.make()
        before = self.snapshot()
        self.assertEqual(self.last(self.ship(tid="T888")), "SHIP T888: stopped unknown ticket")  # ship exists
        for tid in ("x1", "T999\n"):
            with self.subTest(repr(tid)):
                r = self.ship(tid=tid)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertEqual([ln for ln in r.stdout.splitlines() if ln.startswith("SHIP ")], [])
                self.assertNotIn("Traceback", r.stdout + r.stderr)
                self.assertEqual(self.snapshot(), before)
                self.assertEqual(self.gh_calls(), [])


class S8OwnFilesAndText(Ship):
    def test_s8_only_own_files_ship_and_ticket_text_stays_text(self):
        sentence = 'Keep "quotes" and $(touch pwned) and `touch pwned`.'
        self.make(goal=f"{sentence} More.")
        self.write("docs/private.md", "secret\n")
        r = self.ship()
        self.assertMerged(r)
        self.assertNotIn("docs/private.md", self.main_files())
        self.assertIn("?? docs/private.md", self.git("status", "--porcelain").stdout)
        self.assertTrue(any(ln.startswith("WARN") and "docs/private.md" in ln for ln in r.stdout.splitlines()), r.stdout)
        (create,) = self.creates()
        title = create[create.index("--title") + 1] if "--title" in create else \
            next(x.split("=", 1)[1] for x in create if x.startswith("--title="))
        self.assertIn(title, ("T999: " + sentence, "T999: " + sentence[:-1]))
        self.assertEqual(list(self.tmp.rglob("pwned")), [])
        self.assertTrue(re.search(r"T999:", "\n".join(self.changelog_lines())))


if __name__ == "__main__":
    unittest.main()

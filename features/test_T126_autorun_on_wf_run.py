"""T126 S1-S8: /autorun ships queued tickets with `wf run` + `wf ship` (no claude session of its own);
`wf enqueue` queues a ready ticket; the test lock ignores what came from main; the skills know the queue.

Everything runs through `bin/wf` of this clone against temp repos with a bare origin, a stub `gh` and a fake
`claude` (see t126_fixture.py). Never the real gh or claude.
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t126_fixture import REPO, WF, World, spec


class S1ShipInOrder(World):
    def test_s1_queued_tickets_ship_one_after_the_other(self):
        self.build([spec("T901"), spec("T902")])
        r = self.autorun()
        out = self.lines(r)
        self.assertEnds(r, "SUMMARY: shipped 2 (T901 T902); stopped: no queued tickets", 0)
        i1, i2, stop = out.index("SHIPPED T901"), out.index("SHIPPED T902"), out.index("STOP: no queued tickets")
        self.assertTrue(i1 < i2 < stop, out)
        for tid in ("T901", "T902"):
            self.assertRegex(self.on_origin(f"docs/tickets/{tid}-x.md"), r"(?m)^status:\s*done\s*$")
            self.assertEqual(self.row_status(tid, "origin/main"), "done")
            self.assertIn(f'value = "{tid}"', self.on_origin(f"src/{tid.lower()}.py"))
        self.assertEqual(self.git("rev-parse", "HEAD").stdout, self.git("rev-parse", "origin/main").stdout)
        self.assertCleanMain()
        t902 = [c for c in self.calls() if c["tid"] == "T902" and c["role"] == "builder"]
        self.assertTrue(t902 and "t901.py" in t902[0]["src"], f"T902 built without T901's code: {t902}")
        for c in self.calls():
            self.assertNotIn("/workflow:ticket", c["stdin"] + " ".join(c["argv"]))


class S2OnlyQueuedReady(World):
    def test_s2_only_ready_queued_rows_with_done_deps_start(self):
        goal = r"a \| b \| c"
        self.build([spec("T901", row="planned", ticket="ready"), spec("T902", branch=False, ticket=None),
                    spec("T903", ticket="building"), spec("T904", deps=["T905"]),
                    spec("T905", goal=goal + ". Tail.")])
        r = self.autorun()
        out = self.lines(r)
        self.assertEnds(r, "SUMMARY: shipped 2 (T905 T904); stopped: no queued tickets", 0)
        self.assertLess(out.index("SHIPPED T905"), out.index("SHIPPED T904"))
        self.assertEqual(self.started(), ["T905", "T904"])
        self.assertEqual(out.count("SKIP T902: no branch"), 1, out)
        self.assertEqual(out.count("SKIP T903: building"), 1, out)
        self.assertCleanMain()

    def test_s2b_unmet_dependency_on_a_missing_ticket(self):
        self.build([spec("T906", deps=["T999"])])
        r = self.autorun()
        self.assertIn("STOP: unmet deps (T906)", self.lines(r))
        self.assertEnds(r, "SUMMARY: shipped 0 (); stopped: unmet deps", 1)
        self.assertEqual(self.calls(), [])

    def test_s2c_only_planned_rows(self):
        self.build([spec("T901", row="planned", ticket="ready"), spec("T902", row="planned")])
        r = self.autorun()
        self.assertIn("STOP: no queued tickets", self.lines(r))
        self.assertEnds(r, "SUMMARY: shipped 0 (); stopped: no queued tickets", 0)
        self.assertEqual(self.calls(), [])


class S3Parking(World):
    def parked_on_branch(self, tid):
        text = self.git("show", f"feat/{tid}-x:docs/tickets/{tid}-x.md").stdout
        self.assertRegex(text, r"(?m)^status:\s*verifying\s*$")
        self.assertIn("## Verify", text)
        self.assertIn("RESULT S1: pass", text)

    def test_s3a_auto_ship_off_parks_and_blocks_dependants(self):
        self.build([spec("T901"), spec("T902"), spec("T903", deps=["T901"])], harness="auto_ship: false\n")
        r = self.autorun()
        out = self.lines(r)
        self.assertIn("PASSED T901: waiting for you (auto_ship off)", out)
        self.assertIn("PASSED T902: waiting for you (auto_ship off)", out)
        self.assertIn("STOP: unmet deps (T903)", out)
        self.assertEnds(r, "SUMMARY: shipped 0 (); parked 2 (T901 T902); stopped: unmet deps", 1)
        self.assertEqual(self.gh_calls(), [])
        for tid in ("T901", "T902"):
            self.parked_on_branch(tid)
            self.assertEqual(self.row_status(tid), "ticketed")
        self.assertNotIn("feat/", self.origin_git("branch", "--list").stdout)
        self.assertCleanMain()

    def test_s3b_ui_look_parks_and_the_run_goes_on(self):
        self.build([spec("T901", ui=True), spec("T902")])
        r = self.autorun()
        out = self.lines(r)
        self.assertIn("PASSED T901: waiting for you (ui look)", out)
        self.assertIn("SHIPPED T902", out)
        self.assertEnds(r, "SUMMARY: shipped 1 (T902); parked 1 (T901); stopped: no queued tickets", 0)
        self.parked_on_branch("T901")
        self.assertIsNone(self.origin_git("rev-parse", "--verify", "-q", "refs/heads/feat/T901-x").stdout.strip() or None)
        self.assertCleanMain()
        before = len(self.calls())
        r2 = self.autorun()
        self.assertEqual(len(self.calls()), before, r2.stdout)
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)


class S4FailureStopsTheRun(World):
    def stopped(self, r, line):
        self.assertIn(line, self.lines(r), r.stdout + r.stderr)
        last = self.lines(r)[-1]
        self.assertTrue(last.startswith("SUMMARY: shipped 0 ()"), last)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertNotIn("SHIPPED T901", self.lines(r))
        self.assertNotIn("T902", self.started())
        self.assertEqual(self.git("branch", "--show-current").stdout.strip(), "feat/T901-x")

    def test_s4a_verify_fails_every_round(self):
        self.build([spec("T901"), spec("T902")])
        self.script("T901", "verifier", {"fail": True})
        self.stopped(self.autorun(), "STOP T901: fail (3 rounds)")

    def test_s4b_clarification(self):
        self.build([spec("T901"), spec("T902")])
        self.script("T901", "builder", {"work": False, "out": ["BUILD T901: clarification S2"]})
        self.stopped(self.autorun(), "STOP T901: clarification")

    def test_s4c_claude_missing(self):
        self.build([spec("T901"), spec("T902")])
        self.stopped(self.autorun(env=self.env_without_claude()), "STOP T901: builder no claude binary")

    def test_s4d_ci_fails(self):
        self.build([spec("T901"), spec("T902")])
        self.set_gh("checks", "fail")
        self.stopped(self.autorun(), "STOP T901: ship ci fail")

    def test_s4e_blocked_stuck_and_crash(self):
        cases = (({"work": False, "out": ["BUILD T901: blocked"]}, "STOP T901: blocked"),
                 ({"work": False, "out": ["BUILD T901: stuck"]}, "STOP T901: stuck"),
                 ({"work": False, "out": [], "exit": 3}, "STOP T901: builder exit 3"))
        for resp, line in cases:
            with self.subTest(line=line):
                self.build([spec("T901"), spec("T902")])
                self.script("T901", "builder", resp)
                self.stopped(self.autorun(), line)


class S5UnsafeStart(World):
    def refused(self, r, line):
        self.assertIn(line, self.lines(r), r.stdout + r.stderr)
        self.assertTrue(self.lines(r)[-1].startswith("SUMMARY: shipped 0 ()"), r.stdout)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.gh_calls(), [])
        self.assertFalse((self.root / ".git" / "MERGE_HEAD").exists())

    def test_s5a_dirty_tree(self):
        self.build([spec("T901"), spec("T902")])
        self.write("junk.txt", "x\n")
        self.refused(self.autorun(), "STOP: dirty tree")

    def test_s5b_not_on_main(self):
        self.build([spec("T901"), spec("T902")])
        self.git("switch", "-q", "-c", "other")
        self.refused(self.autorun(), "STOP: not on main")
        self.assertEqual(self.git("branch", "--show-current").stdout.strip(), "other")

    def test_s5c_main_diverged_from_origin(self):
        self.build([spec("T901"), spec("T902")])
        other = self.tmp / "clone2"
        subprocess.run(["git", "clone", "-q", str(self.origin), str(other)], check=True, env=self.env,
                       capture_output=True)
        self.write("elsewhere.txt", "y\n", root=other)
        self.git("add", "-A", root=other)
        self.git("-c", "user.name=o", "-c", "user.email=o@o", "commit", "-qm", "other work", root=other)
        self.git("push", "-q", "origin", "main", root=other)
        self.refused(self.autorun(), "STOP: main can't fast-forward to origin")

    def test_s5d_merge_conflict_with_main(self):
        self.build([spec("T901", conflict=True), spec("T902")])
        r = self.autorun()
        self.assertIn("STOP T901: merge conflict with main", self.lines(r), r.stdout + r.stderr)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.calls(), [])
        self.assertFalse((self.root / ".git" / "MERGE_HEAD").exists())
        self.assertCleanMain()
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def test_s5e_max_one(self):
        self.build([spec("T901"), spec("T902")])
        r = self.autorun("--max", "1")
        self.assertIn("SHIPPED T901", self.lines(r))
        self.assertIn("STOP: max 1 reached", self.lines(r))
        self.assertEnds(r, "SUMMARY: shipped 1 (T901); stopped: max 1 reached", 0)
        self.assertEqual(self.started(), ["T901"])

    def test_s5f_bad_options_are_usage_errors(self):
        self.build([spec("T901"), spec("T902")])
        head = self.git("rev-parse", "HEAD").stdout
        for args in (("--max", "0"), ("--max", "abc"), ("--permission-mode", "auto"), ("--max-budget-usd", "4")):
            with self.subTest(args=args):
                r = self.autorun(*args)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertEqual(self.calls(), [])
                self.assertEqual(self.gh_calls(), [])
                self.assertNotIn("Traceback", r.stdout + r.stderr)
                self.assertEqual(self.git("rev-parse", "HEAD").stdout, head)
                self.assertCleanMain()


class S6Enqueue(World):
    def enqueue(self, tid="T901", *extra):
        return subprocess.run([sys.executable, str(WF), "enqueue", tid, "--root", str(self.root), *extra],
                              cwd=self.cwd, capture_output=True, text=True, check=False, env=self.env, timeout=120)

    def snapshot(self):
        return (self.git("rev-parse", "main").stdout, self.git("status", "--porcelain").stdout,
                self.git("branch", "--show-current").stdout)

    def refused(self, reason, tid="T901"):
        before = self.snapshot()
        r = self.enqueue(tid)
        self.assertEqual(self.lines(r)[-1] if self.lines(r) else "", f"QUEUE {tid}: refused {reason}", r.stdout + r.stderr)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.snapshot(), before)
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def test_s6_queue_a_ready_ticket(self):
        self.build([spec("T901", row="planned", ticket="ready"), spec("T902", row="planned", branch=False, ticket=None)])
        self.git("switch", "-q", "feat/T901-x")
        before = self.git("rev-parse", "main").stdout.strip()
        snap = self.snapshot()
        r = self.enqueue("x1")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertEqual(self.snapshot(), snap)
        r = self.enqueue()
        self.assertEnds(r, "QUEUE T901: queued (feat/T901-x)", 0)
        self.assertCleanMain()
        self.assertEqual(self.git("rev-list", "--count", f"{before}..main").stdout.strip(), "1")
        self.assertEqual(self.git("diff", "--name-only", f"{before}..main").stdout.split(), ["docs/backlog.md"])
        old = self.git("show", f"{before}:docs/backlog.md").stdout.splitlines()
        new = self.git("show", "main:docs/backlog.md").stdout.splitlines()
        self.assertEqual(len(old), len(new))
        changed = [(a, b) for a, b in zip(old, new) if a != b]
        self.assertEqual(len(changed), 1, changed)
        self.assertTrue(changed[0][0].startswith("| T901 ") and changed[0][0].rstrip().endswith("| planned |"))
        self.assertEqual(changed[0][1], changed[0][0].replace("| planned |", "| ticketed |"))
        files = self.git("ls-tree", "-r", "--name-only", "main").stdout.split()
        self.assertNotIn("docs/tickets/T901-x.md", files)
        self.assertNotIn("features/test_T901_x.py", files)
        # queued twice: from its branch again, no new commit
        self.git("switch", "-q", "feat/T901-x")
        head = self.git("rev-parse", "main").stdout
        r = self.enqueue()
        self.assertEqual(self.lines(r)[-1], "QUEUE T901: queued (feat/T901-x)", r.stdout + r.stderr)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(self.git("rev-parse", "main").stdout, head)

    def test_s6_refused_draft(self):
        self.build([spec("T901", row="planned", ticket="draft")])
        self.git("switch", "-q", "feat/T901-x")
        self.refused("not ready")

    def test_s6_refused_on_main(self):
        self.build([spec("T901", row="planned", ticket="ready")])
        self.refused("not on ticket branch")

    def test_s6_refused_dirty(self):
        self.build([spec("T901", row="planned", ticket="ready")])
        self.git("switch", "-q", "feat/T901-x")
        self.write("README.md", "changed\n")
        self.refused("dirty tree")

    def test_s6_refused_no_row(self):
        self.build([spec("T901", row="planned", ticket="ready", norow=True)])
        self.git("switch", "-q", "feat/T901-x")
        self.refused("no backlog row on main")

    def test_s6_refused_other_ticket_leaves_everything(self):
        self.build([spec("T901", row="planned", ticket="ready")])
        self.git("switch", "-q", "feat/T901-x")
        before = self.snapshot()
        r = self.enqueue("T902")
        self.assertRegex(self.lines(r)[-1], r"^QUEUE T902: refused ", r.stdout + r.stderr)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.snapshot(), before)


GUARD_HARNESS = "verbs:\n  test: \"true\"\ngate_verbs: [test]\n"


class S7TestLock(unittest.TestCase):
    def git(self, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=self.root,
                              capture_output=True, text=True, check=True)

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def make(self, own_change_to_old=False):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.root, origin = base / "work", base / "origin.git"
        self.root.mkdir()
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
        self.git("init", "-q", "-b", "main")
        self.git("remote", "add", "origin", str(origin))
        self.write(".claude/verify-harness.yaml", GUARD_HARNESS)
        self.write("features/test_old_a.py", "A = 1\n")
        self.write("features/test_old_b.py", "B = 1\n")
        self.write("src/app.py", "x = 1\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "base")
        self.git("push", "-q", "-u", "origin", "main")
        self.git("switch", "-q", "-c", "feat/T902-x")
        if own_change_to_old:
            self.write("features/test_old_a.py", "A = 2\n")
        self.write("features/test_T902_x.py", "def test_t902():\n    assert True\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "test: T902 acceptance tests")
        sha = self.git("rev-parse", "HEAD").stdout.strip()
        self.ticket = self.root / "docs/tickets/T902-x.md"
        self.write("docs/tickets/T902-x.md",
                   "---\nid: T902\nstatus: verifying\ndepends_on: []\nui: false\n---\n## Goal\nDo it.\n\n"
                   f"## Scenarios\nScenario: S1 It works\n\n## Base validation\nTEST SHA: {sha}\n"
                   "TESTS: features/test_T902_x.py\nRESULT S1: fail\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "docs: ticket")
        self.write("src/t902.py", "value = 902\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "feat: T902")
        self.git("switch", "-q", "main")
        self.write("features/test_T901_x.py", "def test_t901():\n    assert True\n")
        self.write("features/test_old_b.py", "B = 2\n")
        self.write("src/t901.py", "value = 901\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "T901 shipped")
        self.git("push", "-q", "origin", "main")
        self.git("switch", "-q", "feat/T902-x")
        self.git("merge", "-q", "--no-edit", "main")

    def guard(self, *args):
        return subprocess.run([sys.executable, str(WF), "guard-diff", *args, "--root", str(self.root)],
                              capture_output=True, text=True, check=False, timeout=120)

    def both(self):
        return self.guard(str(self.ticket)), self.guard("--base", "origin/main")

    def assertClean(self):
        t, b = self.both()
        for r in (t, b):
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("FAIL", r.stdout)
        changed = next(x for x in t.stdout.splitlines() if x.startswith("CHANGED:"))
        self.assertNotIn("src/t901.py", changed)
        self.assertIn("src/t902.py", changed)

    def assertFlags(self, path):
        t, b = self.both()
        for r in (t, b):
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertTrue(any(x.startswith("FAIL") and path in x for x in r.stdout.splitlines()), r.stdout)

    def test_s7_merged_in_tests_are_not_tampering(self):
        self.make()
        self.assertClean()

    def test_s7a_builder_edits_its_own_test(self):
        self.make()
        self.assertClean()
        self.write("features/test_T902_x.py", "def test_t902():\n    assert True\n    pass\n")
        self.git("commit", "-qam", "edit own test")
        self.assertFlags("features/test_T902_x.py")

    def test_s7b_builder_edits_a_merged_in_test(self):
        self.make()
        self.assertClean()
        self.write("features/test_T901_x.py", "def test_t901():\n    pass\n")
        self.git("commit", "-qam", "weaken T901 test")
        self.assertFlags("features/test_T901_x.py")

    def test_s7c_builder_deletes_an_older_test(self):
        self.make()
        self.assertClean()
        self.git("rm", "-q", "features/test_old_a.py")
        self.git("commit", "-qm", "delete older test")
        self.assertFlags("features/test_old_a.py")

    def test_s7d_older_test_put_back_to_mains_version(self):
        self.make(own_change_to_old=True)
        self.assertClean()
        self.git("checkout", "main", "--", "features/test_old_a.py")
        self.git("commit", "-qm", "restore main's version")
        self.assertFlags("features/test_old_a.py")


class S8Skills(unittest.TestCase):
    def text(self, name):
        return (REPO / "skills" / name / "SKILL.md").read_text(encoding="utf-8")

    def test_s8_ticket_skill_queues(self):
        t = self.text("ticket")
        hint = next(x for x in t.splitlines() if x.startswith("argument-hint:"))
        self.assertIn("--queue", hint)
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/bin/wf enqueue", t)
        near = [x for x in t.splitlines() if "queue" in x.lower() and "/build" in x]
        self.assertTrue(any(re.search(r"(?i)\b(not|never|without|instead of|skip)\b|n't", x) for x in near), near)

    def test_s8_ticket_and_build_switch_to_the_existing_branch(self):
        for name in ("ticket", "build"):
            with self.subTest(name):
                t = self.text(name)
                self.assertRegex(t, r"(?is)\bswitch\w*\b.{0,240}feat/T<nnn>-\*|feat/T<nnn>-\*.{0,240}\bswitch\w*\b")

    def test_s8_autorun_skill_describes_the_queue(self):
        t = self.text("autorun")
        head, body = t.split("---", 2)[1:]
        self.assertRegex(body, r"(?i)\bqueued\b|\bticketed\b")
        for removed in ("--permission-mode", "--max-budget-usd"):
            self.assertNotIn(removed, t)
        self.assertNotRegex(t, r"(?i)runs\s+`?/ticket`?\s+headless|per planned row|each eligible `?planned")
        self.assertNotIn("planned", head)
        for key in ("PASSED", "merge conflict", "not on main", "no claude binary", "unmet deps"):
            lines = [x for x in body.splitlines() if key in x]
            self.assertTrue(any(len(x.split(key, 1)[1].strip()) > 12 for x in lines), f"no next step for {key}")


if __name__ == "__main__":
    unittest.main()

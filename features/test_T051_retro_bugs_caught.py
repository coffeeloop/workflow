"""T051 S1-S6: RETRO.md `## Bugs caught` and replay.py per-scenario RESULT / finding re-runs."""
import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
LEDGER = TOOLS / "ledger.py"
REPLAY = TOOLS / "replay.py"

HEAD = "| Id | Slug | Goal (one line) | Epic | Depends on | Est. lines | Layers | Status |\n| --- | --- | --- | --- | --- | --- | --- | --- |\n"


def row(tid, goal, status):
    return f"| {tid} | s-{tid.lower()} | {goal} | - | - | - | - | {status} |\n"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.root = self.base / "repo"
        (self.root / "docs" / "tickets").mkdir(parents=True)
        self.env = {**os.environ, "WF_TRANSCRIPTS": str(self.base / "none")}

    def tearDown(self):
        self.tmp.cleanup()

    def ticket(self, tid, body="", status="done"):
        (self.root / "docs/tickets" / f"{tid}-x.md").write_text(
            f"---\nid: {tid}\nstatus: {status}\n---\n## Goal\nx\n## Scenarios\nScenario: S1 ok\n"
            f"## Verify 2026-11-01\nRESULT S1: pass\n{body}")

    def ledger(self):
        r = subprocess.run(["python3", str(LEDGER), str(self.root)], env=self.env, capture_output=True,
                           text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return (self.root / "docs/RETRO.md").read_text()

    def section(self, retro):
        self.assertIn("## Bugs caught", retro)
        return retro.split("## Bugs caught", 1)[1].split("\n## ", 1)[0]


class Report(Base):
    def test_s1_findings_counted_by_status(self):
        self.ticket("T006")
        rows = (row("T101", "a (from T006)", "done") + row("T102", "b (from T006)", "done")
                + row("T103", "c (from T006)", "planned") + row("T104", "d (from T006)", "ticketed")
                + row("T105", "Dropped: merged into T014 (from T006)", "dropped")
                + row("T106", "Dropped: already fixed (from T006)", "dropped")
                + row("T107", "plain planned feature", "planned"))
        (self.root / "docs/backlog.md").write_text("# Backlog\n\n" + HEAD + rows)
        retro = self.ledger()
        sec = self.section(retro)
        self.assertLess(retro.index("## Problems controlled"), retro.index("## Bugs caught"))
        self.assertIn("- Breaker findings: 2 confirmed (fixed), 2 likely (open); 2 merged or dropped not counted", sec)
        self.assertIn("Lower bound: counts only what the workflow recorded.", sec)

    def test_s2_verify_fix_rounds_summed(self):
        self.ticket("T001", "fix round 1\nfix round 2\n")
        self.ticket("T002", "fix round 1\n")
        self.ticket("T003")
        sec = self.section(self.ledger())
        self.assertIn("- Verify fix rounds: 3 (in 2 tickets)", sec)

    def test_s3_no_findings_no_backlog(self):
        self.ticket("T001")
        sec = self.section(self.ledger())
        self.assertIn("- Breaker findings: 0 confirmed (fixed), 0 likely (open); 0 merged or dropped not counted", sec)
        self.assertIn("- No replay with findings yet (/retro replay).", sec)

    def test_s6_measured_miss_count_shown(self):
        self.ticket("T001")
        lines = [
            {"key": "replay:T001:1", "kind": "replay", "ticket": "T001", "ts": "2026-11-20",
             "findings": {"T002": "missed", "T003": "handled", "T005": "not run"}},
            {"key": "replay:T007:1", "kind": "replay", "ticket": "T007", "ts": "2026-11-21", "cost_usd": 1.0,
             "tokens": {"input": 1, "output": 1, "cache_write": 0, "cache_read": 0}, "turns": 1},
        ]
        (self.root / "docs/ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in lines))
        sec = self.section(self.ledger())
        self.assertIn("- Replay T001: plain Claude missed 1 of 2 fixed breaker findings", sec)
        self.assertIn("Caveat: replay gives plain Claude the workflow's scenarios", sec)
        self.assertNotIn("Replay T007", sec)


class Replay(Base):
    def git(self, *a):
        r = subprocess.run(["git", *a], cwd=self.root, capture_output=True, text=True, check=True)
        return r.stdout.strip()

    def script(self, name, text):
        p = self.base / name
        p.write_text("#!/bin/sh\n" + text)
        p.chmod(p.stat().st_mode | stat.S_IEXEC)
        return p

    def setUp(self):
        super().setUp()
        self.git("init", "-q")
        self.git("config", "user.email", "t@t")
        self.git("config", "user.name", "t")
        (self.root / "README").write_text("x\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "base")
        bindir = self.base / "bin"
        bindir.mkdir()
        fake = bindir / "claude"
        fake.write_text('#!/bin/sh\necho \'{"total_cost_usd":0,"num_turns":1,"usage":{}}\'\n')
        fake.chmod(0o755)
        self.env["PATH"] = f"{bindir}:{self.env['PATH']}"
        self.log = self.base / "cmd.log"

    def shipped(self, tid, scenarios, status="done"):
        """Commit a test file for tid and write its ticket file with Base validation."""
        tf = f"features/test_{tid.lower()}.py"
        (self.root / "features").mkdir(exist_ok=True)
        (self.root / tf).write_text("# test\n")
        self.git("add", "-A")
        self.git("commit", "-qm", f"test {tid}")
        sha = self.git("rev-parse", "HEAD")
        sc = "".join(f"Scenario: S{i} x\n" for i in range(1, scenarios + 1))
        (self.root / "docs/tickets" / f"{tid}-x.md").write_text(
            f"---\nid: {tid}\nstatus: {status}\n---\n## Goal\ng\n## Assumptions\n- [x] A1 a\n## Scenarios\n{sc}"
            f"## Base validation\nTEST SHA: {sha}\nTESTS: {tf}\n")
        return tf

    def replay(self, cmd):
        r = subprocess.run(["python3", str(REPLAY), str(self.root), "T001", "--test-cmd", cmd], env=self.env,
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        lines = [json.loads(x) for x in (self.root / "docs/ledger.jsonl").read_text().splitlines()]
        return [x for x in lines if x["kind"] == "replay"][-1]

    def test_s4_replay_records_per_scenario_result(self):
        self.shipped("T001", 3)
        cmd = self.script("t.sh", 'echo "test_s1_x (m.C.test_s1_x) ... ok"\n'
                                  'echo "test_s2_y (m.C.test_s2_y) ... FAIL"\nexit 1\n')
        rec = self.replay(f"{cmd} {{tests}}")
        self.assertEqual(rec.get("scenarios"), {"S1": "pass", "S2": "fail", "S3": "unknown"})

    def finding_setup(self):
        t1 = self.shipped("T001", 3)
        t2 = self.shipped("T002", 1)
        t3 = self.shipped("T003", 1)
        self.shipped("T004", 1, status="planned")
        (self.root / "docs/backlog.md").write_text(
            "# Backlog\n\n" + HEAD + row("T001", "main", "done") + row("T002", "x (from T001)", "done")
            + row("T003", "y (from T001)", "done") + row("T004", "z (from T001)", "planned"))
        cmd = self.script("t.sh", f'echo "$@" >> {self.log}\n'
                                  'case "$*" in *test_t002*) echo "test_s1_x (m.C.test_s1_x) ... FAIL"; exit 1;; esac\n'
                                  'echo "test_s1_x (m.C.test_s1_x) ... ok"\n')
        return t1, t2, t3, cmd

    def test_s5_replay_reruns_fixed_findings(self):
        _t1, t2, t3, cmd = self.finding_setup()
        rec = self.replay(f"{cmd} {{tests}}")
        self.assertEqual(rec.get("findings"), {"T002": "missed", "T003": "handled"})
        calls = self.log.read_text().splitlines()
        self.assertIn(t2, calls)
        self.assertIn(t3, calls)

    def test_s5_without_tests_placeholder_findings_not_run(self):
        self.finding_setup()
        cmd = self.script("u.sh", 'echo "test_s1_x (m.C.test_s1_x) ... ok"\n')
        rec = self.replay(str(cmd))
        self.assertEqual(rec.get("findings"), {"T002": "not run", "T003": "not run"})


if __name__ == "__main__":
    unittest.main()

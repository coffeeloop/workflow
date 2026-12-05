"""T006 S1-S7: /retro report shows per-control fires in the last N done tickets and flags zero-fire controls."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

LEDGER = Path(__file__).resolve().parent.parent / "tools" / "ledger.py"

LOCK = "Tried to edit a locked acceptance test"
DENY = "Destructive actions refused"
ASK = "Risky actions held for your OK"
DEP = "Hallucinated or unjustified packages refused"
STUCK = "Tickets parked as stuck for you"
BREAKER = "Edge-case bugs caught by the breaker before merge"


class Retro(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root = base / "repo"
        (self.root / "docs" / "tickets").mkdir(parents=True)
        self.rows = []
        self.env = {**os.environ, "WF_TRANSCRIPTS": str(base / "none")}

    def tearDown(self):
        self.tmp.cleanup()

    def ticket(self, n, ts=None, end=None, breaks=0, status="done"):
        tid = f"T{n:03d}"
        body = "".join(f"BREAK case{i}: a -> b\n" for i in range(breaks))
        (self.root / "docs/tickets" / f"{tid}-x.md").write_text(
            f"---\nid: {tid}\nstatus: {status}\n---\n## Goal\nx\n## Scenarios\nScenario: S1 ok\n## Verify 2026-11-01\n"
            f"RESULT S1: pass\n{body}")
        if ts:
            self.rows.append({"key": f"run:{tid}", "kind": "run", "ticket": tid, "step": "build", "agent": "builder",
                              "ts": ts, "end": end or ts, "model": "claude-sonnet-5-5", "api_calls": 1, "tool_calls": 1,
                              "tokens": {"input": 1, "output": 1, "cache_write": 0, "cache_read": 0}})

    def event(self, name, ts, ticket=None):
        self.rows.append({"key": f"event:{name}:{ts}", "kind": "event", "event": name, "ts": ts, "ticket": ticket})

    def five(self, start=1):
        for i in range(5):
            self.ticket(start + i, f"2026-11-{10 + i:02d}T10:00:00Z")

    def report(self, *flags):
        (self.root / "docs/ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in self.rows))
        r = subprocess.run(["python3", str(LEDGER), str(self.root), *flags], env=self.env,
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        return (self.root / "docs/RETRO.md").read_text()

    @staticmethod
    def section(retro, title):
        out, on = [], False
        for ln in retro.splitlines():
            if ln.startswith("## "):
                on = ln == f"## {title}"
                continue
            if on:
                out.append(ln)
        return "\n".join(out)

    @staticmethod
    def cells(retro, label):
        for ln in retro.splitlines():
            if ln.startswith(f"| {label} |"):
                return [c.strip() for c in ln.strip("|").split("|")]
        raise AssertionError(f"no row for {label}")

    def candidates(self, retro):
        sec = self.section(retro, "Removal candidates")
        self.assertTrue(sec.strip(), "## Removal candidates section missing or empty")
        return sec

    def test_s1_zero_fire_control_is_candidate(self):
        self.five()
        self.event("test_lock", "2026-11-12T12:00:00Z")
        sec = self.candidates(self.report())
        self.assertIn(f"- {DENY}: 0 fires in the last 5 tickets", sec)
        self.assertNotIn(LOCK, sec)

    def test_s2_untagged_event_in_window_counts(self):
        self.five()
        self.event("ask", "2026-11-12T12:00:00Z", ticket=None)
        retro = self.report()
        self.assertIn("Last 5 tickets", retro)
        self.assertEqual(self.cells(retro, ASK)[-1], "1")
        self.assertNotIn(ASK, self.candidates(retro))

    def test_s3_fired_only_before_window_is_candidate(self):
        self.ticket(1, "2026-11-01T10:00:00Z")
        for i in range(5):
            self.ticket(2 + i, f"2026-11-{10 + i:02d}T10:00:00Z")
        self.event("dep_deny", "2026-11-05T10:00:00Z")
        retro = self.report()
        self.assertEqual(self.cells(retro, DEP)[1:], ["1", "0"])
        self.assertIn(f"- {DEP}: 0 fires in the last 5 tickets (1 all-time)", self.candidates(retro))

    def test_s4_fewer_than_n_done_tickets(self):
        for i in range(3):
            self.ticket(1 + i, f"2026-11-{10 + i:02d}T10:00:00Z")
        self.ticket(4)  # done, no runs: skipped
        sec = self.candidates(self.report())
        self.assertIn("Not enough data (3 of 5 done tickets).", sec)
        self.assertNotIn("0 fires", sec)

    def test_s5_mixed_timestamp_formats_compare_as_instants(self):
        self.ticket(1, "2026-12-02T10:00:00.000Z")
        for i in range(4):
            self.ticket(2 + i, f"2026-12-0{3 + i % 2}T10:00:00Z")
        self.event("action_deny", "2026-12-02T05:00:00-06:00")  # 11:00Z, inside
        self.event("stuck", "2026-12-02T03:00:00-06:00")  # 09:00Z, outside
        retro = self.report()
        self.assertEqual(self.cells(retro, DENY)[-1], "1")
        self.assertEqual(self.cells(retro, STUCK)[-1], "0")
        self.assertIn(f"- {STUCK}: 0 fires", self.candidates(retro))

    def test_s6_ticket_derived_counts_only_window_tickets(self):
        self.ticket(1, "2026-11-01T10:00:00Z", breaks=4)
        for i in range(5):
            self.ticket(2 + i, f"2026-11-{10 + i:02d}T10:00:00Z")
        retro = self.report()
        self.assertEqual(self.cells(retro, BREAKER)[1:], ["4", "0"])
        self.assertIn(f"- {BREAKER}: 0 fires in the last 5 tickets (4 all-time)", self.candidates(retro))

    def test_s7_window_flag_overrides_n(self):
        for i in range(3):
            self.ticket(1 + i, f"2026-11-{10 + i:02d}T10:00:00Z")
        retro = self.report("--window", "3")
        self.assertIn("Last 3 tickets", retro)
        sec = self.candidates(retro)
        self.assertNotIn("Not enough data", sec)


if __name__ == "__main__":
    unittest.main()

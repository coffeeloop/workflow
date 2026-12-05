"""T019 S1-S2: /retro report survives malformed event timestamps; they count all-time only."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

LEDGER = Path(__file__).resolve().parent.parent / "tools" / "ledger.py"
DEP = "Hallucinated or unjustified packages refused"


class MalformedEventTs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root = base / "repo"
        (self.root / "docs" / "tickets").mkdir(parents=True)
        self.rows = []
        self.env = {**os.environ, "WF_TRANSCRIPTS": str(base / "none")}
        for i in range(5):
            tid = f"T{1 + i:03d}"
            ts = f"2026-11-{10 + i:02d}T10:00:00Z"
            (self.root / "docs/tickets" / f"{tid}-x.md").write_text(
                f"---\nid: {tid}\nstatus: done\n---\n## Goal\nx\n## Scenarios\nScenario: S1 ok\n"
                "## Verify 2026-11-01\nRESULT S1: pass\n")
            self.rows.append({"key": f"run:{tid}", "kind": "run", "ticket": tid, "step": "build", "agent": "builder",
                              "ts": ts, "end": ts, "model": "claude-sonnet-5-5", "api_calls": 1, "tool_calls": 1,
                              "tokens": {"input": 1, "output": 1, "cache_write": 0, "cache_read": 0}})

    def tearDown(self):
        self.tmp.cleanup()

    def event(self, ts, key):
        self.rows.append({"key": f"event:dep_deny:{key}", "kind": "event", "event": "dep_deny", "ts": ts,
                          "ticket": None})

    def report(self):
        (self.root / "docs/ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in self.rows))
        r = subprocess.run(["python3", str(LEDGER), str(self.root)], env=self.env,
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        return (self.root / "docs/RETRO.md").read_text()

    def dep_cells(self, retro):
        for ln in retro.splitlines():
            if ln.startswith(f"| {DEP} |"):
                return [c.strip() for c in ln.strip("|").split("|")]
        raise AssertionError("no dep_deny row")

    def test_s1_garbage_ts_counts_all_time_only(self):
        self.event("2026-11-12T12:00:00Z", "a")
        self.event("garbage", "b")
        self.assertEqual(self.dep_cells(self.report())[1:], ["2", "1"])

    def test_s2_non_string_ts_counts_all_time_only(self):
        self.event(12345, "a")
        self.assertEqual(self.dep_cells(self.report())[1:], ["1", "0"])


if __name__ == "__main__":
    unittest.main()

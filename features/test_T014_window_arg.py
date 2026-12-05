"""T014 S1-S5: ledger.py --window accepts only a positive integer, in both spellings."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

LEDGER = Path(__file__).resolve().parent.parent / "tools" / "ledger.py"


class WindowArg(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root = base / "repo"
        (self.root / "docs" / "tickets").mkdir(parents=True)
        self.env = {**os.environ, "WF_TRANSCRIPTS": str(base / "none")}

    def tearDown(self):
        self.tmp.cleanup()

    def run_ledger(self, *args):
        return subprocess.run(["python3", str(LEDGER), str(self.root), *args], env=self.env,
                              capture_output=True, text=True, check=False)

    def assert_rejected(self, *args):
        r = self.run_ledger(*args)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("--window", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertFalse((self.root / "docs/ledger.jsonl").exists())
        self.assertFalse((self.root / "docs/RETRO.md").exists())

    def test_s1_zero_rejected(self):
        self.assert_rejected("--window", "0")

    def test_s2_negative_rejected(self):
        self.assert_rejected("--window", "-2")

    def test_s3_non_integer_rejected(self):
        self.assert_rejected("--window", "abc")

    def test_s4_missing_value_rejected(self):
        self.assert_rejected("--window")

    def test_s5_equals_form_sets_window(self):
        for i in range(3):
            tid = f"T{1 + i:03d}"
            (self.root / "docs/tickets" / f"{tid}-x.md").write_text(
                f"---\nid: {tid}\nstatus: done\n---\n## Goal\nx\n## Scenarios\nScenario: S1 ok\n"
                "## Verify 2026-11-01\nRESULT S1: pass\n")
        ts = [f"2026-11-{10 + i:02d}T10:00:00Z" for i in range(3)]
        rows = [{"key": f"run:T{1 + i:03d}", "kind": "run", "ticket": f"T{1 + i:03d}", "step": "build",
                 "agent": "builder", "ts": ts[i], "end": ts[i], "model": "claude-sonnet-5-5", "api_calls": 1,
                 "tool_calls": 1, "tokens": {"input": 1, "output": 1, "cache_write": 0, "cache_read": 0}}
                for i in range(3)]
        (self.root / "docs/ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        r = self.run_ledger("--window=3")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Last 3 tickets", (self.root / "docs/RETRO.md").read_text())


if __name__ == "__main__":
    unittest.main()

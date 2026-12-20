"""T156: `wf run` steps append usage records to docs/ledger.jsonl; ledger.py reports them."""
import json
import os
import stat
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import hosts
import ledger
import run


class UsageLedger(unittest.TestCase):
    def fake_claude(self, body):
        d = Path(tempfile.mkdtemp())
        p = d / "claude"
        p.write_text("#!/bin/sh\ncat >/dev/null\n" + body)
        p.chmod(p.stat().st_mode | stat.S_IEXEC)
        return {**os.environ, "PATH": f"{d}:{os.environ['PATH']}"}

    def test_claude_json_gives_text_and_tokens(self):
        env = self.fake_claude('echo \'{"result":"BUILD T9: done","usage":{"input_tokens":5,"output_tokens":7}}\'')
        r = hosts.run("claude", "x", model="sonnet", tier="standard", timeout=10, env=env)
        self.assertEqual(r.text, "BUILD T9: done")
        self.assertEqual((r.usage["input_tokens"], r.usage["output_tokens"]), (5, 7))

    def test_plain_output_still_works_without_tokens(self):
        r = hosts.run("claude", "x", timeout=10, env=self.fake_claude("echo 'RESULT ok'"))
        self.assertEqual(r.text.strip(), "RESULT ok")
        self.assertNotIn("input_tokens", r.usage)

    def test_record_step_and_report(self):
        root = Path(tempfile.mkdtemp())
        (root / "docs" / "tickets").mkdir(parents=True)
        steps = root / ".claude" / "workflow-state" / "steps.jsonl"
        u = root / "u.json"
        u.write_text(json.dumps({"host": "codex", "model": None, "tier": "deep", "seconds": 1.5}))
        run.record_step(Namespace(root=str(root), ticket="T9"), "verifier", u)
        rows = ledger.entries(steps)
        (rec,) = list(rows)
        self.assertEqual((rec["kind"], rec["ticket"], rec["step"], rec["host"], rec["tier"]),
                         ("step", "T9", "verify", "codex", "deep"))
        run.record_step(Namespace(root=str(root), ticket="T9"), "verifier", root / "missing.json")  # no file, no line
        self.assertEqual(len(list(ledger.entries(steps))), 1)
        rows = ledger.write_ledger(root, list(ledger.entries(steps)))
        ledger.report(root, rows, {})
        self.assertIn("| T9 | verify | codex |", (root / "docs" / "RETRO.md").read_text())


if __name__ == "__main__":
    unittest.main()

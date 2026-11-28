"""ledger.py tests against synthetic Claude Code session files (no model, no network)."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
HOOKS = Path(__file__).resolve().parent.parent / "hooks"


def asst(mid, ts, branch, out, cw, cr, model="claude-opus-5-5", text="", tools=()):
    content = [{"type": "text", "text": text}] if text else []
    content += [{"type": "tool_use", "name": n, "input": i} for n, i in tools]
    return {"type": "assistant", "timestamp": ts, "gitBranch": branch,
            "message": {"id": mid, "model": model, "content": content,
                        "usage": {"input_tokens": 2, "output_tokens": out, "cache_creation_input_tokens": cw,
                                  "cache_read_input_tokens": cr}}}


def user(text, ts="2026-11-28T10:00:00Z"):
    return {"type": "user", "timestamp": ts, "message": {"role": "user", "content": text}}


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


class Ledger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root, self.tx = base / "repo", base / "transcripts"
        (self.root / "docs" / "tickets").mkdir(parents=True)
        (self.root / "docs/tickets/T001-login.md").write_text(
            "---\nid: T001\nstatus: done\n---\n## Goal\nLog in.\n## Scenarios\nScenario: S1 ok\n"
            "## Verify 2026-11-28\nRESULT S1: fail\nBREAK empty email: '' -> error vs accepted\nfix round 1\n"
            "## Verify 2026-11-28\nRESULT S1: pass\n")
        b = "feat/T001-login"
        write(self.tx / "s1.jsonl", [
            user("<command-name>/workflow:ticket</command-name>"),
            asst("m1", "2026-11-28T10:00:01Z", b, 100, 20000, 0),
            asst("m1", "2026-11-28T10:00:01Z", b, 100, 20000, 0, tools=[("Read", {})]),  # same response, 2nd block
            asst("m2", "2026-11-28T10:00:02Z", b, 200, 500, 20000, tools=[("Skill", {"skill": "workflow:build"})]),
            asst("m3", "2026-11-28T10:05:00Z", b, 50, 100, 21000),
        ])
        write(self.tx / "s1/subagents/agent-a1.jsonl", [
            asst("a1", "2026-11-28T10:01:00Z", b, 300, 15000, 0, model="claude-sonnet-5-5"),
            asst("a2", "2026-11-28T10:02:00Z", b, 400, 2000, 15000, model="claude-sonnet-5-5",
                 text="BUILD T001: done\nall green"),
        ])
        (self.tx / "s1/subagents/agent-a1.meta.json").write_text(
            json.dumps({"agentType": "workflow:builder", "description": "Build T001"}))
        self.env = {**os.environ, "WF_TRANSCRIPTS": str(self.tx)}

    def tearDown(self):
        self.tmp.cleanup()

    def run_ledger(self, *a):
        r = subprocess.run(["python3", str(TOOLS / "ledger.py"), str(self.root), *a], env=self.env,
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        return [json.loads(x) for x in (self.root / "docs/ledger.jsonl").read_text().splitlines()]

    def test_runs_dedupe_steps_and_agents(self):
        rows = self.run_ledger()
        runs = {(r["agent"], r["step"]): r for r in rows if r["kind"] == "run"}
        self.assertEqual(runs[("main", "ticket")]["tokens"]["output"], 300)  # m1 counted once, m2 still /ticket
        self.assertEqual(runs[("main", "ticket")]["tool_calls"], 2)
        self.assertEqual(runs[("main", "build")]["tokens"]["output"], 50)  # model-invoked /build starts a step
        b = runs[("builder", "build")]
        self.assertEqual((b["ticket"], b["model"], b["result"]), ("T001", "claude-sonnet-5-5", "done"))

    def test_ticket_evidence_estimate_and_report(self):
        rows = self.run_ledger()
        t = next(r for r in rows if r["kind"] == "ticket")
        self.assertEqual((t["breaks"], t["fix_rounds"], t["scenarios"]), (1, 1, {"pass": 1, "total": 1}))
        est = next(r for r in rows if r["kind"] == "estimate")
        self.assertEqual(est["api_calls"], 5)
        self.assertGreater(est["tokens"]["cache_read"], 0)
        retro = (self.root / "docs/RETRO.md").read_text()
        self.assertIn("Estimated plain Claude", retro)
        self.assertIn("| Edge-case bugs caught by the breaker before merge | 1 |", retro)

    def test_rerun_is_idempotent_and_keeps_lines_whose_transcripts_are_gone(self):
        first = self.run_ledger()
        with (self.root / "docs/ledger.jsonl").open("a") as f:
            f.write(json.dumps({"key": "replay:T001:1", "kind": "replay", "ticket": "T001", "ts": "x", "cost_usd": 9.0}) + "\n")
        (self.tx / "s1/subagents/agent-a1.jsonl").unlink()  # Claude Code cleaned up an old transcript
        again = self.run_ledger()
        keys = {r["key"] for r in again}
        self.assertTrue({r["key"] for r in first} <= keys)
        self.assertIn("replay:T001:1", keys)
        self.assertEqual(len(again), len(keys))


class PushGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "docs/tickets").mkdir(parents=True)
        (self.root / "docs/tickets/T001-x.md").write_text("---\nid: T001\nstatus: done\n---\n")
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=self.root, check=True)
        subprocess.run([*g, "add", "-A"], cwd=self.root, check=True)
        subprocess.run([*g, "commit", "-qm", "base"], cwd=self.root, check=True)
        subprocess.run(["git", "switch", "-qc", "feat/T001-x"], cwd=self.root, check=True)
        (self.root / "src.txt").write_text("x")
        subprocess.run([*g, "add", "-A"], cwd=self.root, check=True)
        subprocess.run([*g, "commit", "-qm", "work"], cwd=self.root, check=True)
        self.g = g

    def tearDown(self):
        self.tmp.cleanup()

    def push(self):
        inp = {"session_id": "s", "cwd": str(self.root), "tool_name": "Bash",
               "tool_input": {"command": "git push -u origin HEAD"}}
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root), "WF_TRANSCRIPTS": str(self.root / "none"),
               "WF_NO_NOTIFY": "1"}
        r = subprocess.run(["python3", str(HOOKS / "pre_tool.py")], input=json.dumps(inp), env=env,
                           capture_output=True, text=True, check=False)
        out = json.loads(r.stdout) if r.stdout.strip() else None
        return out["hookSpecificOutput"]["permissionDecision"] if out else "allow"

    def test_push_refused_until_ledger_committed(self):
        self.assertEqual(self.push(), "deny")
        self.assertTrue((self.root / "docs/ledger.jsonl").exists())
        events = (self.root / ".claude/workflow-state/events.jsonl").read_text()
        self.assertIn('"ledger_missing"', events)
        subprocess.run([*self.g, "add", "docs"], cwd=self.root, check=True)
        subprocess.run([*self.g, "commit", "-qm", "docs: ledger"], cwd=self.root, check=True)
        self.assertEqual(self.push(), "allow")


if __name__ == "__main__":
    unittest.main()

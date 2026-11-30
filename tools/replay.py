#!/usr/bin/env python3
"""Re-run ONE shipped ticket with plain Claude (workflow plugin off) to calibrate the ledger's estimate.

  replay.py <root> <ticket> [--test-cmd "<cmd>"] [--budget 5] [--model claude-opus-5-5]

Spends real tokens (capped by --budget via `claude -p --max-budget-usd`). Steps:
  1. git worktree at the commit before the ticket's acceptance tests (TEST SHA^), under .claude/workflow-state/
  2. `claude -p` there with the ticket's Goal, Assumptions and Scenarios as a plain request: same spec, no
     workflow process (no plugin, hooks, agents, locked tests)
  3. copy the acceptance tests in from TEST SHA and run --test-cmd: did plain Claude's version pass them?
  4. append a `replay` line to docs/ledger.jsonl, remove the worktree
"""
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wflib as wf

PROMPT = """Implement this change in the repository in the current directory. Make sure it works before you finish.

{spec}
"""


def opt(name, default=None):
    a = sys.argv
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else default


def run(cmd, cwd, timeout=None, **kw):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False, **kw)


def plugin_key():
    s = wf.load_json(Path.home() / ".claude" / "settings.json", {})
    return next((k for k in s.get("enabledPlugins", {}) if k.startswith("workflow@")), "workflow@coffeeloop")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) < 2:
        sys.exit(__doc__)
    root, tid = Path(args[0]).resolve(), args[1]
    test_cmd, budget, model = opt("--test-cmd"), opt("--budget", "5"), opt("--model", "claude-opus-5-5")
    path = next((p for p in wf.tickets(root) if p.name.startswith(f"{tid}-")), None)
    if not path:
        sys.exit(f"no ticket {tid}")
    _meta, body = wf.read(path)
    sha, tests = wf.test_sha(body), wf.test_paths(body)
    if not sha:
        sys.exit(f"{tid} has no TEST SHA; nothing to replay against")
    secs = wf.sections(body)
    spec = "\n\n".join(f"## {k.title()}\n{secs[k].strip()}" for k in ("goal", "assumptions", "scenarios") if secs.get(k))
    spec = re.sub(r"- \[x\] ", "- ", spec)
    wt = wf.state_dir(root) / f"replay-{tid}"
    if wt.exists():
        run(["git", "worktree", "remove", "--force", str(wt)], root)
    r = run(["git", "worktree", "add", "--detach", str(wt), f"{sha}^"], root)
    if r.returncode:
        sys.exit(f"worktree failed: {r.stderr.strip()}")
    rec = {"key": f"replay:{tid}:{datetime.now():%Y%m%d%H%M%S}", "kind": "replay", "ticket": tid, "ts": wf.today(),
           "model": model, "base": f"{sha[:7]}^", "budget_usd": float(budget)}
    try:
        r = run(["claude", "-p", PROMPT.format(spec=spec), "--model", model, "--output-format", "json",
                 "--max-budget-usd", str(budget), "--no-session-persistence", "--permission-mode", "acceptEdits",
                 "--allowedTools", "Bash Edit Write Read Glob Grep",
                 "--settings", json.dumps({"enabledPlugins": {plugin_key(): False}})], wt, timeout=3600)
        try:
            out = json.loads(r.stdout)
        except ValueError:
            out = {"is_error": True, "result": (r.stderr or r.stdout)[-300:]}
        u = out.get("usage") or {}
        rec |= {"cost_usd": out.get("total_cost_usd"), "turns": out.get("num_turns"),
                "duration_s": round((out.get("duration_ms") or 0) / 1000),
                "tokens": {"input": u.get("input_tokens", 0), "output": u.get("output_tokens", 0),
                           "cache_write": u.get("cache_creation_input_tokens", 0),
                           "cache_read": u.get("cache_read_input_tokens", 0)},
                "error": out.get("result", "")[:300] if out.get("is_error") else None,
                "diff": run(["git", "diff", "--shortstat"], wt).stdout.strip()}
        if test_cmd and tests:
            run(["git", "checkout", sha, "--", *tests], wt)
            t = run(test_cmd, wt, timeout=900, shell=True)
            rec["tests"] = "pass" if t.returncode == 0 else "fail"
            rec["tests_tail"] = (t.stdout + t.stderr).strip()[-400:]
    finally:
        run(["git", "worktree", "remove", "--force", str(wt)], root)
    with open(root / "docs" / "ledger.jsonl", "a") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")
    print(json.dumps({k: rec.get(k) for k in ("ticket", "cost_usd", "turns", "tests", "diff", "error")}))


if __name__ == "__main__":
    main()

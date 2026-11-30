#!/usr/bin/env python3
"""Run one harness verb with its FULL output kept, and treat error lines in a passing run as a failure.

  run_verb.py <verb> --ticket T006 [--root DIR] [--tail 40]

Agents pipe test output through `tail`, so errors printed early (a webServer's 504, a browser console line)
were never read. This keeps the whole log in .claude/workflow-state/logs/<ticket>-<verb>.log, prints only the
tail, then every error-looking line verbatim:
  exit != 0            -> RUN <verb>: fail       (error lines are context for the failing tests)
  exit 0, error lines  -> RUN <verb>: unmatched  (an error no failing test accounts for: a failure, not a note)
  exit 0, none         -> RUN <verb>: pass
Lines matching `console_allow` in the harness print as ALLOWED and don't count. Writes <ticket>-<verb>.json
for tools/gate.py. Exit 1 unless pass.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wflib as wf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("verb")
    ap.add_argument("--ticket", required=True)
    ap.add_argument("--root", default=".")
    ap.add_argument("--tail", type=int, default=40)
    a = ap.parse_args()
    root = Path(a.root).resolve()
    h = wf.harness(root)
    cmd = (h.get("verbs") or {}).get(a.verb)
    if not cmd:
        sys.exit(f"no `verbs.{a.verb}` in .claude/verify-harness.yaml")
    if busy := wf.busy_ports(h):
        print(f"RUN {a.verb}: fail\nport {', '.join(map(str, busy))} already has a server listening; a stale server "
              "can answer for the one under test. Stop it (lsof -i :<port>) and re-run.")
        sys.exit(1)
    allow = wf.console_allow(h)
    env = {**os.environ, "WF_CONSOLE_ALLOW": "\n".join(rx.pattern for rx, _ in allow)}
    r = subprocess.run(cmd, shell=True, cwd=root, capture_output=True, text=True, env=env, check=False)
    out = r.stdout + r.stderr
    log = wf.logs_dir(root) / f"{a.ticket}-{a.verb}.log"
    log.write_text(f"$ {cmd}\n{out}\n[exit {r.returncode}]\n")
    errs, allowed = wf.error_lines(out, allow)
    result = "fail" if r.returncode else "unmatched" if errs else "pass"
    wf.write_run(root, a.ticket, a.verb, {"cmd": cmd, "exit": r.returncode, "result": result,
                                          "errors": errs, "allowed": allowed, "log": str(log.relative_to(root))})
    print("\n".join(out.rstrip().splitlines()[-a.tail:]))
    print(f"--- full log: {log.relative_to(root)}")
    for e in errs:
        print(f"{'UNMATCHED' if result == 'unmatched' else 'ERROR'} {e}")
    for e in allowed:
        print(f"ALLOWED {e}")
    print(f"RUN {a.verb}: {result}")
    sys.exit(0 if result == "pass" else 1)


if __name__ == "__main__":
    main()

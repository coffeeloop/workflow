#!/usr/bin/env python3
"""Run one role prompt (agents/<role>.md) headless on the configured host and print only its result lines.

Usage: host_run.py <role> [--task TEXT] [--host H] [--timeout SECONDS] [--permission-mode M] [--root DIR] [--usage FILE]
Result lines start with an ALL-CAPS word (RESULT, HELD, REASON...). Failures end in one `STOP <role>: <reason>` line.
Exit 0 ok, 1 agent/host failure or timeout, 2 unknown role or host. Stdlib only.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hosts
import wflib as wf

CLONE = Path(__file__).resolve().parent.parent
ROLE = re.compile(r"[a-z][a-z0-9-]*$")
RESULT = re.compile(r"^[A-Z][A-Z_]+(?=[\s:]|$)")
DEFAULT_TIMEOUT = 1800


def positive(v):
    n = int(v)
    if n < 1:
        raise ValueError(v)
    return n


def stop(role, reason, code):
    print(f"STOP {role}: {reason}")
    return code


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("role")
    ap.add_argument("--task", default="")
    ap.add_argument("--host", default=None, help="host (default: `host:` in .claude/verify-harness.yaml, else claude)")
    ap.add_argument("--timeout", type=positive, default=DEFAULT_TIMEOUT, help=f"seconds (default {DEFAULT_TIMEOUT})")
    ap.add_argument("--permission-mode", default="auto")
    ap.add_argument("--root", default=".")
    ap.add_argument("--usage", help="write the run's usage record (JSON) to this file")
    a = ap.parse_args(argv)
    role = a.role
    path = CLONE / "agents" / f"{role}.md"
    if not ROLE.match(role) or not path.is_file():
        return stop(role, "unknown role", 2)
    root = Path(a.root).resolve()
    host = a.host or str(wf.harness(root).get("host") or "claude")
    if host not in hosts.HOSTS:
        return stop(role, f"unknown host {host}", 2)
    meta, body = wf.read(path)
    prompt = f"{body.strip()}\n\n{a.task}"
    try:
        models = wf.load_models(CLONE, root)
    except ValueError as e:
        return stop(role, f"models.yaml: {e}", 2)
    src = CLONE / "prompts" / "roles" / f"{role}.md"
    tier = wf.read(src)[0].get("tier") if src.is_file() else None
    model = wf.model_for(models, host, tier) or (meta.get("model") if host == "claude" else None)
    r = hosts.run(host, prompt, model=model, tier=tier, cwd=root, timeout=a.timeout,
                  env={**os.environ, "WF_AUTORUN": "1"}, opts={"permission_mode": a.permission_mode})
    if a.usage:
        Path(a.usage).write_text(json.dumps(r.usage))
    if r.missing:
        return stop(role, f"no {host} binary", 1)
    if r.timed_out:
        return stop(role, f"timeout ({a.timeout}s)", 1)
    out = r.text
    lines = [ln.rstrip() for ln in out.splitlines() if RESULT.match(ln)]
    for ln in lines:
        print(ln)
    if r.returncode != 0:
        return stop(role, f"exit {r.returncode}", 1)
    if not lines:
        return stop(role, "no result lines", 1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Run one role prompt (agents/<role>.md) headless on the configured host and print only its result lines.

Usage: host_run.py <role> [--task TEXT] [--host H] [--timeout SECONDS] [--permission-mode M] [--root DIR]
Result lines start with an ALL-CAPS word (RESULT, HELD, REASON...). Failures end in one `STOP <role>: <reason>` line.
Exit 0 ok, 1 agent/host failure or timeout, 2 unknown role or host. Stdlib only.
"""
import argparse
import os
import re
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wflib as wf

CLONE = Path(__file__).resolve().parent.parent
ROLE = re.compile(r"[a-z][a-z0-9-]*$")
RESULT = re.compile(r"^[A-Z][A-Z_]+(?=[\s:]|$)")
HOSTS = ("claude", "codex")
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
    a = ap.parse_args(argv)
    role = a.role
    path = CLONE / "agents" / f"{role}.md"
    if not ROLE.match(role) or not path.is_file():
        return stop(role, "unknown role", 2)
    root = Path(a.root).resolve()
    host = a.host or str(wf.harness(root).get("host") or "claude")
    if host not in HOSTS:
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
    env = {**os.environ, "WF_AUTORUN": "1"}
    with tempfile.TemporaryDirectory() as tmp:
        last = Path(tmp) / "last-message.txt"
        if host == "codex":
            cmd = ["codex", "exec", "--dangerously-bypass-approvals-and-sandbox", "-o", str(last), "-"]
            if model:
                cmd[2:2] = ["-m", model]
        else:
            cmd = ["claude", "-p", "--permission-mode", a.permission_mode]
            if model:
                cmd += ["--model", model]
        try:
            p = subprocess.Popen(cmd, cwd=root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, text=True, start_new_session=True)
        except OSError:
            return stop(role, f"no {host} binary", 1)
        try:
            out, _ = p.communicate(prompt, timeout=a.timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.communicate()
            return stop(role, f"timeout ({a.timeout}s)", 1)
        except BrokenPipeError:
            out = ""
        if host == "codex":
            out = last.read_text(errors="replace") if last.is_file() else ""
    lines = [ln.rstrip() for ln in (out or "").splitlines() if RESULT.match(ln)]
    for ln in lines:
        print(ln)
    if p.returncode != 0:
        return stop(role, f"exit {p.returncode}", 1)
    if not lines:
        return stop(role, "no result lines", 1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

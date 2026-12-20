#!/usr/bin/env python3
"""Take a ready ticket through build -> verify -> break, each step its own `wf host-run <role>` process.

Usage: run.py T<nnn> [--root DIR] [--host H] [--timeout S]
Steps get paths and result lines only. Failed verifies retry the builder up to `max_fix_rounds` (default 3).
Breaker `BREAK` lines are filed with `wf backlog add`. Ends with one line:
`TICKET T<nnn>: pass|fail (<n> rounds)|stopped <reason>`. Exit 0 pass, 1 fail/stopped, 2 unknown ticket or bad args.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wflib as wf

CLONE = Path(__file__).resolve().parent.parent
WF = CLONE / "bin" / "wf"
TID = re.compile(r"T\d+$")


def tid_arg(v):
    if not TID.match(v):
        raise argparse.ArgumentTypeError(f"bad ticket id: {v}")
    return v


def end(tid, verdict, code):
    print(f"TICKET {tid}: {verdict}")
    return code


def wf_run(*args):
    r = subprocess.run([sys.executable, str(WF), *map(str, args)], capture_output=True, text=True, check=False)
    return r.stdout.splitlines()


STEP_OF = {"builder": "build", "verifier": "verify", "breaker": "break"}


def record_step(a, role, usage):
    """Append one `step` line (host, model, tier, seconds, tokens) to .claude/workflow-state/steps.jsonl (ledger.py folds it into docs/ledger.jsonl); no usage file, no line."""
    try:
        u = json.loads(usage.read_text())
        usage.unlink()
    except (OSError, ValueError):
        return
    ts = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    rec = {"key": f"step:{a.ticket}:{role}:{ts}", "kind": "step", "ticket": a.ticket, "step": STEP_OF.get(role, role),
           "agent": role, "ts": ts, **u}
    try:
        with open(wf.state_dir(a.root) / "steps.jsonl", "a") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
    except OSError:
        pass


def step(role, task, a):
    """-> (result lines, stop reason or None); prints the lines."""
    usage = Path(tempfile.mkdtemp()) / "usage.json"
    cmd = ["host-run", role, "--root", a.root, "--task", task, "--usage", str(usage)]
    if a.host:
        cmd += ["--host", a.host]
    if a.timeout:
        cmd += ["--timeout", a.timeout]
    lines = wf_run(*cmd)
    record_step(a, role, usage)
    shutil.rmtree(usage.parent, ignore_errors=True)
    for ln in lines:
        print(ln)
    stop = next((ln.split(": ", 1)[-1] for ln in lines if ln.startswith("STOP ")), None)
    return [ln for ln in lines if not ln.startswith("STOP ")], stop


def verdict_of(lines, word, tid):
    for ln in lines:
        m = re.match(rf"{word} {tid}: (\w+)", ln)
        if m:
            return m.group(1)
    return None


def unmet(root, meta):
    out = []
    for dep in meta.get("depends_on") or []:
        files = sorted((root / "docs/tickets").glob(f"{dep}-*.md"))
        if not files or wf.read(files[0])[0].get("status") != "done":
            out.append(dep)
    return out


def verify_head(path):
    heads = [ln[3:] for ln in path.read_text().splitlines() if wf.VERIFY_HEAD.match(ln)]
    return heads[-1] if heads else "Verify"


def ensure_branch(root, stem):
    """Leave main for feat/<stem> (existing or new). -> None, or the git error when no switch worked."""
    if wf.git_out(root, "branch", "--show-current") not in ("main", "master"):
        return None
    want = f"feat/{stem}"
    for cmd in (["git", "switch", want], ["git", "switch", "-c", want]):
        r = subprocess.run(cmd, cwd=root, capture_output=True, text=True, check=False)
        if r.returncode == 0:
            return None
    return (r.stderr.strip().splitlines() or ["git switch failed"])[-1]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ticket", type=tid_arg)
    ap.add_argument("--root", default=".")
    ap.add_argument("--host")
    ap.add_argument("--timeout")
    a = ap.parse_args(argv)
    tid, root = a.ticket, Path(a.root).resolve()
    a.root = str(root)
    files = sorted((root / "docs/tickets").glob(f"{tid}-*.md"))
    if not files:
        return end(tid, "stopped unknown ticket", 2)
    path = files[0]
    meta, _ = wf.read(path)
    status = meta.get("status", "")
    if status == "done":
        return end(tid, "pass", 0)
    if status in ("draft", "stuck"):
        return end(tid, f"stopped {status}", 1)
    if dep := unmet(root, meta):
        return end(tid, f"stopped unmet deps ({', '.join(dep)})", 1)
    if err := ensure_branch(root, path.stem):
        print(f"REASON branch feat/{path.stem}: {err}")
        return end(tid, "stopped branch", 1)
    limit = int(wf.harness(root).get("max_fix_rounds") or 3)
    ticket = f"Ticket: {path}"
    findings, fails = [], 0
    build = status != "verifying"
    while True:
        if build:
            task = f"{ticket}\nSecurity checklist: {CLONE}/skills/build/security.md"
            if findings:
                task += "\nVerify findings:\n" + "\n".join(findings)
            lines, stop = step("builder", task, a)
            word = verdict_of(lines, "BUILD", tid)
            if stop:
                return end(tid, f"stopped builder {stop}", 1)
            if word != "done":
                return end(tid, f"stopped {word or 'builder no result line'}", 1)
        task = (f"{ticket}\nGuard: {WF} guard-diff {path}\nRun_verb: {WF} run-verb\n"
                f"Smoke: {WF} smoke --ticket {tid}")
        lines, stop = step("verifier", task, a)
        word = verdict_of(lines, "VERIFY", tid)
        if stop:
            return end(tid, f"stopped verifier {stop}", 1)
        if word == "pass":
            break
        if word == "fail":
            fails += 1
            if fails >= limit:
                return end(tid, f"fail ({fails} rounds)", 1)
            findings = [ln for ln in lines if not re.match(r"(VERIFY|CHANGED)\b", ln)]
            wf.set_field(path, "status", "building")
            wf.append_section(path, verify_head(path), f"fix round {fails}")
            build = True
            continue
        if word == "clarification":
            return end(tid, "stopped clarification", 1)
        return end(tid, "stopped verifier no result line", 1)
    changed = next((ln for ln in lines if ln.startswith("CHANGED:")), "")
    lines, stop = step("breaker", f"{ticket}\n{changed}".strip(), a)
    if stop:
        print(f"WARN breaker: {stop}")
    for ln in lines:
        if ln.startswith("BREAK "):
            out = wf_run("backlog", "add", path, ln, "--root", root)
            new = next((m.group(1) for o in out if (m := re.match(r"BACKLOG (T\d+):", o))), None)
            wf.append_section(path, verify_head(path), f"{ln} -> {new or 'no backlog'}")
    return end(tid, "pass", 0)


if __name__ == "__main__":
    sys.exit(main())

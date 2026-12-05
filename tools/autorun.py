#!/usr/bin/env python3
"""Ship the backlog unattended: one fresh headless `claude -p "/workflow:ticket T<nnn>"` per eligible planned row.

Usage: autorun.py [root] [--max N] [--permission-mode M] [--max-budget-usd X]
Prints `SHIPPED T<nnn>`, `STOP T<nnn>: <reason>` / `STOP: <reason>`, then `SUMMARY: ...`.
Exit 0 for `no planned rows` / `max <n> reached`, 1 otherwise (incl. `no claude binary`, `unmet deps (<ids>)`). Stdlib only.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wflib as wf

ID = re.compile(r"T\d+$")
CLEAN_STOPS = ("no planned rows",)


def positive(v):
    n = int(v)
    if n < 1:
        raise ValueError(v)
    return n


def backlog(root):
    """-> [(id, status, [dep ids])] in backlog order, header-keyed."""
    f = Path(root) / "docs" / "backlog.md"
    rows, cols = [], None
    if not f.exists():
        return rows
    for line in f.read_text().splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and cells[0].lower() == "id":
            cols = [c.lower().split(" (")[0] for c in cells]
        elif cols and ID.match(cells[0]):
            d = dict(zip(cols, cells))
            deps = [x for x in re.split(r"[,\s]+", d.get("depends on", "-")) if ID.match(x)]
            rows.append((cells[0], d.get("status", "").lower(), deps))
    return rows


def next_eligible(rows):
    status = {r[0]: r[1] for r in rows}
    for tid, st, deps in rows:
        if st == "planned" and all(status.get(d) in ("done", "dropped") for d in deps):
            return tid
    return None


def git(root, *args):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    return r.stdout.strip()


def row_status(root, tid):
    return next((s for i, s, _ in backlog(root) if i == tid), "missing")


def not_shipped_reason(root, tid, code):
    """Reason string for a session that did not ship (A6)."""
    paths = sorted((Path(root) / "docs" / "tickets").glob(f"{tid}-*.md")) + [Path(root) / "docs" / "tickets" / f"{tid}.md"]
    tk = next((p for p in paths if p.exists()), None)
    meta, text = wf.read(tk) if tk else ({}, "")
    if meta.get("status") == "stuck":
        return "stuck"
    if "[BLOCKED]" in text:
        return "blocked"
    if "[CLARIFICATION NEEDED]" in text:
        return "clarification"
    return (f"ship failed (exit {code}, row {row_status(root, tid)}, "
            f"branch {git(root, 'rev-parse', '--abbrev-ref', 'HEAD')})")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--max", type=positive, default=None, help="stop after N sessions")
    ap.add_argument("--permission-mode", default="auto")
    ap.add_argument("--max-budget-usd", default=None)
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    env = {**os.environ, "WF_AUTORUN": "1"}
    shipped, started = [], 0

    def finish(reason, tid=None):
        print(f"STOP {tid}: {reason}" if tid else f"STOP: {reason}")
        ids = " ".join(shipped)
        print(f"SUMMARY: shipped {len(shipped)} ({ids}); stopped: {reason.split(' (')[0]}")
        return 0 if tid is None and reason in CLEAN_STOPS or (tid is None and reason.startswith("max ")) else 1

    while True:
        tid = next_eligible(backlog(root))
        if tid is None:
            planned = [r[0] for r in backlog(root) if r[1] == "planned"]
            return finish(f"unmet deps ({' '.join(planned)})" if planned else "no planned rows")
        if a.max is not None and started >= a.max:
            return finish(f"max {a.max} reached")
        if git(root, "status", "--porcelain"):
            return finish("dirty tree")
        cmd = ["claude", "-p", f"/workflow:ticket {tid}", "--permission-mode", a.permission_mode]
        if a.max_budget_usd is not None:
            cmd += ["--max-budget-usd", a.max_budget_usd]
        started += 1
        try:
            code = subprocess.run(cmd, cwd=root, env=env, check=False).returncode
        except OSError as e:
            return finish(f"no claude binary ({e.strerror})", tid)
        on_main = git(root, "rev-parse", "--abbrev-ref", "HEAD") == "main"
        if row_status(root, tid) == "done" and on_main:
            shipped.append(tid)
            print(f"SHIPPED {tid}")
            continue
        return finish(not_shipped_reason(root, tid, code), tid)


if __name__ == "__main__":
    sys.exit(main())

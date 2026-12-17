#!/usr/bin/env python3
"""Put a ready ticket in the autorun queue (T126).

Usage: enqueue.py T<nnn> [--root DIR]
Run from the ticket's branch `feat/T<nnn>-*`. Sets the row's status to `ticketed` on main as one local commit that
changes only docs/backlog.md; the ticket and its tests stay on their branch. Ends on `main` with one line:
`QUEUE T<nnn>: queued (<branch>)` exit 0 | `QUEUE T<nnn>: refused <reason>` exit 1. A bad id is a usage error (2).
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wflib as wf


def tid_arg(v):
    if not re.fullmatch(r"T\d+", v):
        raise argparse.ArgumentTypeError(f"bad ticket id: {v!r}")
    return v


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)


def end(tid, text, code):
    print(f"QUEUE {tid}: {text}")
    return code


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ticket", type=tid_arg)
    ap.add_argument("--root", default=".")
    a = ap.parse_args(argv)
    tid, root = a.ticket, Path(a.root).resolve()
    branch = wf.git_out(root, "branch", "--show-current")
    if not re.match(rf"feat/{tid}-", branch):
        return end(tid, "refused not on ticket branch", 1)
    files = sorted((root / "docs/tickets").glob(f"{tid}-*.md"))
    if not files:
        return end(tid, "refused unknown ticket", 1)
    if wf.read(files[0])[0].get("status") not in ("ready", "verifying", "building"):
        return end(tid, "refused not ready", 1)
    if git(root, "status", "--porcelain").stdout.strip():
        return end(tid, "refused dirty tree", 1)
    if git(root, "switch", "-q", "main").returncode:
        return end(tid, "refused not on ticket branch", 1)
    _, rows = wf.table(root)
    row = dict(zip(rows[tid][2], rows[tid][1])) if rows and tid in rows else None
    if not row or row.get("status", "").lower() in ("done", "dropped"):
        git(root, "switch", "-q", branch)
        return end(tid, "refused no backlog row on main", 1)
    if row.get("status", "").lower() != "ticketed":
        wf.set_cell(root, tid, "status", "ticketed")
        git(root, "add", "docs/backlog.md")
        r = git(root, "commit", "-q", "-m", f"docs: queue {tid}", "--", "docs/backlog.md")
        if r.returncode:
            git(root, "checkout", "-q", "--", "docs/backlog.md")
            git(root, "switch", "-q", branch)
            print(f"REASON commit failed: {(r.stderr.strip() or r.stdout.strip()).splitlines()[-1:]}")
            return end(tid, "refused dirty tree", 1)
    return end(tid, f"queued ({branch})", 0)


if __name__ == "__main__":
    sys.exit(main())

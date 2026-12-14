#!/usr/bin/env python3
"""Wait for a PR's checks. Exit 0 pass/none, 1 fail, 2 error, 3 timeout (T109)."""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path


SHA_RE = re.compile(r"^(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})$")


def poll(pr, root):
    try:
        p = subprocess.run(["gh", "pr", "checks", pr, "--json", "name,bucket,link"],
                           cwd=root, capture_output=True, text=True, timeout=60, check=False)
    except (OSError, subprocess.SubprocessError) as e:
        raise RuntimeError(f"gh failed: {e}")
    if p.returncode == 1 and not p.stdout.strip() and "no checks reported" in p.stderr:
        return []
    try:
        data = json.loads(p.stdout)
    except ValueError:
        data = None
    if p.returncode not in (0, 1, 8) or not isinstance(data, list):
        raise RuntimeError(f"gh pr checks failed (exit {p.returncode}): "
                           f"{(p.stderr or p.stdout).strip()[:200] or 'no output'}")
    return [c for c in data if isinstance(c, dict)]


def head_oid(pr, root):
    try:
        p = subprocess.run(["gh", "pr", "view", pr, "--json", "headRefOid"],
                           cwd=root, capture_output=True, text=True, timeout=60, check=False)
        oid = json.loads(p.stdout).get("headRefOid")
    except (OSError, subprocess.SubprocessError, ValueError, AttributeError) as e:
        raise RuntimeError(f"gh pr view failed: {e}")
    if p.returncode != 0 or not isinstance(oid, str):
        raise RuntimeError(f"gh pr view failed (exit {p.returncode}): {p.stderr.strip()[:200] or 'no output'}")
    if not SHA_RE.match(oid):
        raise RuntimeError(f"PR head {oid!r} is not a commit SHA")
    return oid.lower()


def line(prefix, c):
    return f"{prefix} {c.get('name', '?')} {c.get('link', '')}".rstrip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pr")
    ap.add_argument("--root", default=".")
    ap.add_argument("--timeout", type=float, default=600)
    ap.add_argument("--grace", type=float, default=60)
    ap.add_argument("--interval", type=float, default=10)
    ap.add_argument("--sha")
    a = ap.parse_args()
    if a.sha is not None and not SHA_RE.match(a.sha):
        print(f"CI pr {a.pr}: error\nREASON --sha {a.sha} is not a full commit SHA")
        sys.exit(2)
    sha = a.sha.lower() if a.sha else None
    root = Path(a.root).resolve()
    has_ci = (root / ".github" / "workflows" / "ci.yml").exists()
    start = time.monotonic()
    deadline = start + a.timeout
    head = f"CI pr {a.pr}:"
    while True:
        try:
            if sha:
                oid = head_oid(a.pr, root)
                if oid != sha:
                    if time.monotonic() >= deadline:
                        print(f"{head} timeout\nREASON PR head {oid} is not {sha}")
                        sys.exit(3)
                    time.sleep(max(0, min(a.interval, deadline - time.monotonic())))
                    continue
            checks = poll(a.pr, root)
        except RuntimeError as e:
            print(f"{head} error\nREASON {e}")
            sys.exit(2)
        bad = [c for c in checks if c.get("bucket") in ("fail", "cancel")]
        pending = [c for c in checks if c.get("bucket") == "pending"]
        if bad:
            print(f"{head} fail")
            print("\n".join(line("FAIL", c) for c in bad))
            sys.exit(1)
        if checks and not pending:
            if any(c.get("bucket") == "pass" for c in checks):
                print(f"{head} pass")
                sys.exit(0)
            print(f"{head} fail\nREASON no check passed (all skipped)")
            sys.exit(1)
        now = time.monotonic()
        if not checks and now - start >= a.grace:
            if has_ci:
                print(f"{head} fail\nREASON no checks reported")
                sys.exit(1)
            print(f"{head} none")
            sys.exit(0)
        if now >= deadline:
            print(f"{head} timeout")
            print("\n".join(line("PENDING", c) for c in pending))
            sys.exit(3)
        limit = deadline if checks else min(deadline, start + a.grace)
        time.sleep(max(0, min(a.interval, limit - now)))


if __name__ == "__main__":
    main()

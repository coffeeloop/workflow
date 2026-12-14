#!/usr/bin/env python3
"""Git pre-push hook: refuse a push that breaks the test lock or marks a ticket done without local evidence.

  prepush.py <remote> [<url>]       hook mode (git feeds `<local ref> <local sha> <remote ref> <remote sha>` on stdin)
  prepush.py --install [--root DIR] write .git/hooks/pre-push (kept if a different one exists)

Runs guard_diff.py --base <remote>/main, then gate.py --base <remote>/main --local, from this file's directory.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ZERO = "0" * 40


def git(root, *args):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    return r.stdout.strip() if r.returncode == 0 else ""


def hook_text(root):
    tools = ".claude/wf" if (root / ".claude" / "wf" / "run_verb.py").exists() else "tools"
    return f'#!/bin/sh\nexec python3 {tools}/prepush.py "$@"\n'


def install(root):
    rel = git(root, "rev-parse", "--git-path", "hooks/pre-push")
    if not rel:
        print("REASON not a git repository")
        return 2
    path = Path(rel) if os.path.isabs(rel) else root / rel
    want = hook_text(root)
    if path.exists():
        print("PREPUSH hook: current" if path.read_text() == want else "PREPUSH hook: kept (existing pre-push hook)")
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(want)
    path.chmod(0o755)
    print("PREPUSH hook: installed")
    return 0


def run_tool(root, tool, *args):
    r = subprocess.run([sys.executable, str(HERE / tool), *args, "--root", str(root)],
                       capture_output=True, text=True, check=False)
    if r.stdout.strip():
        print(r.stdout.rstrip("\n"))
    if r.stderr.strip():
        print(r.stderr.rstrip("\n"))
    return r.returncode


def hook(root, remote, lines):
    base = f"refs/remotes/{remote}/main"
    head = git(root, "rev-parse", "HEAD")
    code = 0
    for ln in lines:
        parts = ln.split()
        if len(parts) < 4:
            continue
        lref, lsha, rref = parts[0], parts[1], parts[2]
        if lsha == ZERO:
            print(f"SKIP pre-push: {rref} deleted")
        elif not git(root, "rev-parse", "--verify", "-q", base):
            print(f"SKIP pre-push: no {remote}/main to compare against")
        elif lsha != head:
            print(f"SKIP pre-push: {lref} is not checked out")
        else:
            for tool in (("guard_diff.py",), ("gate.py", "--local")):
                code = run_tool(root, tool[0], "--base", base, *tool[1:]) or code
    print("PREPUSH: fail" if code else "PREPUSH: pass")
    return 1 if code else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("remote", nargs="?")
    ap.add_argument("url", nargs="?")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    if a.install:
        sys.exit(install(root))
    if not a.remote:
        ap.error("a remote name or --install is required")
    sys.exit(hook(root, a.remote, sys.stdin.read().splitlines()))


if __name__ == "__main__":
    main()

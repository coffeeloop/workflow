#!/usr/bin/env python3
"""Ship queued tickets unattended: for each `ticketed` row, `wf run` then `wf ship` (no claude session of its own).

Usage: autorun.py [root] [--max N] [--host H] [--timeout S]   (host and timeout go to `wf run` only)
Prints `SHIPPED T<nnn>`, `PASSED T<nnn>: waiting for you (<why>)`, `SKIP T<nnn>: <why>`, `STOP T<nnn>: <reason>` /
`STOP: <reason>`, then `SUMMARY: ...`.
Exit 0 for `no queued tickets` / `max <n> reached`, 1 otherwise (incl. `unmet deps (<ids>)`). Stdlib only.
"""
import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wflib as wf

ID = re.compile(r"T\d+$")
CLEAN_STOPS = ("no queued tickets",)
WF = Path(__file__).resolve().parent.parent / "bin" / "wf"
LOOKED = re.compile(r"^LOOKED \d{4}-\d\d-\d\d", re.MULTILINE)


def positive(v):
    n = int(v)
    if n < 1:
        raise ValueError(v)
    return n


def backlog(root):
    """-> [(id, status, [dep ids])] in backlog order, header-keyed (shared wf.table parser)."""
    _, table = wf.table(Path(root))
    rows = []
    for tid, (_, cells, cols) in (table or {}).items():
        d = dict(zip(cols, cells))
        deps = [x for x in re.split(r"[,\s]+", d.get("depends on", "-")) if ID.match(x)]
        rows.append((tid, d.get("status", "").lower(), deps))
    return rows


def git(root, *args):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    return r.returncode, r.stdout.strip()


def ticket_on(root, tid, branch):
    """-> (frontmatter, body) of the ticket as committed on `branch`, or None."""
    _, names = git(root, "ls-tree", "-r", "--name-only", branch, "--", "docs/tickets/")
    name = next((n for n in names.splitlines() if re.fullmatch(rf"docs/tickets/{tid}-[^/]*\.md", n)), None)
    code, text = git(root, "show", f"{branch}:{name}") if name else (1, "")
    if code:
        return None
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d) / f"{tid}.md"
        tmp.write_text(text)
        return wf.read(tmp)


def last_verify(body):
    parts = [p for p in re.split(r"^## ", body, flags=re.MULTILINE)[1:] if p.lower().startswith("verify")]
    return parts[-1] if parts else ""


def stream(root, *args):
    """Run `bin/wf <args>` printing its lines as they come -> (lines, exit code)."""
    p = subprocess.Popen([sys.executable, str(WF), *map(str, args)], cwd=root, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True)
    lines = []
    for ln in p.stdout:
        ln = ln.rstrip("\n")
        print(ln, flush=True)
        lines.append(ln)
    return lines, p.wait()


def verdict(lines, word, tid):
    """Text after `<WORD> T<nnn>: ` on the last such line, or None."""
    hits = [m.group(1) for ln in lines if (m := re.match(rf"{word} {tid}: (.*)$", ln))]
    return hits[-1] if hits else None


def park_reason(root, tid, path):
    meta, body = wf.read(path)
    h = wf.harness(root)
    if str(meta.get("ui", "")).lower() in ("true", "yes") and str(h.get("ui_review", "ask")).lower() != "off" \
            and not LOOKED.search(last_verify(body)):
        return "ui look"
    if h.get("auto_ship") is False or str(h.get("auto_ship", "")).lower() == "false":
        return "auto_ship off"
    return None


def dirty(root):
    out = subprocess.run(["git", "status", "--porcelain", "-z", "-uall"], cwd=root, capture_output=True, text=True,
                         check=False).stdout.split("\0")
    paths, i = [], 0
    while i < len(out):
        if len(out[i]) > 3:
            paths.append(out[i][3:])
            i += out[i][0] in "RC"
        i += 1
    return paths


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--max", type=positive, default=None, help="stop after N tickets")
    ap.add_argument("--host")
    ap.add_argument("--timeout")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    shipped, parked, started, said = [], [], 0, set()
    for tid, using, ignored in wf.duplicates(root):
        word = "line" if len(ignored) == 1 else "lines"
        print(f"WARN backlog: duplicate id {tid}, using line {using} (ignoring {word} {', '.join(map(str, ignored))})", file=sys.stderr)

    def finish(reason, tid=None):
        print(f"STOP {tid}: {reason}" if tid else f"STOP: {reason}")
        extra = f"parked {len(parked)} ({' '.join(parked)}); " if parked else ""
        print(f"SUMMARY: shipped {len(shipped)} ({' '.join(shipped)}); {extra}stopped: {reason.split(' (')[0]}")
        return 0 if tid is None and (reason in CLEAN_STOPS or reason.startswith("max ")) else 1

    def skip(tid, why):
        if (tid, why) not in said:
            said.add((tid, why))
            print(f"SKIP {tid}: {why}")

    def queue():
        """-> [(id, branch, deps)] of ready queued tickets, in backlog order."""
        out = []
        for tid, st, deps in backlog(root):
            if st != "ticketed":
                continue
            _, refs = git(root, "for-each-ref", "--format=%(refname:short)", f"refs/heads/feat/{tid}-*")
            branch = refs.splitlines()[0] if refs else None
            if not branch:
                skip(tid, "no branch")
                continue
            got = ticket_on(root, tid, branch)
            status = got[0].get("status", "") if got else "no ticket"
            if status != "ready":
                skip(tid, status)
                continue
            out.append((tid, branch, deps))
        return out

    if git(root, "branch", "--show-current")[1] != "main":
        return finish("not on main")
    if dirty(root):
        return finish("dirty tree")
    if git(root, "remote", "get-url", "origin")[0] == 0 and git(root, "pull", "--ff-only", "-q", "origin", "main")[0]:
        return finish("main can't fast-forward to origin")

    while True:
        ready = queue()
        status = {r[0]: r[1] for r in backlog(root)}
        pick = next(((t, b) for t, b, deps in ready if all(status.get(d) in ("done", "dropped") for d in deps)), None)
        if pick is None:
            return finish(f"unmet deps ({' '.join(t for t, _, _ in ready)})" if ready else "no queued tickets")
        tid, branch = pick
        if a.max is not None and started >= a.max:
            return finish(f"max {a.max} reached")
        if dirty(root):
            return finish("dirty tree")
        started += 1
        if git(root, "switch", "-q", branch)[0]:
            return finish(f"can't check out {branch}", tid)
        if git(root, "merge", "--no-edit", "-q", "main")[0]:
            git(root, "merge", "--abort")
            git(root, "switch", "-q", "main")
            return finish("merge conflict with main", tid)
        cmd = ["run", tid, "--root", root] + (["--host", a.host] if a.host else []) + \
              (["--timeout", a.timeout] if a.timeout else [])
        lines, code = stream(root, *cmd)
        word = verdict(lines, "TICKET", tid)
        if word != "pass" or code:
            return finish(word.removeprefix("stopped ") if word and word != "pass" else
                          ("run no result line" if word is None else f"run exit {code}"), tid)
        path = next(iter(sorted((root / "docs/tickets").glob(f"{tid}-*.md"))), None)
        why = park_reason(root, tid, path) if path else None
        if why:
            own = [p for p in dirty(root) if re.fullmatch(rf"docs/tickets/{tid}-[^/]*\.md|docs/backlog\.md|docs/logs/{tid}\.md", p)]
            if len(own) != len(dirty(root)):
                return finish("dirty tree", tid)
            print(f"PASSED {tid}: waiting for you ({why})")
            if own:
                git(root, "add", "--", *own)
                git(root, "commit", "-q", "-m", f"docs: {tid} passed, waiting for you ({why})")
            git(root, "switch", "-q", "main")
            parked.append(tid)
            continue
        lines, code = stream(root, "ship", tid, "--root", root)
        word = verdict(lines, "SHIP", tid)
        if word is None or code or not word.startswith("merged"):
            return finish("ship no result line" if word is None else f"ship {word.removeprefix('stopped ')}"
                          if not word.startswith("merged") else f"ship exit {code}", tid)
        if git(root, "branch", "--show-current")[1] != "main":
            git(root, "switch", "-q", "main")
        shipped.append(tid)
        print(f"SHIPPED {tid}")


if __name__ == "__main__":
    sys.exit(main())

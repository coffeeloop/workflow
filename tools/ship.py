#!/usr/bin/env python3
"""Ship a verified ticket to main by script, no model (T147).

Usage: ship.py T<nnn> [--root DIR] [--timeout S]
Order: gate -> changelog, version, ledger -> checks again -> gate -> done -> push -> PR -> resume note -> push
-> ci-wait -> merge -> main. Other tools run as `bin/wf <verb>`; gh and git get argument lists, never a shell.
Ends with one line: `SHIP T<nnn>: merged (PR #<n>)` | `SHIP T<nnn>: stopped <reason>`.
Exit 0 merged, 1 stopped, 2 unknown ticket or bad arguments. Safe to run again after a stop.
Every git/gh call is killed after WF_CMD_TIMEOUT seconds (default 300), so a hung network call stops the ship.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wflib as wf

WF = Path(__file__).resolve().parent.parent / "bin" / "wf"
PLUGIN_DIRS = (".claude-plugin/", "skills/", "agents/", "hooks/", "tools/", "bin/", "templates/")
OWNED = ("docs/backlog.md", "docs/STATUS.md", "docs/site", "docs/ledger.jsonl", "docs/RETRO.md", "CHANGELOG.md",
         ".claude-plugin/plugin.json", ".claude/github-project.json")
MARK = "<!-- BOARD:START -->"


class Stop(Exception):
    def __init__(self, reason, code=1):
        super().__init__(reason)
        self.reason, self.code = reason, code


def tid_arg(v):
    if not re.fullmatch(r"T\d+", v):
        raise argparse.ArgumentTypeError(f"bad ticket id: {v!r}")
    return v


def cmd_timeout():
    try:
        return max(1.0, float(os.environ.get("WF_CMD_TIMEOUT") or 300))
    except ValueError:
        return 300.0


def run(cmd, root, bounded=True):
    """Run a command. git/gh calls are bounded: a hang past WF_CMD_TIMEOUT becomes exit 124 `timed out`.
    Local `wf` verbs (test suites, ci-wait with its own --timeout) run unbounded."""
    limit = cmd_timeout() if bounded else None
    try:
        return subprocess.run(cmd, cwd=root, capture_output=True, text=True, check=False, timeout=limit)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, "", f"timed out after {limit:g}s")
    except OSError as e:
        return subprocess.CompletedProcess(cmd, 127, "", str(e))


def merged(root, pr):
    """True when GitHub reports the PR merged (a failed local cleanup after the merge is not a failed merge)."""
    r = run(["gh", "pr", "view", str(pr), "--json", "state"], root)
    try:
        return r.returncode == 0 and json.loads(r.stdout).get("state") == "MERGED"
    except (ValueError, AttributeError):
        return False


def wfv(root, *args):
    """Run `bin/wf <verb>`, print its lines -> exit code."""
    r = run([sys.executable, str(WF), *map(str, args)], root, bounded=False)
    for ln in (r.stdout + r.stderr).splitlines():
        print(ln)
    return r.returncode


def need(r, reason, what):
    """Stop with `reason` when a git/gh command failed; the first stderr line goes above the SHIP line."""
    if r.returncode:
        detail = (r.stderr.strip() or r.stdout.strip()).splitlines()
        print(f"REASON {what}: {detail[-1] if detail else 'failed'}")
        raise Stop(reason)
    return r.stdout


def dirty_paths(root):
    out = run(["git", "status", "--porcelain", "-z", "-uall"], root).stdout.split("\0")
    paths, i = [], 0
    while i < len(out):
        e = out[i]
        if len(e) > 3:
            paths.append(e[3:])
            if e[0] in "RC":
                i += 1
        i += 1
    return paths


def owned(path, tid):
    own = OWNED + (f"docs/logs/{tid}.md",)
    return path.startswith("docs/tickets/" + tid + "-") or any(path == o or path.startswith(o + "/") for o in own)


def commit(root, tid, msg, ticket):
    rels = [str(ticket.relative_to(root)), *OWNED, f"docs/logs/{tid}.md"]
    rels = [p for p in rels if (root / p).exists()]
    need(run(["git", "add", "-A", "--", *rels], root), "commit", "git add")
    if run(["git", "diff", "--cached", "--quiet", "--", *rels], root).returncode == 0:
        return
    need(run(["git", "commit", "-q", "-m", msg, "--", *rels], root), "commit", "git commit")


def first_sentence(body):
    goal = (wf.sections(body).get("goal") or "").strip().split("\n\n")[0]
    return re.split(r"(?<=[.!?])\s+", " ".join(goal.split()))[0]


def add_changelog(root, tid, sentence):
    f = root / "CHANGELOG.md"
    text = f.read_text() if f.exists() else "# Changelog\n"
    if re.search(rf"(?m)^- .*\b{tid}: ", text):
        return
    line = f"- {date.today().isoformat()} {tid}: {sentence}\n"
    lines = text.splitlines(keepends=True)
    at = next((i for i, ln in enumerate(lines) if ln.startswith("- ")), None)
    if at is None:
        lines += ["\n"] if lines and lines[-1].strip() else []
        lines.append(line)
    else:
        lines.insert(at, line)
    f.write_text("".join(lines))


VERSION = re.compile(r'("version"\s*:\s*")(\d+)\.(\d+)\.(\d+)(")')


def bump_version(root):
    f = root / ".claude-plugin" / "plugin.json"
    if not f.exists():
        return
    run(["git", "fetch", "-q", "origin", "main"], root)
    base = run(["git", "show", "origin/main:.claude-plugin/plugin.json"], root)
    m, bm = VERSION.search(f.read_text()), VERSION.search(base.stdout) if base.returncode == 0 else None
    if not (m and bm) or m.groups()[1:4] != bm.groups()[1:4]:
        return
    names = run(["git", "diff", "--name-only", "origin/main"], root).stdout.split()
    if any(n.startswith(PLUGIN_DIRS) for n in names):
        f.write_text(VERSION.sub(lambda x: f"{x[1]}{x[2]}.{x[3]}.{int(x[4]) + 1}{x[5]}", f.read_text(), count=1))


def check_gate(root, ticket):
    if wfv(root, "gate", ticket, "--root", root):
        raise Stop("gate")


def run_checks(root, tid, h):
    verbs = h.get("verbs") or {}
    names = list(h.get("gate_verbs") or [v for v in ("test", "e2e") if v in verbs])
    names += [v for v in ("lint",) if v in verbs and v not in names]
    for v in names:
        if wfv(root, "run-verb", v, "--ticket", tid, "--root", root):
            raise Stop(f"checks {v}")
    sm = h.get("smoke") or {}
    if sm.get("build") and sm.get("preview") and wfv(root, "smoke", "--ticket", tid, "--root", root):
        raise Stop("checks smoke")


def mark_done(root, tid, ticket):
    wf.set_field(ticket, "status", "done")
    if not wf.set_cell(root, tid, "status", "done"):
        print(f"WARN no backlog row for {tid}; status cell not updated")
    wfv(root, "render-status", root)


def issue_of(root, tid):
    d = wf.load_json(root / ".claude" / "github-project.json", {}) or {}
    return ((d.get("items") or {}).get(tid) or {}).get("issue")


def open_pr(root, tid, branch, sentence, body):
    r = run(["gh", "pr", "list", "--head", branch, "--state", "open", "--json", "number,url"], root)
    try:
        found = json.loads(r.stdout) if r.returncode == 0 else []
    except ValueError:
        found = []
    if found:
        return found[0]["number"], found[0]["url"]
    goal = (wf.sections(body).get("goal") or "").strip()
    res = [m.group(0).strip() for m in re.finditer(r"(?m)^\s*RESULT\s.*$", wf.sections(body).get("verify", ""))]
    text = goal + ("\n\n" + "\n".join(res) if res else "")
    if issue := issue_of(root, tid):
        text += f"\n\nCloses #{issue}"
    title = f"{tid}: {sentence}"[:200]
    url = need(run(["gh", "pr", "create", "--base", "main", "--head", branch, "--title", title, "--body", text],
                   root), "pr", "gh pr create").strip().splitlines()[-1]
    m = re.search(r"/pull/(\d+)", url)
    if not m:
        print(f"REASON gh pr create: no PR number in {url!r}")
        raise Stop("pr")
    return int(m.group(1)), url


def write_note(root, tid, sentence, url, body):
    f = root / "docs/STATUS.md"
    text = f.read_text() if f.exists() else ""
    if MARK not in text:
        print("WARN docs/STATUS.md has no board marker; resume note not written")
        return
    rounds = len(re.findall(r"(?m)^\s*fix round\b", body))
    _lines, rows = wf.table(root)
    brk = []
    for fid, src, _ in wf.findings(root):
        if src == tid:
            _, cells, cols = rows[fid]
            brk.append(f"- {fid}: {dict(zip(cols, cells)).get('goal', '')}")
    note = [f"{tid} shipped: {sentence}", f"PR: {url}", f"Fix rounds: {rounds}",
            "New backlog rows from the breaker:" + ("" if brk else " none"), *brk, "Next: /clear, then /ticket"]
    f.write_text("# Status\n\n" + "\n".join(note) + "\n\n" + MARK + text.split(MARK, 1)[1])


def ship(a, root, tid, ticket):
    meta, body = wf.read(ticket)
    status = meta.get("status", "")
    if status in ("draft", "stuck"):
        raise Stop(status)
    branch = wf.git_out(root, "branch", "--show-current")
    if not re.search(rf"(?<![A-Za-z0-9]){tid}(?!\d)", branch):
        raise Stop("not on ticket branch")
    if not wf.git_out(root, "remote", "get-url", "origin"):
        raise Stop("no origin")
    if not shutil.which("gh"):
        raise Stop("no gh")
    dirty = dirty_paths(root)
    if any(not p.startswith(("docs/", ".claude/")) for p in dirty):
        raise Stop("dirty tree")
    for p in dirty:
        if not owned(p, tid):
            print(f"WARN {p} is not part of this ship; left uncommitted")
    sentence = first_sentence(body)
    h = wf.harness(root)
    log = root / "CHANGELOG.md"
    if not (log.exists() and re.search(rf"(?m)^- .*\b{tid}: ", log.read_text())):
        check_gate(root, ticket)
    add_changelog(root, tid, sentence)
    bump_version(root)
    wfv(root, "ledger", root, "--ship")
    commit(root, tid, f"chore: {tid} changelog, version, ledger", ticket)
    run_checks(root, tid, h)
    check_gate(root, ticket)
    mark_done(root, tid, ticket)
    commit(root, tid, f"docs: {tid} done", ticket)
    push = ["git", "push", "-q", "-u", "origin", branch]
    need(run(push, root), "push", "git push")
    pr, url = open_pr(root, tid, branch, sentence, body)
    write_note(root, tid, sentence, url, ticket.read_text())
    commit(root, tid, f"docs: {tid} shipped note", ticket)
    need(run(push, root), "push", "git push")
    cmd = ["ci-wait", pr, "--sha", wf.git_out(root, "rev-parse", "HEAD"), "--root", root]
    if a.timeout:
        cmd += ["--timeout", a.timeout]
    code = wfv(root, *cmd)
    if code:
        raise Stop({1: "ci fail", 3: "ci timeout"}.get(code, "ci error"))
    r = run(["gh", "pr", "merge", str(pr), "--merge", "--delete-branch"], root)
    if r.returncode and merged(root, pr):
        print(f"WARN gh pr merge exited {r.returncode} after PR #{pr} merged: {(r.stderr.strip() or 'no message')}")
    else:
        need(r, "merge", "gh pr merge")
    for step in (["git", "switch", "main"], ["git", "pull", "--ff-only", "origin", "main"]):
        r = run(step, root)
        if r.returncode:
            print(f"REASON PR #{pr} is merged, but `{' '.join(step)}` failed: {r.stderr.strip()}")
            raise Stop("pull")
    return pr


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ticket", type=tid_arg)
    ap.add_argument("--root", default=".")
    ap.add_argument("--timeout")
    a = ap.parse_args(argv)
    tid, root = a.ticket, Path(a.root).resolve()
    try:
        files = sorted((root / "docs/tickets").glob(f"{tid}-*.md"))
        if not files:
            raise Stop("unknown ticket", 2)
        pr = ship(a, root, tid, files[0])
    except Stop as s:
        print(f"SHIP {tid}: stopped {s.reason}")
        return s.code
    print(f"SHIP {tid}: merged (PR #{pr})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

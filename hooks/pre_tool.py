#!/usr/bin/env python3
"""PreToolUse dispatcher: one process per tool call, strictest decision wins (deny > ask > allow).

Checks: guard_tests (P5), guard_stuck, guard_design, guard_actions (P13), guard_deps (P6), guard_ledger.
"""
import json
import os
import re
import shlex
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import wflib as wf

RANK = {"allow": 0, "ask": 1, "deny": 2}
WRITE_OP = re.compile(r"(>|\btee\b|\bsed\s+(-\w*\s+)*-i|\bperl\s+-\w*i|\brm\b|\bmv\b|\bcp\b|\btruncate\b|"
                      r"\bgit\s+(checkout|restore|rm|mv)\b|\bunlink\b)")
SPLIT = re.compile(r"\s*(?:&&|\|\||;|\||\n)\s*")


def parts(cmd):
    out = []
    for seg in SPLIT.split(cmd):
        try:
            out.append(shlex.split(seg))
        except ValueError:
            out.append(seg.split())
    return [p for p in out if p]


# ---------- P5: acceptance tests are read-only while their ticket is past `ready`
def guard_tests(inp, root):
    locked = wf.locked_tests(root)
    if not locked:
        return None
    ti = inp.get("tool_input", {})
    if inp.get("tool_name") == "Bash":
        cmd = ti.get("command", "")
        if not WRITE_OP.search(cmd):
            return None
        hit = next(((p, t) for p, t in locked.items() if p.rstrip("/") in cmd), None)
    else:
        rel = wf.rel_to(root, ti.get("file_path") or ti.get("notebook_path") or "")
        tid = rel and wf.is_under(rel, locked)
        hit = (rel, tid) if tid else None
    if hit:
        return ("deny", (f"{hit[0]} is an acceptance test for {hit[1]}, which is past `ready`; tests are read-only. "
                        f"If the test is wrong, add [CLARIFICATION NEEDED] to {hit[1]} and stop."))
    return None


# ---------- stuck tickets: only the user clears `status: stuck` (their edits don't pass through hooks)
def guard_stuck(inp, root):
    ti = inp.get("tool_input", {})
    rel = wf.rel_to(root, ti.get("file_path", "")) if inp.get("tool_name") in ("Edit", "Write", "MultiEdit") else None
    if not rel or not re.match(r"docs/tickets/T[^/]*\.md$", rel) or not (root / rel).exists():
        return None
    if wf.read(root / rel)[0].get("status") != "stuck":
        return None
    new = ti.get("content") or ti.get("new_string") or "".join(e.get("new_string", "") for e in ti.get("edits", []))
    old = ti.get("old_string") or "".join(e.get("old_string", "") for e in ti.get("edits", []))
    touches = "status:" in old or (ti.get("content") is not None and "status: stuck" not in new)
    return ("deny", "This ticket is `stuck`; only the user can change its status.") if touches else None


# ---------- P13: destructive or leaking actions
SECRET = re.compile(r"(^|/)\.env(\.(?!example|sample|template)[\w.-]+)?$")


def outside(root, cwd, target):
    if target in {"/", "~", "*", ".", ".."} or target.startswith(("~", "$")):
        return True
    p = (Path(cwd) / target).resolve()
    return p == root or root not in p.parents


def guard_actions(inp, root):
    ti = inp.get("tool_input", {})
    if inp.get("tool_name") == "Read":
        return ("ask", "Reading a secrets file.") if SECRET.search(ti.get("file_path", "")) else None
    cmd = ti.get("command", "")
    cwd = inp.get("cwd") or str(root)
    worst = None

    def bump(d, why):
        nonlocal worst
        if not worst or RANK[d] > RANK[worst[0]]:
            worst = (d, why)

    for a in parts(cmd):
        s = " ".join(a)
        recursive_rm = a[0] == "rm" and any(x.startswith("-") and "r" in x.lower() for x in a[1:])
        if recursive_rm and any(outside(root, cwd, t) for t in a[1:] if not t.startswith("-")):
            bump("deny", "Recursive rm reaches outside the project (or the project root itself).")
        if a[:2] == ["git", "push"]:
            if any(x in ("-f", "--force") or x.startswith(("--force-with-lease", "+")) for x in a[2:]):
                bump("deny", "Force-push is never allowed from an agent session.")
            refs = [x for x in a[2:] if not x.startswith("-")]
            branch = refs[-1].split(":")[-1] if len(refs) >= 2 else current_branch(cwd)
            if branch in ("main", "master"):
                bump("ask", f"Push to {branch}.")
        if re.match(r"git (reset --hard|clean -\w*f|branch -D|checkout -- \.|restore \.)", s):
            bump("ask", "Discards work irreversibly.")
        if re.search(r"\b(migrate|db:migrate|alembic upgrade|prisma migrate)\b|\b(DROP|TRUNCATE)\s+(TABLE|DATABASE)\b", s, re.IGNORECASE):
            bump("ask", "Database migration or destructive SQL.")
        if any(SECRET.search(x) for x in a[1:]):
            bump("ask", "Touches a secrets file.")
    if re.search(r"\b(curl|wget)\b[^|]*\|\s*(ba|z)?sh\b", cmd):
        bump("ask", "Pipes a download into a shell.")
    return worst


def current_branch(cwd):
    try:
        return subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], check=False, cwd=cwd, capture_output=True,
                              text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


# ---------- P6: every new package must exist, be justified in the ticket, and be approved
INSTALL = [  # (argv prefix, registry)
    (["npm", "install"], "npm"), (["npm", "i"], "npm"), (["npm", "add"], "npm"), (["pnpm", "add"], "npm"),
    (["yarn", "add"], "npm"), (["bun", "add"], "npm"), (["pip", "install"], "pypi"), (["pip3", "install"], "pypi"),
    (["uv", "add"], "pypi"), (["uv", "pip", "install"], "pypi"), (["poetry", "add"], "pypi"),
    (["cargo", "add"], "crates"), (["go", "get"], "go"),
]
VALUED = {"-r", "--requirement", "-c", "--constraint", "-e", "--editable", "--index-url", "-i", "--registry", "--group", "-G"}


def requested(argv):
    for prefix, reg in INSTALL:
        if argv[:len(prefix)] == prefix:
            pkgs, skip = [], False
            for x in argv[len(prefix):]:
                if skip:
                    skip = False
                elif x in VALUED:
                    skip = True
                elif not x.startswith("-") and not x.startswith((".", "/")) and "://" not in x:
                    pkgs.append(x)
            return reg, pkgs
    return None, []


def bare(name, reg):
    if reg == "npm":
        return re.sub(r"(?<!^)@.*$", "", name)
    if reg == "pypi":
        return re.split(r"[<>=!~\[;]", name)[0]
    return name.split("@")[0]


def lookup(name, reg):
    """-> None if missing, else short facts string. WF_REGISTRY_STUB (json file) replaces the network in tests."""
    stub = os.environ.get("WF_REGISTRY_STUB")
    if stub:
        return wf.load_json(stub, {}).get(f"{reg}:{name}")
    url = {"npm": f"https://registry.npmjs.org/{name}", "pypi": f"https://pypi.org/pypi/{name}/json",
           "crates": f"https://crates.io/api/v1/crates/{name}"}.get(reg)
    if not url:
        return "not checked (no registry lookup for this ecosystem)"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "workflow-plugin-dep-check"})
        with urllib.request.urlopen(req, timeout=4) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        return None if e.code == 404 else f"lookup failed (HTTP {e.code})"
    except (OSError, ValueError):
        return "lookup failed (offline?)"
    if reg == "npm":
        return f"created {d.get('time', {}).get('created', '?')[:10]}, {len(d.get('maintainers', []))} maintainers"
    if reg == "pypi":
        ups = [f[0]["upload_time"][:10] for f in d.get("releases", {}).values() if f]
        return f"first release {min(ups) if ups else '?'}, {len(d.get('releases', {}))} releases"
    c = d.get("crate", {})
    return f"created {c.get('created_at', '?')[:10]}, {c.get('downloads', '?')} downloads"


def guard_deps(inp, root):
    if inp.get("tool_name") != "Bash":
        return None
    asks = []
    t = wf.session_ticket(root, wf.actor(inp), inp.get("session_id"))
    deps = wf.sections(wf.read(t)[1]).get("dependencies", "") if t else ""
    gated = bool(t or wf.tickets(root))  # justification only required in workflow repos
    for a in parts(inp.get("tool_input", {}).get("command", "")):
        reg, pkgs = requested(a)
        for p in pkgs:
            name = bare(p, reg)
            facts = lookup(name, reg)
            if facts is None:
                return ("deny", f"`{name}` does not exist on {reg}. Possibly a hallucinated name; do not install a look-alike.")
            if gated and not re.search(rf"(^|[\s`*-]){re.escape(name)}\b", deps):
                return ("deny", (f"New dependency `{name}` has no line in the ticket's `## Dependencies`. "
                                f"Add `- {name}: <one-line reason; why existing deps don't cover it>` first."))
            asks.append(f"{name} ({reg}: {facts})")
    return ("ask", "New dependency: " + "; ".join(asks)) if asks else None


# ---------- design gate: no new backlog or epic until /design's mockup is recorded and approved in docs/design.md
PLAN_FILE = re.compile(r"docs/(backlog\.md|epics/E[^/\s]*\.md)")


def guard_design(inp, root):
    if not (root / "docs" / "tickets").exists():
        return None
    ti = inp.get("tool_input", {})
    if inp.get("tool_name") == "Bash":
        cmd = ti.get("command", "")
        targets = PLAN_FILE.findall(cmd) if WRITE_OP.search(cmd) else []
        targets = [f"docs/{t}" for t in targets]
    elif inp.get("tool_name") in ("Edit", "Write", "MultiEdit"):
        rel = wf.rel_to(root, ti.get("file_path", ""))
        targets = [rel] if rel and PLAN_FILE.fullmatch(rel) else []
    else:
        return None
    if not any(not (root / t).exists() for t in targets):
        return None
    design = root / "docs" / "design.md"
    if design.exists() and wf.read(design)[0].get("status") == "approved":
        return None
    return ("deny", ("No approved design yet. Run /design to mock up the front end, then /roadmap records it in "
                     "docs/design.md (`status: approved` after the user approves) before any backlog or epic is written."))


LEDGER_EVENT = {"guard_tests": "test_lock", "guard_stuck": "stuck_protect", "guard_actions": "action_deny",
                "guard_deps": "dep_deny", "guard_ledger": "ledger_missing", "guard_design": "design_missing"}
PUSH = re.compile(r"\bgit\s+push\b")


def guard_ledger(inp, root):
    """Backstop for /ship: a ticket branch can't be pushed until its ledger (docs/ledger.jsonl, docs/RETRO.md)
    is committed on it. Runs tools/ledger.py itself, so the agent only has to commit and push again."""
    if inp.get("tool_name") != "Bash" or not PUSH.search(inp.get("tool_input", {}).get("command", "")):
        return None
    if not (root / "docs" / "tickets").exists():
        return None
    def git(*a):
        return subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, check=False).stdout
    branch = git("rev-parse", "--abbrev-ref", "HEAD").strip()
    if branch in ("main", "master", "HEAD"):
        return None
    base = "origin/main" if git("rev-parse", "--verify", "-q", "origin/main").strip() else "main"
    if "docs/ledger.jsonl" in git("diff", "--name-only", f"{base}...HEAD").split():
        return None
    subprocess.run([sys.executable, str(Path(__file__).resolve().parent.parent / "tools" / "ledger.py"), str(root),
                    "--ship"], capture_output=True, timeout=15, check=False)
    return ("deny", ("The project ledger was not committed on this branch. tools/ledger.py just updated "
                    "docs/ledger.jsonl and docs/RETRO.md: commit them (`docs: ledger`), then push again."))


def main():
    inp = wf.hook_input()
    root = wf.project_root(inp)
    worst, by = None, None
    for check in (guard_tests, guard_stuck, guard_design, guard_actions, guard_deps, guard_ledger):
        r = check(inp, root)
        if r and (not worst or RANK[r[0]] > RANK[worst[0]]):
            worst, by = r, check.__name__
            if r[0] == "deny":
                break
    if worst:
        wf.log_event(root, inp, LEDGER_EVENT[by] if worst[0] == "deny" else "ask", worst[1])
        wf.pre_decision(*worst)


if __name__ == "__main__":
    main()

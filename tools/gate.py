#!/usr/bin/env python3
"""Done gate: a ticket may become `status: done` only with runtime evidence and no untriaged problems.

  gate.py docs/tickets/T006-x.md [--root DIR]
  gate.py --base REF [--root DIR]     CI: gate every ticket the PR marks done, on CI's `ci-<verb>.json` evidence;
                                      smoke is skipped (local gate only)
  gate.py --base REF --local          pre-push: same range, on the ticket's own `T<nnn>-<verb>.json` and smoke

Refuses (exit 1, one REASON line each) when:
  - the latest `## Verify` has no RESULT lines, or any that isn't pass;
  - a harness test verb (`gate_verbs`, default test + e2e) has no run_verb.py record for this ticket, or its
    latest record isn't `pass` (unmatched error lines count as failure), or code changed since that run;
  - `smoke:` is configured and the latest smoke run isn't a fresh pass; or the ticket added an app entry
    (index.html) and no `smoke:` is configured;
  - a line in `## Review` or the latest `## Verify` reports an error ("Worker failed to load", "console
    errors") and isn't marked `[accepted by user <date>]` -- errors are fixed, not parked;
  - a line there says to check/verify/confirm something, or NOT RUN / DENIED, and isn't triaged as
    `-> T<nnn>` (a row in docs/backlog.md) or accepted by the user;
  - frontmatter `ui: true`, harness `ui_review` isn't `off`, and the latest `## Verify` has no `LOOKED <date>`.
hooks/post_tool.py runs this when a ticket is set to `done` and reverts it on failure.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wflib as wf

# Observed errors, not code that handles them ("throws RangeError" is a description, "Uncaught RangeError" isn't).
PROSE_ERROR = re.compile(r"\bUncaught\b|failed to (load|fetch|resolve|compile)|\bpageerror\b|console\.error|"
                         r"(^|\s)\w*Error: |\bERR!|\bERR_[A-Z_]{3,}|Outdated Optimize Dep|internal server error|"
                         r"\b[45]\d\d (response|status|error)\b|script served as HTML|"
                         r"\b(console|runtime|browser|server|page|webserver) errors?\b|"
                         r"\berrors? (in|on|from) (the )?(log|console|output|webserver)\b", re.IGNORECASE)
CHECK = re.compile(r"\bcheck (that|the|whether|if|it)\b|\bverify (that|the|whether|it)\b|\bmake sure\b|"
                   r"\bconfirm (that|the|whether)\b|\bNOT RUN\b|\bDENIED\b|\bTODO\b|\bTBD\b|\btests? pass(es)?,? but\b",
                   re.IGNORECASE)
ACCEPTED = re.compile(r"\[accepted by user [^\]]+\]", re.IGNORECASE)
TRIAGED = re.compile(r"->\s*(T\d{3,})\b")
QUIET = re.compile(r"^\s*(RESULT \S+: pass|HELD\b|OUT\b|ALLOWED |RUN \S+: pass|SMOKE \S+: pass|SHOT |LOOKED |fix round|BREAK\b)")
APP_ENTRY = re.compile(r"(^|/)index\.html$")


def last_section(body, prefix):
    """Body of the last `## <prefix>...` section."""
    parts = re.split(r"^## ", body, flags=re.MULTILINE)
    hits = [p for p in parts[1:] if p.lower().startswith(prefix)]
    return hits[-1].split("\n", 1)[1] if hits and "\n" in hits[-1] else ""


def fresh(root, head):
    """No code change (outside docs/ and .claude/) since the commit the evidence ran at."""
    if not head:
        return False
    r = subprocess.run(["git", "diff", "--quiet", head, "--", ".", ":(exclude)docs", ":(exclude).claude"],
                       cwd=root, capture_output=True, check=False)
    if r.returncode != 0:
        return False
    u = subprocess.run(["git", "ls-files", "--others", "--exclude-standard", "--", ".", ":(exclude)docs", ":(exclude).claude"],
                       cwd=root, capture_output=True, text=True, check=False)
    return u.returncode == 0 and not u.stdout.strip()


def ci_drift(root):
    """REASON when ci.yml (or its vendored runner) isn't what ci_gen.py writes; a crash or timeout counts as drift."""
    tool = Path(wf.__file__).with_name("ci_gen.py")
    try:
        r = subprocess.run([sys.executable, str(tool), "--check", "--root", str(root)],
                           capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.SubprocessError) as e:
        return [f"ci.yml check failed to run ({type(e).__name__}); rerun python3 {tool}"]
    if r.returncode == 0:
        return []
    detail = "; ".join(ln.strip() for ln in r.stdout.splitlines() if ln.startswith(("CI ", "REASON "))) or "no output"
    return [f"ci.yml is not what ci_gen.py generates ({detail}); rerun python3 {tool}"]


def check(root, ticket, ci=False):
    meta, body = wf.read(ticket)
    tid = meta.get("id") or ticket.stem.split("-")[0]
    h = wf.harness(root)
    out = []
    verify = last_section(body, "verify")
    res = wf.RES.findall(verify)
    if not res:
        out.append("latest ## Verify has no RESULT lines")
    out += [f"RESULT {sid}: {r}" for sid, r in res if r.lower() != "pass"]


    verbs = h.get("verbs") or {}
    for v in h.get("gate_verbs") or [v for v in ("test", "e2e") if v in verbs]:
        rec = wf.load_json(wf.logs_dir(root) / (f"ci-{v}.json" if ci else f"{tid}-{v}.json"), None)
        if not rec:
            out.append(f"no evidence run for `{v}`: python3 <plugin>/tools/run_verb.py {v} --ticket {tid}")
        elif rec.get("result") != "pass":
            out.append(f"`{v}` latest run is {rec.get('result')}: " + "; ".join(rec.get("errors", [])[:3]))
        elif not fresh(root, rec.get("head")):
            out.append(f"`{v}` evidence is stale: code changed since it ran at {rec.get('head', '')[:7]}")
    sm = h.get("smoke") or {}
    if sm.get("build") and sm.get("preview"):
        rec = wf.load_json(wf.logs_dir(root) / f"{tid}-smoke.json", None)
        if ci:
            pass
        elif not rec:
            out.append(f"built site never smoked: python3 <plugin>/tools/smoke.py --ticket {tid}")
        elif rec.get("result") != "pass":
            out.append("smoke failed: " + "; ".join(rec.get("errors", [])[:3]))
        elif not fresh(root, rec.get("head")):
            out.append(f"smoke evidence is stale: code changed since it ran at {rec.get('head', '')[:7]}")
    elif (sha := wf.test_sha(body)) and any(
            APP_ENTRY.search(p) and "node_modules" not in p
            for p in (wf.git_out(root, "diff", "--name-only", "--diff-filter=A", sha) + "\n"
                      + wf.git_out(root, "ls-files", "--others", "--exclude-standard")).split()):
        out.append("this ticket adds an app entry (index.html) but the harness has no `smoke:`; configure it "
                   "so the built site gets loaded")

    if (root / ".github" / "workflows" / "ci.yml").exists():
        out += ci_drift(root)

    backlog = (root / "docs" / "backlog.md").read_text() if (root / "docs" / "backlog.md").exists() else ""
    for name, text in (("Review", wf.sections(body).get("review", "")), ("Verify", verify)):
        for ln in text.splitlines():
            if not ln.strip() or QUIET.match(ln) or ACCEPTED.search(ln):
                continue
            if PROSE_ERROR.search(ln):
                out.append(f"{name} reports an error; fix it (another round) or ask the user, who may mark it "
                           f"[accepted by user <date>]: {ln.strip()}")
            elif CHECK.search(ln):
                m = TRIAGED.search(ln)
                if not (m and re.search(rf"\b{m.group(1)}\b", backlog)):
                    out.append(f"{name} leaves something unchecked; resolve it, or add a backlog row and end the "
                               f"line with `-> T<nnn>`: {ln.strip()}")

    if str(meta.get("ui", "")).lower() in ("true", "yes") and str(h.get("ui_review", "ask")).lower() != "off" \
            and not re.search(r"^LOOKED \d{4}-\d\d-\d\d", verify, re.MULTILINE):
        out.append("ui ticket: show the user the smoke screenshot and record `LOOKED <date>` under ## Verify")
    return tid, out


def pull_first(root, ticket):
    """Pull this ticket's GitHub edits before it is read; a failed pull only prints a WARN, never changes the verdict."""
    try:
        tid = wf.read(ticket)[0].get("id") or ticket.stem.split("-")[0]
    except OSError:
        return
    tool = Path(wf.__file__).with_name("ghproject.py")
    try:
        r = subprocess.run([sys.executable, str(tool), str(root), "--pull", str(tid)],
                           capture_output=True, text=True, timeout=30, check=False)
        if r.stdout.strip():
            print(r.stdout.rstrip("\n"))
    except subprocess.TimeoutExpired:
        print("WARN pull: timed out, using the local copy")
    except (OSError, subprocess.SubprocessError):
        print("WARN pull: failed, using the local copy")


def newly_done(root, ref):
    """Ticket paths the range merge-base(ref, HEAD)..HEAD sets to `done` (not done at the merge-base); None if ref is unusable."""
    mb = wf.git_out(root, "merge-base", ref, "HEAD")
    if not mb:
        return None
    names = wf.git_out(root, "diff", "--name-only", "--no-renames", "--diff-filter=AM", f"{mb}..HEAD",
                       "--", "docs/tickets/").splitlines()
    hits = []
    for name in names:
        path = root / name
        if not re.fullmatch(r"T[^/]*\.md", path.name) or not path.is_file():
            continue
        if wf.read(path)[0].get("status") != "done":
            continue
        old = wf.git_out(root, "show", f"{mb}:{name}")
        m = wf.FM.match(old + "\n") if old else None
        if not (m and re.search(r"^status:\s*done\s*$", m.group(1), re.MULTILINE)):
            hits.append(path)
    return hits


def run_base(root, ref, local=False):
    """CI mode (ci-<verb>.json, smoke skipped) or, with local, the pre-push mode (T<nnn>-<verb>.json, smoke checked): -> exit code."""
    paths = newly_done(root, ref)
    if paths is None:
        print(f"REASON cannot find a merge-base between `{ref}` and HEAD (unknown ref or no common history)")
        return 2
    if not paths:
        print("GATE: none")
        return 0
    smoke = wf.harness(root).get("smoke") or {}
    code = 0
    for path in sorted(paths):
        tid, reasons = check(root, path, ci=not local)
        for r in reasons:
            print(f"REASON {r}")
        if not local and smoke.get("build") and smoke.get("preview"):
            print(f"SKIP {tid}: smoke (local gate only)")
        print(f"GATE {tid}: {'fail' if reasons else 'pass'}")
        code = code or (1 if reasons else 0)
    return code


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ticket", nargs="?")
    ap.add_argument("--base")
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    if a.local and not a.base:
        ap.error("--local needs --base REF")
    root = Path(a.root).resolve()
    if a.base:
        sys.exit(run_base(root, a.base, a.local))
    if not a.ticket:
        ap.error("a ticket path or --base REF is required")
    path = (root / a.ticket) if not Path(a.ticket).is_absolute() else Path(a.ticket)
    pull_first(root, path)
    tid, reasons = check(root, path)
    for r in reasons:
        print(f"REASON {r}")
    print(f"GATE {tid}: {'fail' if reasons else 'pass'}")
    sys.exit(1 if reasons else 0)


if __name__ == "__main__":
    main()

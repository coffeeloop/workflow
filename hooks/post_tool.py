#!/usr/bin/env python3
"""PostToolUse dispatcher.

track_ticket: remembers which ticket this session works on; gates `status: ready` (P8, P5).
loop_detect:  same failure 3x in one session or subagent -> [BLOCKED]; same fingerprint after a /ticket fix -> stuck + notify (P14).
"""
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import wflib as wf

LIMIT = 3
TESTISH = re.compile(r"\b(test|tests|pytest|jest|vitest|mocha|rspec|phpunit|tsc|eslint|ruff|mypy|pyright|"
                     r"go (test|build|vet)|cargo (test|build|check|clippy)|make|npm run|pnpm|yarn|bun|gradle|mvn|dotnet)\b")
FAIL = re.compile(r"\b(FAIL(ED)?|ERROR|[Ee]rror:?|Traceback|AssertionError|panic:|failed)\b")
OK_SUMMARY = re.compile(r"\b0 (failed|errors?)\b", re.IGNORECASE)


def block(reason):
    wf.emit({"decision": "block", "reason": reason})


def track_ticket(inp, root):
    rel = wf.rel_to(root, inp.get("tool_input", {}).get("file_path", ""))
    if not rel or not re.match(r"docs/tickets/T[^/]*\.md$", rel):
        return
    wf.remember_ticket(root, wf.actor(inp), rel)
    path = root / rel
    meta, body = wf.read(path)
    if meta.get("status") != "ready":
        return
    secs = wf.sections(body)
    problems = []
    if "- [ ]" in secs.get("assumptions", ""):
        problems.append("unapproved items in ## Assumptions")
    bv = secs.get("base validation", "")
    if not (wf.test_sha(body) or "NOT RUN" in bv):
        problems.append("no `TEST SHA:` in ## Base validation")
    if not wf.test_paths(body) and "NOT RUN" not in bv:
        problems.append("no `TESTS:` lines in ## Base validation")
    if problems:
        wf.set_field(path, "status", "draft")
        wf.log_event(root, inp, "reset", "; ".join(problems))
        block(f"{meta.get('id')} reset to draft: " + "; ".join(problems) + ". Fix these, then ask the user to approve.")


NOISE = re.compile(r"0x[0-9a-f]+|\d{4}-\d\d-\d\d[t ][\d:.]+|\d+(\.\d+)?\s*(ms|s|sec|seconds)\b")


def fingerprint(text):
    """Hash of the failure lines, minus timings/addresses/timestamps, so reruns of one failure match."""
    lines = {re.sub(r"\s+", " ", NOISE.sub("N", ln.lower())).strip()
             for ln in text.splitlines() if FAIL.search(ln) and not OK_SUMMARY.search(ln)}
    return hashlib.sha1("\n".join(sorted(lines)[:50]).encode()).hexdigest()[:10] if lines else None


def loop_detect(inp, root):
    cmd = inp.get("tool_input", {}).get("command", "")
    if not TESTISH.search(cmd):
        return
    resp = inp.get("tool_response", {})
    out = resp if isinstance(resp, str) else f"{resp.get('stdout', '')}\n{resp.get('stderr', '')}"
    fp = fingerprint(out)
    if not fp:
        return
    sid = wf.actor(inp)
    sf = wf.state_dir(root) / f"loop-{sid}.json"
    counts = wf.load_json(sf, {})
    counts[fp] = counts.get(fp, 0) + 1
    sf.write_text(json.dumps(counts))
    if counts[fp] < LIMIT:
        return
    t = wf.session_ticket(root, sid, inp.get("session_id"))
    if counts[fp] > LIMIT:
        block(f"Already blocked on failure fp={fp}. Stop working on it; summarize for the user.")
    if not t:
        block(f"Same failure {LIMIT} times (fp={fp}). Stop. Tell the user what fails, what you tried, and your best hypothesis.")
    meta, body = wf.read(t)
    tid = meta.get("id", t.stem)
    if fp in wf.BLOCKED.findall(body):
        wf.append_section(t, "Blocked", f"[BLOCKED] fp={fp} {wf.today()} SAME FAILURE AFTER /ticket FIX -> stuck")
        wf.set_field(t, "status", "stuck")
        wf.log_event(root, inp, "stuck", f"fp={fp}")
        wf.notify(f"{tid} is stuck: the same failure came back after a /ticket fix.")
        block(f"{tid} is now `status: stuck`: this failure (fp={fp}) already blocked it once and a /ticket fix did not "
              f"change it. Stop all work on {tid} and report it as stuck; it needs the user's decision.")
    wf.append_section(t, "Blocked", f"[BLOCKED] fp={fp} {wf.today()} ({LIMIT} identical failures in one run)")
    wf.log_event(root, inp, "blocked", f"fp={fp}")
    block(f"Same failure {LIMIT} times (fp={fp}); recorded [BLOCKED] in {t.name}. Stop. Under `## Blocked` add 3 lines: "
          f"what fails, what you tried, best hypothesis. Then stop and report BLOCKED; the fix goes through `/ticket {tid}`.")


def main():
    inp = wf.hook_input()
    root = wf.project_root(inp)
    if inp.get("tool_name") == "Bash":
        loop_detect(inp, root)
    else:
        track_ticket(inp, root)


if __name__ == "__main__":
    main()

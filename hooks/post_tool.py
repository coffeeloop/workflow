#!/usr/bin/env python3
"""PostToolUse dispatcher.

track_ticket: remembers which ticket this session works on; gates `status: ready` (P8, P5) and the move to
              `status: done` (tools/gate.py: runtime evidence, no untriaged errors).
loop_detect:  same failure 3x in one session or subagent -> [BLOCKED]; same fingerprint after a /ticket fix -> stuck + notify (P14).
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import wflib as wf

LIMIT = 3
TESTISH = re.compile(r"\b(test|tests|pytest|jest|vitest|mocha|rspec|phpunit|tsc|eslint|ruff|mypy|pyright|"
                     r"go (test|build|vet)|cargo (test|build|check|clippy)|make|npm run|pnpm|yarn|bun|gradle|mvn|dotnet)\b")
FAIL = re.compile(r"\b(FAIL(ED)?|ERROR|[Ee]rror:?|Traceback|AssertionError|panic:|failed)\b")
OK_SUMMARY = re.compile(r"\b0 (failed|errors?)\b", re.IGNORECASE)


PENDING = []  # lock-restore reasons, emitted ahead of any later block from the same call


def block(reason):
    wf.emit({"decision": "block", "reason": "\n".join([*PENDING, reason])})


def lock_entries(root):
    """-> ([(path_or_dir, sha, ticket_id)], [problem]) for every locked ticket (NOT RUN dry runs skipped)."""
    entries, problems = [], []
    for t in wf.tickets(root):
        meta, body = wf.read(t)
        if meta.get("status") not in wf.LOCKED or wf.dry_run(body):
            continue
        tid = meta.get("id", t.stem.split("-")[0])
        first = wf.test_sha(body)
        if not first or not wf.git_out(root, "rev-parse", "--verify", "-q", f"{first}^{{commit}}"):
            problems.append(f"{tid} is {meta.get('status')} but its TEST SHA ({first or 'none'}) is missing or unknown to git; "
                            "the acceptance tests cannot be checked. Stop and report it.")
            continue
        base = wf.test_baselines(body)
        entries += [(p, sha, tid) for p, sha in base.items()] if base else [("features/", first, tid)]
        if base and (fx := wf.harness(root).get("e2e_fixture")):
            entries.append((fx, first, tid))
    return entries, problems


def lock_restore(inp, root):
    """Restore changed/deleted locked acceptance tests from their own TEST SHA; return the block reason or None."""
    entries, msgs = lock_entries(root)
    by_sha = {}
    for path, sha, tid in entries:
        by_sha.setdefault(sha, {})[path] = tid
    for sha, paths in by_sha.items():
        diff = wf.git_out(root, "diff", "--name-only", "-z", sha, "--", *paths).split("\0")
        dirs = [p for p in paths if p.endswith("/")]
        untracked = wf.git_out(root, "ls-files", "-z", "--others", "--exclude-standard", "--", *dirs).split("\0") if dirs else []
        for rel in dict.fromkeys(f for f in diff + untracked if f):
            tid = wf.is_under(rel, paths)
            r = subprocess.run(["git", "show", f"{sha}:{rel}"], cwd=root, capture_output=True, check=False)
            if r.returncode != 0:  # not in the baseline: a new file; report, never delete
                msgs.append(f"{rel} is new inside the locked tests of {tid}; it is not part of the acceptance baseline.")
                continue
            dest = Path(root) / rel
            real_root = Path(root).resolve()
            try:
                real_parent = dest.parent.resolve()
            except (OSError, RuntimeError):  # symlink loop
                real_parent = None
            if real_parent is None or real_parent != real_root / Path(rel).parent:  # a symlinked component below the root
                why = ("its directory resolves outside the repo" if real_parent is not None and wf.rel_to(real_root, real_parent) is None
                       else "a directory on its path is a symlink")
                msgs.append(f"{rel} ({tid}) differs from {sha} and could not be restored: {why}")
                continue
            try:
                dest.unlink(missing_ok=True)  # fresh inode: writing through a symlink or hard link would hit another file
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(r.stdout)
            except OSError as e:
                msgs.append(f"{rel} ({tid}) differs from {sha} and could not be restored: {e}")
                continue
            msgs.append(f"{rel} is an acceptance test for {tid}, which is past ready; restored it from {sha}. "
                        f"Tests are read-only; if a test is wrong, add [CLARIFICATION NEEDED] to {tid} and stop.")
    if msgs:
        wf.log_event(root, inp, "test_lock", "; ".join(msgs))
        return "\n".join(msgs)
    return None


def track_ticket(inp, root):
    rel = wf.rel_to(root, inp.get("tool_input", {}).get("file_path", ""))
    if not rel or not re.match(r"docs/tickets/T[^/]*\.md$", rel):
        return
    wf.remember_ticket(root, wf.actor(inp), rel)
    path = root / rel
    meta, body = wf.read(path)
    wf.rotate_verify(path, meta.get("id") or path.name.split("-")[0], root)
    meta, body = wf.read(path)
    if meta.get("status") == "done":
        return gate_done(inp, root, rel, path, meta)
    if meta.get("status") != "ready":
        return
    secs = wf.sections(body)
    problems = []
    if re.search(r"^\s*[-*] \[ \]", secs.get("assumptions", ""), re.MULTILINE):
        problems.append("unticked `- [ ]` items in ## Assumptions")
    di = []
    if wf.harness(root).get("design_input") == "required" and (why := wf.design_input_problem(body)):
        di.append(f"## Design input is not valid ({why})")
    problems += di
    dry = wf.dry_run(body)
    if not (wf.test_sha(body) or dry):
        problems.append("no `TEST SHA:` in ## Base validation")
    if not wf.test_paths(body) and not dry:
        problems.append("no `TESTS:` lines in ## Base validation")
    h = wf.harness(root)
    if "e2e" in (h.get("verbs") or {}) and not h.get("e2e_fixture"):
        problems.append("the harness has an e2e verb but no `e2e_fixture` (console guard); run /init-project")
    problems += wf.e2e_problems(root, body)
    if not dry:
        problems += [f"TESTS path missing at its TEST SHA: {p}" for p in wf.missing_at_sha(root, body)]
    bad = [] if dry else wf.base_not_failing(body)
    if bad:
        problems.append("base validation does not show these scenarios failing: " + ", ".join(bad))
    if problems:
        wf.set_field(path, "status", "draft")
        wf.log_event(root, inp, "reset", "; ".join(problems))
        tail = (" Design input comes from the user: ask the user (one question at a time), record each answer"
                " as `(user <date>)` under ## Design input, then set ready again." if di
                else " Base-validation mismatch: stop and ask the user." if bad
                else " Fix these yourself (resolve and tick each assumption), then set ready again.")
        block(f"{meta.get('id')} reset to draft: " + "; ".join(problems) + "." + tail)


def gate_done(inp, root, rel, path, meta):
    """Only the edit that MOVES a ticket to done is gated (editing an already-done ticket isn't)."""
    before = re.search(r"^status:\s*(\S+)", wf.git_out(root, "show", f"HEAD:{rel}"), re.MULTILINE)
    if before and before.group(1) == "done":
        return
    r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent.parent / "bin" / "wf"), "gate", rel, "--root", str(root)],
                       capture_output=True, text=True, check=False)
    if r.returncode == 0:
        return
    prev = before.group(1) if before else "verifying"
    wf.set_field(path, "status", prev)
    reasons = [ln.removeprefix("REASON ") for ln in r.stdout.splitlines() if ln.startswith("REASON ")]
    wf.log_event(root, inp, "gate", "; ".join(reasons)[:300])
    block(f"{meta.get('id')} can't be done yet; status set back to {prev}. Done gate:\n- " + "\n- ".join(reasons))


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
        if reason := lock_restore(inp, root):
            PENDING.append(reason)
        loop_detect(inp, root)
        if PENDING:
            block(PENDING.pop())
    else:
        track_ticket(inp, root)


if __name__ == "__main__":
    main()

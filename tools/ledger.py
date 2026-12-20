#!/usr/bin/env python3
"""Build docs/ledger.jsonl and docs/RETRO.md from Claude Code's own session files. No model calls; stdlib only.

  ledger.py [root] [--ship]

Sources
  ~/.claude/projects/<encoded root>/<session>.jsonl              main sessions (per-message token usage)
  ~/.claude/projects/<encoded root>/<session>/subagents/agent-*.jsonl + .meta.json   subagent runs
  .claude/workflow-state/events.jsonl                            hook interventions (written by the hooks)
  .claude/workflow-state/steps.jsonl                             `wf run` step usage: host, model, tier, seconds, tokens
  docs/tickets/*.md                                              verify/break/fix-round evidence (--ship)

Ledger line kinds (one JSON object per line, `key` is unique; lines are recomputed while their transcript
exists and kept as-is after Claude Code deletes old transcripts):
  step      one `wf run` step on any host (host, model, tier, seconds, tokens when reported)
  run       tokens/calls for one (session or subagent, step, ticket)
  event     a hook intervention (deny, ask, blocked, stuck, reset)
  ship      per-ticket outcome at /ship: commit, diff vs budget, scenarios, fix rounds, breaks
  estimate  per-ticket "plain Claude" estimate: same calls replayed as one growing Opus session
  replay    a real sampled re-run by tools/replay.py (written there, kept here)
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wflib as wf

TID = re.compile(r"\bT\d{3,}\b")
CMD = re.compile(r"<command-name>/?([\w:-]+)</command-name>")
STEP_OF_AGENT = {"builder": "build", "verifier": "verify", "breaker": "break", "base-validator": "ticket",
                 "explore": "ticket"}
TOKENS = ("input", "output", "cache_write", "cache_read")
COMPACT_AT, COMPACT_TO = 800_000, 40_000  # plain-session estimate: auto-compact threshold and summary size


# ---------- sources
def transcripts_dir(root):
    if os.environ.get("WF_TRANSCRIPTS"):
        return Path(os.environ["WF_TRANSCRIPTS"])
    return Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(root))


def entries(path):
    try:
        with open(path) as f:
            for line in f:
                try:
                    yield json.loads(line)
                except ValueError:
                    continue
    except OSError:
        return


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def usage4(u):
    return {"input": u.get("input_tokens", 0), "output": u.get("output_tokens", 0),
            "cache_write": u.get("cache_creation_input_tokens", 0), "cache_read": u.get("cache_read_input_tokens", 0)}


def calls(path):
    """-> list of API calls (deduped by message id) with ts, model, branch, tokens, tool_uses, and the user
    command in force; plus the final assistant text."""
    seen, out, step, last_text = {}, [], None, ""
    for e in entries(path):
        msg = e.get("message") or {}
        if e.get("type") == "user" and (m := CMD.search(text_of(msg.get("content")))):
            step = m.group(1).split(":")[-1]
        if e.get("type") != "assistant" or not msg.get("usage"):
            continue
        uses = [b for b in msg.get("content") or [] if isinstance(b, dict) and b.get("type") == "tool_use"]
        tools = len(uses)
        if t := text_of(msg.get("content")).strip():
            last_text = t
        mid = msg.get("id") or e.get("uuid")
        if mid in seen:  # one API response is logged once per content block
            seen[mid]["tool_uses"] += tools
            continue
        c = {"ts": e.get("timestamp", ""), "model": msg.get("model", "?"), "branch": e.get("gitBranch", ""),
             "step": step, "tool_uses": tools, **usage4(msg["usage"])}
        seen[mid] = c
        out.append(c)
        for b in uses:  # a skill the model invokes (e.g. /ticket handing off to /build) starts a new step
            if b.get("name") == "Skill" and (sk := (b.get("input") or {}).get("skill")):
                step = sk.split(":")[-1]
    return out, last_text


def ticket_of(*texts):
    for t in texts:
        if t and (m := TID.search(t)):
            return m.group(0)
    return None


# ---------- records
def aggregate(key, base, cs, result=None, message=None):
    r = {"key": key, "kind": "run", **base, "ts": cs[0]["ts"], "end": cs[-1]["ts"],
         "model": max({c["model"] for c in cs}, key=lambda m: sum(c["output"] for c in cs if c["model"] == m)),
         "api_calls": len(cs), "tool_calls": sum(c["tool_uses"] for c in cs),
         "tokens": {k: sum(c[k] for c in cs) for k in TOKENS}}
    if result:
        r["result"], r["message"] = result, (message or "")[:200]
    return r


def agent_result(text):
    """First line of a builder/verifier/breaker reply -> (result, message)."""
    first = (text.strip().splitlines() or [""])[0]
    if m := re.match(r"(?:BUILD|VERIFY)\s+\S+:\s*(\w+)(.*)", first):
        return m.group(1).lower(), first
    if "BREAK " in text:
        return "break", " ".join(ln for ln in text.splitlines() if ln.startswith("BREAK"))
    if m := re.search(r"HELD\s+\d+", text):
        return "pass", m.group(0)
    return None, first


def scan(root):
    """-> (run records, per-ticket call lists for the estimate)."""
    d = transcripts_dir(root)
    runs, by_ticket = [], defaultdict(list)
    if not d.exists():
        return runs, by_ticket
    for main in sorted(d.glob("*.jsonl")):
        sid = main.stem
        cs, _ = calls(main)
        groups = defaultdict(list)
        for c in cs:
            t = ticket_of(c["branch"]) or "-"
            groups[(c["step"] or "chat", t)].append(c)
            by_ticket[t].append(dict(c, who="main"))
        for (step, t), g in groups.items():
            runs.append(aggregate(f"run:{sid}:main:{step}:{t}", {"session": sid, "agent": "main", "step": step,
                                                                  "ticket": t}, g))
        for meta in sorted((d / sid / "subagents").glob("*.meta.json")):
            m = wf.load_json(meta, {})
            aid = meta.name.removesuffix(".meta.json")
            cs, last = calls(meta.with_name(aid + ".jsonl"))
            if not cs:
                continue
            kind = (m.get("agentType") or "?").split(":")[-1]
            t = ticket_of(cs[0]["branch"], m.get("description")) or "-"
            res, msg = agent_result(last)
            if kind == "verifier" and res == "fail" and re.search(r"guard\S*.*\bFAIL\b|\bFAIL\b.*guard", last, re.IGNORECASE):
                msg = "guard: " + msg
            runs.append(aggregate(f"run:{sid}:{aid}", {"session": sid, "agent": kind, "agent_id": aid,
                                                        "step": STEP_OF_AGENT.get(kind, kind), "ticket": t,
                                                        "description": m.get("description", "")}, cs, res, msg))
            by_ticket[t].extend(dict(c, who=aid) for c in cs)
    return runs, by_ticket


def events(root):
    out = []
    for e in entries(wf.state_dir(root) / "events.jsonl"):
        h = hashlib.sha1(json.dumps(e, sort_keys=True).encode()).hexdigest()[:12]
        out.append({"key": f"event:{h}", "kind": "event", **e})
    return out


# ---------- prices and the plain-Claude estimate
def prices(root):
    table = wf.load_json(Path(__file__).resolve().parent / "prices.json", {}).get("models", {})
    table.update(wf.load_json(root / ".claude" / "prices.json", {}).get("models", {}))
    return table


def cost(tokens, model, table):
    pr = table.get(model) or next((v for k, v in table.items() if k in model), None)
    if not pr:
        return None
    return round(sum(tokens[k] * pr[k] for k in TOKENS) / 1e6, 4)


def estimate(ticket, cs, table, baseline_model="claude-opus-5-5"):
    """Replay the ticket's real calls as ONE plain session on one model: each call re-reads the whole growing
    context (from cache), writes only its new content, and the context compacts near the limit.
    New content of a call = its uncached input + cache writes; a subagent's first call drops the part that is
    its own system prompt (estimated as the smallest first-call context seen), since one session has one."""
    cs = sorted(cs, key=lambda c: c["ts"])
    firsts = {}
    for c in cs:
        firsts.setdefault(c["who"], c)
    base = min((c["input"] + c["cache_write"] + c["cache_read"] for c in firsts.values()), default=0)
    ctx, tot, compactions = 0, dict.fromkeys(TOKENS, 0), 0
    for c in cs:
        new = c["input"] + c["cache_write"]
        if firsts[c["who"]] is c:
            new = max(0, new + c["cache_read"] - (base if ctx else 0))
        tot["cache_read"] += ctx
        tot["cache_write"] += new
        tot["output"] += c["output"]
        ctx += new + c["output"]
        if ctx > COMPACT_AT:
            compactions += 1
            tot["output"] += COMPACT_TO  # the summary is generated
            ctx = COMPACT_TO
    return {"key": f"estimate:{ticket}", "kind": "estimate", "ticket": ticket, "ts": cs[-1]["ts"] if cs else "",
            "model": baseline_model, "api_calls": len(cs), "tokens": tot, "compactions": compactions,
            "cost_usd": cost(tot, baseline_model, table),
            "assumptions": f"same calls as one {baseline_model} session; cached context re-read each call; "
                           f"compact at {COMPACT_AT:,} to {COMPACT_TO:,}; same work done (no skipped testing, "
                           f"no extra rework)"}


# ---------- ship record
def git(root, *a):
    r = subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, check=False)
    return r.stdout.strip()


def ticket_record(path):
    """Evidence the ticket file holds: scenarios, fix rounds, breaks, clarifications, blocks, off-plan edits."""
    meta, body = wf.read(path)
    p = wf.parse(path)
    res = [r for _, r in p["scenarios"].values()]
    notes = wf.sections(body).get("build notes", "")
    off = re.search(r"off-plan edits:?(.*)", notes, re.IGNORECASE | re.DOTALL)
    return {"key": f"ticket:{p['id']}", "kind": "ticket", "ticket": p["id"], "ts": "", "status": meta.get("status"),
            "scenarios": {"pass": res.count("pass"), "total": len(res)},
            "fix_rounds": len(set(re.findall(r"fix round (\d+)", body, re.IGNORECASE))),
            "breaks": len(re.findall(r"\bBREAK\s+(?!none\b)\S", body)),
            "clarifications": body.count("[CLARIFICATION NEEDED]"), "blocked": len(wf.BLOCKED.findall(body)),
            "off_plan": bool(off and off.group(1).strip(" :-\n").lower() not in ("", "none"))}


def ship_record(root):
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")
    t = ticket_of(branch)
    tickets = [p for p in wf.tickets(root) if p.name.startswith(f"{t}-")] if t else []
    if not tickets:
        return None
    meta, body = wf.read(tickets[0])
    stat = git(root, "diff", "--shortstat", "origin/main...HEAD") or git(root, "diff", "--shortstat", "main...HEAD")
    nums = [int(x) for x in re.findall(r"(\d+) (?:files? changed|insertions?|deletions?)", stat)] + [0, 0, 0]
    budget = re.search(r"^budget:\s*(\d+)", body, re.MULTILINE)
    return {"key": f"ship:{t}", "kind": "ship", "ticket": t, "ts": wf.today(), "branch": branch,
            "commit": git(root, "rev-parse", "--short", "HEAD"), "status": meta.get("status"),
            "diff": {"files": nums[0], "added": nums[1], "removed": nums[2],
                     "budget": int(budget.group(1)) if budget else None}}


# ---------- merge, write, report
def write_ledger(root, fresh):
    f = root / "docs" / "ledger.jsonl"
    old = {r["key"]: r for r in entries(f)} if f.exists() else {}
    old.update({r["key"]: r for r in fresh})
    rows = sorted(old.values(), key=lambda r: (str(r.get("ts", "")), r["key"]))
    f.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    return rows


def fmt(n):
    return f"{n / 1e6:.2f}M" if n >= 1e6 else f"{n / 1e3:.0f}k" if n >= 1e3 else str(n)


def money(x):
    return "n/a" if x is None else f"${x:,.2f}"


CONTROL = [("test_lock", "Tried to edit a locked acceptance test"), ("guard_fail", "Test theater caught by guard_diff"),
           ("break", "Edge-case bugs caught by the breaker before merge"), ("blocked", "Loops stopped ([BLOCKED])"),
           ("stuck", "Tickets parked as stuck for you"), ("dep_deny", "Hallucinated or unjustified packages refused"),
           ("action_deny", "Destructive actions refused"), ("design_missing", "Roadmap held until a design was approved"), ("ask", "Risky actions held for your OK"),
           ("gate", "Done refused: missing runtime evidence or an untriaged error"),
           ("clarification", "Guesses avoided ([CLARIFICATION NEEDED])"), ("reset", "Tickets sent back to draft (unapproved)"),
           ("off_plan", "Tickets with edits outside ## Files")]


def instant(ts):
    """ISO timestamp (Z or offset) -> aware datetime; naive is read as UTC."""
    d = datetime.fromisoformat(ts)
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def report(root, rows, table, window=5):
    runs = [r for r in rows if r["kind"] == "run"]
    est = {r["ticket"]: r for r in rows if r["kind"] == "estimate"}
    ships = {r["ticket"]: r for r in rows if r["kind"] == "ship"}
    tix = {r["ticket"]: r for r in rows if r["kind"] == "ticket"}
    reps = [r for r in rows if r["kind"] == "replay"]
    evs = [r for r in rows if r["kind"] == "event"]
    for r in runs:
        r["_cost"] = cost(r["tokens"], r["model"], table)

    def total(rs):
        return {k: sum(r["tokens"][k] for r in rs) for k in TOKENS}

    def usd(rs):
        cs = [r["_cost"] for r in rs]
        return None if any(c is None for c in cs) else sum(cs)

    tickets = sorted({r["ticket"] for r in runs if r["ticket"] != "-"})
    L = ["# Retro", "", ("Generated by `tools/ledger.py` from Claude Code's session files and `docs/ledger.jsonl`. "
         "Do not edit by hand. Dollar figures are API-equivalent prices from `prices.json`, not a subscription bill."), ""]
    allr = total(runs)
    L += ["## Project totals", "", "| | Input | Output | Cache write | Cache read | API-equivalent |",
          "| --- | --- | --- | --- | --- | --- |",
          (f"| Actual, with workflow | {fmt(allr['input'])} | {fmt(allr['output'])} | {fmt(allr['cache_write'])} | "
          f"{fmt(allr['cache_read'])} | {money(usd(runs))} |")]
    shipped = [t for t in tickets if t in est]
    if shipped:
        a = usd([r for r in runs if r["ticket"] in shipped])
        e = sum(est[t]["cost_usd"] or 0 for t in shipped)
        et = {k: sum(est[t]["tokens"][k] for t in shipped) for k in TOKENS}
        L.append(f"| Estimated plain Claude, same work ({len(shipped)} tickets) | {fmt(et['input'])} | {fmt(et['output'])} | "
                 f"{fmt(et['cache_write'])} | {fmt(et['cache_read'])} | {money(e)} |")
        if a and e:
            tw = [r for r in runs if r["ticket"] in shipped]
            on_opus = sum(cost(r["tokens"], "claude-opus-5-5", table) or 0 for r in tw)
            L += ["", f"Estimate ratio (plain / workflow) on ticket work: **{e / a:.2f}x**.",
                  (f"- Model choice: the workflow's own tokens priced all at Opus would be {money(on_opus)} "
                  f"({on_opus / a:.2f}x). The rest of the gap is one ever-growing context re-read on every call."),
                  f"- Assumes {next(iter(est.values()))['assumptions']}.",
                  ("- Not counted: work plain Claude might skip (acceptance tests, verify, breaker) or redo (bugs found later). "
                  "A sampled `/retro` replay measures both on a real ticket.")]
    if reps:
        L += ["", "Sampled real re-runs (`/retro` replay):", "",
              "| Ticket | Plain Claude cost | Workflow cost | Ratio | Acceptance tests on plain result |",
              "| --- | --- | --- | --- | --- |"]
        for r in reps:
            w = usd([x for x in runs if x["ticket"] == r["ticket"]])
            ratio = f"{r['cost_usd'] / w:.2f}x" if w and r.get("cost_usd") else "n/a"
            L.append(f"| {r['ticket']} | {money(r.get('cost_usd'))} | {money(w)} | {ratio} | {r.get('tests', 'not run')} |")
    steps = defaultdict(list)
    for r in runs:
        steps[r["step"]].append(r)
    L += ["", "## Where the tokens went", "", "| Step | Runs | Output | Cache read | API-equivalent |", "| --- | --- | --- | --- | --- |"]
    for s, rs in sorted(steps.items(), key=lambda kv: -(usd(kv[1]) or 0)):
        t = total(rs)
        L.append(f"| {s} | {len(rs)} | {fmt(t['output'])} | {fmt(t['cache_read'])} | {money(usd(rs))} |")
    def count(evs, runs, tix):
        c = defaultdict(int)
        for e in evs:
            c[e.get("event")] += 1
        c["guard_fail"] += sum(1 for r in runs if r.get("message", "").startswith("guard: "))
        for s in tix:
            c["break"] += s["breaks"]
            c["clarification"] += s["clarifications"]
            c["off_plan"] += int(s["off_plan"])
            c["blocked"] += s["blocked"] if not any(e.get("event") == "blocked" and e.get("ticket") == s["ticket"] for e in evs) else 0
        return c

    counts = count(evs, runs, tix.values())
    # last N done tickets (with runs), by latest run end; window runs from their earliest run start to now
    by_t = defaultdict(list)
    for r in runs:
        by_t[r["ticket"]].append(r)
    done = sorted((t for t in by_t if t in tix and tix[t]["status"] == "done"),
                  key=lambda t: max(instant(r["end"]) for r in by_t[t]))
    last = done[-window:]
    enough = len(done) >= window
    if last:
        start = min(instant(r["ts"]) for t in last for r in by_t[t])
        def inwin(r):
            try:
                return instant(r["ts"]) >= start
            except (KeyError, TypeError, ValueError):  # missing/malformed ts: all-time only
                return False
        wc = count([e for e in evs if inwin(e)], [r for r in runs if inwin(r)], [tix[t] for t in last])
    else:
        wc = defaultdict(int)
    L += ["", "## Problems controlled", "", f"| Control | Count | Last {window} tickets |", "| --- | --- | --- |"]
    L += [f"| {label} | {counts[k]} | {wc[k]} |" for k, label in CONTROL]
    L += ["", "## Bugs caught", ""]
    fs = wf.findings(root)
    fixed = sum(1 for *_, s in fs if s == "done")
    dropped = sum(1 for *_, s in fs if s == "dropped")
    rounds = [k["fix_rounds"] for k in tix.values() if k["fix_rounds"]]
    L += [(f"- Breaker findings: {fixed} confirmed (fixed), {len(fs) - fixed - dropped} likely (open); "
           f"{dropped} merged or dropped not counted"),
          f"- Verify fix rounds: {sum(rounds)} (in {len(rounds)} tickets)",
          "Lower bound: counts only what the workflow recorded.", ""]
    shown = False
    for r in reps:
        fr = [v for v in (r.get("findings") or {}).values() if v != "not run"]
        if fr:
            shown = True
            L.append(f"- Replay {r['ticket']}: plain Claude missed {fr.count('missed')} of {len(fr)} fixed breaker findings")
    L += ["Caveat: replay gives plain Claude the workflow's scenarios, so it under-counts misses."] if shown else [
        "- No replay with findings yet (/retro replay)."]
    L += ["", "## Removal candidates", ""]
    if not enough:
        L.append(f"Not enough data ({len(done)} of {window} done tickets).")
    else:
        zero = [(k, label) for k, label in CONTROL if wc[k] == 0]
        if zero:
            L += ["Flag only: you decide whether to remove these.", ""]
            L += [f"- {label}: 0 fires in the last {window} tickets ({counts[k]} all-time)" for k, label in zero]
        else:
            L.append(f"None: every control fired in the last {window} tickets.")
    L += ["", "## Per ticket", "", "| Ticket | Runs | Fix rounds | Scenarios | Lines (+/-) vs budget | Workflow | Plain estimate |",
          "| --- | --- | --- | --- | --- | --- | --- |"]
    for t in tickets:
        rs = [r for r in runs if r["ticket"] == t]
        s, k = ships.get(t), tix.get(t)
        sc = f"{k['scenarios']['pass']}/{k['scenarios']['total']}" if k else "-"
        ln = f"+{s['diff']['added']}/-{s['diff']['removed']} vs {s['diff']['budget']}" if s else "-"
        L.append(f"| {t} | {len(rs)} | {k['fix_rounds'] if k else '-'} | {sc} | {ln} | {money(usd(rs))} | "
                 f"{money(est[t]['cost_usd']) if t in est else '-'} |")
    steps = [r for r in rows if r["kind"] == "step"]
    if steps:
        L += ["", "## Steps run by `wf run`", "",
              "| Ticket | Step | Host | Model | Tier | Seconds | Tokens in/out |", "| --- | --- | --- | --- | --- | --- | --- |"]
        for r in sorted(steps, key=lambda r: r["ts"]):
            tin = r.get("input_tokens")
            tok = f"{fmt(tin)}/{fmt(r.get('output_tokens', 0))}" if tin is not None else "-"
            L.append(f"| {r['ticket']} | {r['step']} | {r.get('host', '-')} | {r.get('model') or '-'} | "
                     f"{r.get('tier') or '-'} | {r.get('seconds', '-')} | {tok} |")
    (root / "docs" / "RETRO.md").write_text("\n".join(L) + "\n")


def positive_int(v):
    n = int(v) if re.fullmatch(r"[0-9]+", v) else 0
    if n < 1:
        raise argparse.ArgumentTypeError(f"--window must be a positive integer, got {v!r}")
    return n


def main():
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--ship", action="store_true")
    ap.add_argument("--window", type=positive_int, default=5, metavar="N")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    if not (root / "docs" / "tickets").exists():
        sys.exit("no docs/tickets; run /init-project")
    table = prices(root)
    runs, by_ticket = scan(root)
    fresh = runs + events(root) + list(entries(wf.state_dir(root) / "steps.jsonl"))
    fresh += [estimate(t, cs, table) for t, cs in by_ticket.items() if t != "-" and cs]
    fresh += [ticket_record(p) for p in wf.tickets(root)]
    if a.ship and (s := ship_record(root)):
        fresh.append(s)
    rows = write_ledger(root, fresh)
    report(root, rows, table, a.window)
    print(f"ledger: {len(rows)} lines -> docs/ledger.jsonl, docs/RETRO.md")


if __name__ == "__main__":
    main()

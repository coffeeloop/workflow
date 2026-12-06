"""Shared ticket parsing, state, and hook I/O for the workflow plugin. Stdlib only.

Ticket: docs/tickets/T*.md = frontmatter (id, epic, status, depends_on, risk) + `## Section` body.
The section layout lives in templates/ticket.md; this module is the only parser of it.
"""
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

STATUSES = ["draft", "ready", "building", "verifying", "done", "stuck"]
LOCKED = {"building", "verifying", "stuck"}  # acceptance tests are read-only in these
FM = re.compile(r"\A---\n(.*?)\n---\n?", re.DOTALL)
SC = re.compile(r"^\s*(?:#+\s*)?(?:Scenario:?|SCENARIO)\s+(?!(?i:outline)\b)([A-Za-z0-9_.@-]+)[:\s]*(.*)$")
RES = re.compile(r"^\s*(?:[-*]\s+)?RESULT\s+(\S+?):\s*(pass|fail|not run)(?![\w-])", re.IGNORECASE | re.MULTILINE)
TESTS = re.compile(r"^\s*TESTS?:\s*(.+)$", re.MULTILINE)
TEST_SHA = re.compile(r"^\s*TEST SHA:\s*([0-9a-f]{7,40})", re.MULTILINE | re.IGNORECASE)
DRY_RUN = re.compile(r"^[ \t]*BASE[ \t]+\S+:[ \t]*NOT RUN(?!\w)", re.MULTILINE | re.IGNORECASE)
BLOCKED = re.compile(r"\[BLOCKED\]\s+fp=([0-9a-f]+)")
MARKERS = ("[CLARIFICATION NEEDED]", "[BLOCKED]")


# ---------- tickets
def read(path):
    """-> (meta, body). Lists like `[a, b]` become python lists."""
    text = Path(path).read_text()
    meta, body = {}, text
    if m := FM.match(text):
        body = text[m.end():]
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                v = _strip_comment(v.strip())
                if v.startswith("["):
                    v = [x.strip() for x in v.strip("[]").split(",") if x.strip()]
                meta[k.strip()] = v
    return meta, body


FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)$")


def heading_mask(lines):
    """Per line: True if it is a `## ` heading outside a fenced code block (CommonMark fences; unclosed runs to EOF)."""
    return fence_scan(lines)[0]


def fence_scan(lines):
    """(heading mask, opening fence run still open at EOF or None); the one fence scan."""
    out, fence = [], None
    for ln in lines:
        ln = ln.rstrip("\r\n")
        m = FENCE.match(ln)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
                fence = None
            out.append(False)
        elif m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
            fence = m.group(1)
            out.append(False)
        else:
            out.append(ln.startswith("## "))
    return out, fence


def sections(body):
    """`## Name ...` -> {"name": text}. Name is the heading's first words, lowercased, before any date."""
    out, cur = {}, None
    lines = body.splitlines()
    for line, is_head in zip(lines, heading_mask(lines)):
        if is_head:
            cur = re.sub(r"\s+\d{4}-\d\d-\d\d.*$", "", line[3:]).strip().lower()
            out.setdefault(cur, "")
        elif cur:
            out[cur] += line + "\n"
    return out


def design_input_problem(body):
    """None when ## Design input is valid, else a short reason (A2). Fences and HTML comments are masked."""
    sec = sections(body).get("design input")
    if sec is None:
        return "missing"
    sec = re.sub(r"<!--.*?(-->|\Z)", "", sec, flags=re.DOTALL)
    items, fence = [], None
    for ln in sec.splitlines():
        m = FENCE.match(ln)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
                fence = None
        elif m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
            fence = m.group(1)
        elif re.match(r"\s*[-*] ", ln):
            items.append(ln)
    none = re.search(r"^DESIGN INPUT:\s*none\b(.*)$", sec, re.MULTILINE)
    if none:
        if items:
            return "`none` line plus items"
        return None if re.search(r"\(\s*[^)\s][^)]*\)", none.group(1)) else "`none` needs a reason"
    if not items:
        return "empty"
    if any(not re.search(r"\(user \d{4}-\d\d-\d\d\)", i) for i in items):
        return "an item lacks `(user YYYY-MM-DD)`"
    return None


def dry_run(body):
    """True when ## Base validation has a `BASE <sha>: NOT RUN` line (a real dry run)."""
    return bool(DRY_RUN.search(sections(body).get("base validation", "")))


def base_not_failing(body):
    """Scenario ids whose last RESULT in ## Base validation is not `fail` (or that have none)."""
    last = {m.group(1): m.group(2).lower() for m in RES.finditer(sections(body).get("base validation", ""))}
    ids = [m.group(1) for ln in sections(body).get("scenarios", "").splitlines() if (m := SC.match(ln))]
    return [i for i in dict.fromkeys(ids) if last.get(i) != "fail"]


def set_field(path, key, value):
    p = Path(path)
    text = p.read_text()
    m = FM.match(text)
    if not m:
        p.write_text(f"---\n{key}: {value}\n---\n{text}")
        return
    fm = m.group(1)
    if re.search(rf"^{re.escape(key)}:", fm, re.MULTILINE):
        fm = re.sub(rf"^{re.escape(key)}:.*$", lambda m: f"{key}: {value}{m.group(0)[len(_strip_comment(m.group(0))):]}", fm, flags=re.MULTILINE)
    else:
        fm += f"\n{key}: {value}"
    p.write_text(f"---\n{fm}\n---\n{text[m.end():]}")


VERIFY_HEAD = re.compile(r"## Verify(\s|$)")


def rotate_verify(path, tid, root):
    """Move every `## Verify...` section but the last from the ticket to docs/logs/<tid>.md (appended, oldest first)."""
    p = Path(path)
    lines = p.read_text().splitlines(keepends=True)
    spans, start = [], None
    full = lines + ["## end\n"]
    for i, (ln, is_head) in enumerate(zip(full, heading_mask(full))):
        if is_head:
            if start is not None:
                spans.append((start, i))
            start = i if VERIFY_HEAD.match(ln) else None
    if len(spans) < 2:
        return
    old = [("".join(lines[a:b]).rstrip("\n") + "\n\n") for a, b in spans[:-1]]
    log = Path(root) / "docs" / "logs" / f"{tid}.md"
    log.parent.mkdir(parents=True, exist_ok=True)
    prev = log.read_text() if log.exists() else f"# {tid} verify log\n\n"
    if not prev.endswith("\n\n"):
        prev = prev.rstrip("\n") + "\n\n"
    log.write_text(prev + "".join(old))
    drop = {i for a, b in spans[:-1] for i in range(a, b)}
    p.write_text("".join(ln for i, ln in enumerate(lines) if i not in drop))


def append_section(path, name, line):
    """Append `line` under `## name`, creating the section at the end if missing."""
    p = Path(path)
    lines = p.read_text().splitlines()
    head = f"## {name}"
    mask, fence = fence_scan(lines)
    at = [j for j, ln in enumerate(lines) if mask[j] and ln == head]
    if not at:
        close = f"\n{fence}" if fence else ""
        p.write_text("\n".join(lines).rstrip() + f"{close}\n\n{head}\n{line}\n")
        return
    i = at[0] + 1
    while i < len(lines) and not mask[i]:
        i += 1
    while i > 0 and not lines[i - 1].strip():
        i -= 1
    lines.insert(i, line)
    p.write_text("\n".join(lines) + "\n")


def tickets(root):
    d = Path(root) / "docs" / "tickets"
    return sorted(d.glob("T*.md")) if d.exists() else []


def parse(path):
    """Full parse for rendering: meta + scenarios with last RESULT + markers."""
    path = Path(path)
    meta, body = read(path)
    scen, res = {}, {}
    for line in body.splitlines():
        if r := RES.match(line):
            res[r.group(1)] = r.group(2).lower()
        elif s := SC.match(line):
            scen.setdefault(s.group(1), s.group(2).strip())
    meta.setdefault("id", path.stem.split("-")[0])
    meta["file"] = meta["title"] = path.stem
    meta["scenarios"] = {k: (t, res.get(k, "not run")) for k, t in scen.items()}
    meta["flag"] = any(mk in body for mk in MARKERS)
    return meta


def _split_paths(text):
    """Backtick-quoted spans are one path (spaces kept); elsewhere split on whitespace/commas.
    An unbalanced backtick has no quoting effect and is stripped."""
    out = []
    for i, part in enumerate(re.split(r"`([^`]*)`", text)):
        if i % 2:
            if part.strip():
                out.append(part.strip())
        else:
            out += [p for p in re.split(r"[,\s]+", part.replace("`", "")) if p]
    return out


def missing_at_sha(root, body):
    """TESTS paths that do not exist at their own baseline SHA (`git cat-file -e`)."""
    return [p for p, sha in test_baselines(body).items()
            if subprocess.run(["git", "cat-file", "-e", f"{sha}:{p}"], cwd=root, capture_output=True,
                              check=False).returncode]


def test_paths(body):
    """Acceptance test paths named by `TESTS:` lines in ## Base validation."""
    sec = sections(body).get("base validation", "")
    return [p for m in TESTS.finditer(sec) for p in _split_paths(m.group(1))]


def test_sha(body):
    m = TEST_SHA.search(sections(body).get("base validation", ""))
    return m.group(1) if m else None


def test_baselines(body):
    """-> {acceptance path: sha}. Each `TESTS:` line binds to the nearest `TEST SHA:` above it (before any: the
    first); a path listed under several SHAs takes the latest."""
    sec = sections(body).get("base validation", "")
    first = TEST_SHA.search(sec)
    out, sha = {}, first.group(1) if first else None
    for line in sec.splitlines():
        if m := TEST_SHA.match(line):
            sha = m.group(1)
        elif (m := TESTS.match(line)) and sha:
            out.update({p: sha for p in _split_paths(m.group(1))})
    return out


def locked_tests(root):
    """-> {path_or_dir: ticket_id} for every ticket in a LOCKED status.
    A locked ticket with no TESTS lines locks all of features/ (conservative fallback)."""
    out = {}
    for t in tickets(root):
        meta, body = read(t)
        if meta.get("status") not in LOCKED:
            continue
        tid = meta.get("id", t.stem.split("-")[0])
        for p in test_paths(body) or ["features/"]:
            out.setdefault(p, tid)
    if out and (fx := harness(root).get("e2e_fixture")):  # the console guard is locked whenever any tests are
        out.setdefault(fx, next(iter(out.values())))
    return out


def is_under(rel, locked):
    """rel matches a locked file or sits inside a locked dir (entries ending in /)."""
    for p, tid in locked.items():
        if rel == p.rstrip("/") or (p.endswith("/") and rel.startswith(p)):
            return tid
    return None


# ---------- per-session state (gitignored .claude/workflow-state/)
def state_dir(root):
    d = Path(root) / ".claude" / "workflow-state"
    d.mkdir(parents=True, exist_ok=True)
    return d


def actor(inp):
    """State key for a hook call: the subagent's id inside a subagent, else the session id.
    Builder/verifier agents in one pipeline session each get their own ticket mapping and failure counts."""
    return inp.get("agent_id") or inp.get("session_id", "")


def session_ticket(root, sid, fallback=None):
    """Ticket remembered for `sid`; else for `fallback` (the parent session of a subagent)."""
    for key in (sid, fallback):
        f = state_dir(root) / f"ticket-{key}" if key else None
        if f and f.exists():
            p = Path(root) / f.read_text().strip()
            if p.exists():
                return p
    return None


def remember_ticket(root, sid, rel):
    (state_dir(root) / f"ticket-{sid}").write_text(rel)


def log_event(root, inp, event, message):
    """Append a hook intervention to .claude/workflow-state/events.jsonl; tools/ledger.py moves it into the ledger."""
    try:
        t = session_ticket(root, actor(inp), inp.get("session_id"))
        rec = {"ts": datetime.now().astimezone().isoformat(timespec="seconds"), "event": event,
               "session": inp.get("session_id", ""), "agent_id": inp.get("agent_id"), "tool": inp.get("tool_name"),
               "ticket": read(t)[0].get("id", t.stem.split("-")[0]) if t else None, "message": message[:200]}
        with open(state_dir(root) / "events.jsonl", "a") as f:
            f.write(json.dumps(rec) + "\n")
    except OSError:
        pass


def load_json(f, default):
    try:
        return json.loads(Path(f).read_text())
    except (OSError, ValueError):
        return default


# ---------- hook I/O
def hook_input():
    try:
        return json.load(sys.stdin)
    except ValueError:
        return {}


def project_root(inp):
    import os
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or inp.get("cwd") or ".").resolve()


def rel_to(root, path):
    try:
        return str(Path(path).resolve().relative_to(root))
    except ValueError:
        return None


def emit(obj):
    print(json.dumps(obj))
    sys.exit(0)


def pre_decision(decision, reason):
    emit({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                 "permissionDecision": decision, "permissionDecisionReason": reason}})


def notify(msg, title="workflow"):
    """Best-effort desktop notification; never fails the hook. WF_NO_NOTIFY=1 disables (tests)."""
    import os
    if os.environ.get("WF_NO_NOTIFY"):
        return
    for cmd in (["osascript", "-e", f"display notification {json.dumps(msg)} with title {json.dumps(title)}"],
                ["notify-send", title, msg]):
        try:
            subprocess.run(cmd, check=False, timeout=3, capture_output=True)
            return
        except (OSError, subprocess.SubprocessError):
            continue


def today():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


# ---------- .claude/verify-harness.yaml (+ .local.yaml): a small YAML subset, enough for the harness
def _scalar(v):
    v = v.strip()
    if v in ("", "~", "null"):
        return None
    if v == "{}":
        return {}
    if v == "[]":
        return []
    if v.startswith("[") and v.endswith("]"):
        return [_scalar(x) for x in v[1:-1].split(",") if x.strip()]
    if len(v) > 1 and v[0] == v[-1] and v[0] in "'\"":
        return v[1:-1]
    if v in ("true", "false"):
        return v == "true"
    return int(v) if re.fullmatch(r"-?\d+", v) else v


def _closes(line, i):
    """True if the quote at line[i] can close a span: end of line, whitespace or one of `,]}:` follows."""
    return i + 1 >= len(line) or line[i + 1] in " \t,]}:"


def _strip_comment(line):
    """Drop a trailing `# comment`. A quote opens a span only at a token start and only if a closing quote follows on the line."""
    out, q = [], None
    for i, ch in enumerate(line):
        if q:
            q = None if ch == q and _closes(line, i) else q
        elif ch in "'\"" and (i == 0 or line[i - 1] in " \t[{,") and any(line[j] == ch and _closes(line, j) for j in range(i + 1, len(line))):
            q = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            break
        out.append(ch)
    return "".join(out).rstrip()


def parse_yaml(text):
    """Maps, `- ` lists (of scalars or maps), inline [] {} and quoted scalars. No anchors or multi-line strings."""
    lines = [(len(ln) - len(ln.lstrip()), ln.strip()) for ln in map(_strip_comment, text.splitlines()) if ln.strip()]

    def block(i, ind):
        if lines[i][1].startswith("- "):
            out = []
            while i < len(lines) and lines[i][0] == ind and lines[i][1].startswith("- "):
                item = lines[i][1][2:]
                if re.match(r"[\w.-]+:(\s|$)", item):  # list of maps: re-read the item as a map indented by 2
                    lines[i] = (ind + 2, item)
                    val, i = block(i, ind + 2)
                else:
                    val, i = _scalar(item), i + 1
                out.append(val)
            return out, i
        out = {}
        while i < len(lines) and lines[i][0] == ind:
            k, _, v = lines[i][1].partition(":")
            i += 1
            if v.strip():
                out[k.strip()] = _scalar(v)
            elif i < len(lines) and lines[i][0] > ind:
                out[k.strip()], i = block(i, lines[i][0])
            else:
                out[k.strip()] = None
        return out, i

    return block(0, lines[0][0])[0] if lines else {}


def harness(root):
    """verify-harness.yaml merged with .local.yaml (one level deep)."""
    out = {}
    for name in ("verify-harness.yaml", "verify-harness.local.yaml"):
        f = Path(root) / ".claude" / name
        try:
            d = parse_yaml(f.read_text()) or {}
        except OSError:
            continue
        for k, v in d.items():
            out[k] = {**out[k], **v} if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def console_allow(h):
    """-> [(regex, label)] from `console_allow: [{match, ticket, reason}]`."""
    out = []
    for a in h.get("console_allow") or []:
        if isinstance(a, dict) and a.get("match"):
            out.append((re.compile(str(a["match"])), f"{a.get('ticket', '?')}: {a.get('reason', '')}"))
    return out


# ---------- runtime evidence: error lines in logs, run records the done gate reads
ERROR_LINE = re.compile(
    r"\bUncaught\b|[Ff]ailed to (load|fetch|resolve|compile)|\bpageerror\b|console\.error|^CONSOLE |"
    r"\b(Type|Reference|Syntax|Range)Error\b|(^|\s)Error: |\bERR!|\bERR_[A-Z_]{3,}|Outdated Optimize Dep|"
    r"Internal [Ss]erver [Ee]rror|\b(GET|POST|PUT|DELETE) \S+ [45]\d\d\b|\bhttp [45]\d\d:|script served as HTML|"
    r"\[vite\].*\berror\b", re.MULTILINE)


def error_lines(text, allow=()):
    """-> (errors, allowed): error-looking lines, exact text; those matching a console_allow entry are split out."""
    errs, allowed = [], []
    for ln in text.splitlines():
        if ERROR_LINE.search(ln):
            hit = next((label for rx, label in allow if rx.search(ln)), None)
            (allowed if hit else errs).append(ln.strip()[:400] + (f"  [allowed: {hit}]" if hit else ""))
    return list(dict.fromkeys(errs)), list(dict.fromkeys(allowed))


def git_out(root, *args):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    return r.stdout.strip() if r.returncode == 0 else ""


def logs_dir(root):
    d = state_dir(root) / "logs"
    d.mkdir(exist_ok=True)
    return d


def write_run(root, ticket, verb, rec):
    """Record one evidence run (test verb or smoke) for the done gate, stamped with HEAD."""
    rec = {"ticket": ticket, "verb": verb, "head": git_out(root, "rev-parse", "HEAD"), "ts": today(), **rec}
    (logs_dir(root) / f"{ticket}-{verb}.json").write_text(json.dumps(rec, indent=1))
    return rec


def e2e_problems(root, body):
    """Acceptance e2e specs must take `test` from the console guard, not straight from @playwright/test."""
    if not harness(root).get("e2e_fixture"):
        return []
    out = []
    for p in test_paths(body):
        try:
            src = (Path(root) / p).read_text()
        except OSError:
            continue
        if re.search(r"import\s*\{[^}]*\btest\b[^}]*\}\s*from\s*['\"]@playwright/test['\"]", src):
            out.append(f"{p}: imports `test` from @playwright/test; import it from the console guard "
                       f"({harness(root)['e2e_fixture']}) so browser errors fail the test")
    return out


def port_busy(port):
    """Something listens on the port, over IPv4 or IPv6 (dev servers on macOS often bind only ::1)."""
    import socket
    for fam, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            with socket.socket(fam) as s:
                s.settimeout(0.3)
                if s.connect_ex((host, int(port))) == 0:
                    return True
        except OSError:
            continue
    return False


def busy_ports(h):
    """Harness `ports:` that already have a listener. Test runners that reuse an existing server (Playwright's
    reuseExistingServer) would test whatever stale build is there."""
    return [p for p in (h.get("ports") or []) if port_busy(p)]


CELL_SPLIT = re.compile(r"(?<!\\)\|")


def table(root):
    """-> (lines, {id: (line_index, cells, cols)}) keyed by header names; (None, None) when no backlog table."""
    f = root / "docs/backlog.md"
    lines = f.read_text(encoding="utf-8").splitlines() if f.is_file() else []
    rows, cols = {}, None
    for i, ln in enumerate(lines):
        if not ln.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in CELL_SPLIT.split(ln.strip())[1:-1]]
        if cells and cells[0].lower() == "id":
            cols = [c.lower().split(" (")[0] for c in cells]
        elif cols and re.match(r"^T\d{3,}$", cells[0] if cells else ""):
            rows[cells[0]] = (i, cells, cols)
    return (lines, rows) if rows else (None, None)


FROM = re.compile(r"\(from (T\d{3,})\)")


def findings(root):
    """Breaker findings in the backlog -> [(id, source ticket, lowercase status)]: rows whose goal has `(from T<nnn>)`."""
    _, rows = table(Path(root))
    out = []
    for tid, (_, cells, cols) in (rows or {}).items():
        d = dict(zip(cols, cells))
        if m := FROM.search(d.get("goal", "")):
            out.append((tid, m.group(1), d.get("status", "").lower()))
    return out

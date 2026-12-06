"""Ticket parsing: frontmatter, sections, scenarios, acceptance-test bindings. Stdlib only."""
import re
from pathlib import Path

from wfcore.yamlish import _strip_comment, harness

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

"""Backlog table and breaker findings. Stdlib only."""
import re
from pathlib import Path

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

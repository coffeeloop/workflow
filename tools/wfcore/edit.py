"""Ticket mutation: frontmatter fields and sections. Stdlib only."""
import re
from pathlib import Path

from wfcore.tables import CELL_SPLIT, table
from wfcore.ticket import FM, fence_scan, heading_mask
from wfcore.yamlish import _strip_comment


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


def set_cell(root, tid, col, value):
    """Rewrite one cell of a backlog row (header name `col`, lowercase) in docs/backlog.md -> False when no such row."""
    _lines, rows = table(Path(root))
    if not rows or tid not in rows or col not in rows[tid][2]:
        return False
    i, _, cols = rows[tid]
    f = Path(root) / "docs/backlog.md"
    text = f.read_text().splitlines(keepends=True)
    bare = text[i].rstrip("\r\n")
    parts = CELL_SPLIT.split(bare)
    parts[1 + cols.index(col)] = f" {value} "
    text[i] = "|".join(parts) + text[i][len(bare):]
    f.write_text("".join(text))
    return True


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

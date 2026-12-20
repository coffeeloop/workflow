#!/usr/bin/env python3
"""Turn an advisory finding (breaker, verifier note) into a backlog row, so it is recorded instead of blocking.

  backlog.py add <ticket> "<finding text>" [--root DIR]
      -> `BACKLOG T<nnn>: <text>` (exit 0). Same finding from the same ticket again -> the existing id, no new row.
      No table in docs/backlog.md -> `REASON no backlog table in docs/backlog.md` (exit 1); run /roadmap first.

      A text starting `BREAK ` needs `via <real caller|user command|builder|GitHub edit> <source>` (source: first token has a letter or digit), else REASON (exit 1), no row.

  backlog.py add --source "audit <date>" [--first] "<text>" [--root DIR]
      -> row goal ends `(audit <date>)`; --first inserts above the first planned row. Blank or `|` source -> REASON, exit 1.

  backlog.py review [--root DIR]
      -> one `ALIKE <ids>: <key>` line per shared source (`from T<id>`) or file path among planned rows, or `ALIKE none`.
  backlog.py merge <survivor> <id>... [--goal "<text>"] [--root DIR]
      -> marks each <id> `dropped` ("; merged into <survivor>"), optionally widens the survivor's goal. All ids must
      be planned, else `REASON <id>: <why>` (exit 1) and no write. Rows are never renumbered or reordered.

Row: `| T<nnn> | <slug> | <text> (from T<id>) | - | - | - | - | planned |`, inserted after the table's last row.
The id is one past the highest T<nnn> in the backlog and in docs/tickets/.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wflib as wf

TID = re.compile(r"\bT(\d{3,})\b")
VIA = re.compile(r"\bvia (?:real caller|user command|builder|GitHub edit)\s+\S*[^\W_]")
VIA_REASON = "REASON BREAK without via <real caller|user command|builder|GitHub edit> <source>: no backlog row"


def slug(text):
    words = re.findall(r"[a-z0-9]+", text.lower())[:4]
    return "-".join(words) or "finding"


def next_id(lines, rows, root, tid):
    """Next free number from the Id column, ticket file names and the source ticket; never from goal text."""
    ids = [re.match(r"^\|\s*T(\d+)", lines[i]).group(1) for i in rows]
    ids += [m.group(1) for p in (root / "docs/tickets").glob("T*.md") if (m := re.match(r"T(\d+)", p.name))]
    ids += TID.findall(tid)
    return max(int(n) for n in ids) + 1


def add(root, tid, text, source=None, first=False):
    f = root / "docs/backlog.md"
    lines = f.read_text(encoding="utf-8").splitlines() if f.is_file() else []
    rows = [i for i, ln in enumerate(lines) if re.match(r"^\|\s*T\d{3,}\s*\|", ln)]
    if not rows:
        return None, "REASON no backlog table in docs/backlog.md"
    text = " ".join(text.split())
    goal = f"{text.replace('|', chr(92) + '|')} ({source or f'from {tid}'})"
    for i in rows:
        if f"| {goal} |" in lines[i]:
            return re.match(r"^\|\s*(T\d+)", lines[i]).group(1), None
    nxt = next_id(lines, rows, root, tid)
    new = f"T{nxt:03d}"
    at = rows[-1] + 1
    if first:
        at = next((i for i in rows if lines[i].rstrip().rstrip("|").rsplit("|", 1)[-1].strip().lower() == "planned"), at)
    lines.insert(at, f"| {new} | {slug(text)} | {goal} | - | - | - | - | planned |")
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return new, None


KEY_PATH = re.compile(r"[\w./-]+\.(?:py|md|mjs|json|yaml|yml)\b")
KEY_FROM = re.compile(r"\(from (T\d{3,})\)")


def review(root):
    _, rows = wf.table(root)
    if rows is None:
        return None, "REASON no backlog table in docs/backlog.md"
    groups = {}
    for tid, (_, cells, cols) in rows.items():
        d = dict(zip(cols, cells))
        if d.get("status", "").lower() != "planned":
            continue
        goal = d.get("goal", "")
        keys = {f"from {m}" for m in KEY_FROM.findall(goal)} | set(KEY_PATH.findall(goal))
        for k in keys:
            groups.setdefault(k, []).append(tid)
    out = [f"ALIKE {' '.join(ids)}: {k}" for k, ids in sorted(groups.items()) if len(ids) > 1]
    return out or ["ALIKE none"], None


def merge(root, survivor, ids, goal):
    lines, rows = wf.table(root)
    if rows is None:
        return None, "REASON no backlog table in docs/backlog.md"
    ids = list(dict.fromkeys(ids))
    for tid in [survivor] + ids:
        if tid not in rows:
            return None, f"REASON {tid}: not in the backlog"
        _, cells, cols = rows[tid]
        if dict(zip(cols, cells)).get("status", "").lower() != "planned":
            return None, f"REASON {tid}: not planned"
    if survivor in ids:
        return None, f"REASON {survivor}: survivor is also in the merged list"
    goal = " ".join(goal.split()).replace("|", chr(92) + "|") if goal else None

    def put(tid, **vals):
        i, cells, cols = rows[tid]
        for k, v in vals.items():
            cells[cols.index(k)] = v
        lines[i] = "| " + " | ".join(cells) + " |"

    out = []
    for tid in ids:
        _, cells, cols = rows[tid]
        put(tid, status="dropped", goal=f"{cells[cols.index('goal')]}; merged into {survivor}")
        out.append(f"MERGED {tid} -> {survivor}")
    if goal:
        put(survivor, goal=goal)
        out.append(f"GOAL {survivor}: {goal.replace(chr(92) + '|', '|')}")
    (root / "docs/backlog.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("add", "review", "merge"))
    ap.add_argument("args", nargs="*")
    ap.add_argument("--goal")
    ap.add_argument("--source")
    ap.add_argument("--first", action="store_true")
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    if a.cmd in ("review", "merge"):
        if a.cmd == "review":
            out, err = review(root)
        elif len(a.args) < 2:
            ap.error("merge needs <survivor> <id>...")
        else:
            out, err = merge(root, a.args[0], a.args[1:], a.goal)
        if err:
            print(err)
            sys.exit(1)
        print("\n".join(out))
        return
    if a.source is not None:
        if len(a.args) != 1:
            ap.error("add --source needs <text> only")
        if not a.source.strip() or "|" in a.source:
            print("REASON source must be non-blank text without |")
            sys.exit(1)
        a.source = " ".join(a.source.split())
        a.text, tid = a.args[0], ""
    else:
        if len(a.args) != 2 or a.first:
            ap.error("add needs <ticket> <text>")
        a.ticket, a.text = a.args
        ticket = Path(a.ticket) if Path(a.ticket).is_absolute() else root / a.ticket
        tid = wf.parse(ticket)["id"]
        norm = " ".join(a.text.split())
        if norm.startswith("BREAK ") and not VIA.search(norm):
            print(VIA_REASON)
            sys.exit(1)
    new, err = add(root, tid, a.text, a.source, a.first)
    if err:
        print(err)
        sys.exit(1)
    print(f"BACKLOG {new}: {' '.join(a.text.split())}")


if __name__ == "__main__":
    main()

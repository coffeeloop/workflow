#!/usr/bin/env python3
"""Turn an advisory finding (breaker, verifier note) into a backlog row, so it is recorded instead of blocking.

  backlog.py add <ticket> "<finding text>" [--root DIR]
      -> `BACKLOG T<nnn>: <text>` (exit 0). Same finding from the same ticket again -> the existing id, no new row.
      No table in docs/backlog.md -> `REASON no backlog table in docs/backlog.md` (exit 1); run /roadmap first.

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


def slug(text):
    words = re.findall(r"[a-z0-9]+", text.lower())[:4]
    return "-".join(words) or "finding"


def add(root, tid, text):
    f = root / "docs/backlog.md"
    lines = f.read_text(encoding="utf-8").splitlines() if f.is_file() else []
    rows = [i for i, ln in enumerate(lines) if re.match(r"^\|\s*T\d{3,}\s*\|", ln)]
    if not rows:
        return None, "REASON no backlog table in docs/backlog.md"
    text = " ".join(text.split())
    goal = f"{text.replace('|', chr(92) + '|')} (from {tid})"
    for i in rows:
        if f"| {goal} |" in lines[i]:
            return re.match(r"^\|\s*(T\d+)", lines[i]).group(1), None
    names = " ".join(p.name for p in (root / "docs/tickets").glob("T*.md"))
    nxt = max(int(n) for n in TID.findall("\n".join(lines) + " " + names + " " + tid)) + 1
    new = f"T{nxt:03d}"
    lines.insert(rows[-1] + 1, f"| {new} | {slug(text)} | {goal} | - | - | - | - | planned |")
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return new, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("add",))
    ap.add_argument("ticket")
    ap.add_argument("text")
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    ticket = Path(a.ticket) if Path(a.ticket).is_absolute() else root / a.ticket
    tid = wf.parse(ticket)["id"]
    new, err = add(root, tid, a.text)
    if err:
        print(err)
        sys.exit(1)
    print(f"BACKLOG {new}: {' '.join(a.text.split())}")


if __name__ == "__main__":
    main()

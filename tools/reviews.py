#!/usr/bin/env python3
"""Review fan-out plumbing for /build: pick reviewers, merge their replies into one ranked list, gate on P1s.

  reviews.py select <ticket> --changed <files...> [--root DIR]
      -> `REVIEWERS <id>: breaker quality-reviewer` (or `none` when nothing changed)
  reviews.py merge <ticket> <dir> --expect <reviewers...> [--root DIR]
      <dir>/<agent>.txt = each agent's reply verbatim; <dir>/validations.txt = finding-validator replies.
      -> VALIDATE / FINDING / MISSING / MALFORMED lines, then `REVIEW <id>: pass|fail|validate`.
      Exit 0 pass, 1 fail, 2 P1s still need a validator.

Reply contract: reviewers send `FINDING P<1|2|3> <path>:<line> <text>` lines and end with
`REVIEWED <name>: <n> findings`. The breaker sends `BREAK ...` (confirmed P1), `OUT ...`, and ends with `HELD <n>`.
"""
import argparse
import fnmatch
import posixpath
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wflib as wf

# (name, `when` globs or None = always). Later tickets add one reviewer each.
REGISTRY = [("breaker", None), ("quality-reviewer", None)]
FINDING = re.compile(r"^FINDING P([123]) (\S+:\d+) (.*\S)\s*$")
DECOR = "-*>#`_ \t"
VERDICT = re.compile(r"^(CONFIRMED|REJECTED) (\S+:\d+)\b")


def norm_key(key):
    path, _, line = key.rpartition(":")
    return f"{posixpath.normpath(path)}:{int(line)}"


def select(changed):
    return [n for n, when in REGISTRY if changed and (when is None or any(
        fnmatch.fnmatch(f, g) for f in changed for g in when))]


def read_reply(path, name):
    """-> (findings [(prio, key, text)], breaks [text], malformed [line], done)."""
    findings, breaks, bad, done = [], [], [], False
    term = re.compile(r"^HELD (\d+)\b" if name == "breaker" else rf"^REVIEWED {re.escape(name)}: (\d+) findings?\b")
    claimed = None
    try:
        text = path.read_bytes().decode("utf-8-sig")
    except (UnicodeDecodeError, OSError):
        return findings, breaks, ["unreadable"], True
    for ln in text.splitlines():
        ln = ln.strip().lstrip("\ufeff")
        words = ln.strip(DECOR).split(None, 1)
        word = words[0].rstrip(":").lower() if words else ""
        if m := term.match(ln):
            done, claimed = True, int(m.group(1))
        elif word == "finding":
            m = FINDING.match(ln)
            findings.append((int(m.group(1)), norm_key(m.group(2)), m.group(3))) if m else bad.append(ln)
        elif word == "break":
            if name == "breaker" and (ln == "BREAK" or ln.startswith("BREAK ")):
                breaks.append(ln[5:].strip() or "(no detail)")
            else:
                bad.append(ln)
    if name != "breaker" and done and claimed != len(findings) + len(bad):
        bad.append(f"count: said {claimed}, found {len(findings) + len(bad)}")
    return findings, breaks, bad, done


def merge(tid, rdir, expect):
    out, failed = [], False
    found = {}  # key -> [(prio, reviewer, text)]
    for name in expect:
        f = Path(rdir) / f"{name}.txt"
        if not f.exists():
            out.append(f"MISSING {name}")
            failed = True
            continue
        findings, breaks, bad, done = read_reply(f, name)
        if not done:
            out.append(f"MISSING {name}")
            failed = True
        for ln in bad:
            out.append(f"MALFORMED {name}: {ln}")
            failed = True
        for prio, key, text in findings:
            found.setdefault(key, []).append((prio, name, text))
        for text in breaks:
            found.setdefault((len(found),), []).append((1, name, text))
    verdicts = {}
    vf = Path(rdir) / "validations.txt"
    for ln in vf.read_text(encoding="utf-8", errors="replace").splitlines() if vf.is_file() else []:
        if m := VERDICT.match(ln.strip()):
            k = norm_key(m.group(2))
            if verdicts.get(k) != "CONFIRMED":  # fail-safe: confirmed wins
                verdicts[k] = m.group(1)
    rows, pending = [], False
    for key, items in found.items():
        brk = isinstance(key, tuple)
        if not brk and verdicts.get(key) == "REJECTED":
            items = [i for i in items if i[0] != 1]
        elif not brk and any(i[0] == 1 for i in items) and verdicts.get(key) != "CONFIRMED":
            top = next(i for i in items if i[0] == 1)
            out.append(f"VALIDATE P1 {key} {top[2]}")
            pending = True
            continue
        if items:
            prio = min(i[0] for i in items)
            top = next(i for i in items if i[0] == prio)
            names = ", ".join(dict.fromkeys(i[1] for i in items))
            rows.append((prio, f"FINDING P{prio} {'' if brk else key + ' '}({names}) {top[2]}"))
    for prio, line in sorted(rows, key=lambda r: r[0]):
        out.append(line)
        failed = failed or prio == 1
    status = "fail" if failed else "validate" if pending else "pass"
    out.append(f"REVIEW {tid}: {status}")
    return out, {"pass": 0, "fail": 1, "validate": 2}[status]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("select", "merge"))
    ap.add_argument("ticket")
    ap.add_argument("dir", nargs="?")
    ap.add_argument("--changed", nargs="*", default=[])
    ap.add_argument("--expect", nargs="*", default=[])
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    ticket = Path(a.ticket) if Path(a.ticket).is_absolute() else root / a.ticket
    tid = wf.parse(ticket)["id"]
    if a.cmd == "select":
        print(f"REVIEWERS {tid}: {' '.join(select(a.changed)) or 'none'}")
        return
    lines, code = merge(tid, a.dir, a.expect)
    print("\n".join(lines))
    sys.exit(code)


if __name__ == "__main__":
    main()

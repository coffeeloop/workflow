#!/usr/bin/env python3
"""Measure a repo's code structure (any language, stdlib only) and write docs/AUDIT.md.

  audit.py <root>

Prints one `FINDING <metric> <file:line> <value>` line per breach: file-size (>400 lines), function-size
(>60 lines), duplicate (6-line windows), layer (imports breaking the ```layers block in docs/architecture.md),
check:<name> (harness `checks` scanners). Hotspots and test:src are informational.
Exit 0 = audit written, no FINDING; 1 = written with findings; 2 = `ERROR <reason>` on stderr, nothing written.
"""
import fnmatch
import re
import shlex
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wflib as wf

CODE_EXT = {"py", "js", "mjs", "cjs", "ts", "tsx", "jsx", "go", "rs", "java", "kt", "rb", "php", "c", "h",
            "cc", "cpp", "hpp", "cs", "swift", "scala", "sh"}
MAX_FILE, MAX_FUNC, WINDOW = 400, 60, 6
TEST_NAMES = ("test_*", "*_test.*", "*.test.*", "*.spec.*")
TEST_DIRS = {"test", "tests", "__tests__", "spec"}
FUNC = re.compile(r"^\s*(?:(?:async|export|pub|static|public|private|protected|default|final|unsafe|extern|const)"
                  r"\s+)*(?:def|function|func|fn)\s+\w+")
IMPORT_START = re.compile(r"^\s*(?:import|from|require|#include|use)\b")
LAYER_BLOCK = re.compile(r"```layers\n(.*?)```", re.DOTALL)
ROWS = ["files", "lines", "file-size", "function-size", "duplicate", "layer", "check failures", "test:src"]


def is_test(path):
    p = Path(path)
    return any(fnmatch.fnmatch(p.name, g) for g in TEST_NAMES) or bool(TEST_DIRS & set(p.parts[:-1]))


def indent(line):
    return len(line) - len(line.lstrip())


def function_sizes(lines):
    """-> [(def line no, length)] for every function start (indentation-based end)."""
    out = []
    for i, ln in enumerate(lines):
        if not FUNC.match(ln):
            continue
        base, last = indent(ln), i
        for j in range(i + 1, len(lines)):
            s = lines[j]
            if not s.strip():
                continue
            if indent(s) <= base:
                if indent(s) == base and s.lstrip()[0] in "})]":
                    last = j
                break
            last = j
        out.append((i + 1, last - i + 1))
    return out


def duplicates(texts):
    """-> [(path, line, first 'path:line')], each repeated window once at its later occurrence."""
    seen, out = {}, []
    for path in sorted(texts):
        ne = [(n + 1, ln.strip()) for n, ln in enumerate(texts[path].splitlines()) if ln.strip()]
        prev_first = None
        for k in range(len(ne) - WINDOW + 1):
            win = ne[k:k + WINDOW]
            key = tuple(s for _, s in win)
            if all(len(s) < 4 for s in key):
                prev_first = None
                continue
            first = seen.setdefault(key, (path, win[0][0]))
            if first == (path, win[0][0]):
                prev_first = None
            elif prev_first is None or prev_first[0] != first[0]:
                out.append((path, win[0][0], f"{first[0]}:{first[1]}"))
                prev_first = first
            else:
                prev_first = first
    return out


def layer_rules(root):
    try:
        text = (root / "docs" / "architecture.md").read_text()
    except OSError:
        return None
    m = LAYER_BLOCK.search(text)
    if not m:
        return None
    rules = []
    for ln in m.group(1).splitlines():
        if "->" in ln:
            left, right = ln.split("->", 1)
            rules.append((left.strip(), [g.strip() for g in right.split(",") if g.strip()]))
    return rules


def layer_findings(texts, rules):
    stems = {}
    for p in texts:
        stems.setdefault(Path(p).stem, []).append(p)
    out = []
    for path in sorted(texts):
        rule = next((r for r in rules if fnmatch.fnmatch(path, r[0])), None)
        if rule is None:
            continue
        for n, ln in enumerate(texts[path].splitlines(), 1):
            if not (IMPORT_START.match(ln) or "require(" in ln or "import(" in ln):
                continue
            for word in dict.fromkeys(re.findall(r"\w+", ln)):
                targets = [t for t in stems.get(word, []) if t != path]
                if targets and not any(fnmatch.fnmatch(t, g) for t in targets for g in rule[1]):
                    out.append((path, n, targets[0]))
    return out


def run_checks(root, checks, files):
    """-> [(name, status, exit, tail)] status in passed|failed|skipped."""
    out = []
    quoted = " ".join(shlex.quote(f) for f in files)
    for name, cmd in (checks if isinstance(checks, dict) else {}).items():
        if not isinstance(cmd, str) or not cmd.strip():
            out.append((name, "skipped", 0, ""))
            continue
        r = subprocess.run(cmd.replace("{files}", quoted), shell=True, cwd=root, capture_output=True,
                           text=True, check=False)
        tail = "\n".join((r.stdout + r.stderr).splitlines()[-20:])
        out.append((name, "passed" if r.returncode == 0 else "failed", r.returncode, tail))
    return out


def previous_metrics(path):
    prev = {}
    try:
        text = path.read_text()
    except OSError:
        return prev
    for ln in text.splitlines():
        if ln.lstrip().startswith("|"):
            cells = [c.strip() for c in wf.CELL_SPLIT.split(ln.strip())[1:-1]]
            if len(cells) >= 2:
                prev[cells[0]] = cells[1]
    return prev


def num(s):
    for t in (int, float):
        try:
            return t(s)
        except (TypeError, ValueError):
            pass
    return None


def change(now, before):
    a, b = num(now), num(before)
    if before is None:
        return "new"
    if a is None or b is None:
        return "n/a"
    d = a - b
    if d == 0:
        return "0"
    return f"{d:+d}" if isinstance(d, int) else f"{d:+.2f}"


def hotspots(root, sizes):
    log = wf.git_out(root, "-c", "core.quotepath=off", "log", "--format=", "--name-only")
    counts = Counter(f for f in log.splitlines() if f in sizes)
    top = sorted(((c * sizes[f], f, c) for f, c in counts.items()), key=lambda x: (-x[0], x[1]))[:10]
    return [f"- {f}: {score} ({c} commits x {sizes[f]} lines)" for score, f, c in top]


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: audit.py <root>")
    root = Path(sys.argv[1])
    if not root.is_dir():
        print(f"ERROR root not found: {root}", file=sys.stderr)
        sys.exit(2)
    root = root.resolve()
    if wf.git_out(root, "rev-parse", "--is-inside-work-tree") != "true":
        print(f"ERROR not a git work tree: {root}", file=sys.stderr)
        sys.exit(2)
    tracked = wf.git_out(root, "-c", "core.quotepath=off", "ls-files", "-z").split("\0")
    texts = {}
    for f in sorted(x for x in tracked if x and x.rsplit(".", 1)[-1] in CODE_EXT and "." in x):
        p = root / f
        if p.is_file():
            texts[f] = p.read_text(errors="replace")
    sizes = {f: len(t.splitlines()) for f, t in texts.items()}
    findings = [f"FINDING file-size {f}:1 {n}" for f, n in sizes.items() if n > MAX_FILE]
    findings += [f"FINDING function-size {f}:{ln} {n}" for f, t in texts.items()
                 for ln, n in function_sizes(t.splitlines()) if n > MAX_FUNC]
    findings += [f"FINDING duplicate {p}:{ln} {first}" for p, ln, first in duplicates(texts)]
    rules = layer_rules(root)
    layer = [] if rules is None else [f"FINDING layer {p}:{n} {t}" for p, n, t in layer_findings(texts, rules)]
    findings += layer
    src = [f for f in texts if not is_test(f)]
    checks = run_checks(root, wf.harness(root).get("checks"), src)
    findings += [f"FINDING check:{n} - exit {code}" for n, st, code, _ in checks if st == "failed"]

    by = Counter(x.split()[1] for x in findings)
    test_lines = sum(sizes[f] for f in texts if is_test(f))
    src_lines = sum(sizes[f] for f in src)
    values = {"files": len(texts), "lines": sum(sizes.values()), "file-size": by["file-size"],
              "function-size": by["function-size"], "duplicate": by["duplicate"],
              "layer": "not configured" if rules is None else len(layer),
              "check failures": sum(1 for c in checks if c[1] == "failed"),
              "test:src": f"{test_lines / src_lines:.2f}" if src_lines else "n/a"}
    md_path = root / "docs" / "AUDIT.md"
    prev = previous_metrics(md_path)
    md = ["# Audit", "", "## Metrics", "| Metric | Value | Change |", "|---|---|---|"]
    md += [f"| {k} | {values[k]} | {change(values[k], prev.get(k))} |" for k in ROWS]
    md += ["", "## Findings", *(findings or ["none"]), "", "## Hotspots",
           *(hotspots(root, {f: sizes[f] for f in src}) or ["none"]), "", "## Checks"]
    for name, st, code, tail in checks:
        md.append(f"- {name}: {st}" + (f" (exit {code})" if st == "failed" else ""))
        if st == "failed" and tail:
            md += ["  ```", *("  " + x for x in tail.splitlines()), "  ```"]
    if not checks:
        md.append("none configured")
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text("\n".join(md) + "\n")
    print("\n".join(findings))
    sys.exit(1 if findings else 0)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Diff guard for the verifier agent (/build pipeline): compares the working tree to the ticket's TEST SHA.

FAIL (exit 1) - test theater (P5): acceptance tests or features/ changed; assertions removed;
               skip/only markers added; tests deleted; the code under test mocked; the e2e console guard
               changed, or an acceptance spec bypasses it.
WARN          - scope (P3): files outside `## Files`, line budget exceeded.
Last line     - CHANGED: <non-test files>, for expanding {files} in harness checks.

Usage: guard_diff.py docs/tickets/T001-x.md [--root DIR]
       guard_diff.py --base REF [--root DIR]   CI: the full guard for every ticket base-validated in merge-base(REF, HEAD)..HEAD
"""
import argparse
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wflib as wf

IS_TEST = re.compile(r"(^|/)(tests?|__tests__|spec|features)/|(^|/)test_[^/]*$|_test\.\w+$|\.(test|spec)\.\w+$")
ASSERT = re.compile(r"\b(assert\w*|expect\s*\(|should\b|t\.(Error|Fatal|Fail)\w*|require\.\w+)|\.to(Be|Equal|Have|Throw|Match)\w*")
SKIP = re.compile(r"@pytest\.mark\.(skip|xfail)|pytest\.skip\(|\b(it|test|describe)\.(skip|only|todo)\b|"
                  r"\bx(it|describe|test)\s*\(|\bt\.Skip|@(Disabled|Ignore)\b|#\[ignore\]")
TESTDEF = re.compile(r"^\s*(async\s+)?(def test_\w+|func Test\w+|#\[test\]|@Test\b|(it|test)\s*\()")
MOCK = re.compile(r"(mock\.patch|\bpatch\(|jest\.mock\(|vi\.mock\(|sinon\.stub|monkeypatch\.setattr)\s*\(?\s*['\"]([^'\"]+)")
DEFAULT_BUDGET = 400


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout


def planned(body):
    sec = wf.sections(body).get("files", "")
    budget = int(m.group(1)) if (m := re.search(r"^budget:\s*(\d+)", sec, re.MULTILINE)) else DEFAULT_BUDGET
    files = [x.strip("`") for x in re.findall(r"^\s*-\s+(\S+)", sec, re.MULTILINE) if not x.endswith("...")]
    return files, budget


def from_main(root, ref, fork, base, p):
    """True when `p` is what main (`ref`) has and the ticket's TEST SHA did not itself change it since `fork`."""
    shown = subprocess.run(["git", "show", f"{ref}:{p}"], cwd=root, capture_output=True, check=False)
    f = root / p
    if shown.returncode:
        same = not f.exists()
    else:
        same = f.is_file() and f.read_bytes() == shown.stdout
    return same and not git(root, "diff", "--name-only", "--no-renames", fork, base, "--", p).strip()


def main_ref(root):
    for ref in ("origin/main", "main"):
        if subprocess.run(["git", "rev-parse", "--verify", "-q", f"{ref}^{{commit}}"], cwd=root,
                          capture_output=True, check=False).returncode == 0:
            return ref
    return None


def check(root, ticket, ref=None):
    """ref: the main to compare against (what was merged in from it is not the builder's change)."""
    _meta, body = wf.read(ticket)
    base = wf.test_sha(body)
    if not base:
        return [("FAIL", f"{ticket.name}: no `TEST SHA:` in ## Base validation")], []
    baselines = wf.test_baselines(body)
    for sha in dict.fromkeys([base, *baselines.values()]):
        try:
            git(root, "rev-parse", "--verify", "-q", f"{sha}^{{commit}}")
        except subprocess.CalledProcessError:
            return [("FAIL", f"{sha}: unknown TEST SHA")], []
    status = {}
    for line in git(root, "diff", "--name-status", "--no-renames", base).splitlines():
        st, path = line.split("\t", 1)
        status[path] = st[0]
    untracked = git(root, "ls-files", "--others", "--exclude-standard").splitlines()
    for p in untracked:
        status.setdefault(p, "A")
    for p in baselines:  # added after the first SHA, then deleted: absent from the diff above
        if p not in status and not (root / p).exists():
            status[p] = "D"
    acceptance = set(wf.test_paths(body))
    if ref and subprocess.run(["git", "merge-base", base, ref], cwd=root, capture_output=True, check=False).returncode == 0:
        fork = git(root, "merge-base", base, ref).strip()
        for p in [p for p in status if p not in acceptance and p not in baselines]:
            if from_main(root, ref, fork, base, p):
                del status[p]
    tests = {p for p in status if IS_TEST.search(p)}
    src = sorted(set(status) - tests)
    out = []

    own_changed = {}
    for sha in set(baselines.values()) - {base}:
        own_changed[sha] = set(git(root, "diff", "--name-only", "--no-renames", sha).splitlines())
    for p in sorted(tests):
        sha = baselines.get(p, base)
        own = p in baselines and sha != base  # own baseline: only a change since that SHA counts
        if own:
            hit = p in own_changed[sha] or (p in untracked and p not in git(root, "ls-tree", "-r", "--name-only", sha).splitlines())
        else:
            hit = p in acceptance or p.startswith("features/")
        if hit:
            out.append(("FAIL", f"{p}: acceptance test changed since {sha} (tests are read-only after base validation)"))
        elif status[p] == "D":
            out.append(("FAIL", f"{p}: test file deleted"))

    fixture = wf.harness(root).get("e2e_fixture")
    if fixture and fixture in status:
        out.append(("FAIL", (f"{fixture}: console guard changed since {base} (exceptions go in the harness "
                            "`console_allow` via /ticket, never in the guard)")))
    out += [("FAIL", msg) for msg in wf.e2e_problems(root, body)]

    stems = {Path(s).stem for s in src if Path(s).stem not in ("__init__", "index")}
    for p, (add, rem) in hunks(root, base, [t for t in tests if status[t] == "M" and t not in acceptance]).items():
        a = sum(bool(ASSERT.search(x)) for x in add)
        r = sum(bool(ASSERT.search(x)) for x in rem)
        if r > a:
            out.append(("FAIL", f"{p}: assertions removed ({r} removed, {a} added)"))
        if any(SKIP.search(x) for x in add):
            out.append(("FAIL", f"{p}: skip/only/xfail marker added"))
        if sum(bool(TESTDEF.search(x)) for x in rem) > sum(bool(TESTDEF.search(x)) for x in add):
            out.append(("FAIL", f"{p}: test cases removed"))
        for x in add:
            if (m := MOCK.search(x)) and any(s in re.split(r"[./:]", m.group(2)) for s in stems):
                out.append(("FAIL", f"{p}: mocks `{m.group(2)}`, which this ticket changed (mocking the code under test)"))

    files, budget = planned(body)
    for p in src:
        if files and not any(p == f or (f.endswith("/") and p.startswith(f)) for f in files) and not p.startswith("docs/"):
            out.append(("WARN", f"{p}: not in ## Files"))
    counted = [p for p in src if not p.startswith("docs/")]
    lines = 0
    for row in git(root, "diff", "--numstat", base, "--", *counted).splitlines() if counted else []:
        a, d, _ = row.split("\t", 2)
        lines += int(a) + int(d) if a != "-" else 0
    lines += sum(len((root / p).read_text(errors="ignore").splitlines()) for p in counted if p in untracked)
    if lines > budget:
        out.append(("WARN", f"{lines} changed lines in non-test files, budget {budget}"))
    return out, [p for p in src if not p.startswith("docs/") and status[p] != "D"]


def hunks(root, base, paths):
    res = defaultdict(lambda: ([], []))
    if not paths:
        return res
    cur = None
    for line in git(root, "diff", "-U0", base, "--", *paths).splitlines():
        if line.startswith("+++ "):
            cur = line[6:] if line.startswith("+++ b/") else None
        elif cur and line.startswith("+") and not line.startswith("+++"):
            res[cur][0].append(line[1:])
        elif cur and line.startswith("-") and not line.startswith("---"):
            res[cur][1].append(line[1:])
    return res


def is_ancestor(root, sha, rev):
    return subprocess.run(["git", "merge-base", "--is-ancestor", sha, rev], cwd=root, capture_output=True,
                          check=False).returncode == 0


def run_base(root, ref):
    """CI mode: -> (lines, fails, warns, exit code)."""
    try:
        mb = git(root, "merge-base", ref, "HEAD").strip()
        names = git(root, "diff", "--name-only", "--no-renames", "--diff-filter=AM", f"{mb}..HEAD",
                    "--", "docs/tickets/").splitlines()
    except (subprocess.CalledProcessError, OSError):
        return [f"REASON cannot find a merge-base between `{ref}` and HEAD (unknown ref or no common history)"], 0, 0, 2
    lines, fails, warns = [], 0, 0
    found = False
    for name in names:
        path = root / name
        if not re.fullmatch(r"T[^/]*\.md", path.name) or not path.is_file():
            continue
        found = True
        tid = path.name.split("-")[0].removesuffix(".md")
        meta, body = wf.read(path)
        shas = list(dict.fromkeys(x for x in [wf.test_sha(body), *wf.test_baselines(body).values()] if x))
        if not shas:
            if meta.get("status") in wf.LOCKED | {"done"} and not wf.dry_run(body):
                lines += [f"LOCK {tid}: fail", f"REASON status {meta.get('status')} but no `TEST SHA:` in ## Base validation"]
                fails += 1
            else:
                lines += [f"LOCK {tid}: skipped", "REASON no TEST SHA (not base-validated yet)"]
            continue
        if all(is_ancestor(root, x, mb) for x in shas):
            lines += [f"LOCK {tid}: skipped", "REASON tests locked before this PR (TEST SHA is in the base)"]
            continue
        findings, _ = check(root, path, mb)
        bad = [m for lvl, m in findings if lvl == "FAIL"]
        lines.append(f"LOCK {tid}: {'fail' if bad else 'ok'}")
        if bad:
            lines.append(f"REASON {len(bad)} guard failure(s) since the ticket's TEST SHA")
        lines += [f"{lvl} {m}" for lvl, m in findings]
        fails += len(bad)
        warns += len(findings) - len(bad)
    if not found:
        return ["LOCK: none"], 0, 0, 0
    return lines, fails, warns, 1 if fails else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ticket", nargs="?")
    ap.add_argument("--base")
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    if a.base:
        lines, fails, warns, code = run_base(root, a.base)
        print("\n".join(lines))
        if code != 2:
            print(f"GUARD: {fails} fail, {warns} warn")
        sys.exit(code)
    if not a.ticket:
        ap.error("a ticket path or --base REF is required")
    findings, changed = check(root, (root / a.ticket) if not Path(a.ticket).is_absolute() else Path(a.ticket),
                              main_ref(root))
    for level, msg in findings:
        print(f"{level} {msg}")
    fails = sum(lvl == "FAIL" for lvl, _ in findings)
    print(f"GUARD: {fails} fail, {len(findings) - fails} warn")
    print("CHANGED: " + " ".join(changed))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

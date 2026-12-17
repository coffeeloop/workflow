"""Shared fixture for the T126 tests (and the amended T054/T055/T085/T088): a temp repo with a bare `origin`,
a stub `gh` that only touches that origin, a fake `claude` that tells its role from stdin, and queued tickets
(each `ready` on its own `feat/` branch, rows `ticketed` on local main). Not a test module itself.

Every run goes through `bin/wf` of this clone with an isolated PATH: never the real gh or claude.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
WF = REPO / "bin" / "wf"

GH_STUB = r'''#!/usr/bin/env python3
import json, os, subprocess, sys
from pathlib import Path
st = Path(os.environ["FAKE_GH_STATE"])
a = sys.argv[1:]
with (st / "calls.log").open("a") as f:
    f.write(json.dumps({"args": a, "cwd": os.getcwd()}) + "\n")


def mode(name, default):
    p = st / name
    return p.read_text().strip() if p.exists() else default


origin = mode("origin", "")


def git(*x):
    return subprocess.run(["git", "--git-dir", origin, *x], capture_output=True, text=True)


def flag(name):
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else None


prs = json.loads((st / "prs.json").read_text()) if (st / "prs.json").exists() else {}


def save():
    (st / "prs.json").write_text(json.dumps(prs))


def find(ref):
    for p in prs.values():
        if str(p["number"]) == str(ref) or p["branch"] == ref:
            return p
    return None


def body(p):
    sha = git("rev-parse", "--verify", "-q", "refs/heads/" + p["branch"]).stdout.strip()
    return {"number": p["number"], "url": p["url"], "state": p["state"], "title": p["title"],
            "headRefName": p["branch"], "baseRefName": "main", "headRefOid": sha, "mergeable": "MERGEABLE"}


if a[:1] == ["auth"]:
    sys.exit(0)
if a[:2] == ["pr", "list"]:
    head = flag("--head")
    out = [body(p) for p in prs.values() if p["state"] == "OPEN" and head in (None, p["branch"])]
    print(json.dumps(out))
    sys.exit(0)
if a[:2] == ["pr", "view"]:
    p = find(a[2]) if len(a) > 2 and not a[2].startswith("-") else next(iter(prs.values()), None)
    if not p:
        sys.stderr.write("no pull requests found\n")
        sys.exit(1)
    print(json.dumps(body(p)))
    sys.exit(0)
if a[:2] == ["pr", "create"]:
    branch = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip()
    n = len(prs) + 7
    prs[str(n)] = {"number": n, "url": f"https://github.com/o/r/pull/{n}", "state": "OPEN",
                   "title": flag("--title") or "", "branch": branch}
    save()
    print(prs[str(n)]["url"])
    sys.exit(0)
if a[:2] == ["pr", "checks"]:
    bucket = mode("checks", "pass")
    print(json.dumps([{"name": "ci", "bucket": bucket, "link": "https://x/run/ci"}]))
    sys.exit({"pass": 0, "fail": 1, "pending": 8}[bucket])
if a[:2] == ["pr", "merge"]:
    p = find(a[2])
    sha = git("rev-parse", "--verify", "-q", "refs/heads/" + p["branch"]).stdout.strip()
    if git("merge-base", "--is-ancestor", "refs/heads/main", sha).returncode != 0:
        sys.stderr.write("not mergeable\n")
        sys.exit(1)
    git("update-ref", "refs/heads/main", sha)
    git("update-ref", "-d", "refs/heads/" + p["branch"])
    p["state"] = "MERGED"
    save()
    sys.exit(0)
sys.stderr.write("fake gh: unsupported " + " ".join(a) + "\n")
sys.exit(1)
'''

# Fake `claude`: role from stdin; behaviour per ticket and role from $FAKE_DIR/script.json
# ({tid: {role: [response, ...]}}, the last response repeats). The verifier runs the Guard and Run_verb commands
# it is given and leaves a `## Verify` section; the builder commits code and sets the ticket `verifying`.
FAKE_CLAUDE = r'''#!/usr/bin/env python3
import datetime, json, os, re, subprocess, sys
from pathlib import Path
fx = Path(os.environ["FAKE_DIR"])
stdin = sys.stdin.read()
role = ("builder" if "You receive a ticket path, the security checklist path" in stdin else
        "verifier" if "You did not build this" in stdin else
        "breaker" if "find inputs where the change is wrong" in stdin else "unknown")
m = re.search(r"^Ticket: (\S+)", stdin, re.MULTILINE)
ticket = Path(m.group(1)) if m else None
tid = ticket.name.split("-")[0] if ticket else "?"
cwd = Path.cwd()
branch = subprocess.run(["git", "branch", "--show-current"], capture_output=True, text=True).stdout.strip()
log = fx / "calls.log"
n = sum(1 for x in log.read_text().splitlines() if json.loads(x)["role"] == role and json.loads(x)["tid"] == tid) \
    if log.exists() else 0
src = sorted(p.name for p in (cwd / "src").glob("*.py")) if (cwd / "src").is_dir() else []
with log.open("a") as f:
    f.write(json.dumps({"role": role, "tid": tid, "stdin": stdin, "argv": sys.argv[1:], "branch": branch, "src": src,
                        "wf": os.environ.get("WF_AUTORUN")}) + "\n")
script = json.loads((fx / "script.json").read_text()) if (fx / "script.json").exists() else {}
seq = (script.get(tid) or {}).get(role) or [{}]
resp = seq[min(n, len(seq) - 1)]


def git(*g):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *g], cwd=cwd, capture_output=True,
                          text=True)


def set_status(word):
    t = ticket.read_text()
    ticket.write_text(re.sub(r"(?m)^status:.*$", f"status: {word}", t, count=1))


out = None
if role == "builder" and resp.get("work", True):
    (cwd / "src").mkdir(exist_ok=True)
    (cwd / "src" / f"{tid.lower()}.py").write_text(f'value = "{tid}"\n')
    set_status("verifying")
    git("add", "-A")
    git("commit", "--allow-empty", "-q", "-m", f"feat: {tid}")
    if resp.get("untracked"):
        (cwd / resp["untracked"]).write_text("left over\n")
    out = [f"BUILD {tid}: done"]
elif role == "verifier" and resp.get("work", True):
    guard = re.search(r"^Guard: (.*)$", stdin, re.MULTILINE).group(1)
    runv = re.search(r"^Run_verb: (.*)$", stdin, re.MULTILINE).group(1)
    g = subprocess.run(guard, shell=True, cwd=cwd, capture_output=True, text=True)
    r = subprocess.run(f"{runv} test --ticket {tid} --root {cwd}", shell=True, cwd=cwd, capture_output=True,
                       text=True)
    changed = next((x for x in g.stdout.splitlines() if x.startswith("CHANGED:")), "CHANGED:")
    fails = [x for x in g.stdout.splitlines() if x.startswith("FAIL ")]
    if resp.get("fail") or g.returncode or r.returncode:
        out = [f"VERIFY {tid}: fail", *(fails or [f"FAIL S1 failed (guard {g.returncode}, run-verb {r.returncode})"]),
               changed]
    else:
        set_status("verifying")
        with ticket.open("a") as f:
            f.write(f"\n## Verify {datetime.date.today().isoformat()}\nRESULT S1: pass\n")
        out = [f"VERIFY {tid}: pass", changed]
elif role == "breaker":
    out = ["HELD 1"]
for line in (resp["out"] if "out" in resp else out or []):
    print(line)
sys.exit(resp.get("exit", 0))
'''

BACKLOG_HEAD = ("# Backlog\n\n| Id | Slug | Goal (one line) | Epic | Depends on | Est. lines | Layers | Status |\n"
                "| --- | --- | --- | --- | --- | --- | --- | --- |\n")
STATUS_MD = "# Status\nold note\n\n<!-- BOARD:START -->\nold board\n<!-- BOARD:END -->\n"


def spec(tid, **kw):
    """One backlog row. row: status on main after queueing; ticket: status of its file on its branch (None: no
    ticket at all); branch: whether a feat/ branch exists."""
    d = {"id": tid, "slug": "x", "row": "ticketed", "ticket": "ready", "branch": True, "deps": [], "ui": False,
         "goal": f"Do {tid}. More text.", "conflict": False, "dep_row": None}
    d.update(kw)
    if d["row"] in ("done", "dropped") and "branch" not in kw:
        d["branch"] = False
    if d["row"] in ("planned", "done", "dropped") and "ticket" not in kw:
        d["ticket"] = "done" if d["row"] == "done" else None
    return d


def ticket_text(s, sha=None):
    deps = "[" + ", ".join(s["deps"]) + "]"
    base = ""
    if sha:
        base = (f"\n## Base validation\nTEST SHA: {sha}\nTESTS: features/test_{s['id']}_x.py\n"
                f"RESULT S1: fail   (base; expected: nothing yet)\n")
    return (f"---\nid: {s['id']}\nepic: E03\nstatus: {s['ticket']}\ndepends_on: {deps}\nui: "
            f"{'true' if s['ui'] else 'false'}\nrisk: []\n---\n## Goal\n{s['goal']}\n\n## Scenarios\n"
            f"Scenario: S1 It works\n  Given a\n  When b\n  Then c\n{base}")


def row_line(s, status):
    deps = " ".join(s["deps"]) or "-"
    return f"| {s['id']} | {s['slug']} | {s['goal']} | - | {deps} | 10 | tools | {status} |\n"


class World(unittest.TestCase):
    """setUp builds nothing; call `self.build(...)` with the tickets wanted."""

    def build(self, specs, harness="", origin=True, dup_rows=()):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "work"
        self.origin = self.tmp / "origin.git"
        self.state = self.tmp / "gh-state"
        self.stub = self.tmp / "stub"
        self.fakebin = self.tmp / "fakebin"
        self.fx = self.tmp / "fx"
        self.cwd = self.tmp / "cwd"
        for d in (self.root, self.state, self.stub, self.fakebin, self.fx, self.cwd):
            d.mkdir()
        (self.stub / "gh").write_text(GH_STUB)
        (self.stub / "gh").chmod(0o755)
        (self.fakebin / "claude").write_text(FAKE_CLAUDE)
        (self.fakebin / "claude").chmod(0o755)
        (self.state / "origin").write_text(str(self.origin))
        for name, exe in (("git", shutil.which("git")), ("python3", os.path.realpath(sys.executable))):
            (self.stub / name).symlink_to(exe)
        self.env = {"PATH": f"{self.fakebin}{os.pathsep}{self.stub}", "FAKE_GH_STATE": str(self.state),
                    "FAKE_DIR": str(self.fx), "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
                    "PYTHONDONTWRITEBYTECODE": "1", "HOME": str(self.tmp)}
        self.specs = specs
        if origin:
            subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.origin)], check=True, env=self.env)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@t")
        self.git("config", "user.name", "t")
        if origin:
            self.git("remote", "add", "origin", str(self.origin))
        self.write("README.md", "readme\n")
        self.write("src/app.py", "x = 1\n")
        self.write(".gitignore", ".claude/workflow-state/\n")
        self.write(".claude/verify-harness.yaml",
                   "verbs:\n  test: \"true\"\n  lint: \"true\"\ngate_verbs: [test]\n" + harness)
        self.write("CHANGELOG.md", "# Changelog\n\n- 2026-01-01 T001: old thing\n")
        self.write("docs/STATUS.md", STATUS_MD)
        rows = [row_line(s, "planned" if s["row"] == "ticketed" else s["row"]) for s in specs if not s.get("norow")]
        rows += [row_line(s, s["row"]) for s in dup_rows]
        self.write("docs/backlog.md", BACKLOG_HEAD + "".join(rows))
        for s in specs:
            if s["ticket"] == "done":
                self.write(f"docs/tickets/{s['id']}-{s['slug']}.md", ticket_text(s))
        self.git("add", "-A")
        self.git("commit", "-qm", "base")
        if origin:
            self.git("push", "-q", "-u", "origin", "main")
        for s in specs:
            if s["branch"] and s["ticket"] not in (None, "done"):
                self.branch_for(s)
        if any(s["conflict"] for s in specs):
            self.write("README.md", "main side\n")
            self.git("commit", "-qam", "main edits readme")
        # queue: only the status cell of each queued row changes, as a local commit on main
        text = (self.root / "docs/backlog.md").read_text()
        for s in specs:
            if s["row"] == "ticketed":
                text = text.replace(row_line(s, "planned"), row_line(s, "ticketed"), 1)
        self.write("docs/backlog.md", text)
        self.git("commit", "-qam", "docs: queue", check=False)
        self.queued_head = self.git("rev-parse", "HEAD").stdout.strip()
        return self

    def branch_for(self, s):
        name = f"{s['id']}-{s['slug']}"
        self.git("switch", "-q", "-c", f"feat/{name}", "main")
        self.write(f"features/test_{s['id']}_x.py", f"import unittest\n\n\nclass T(unittest.TestCase):\n"
                   f"    def test_{s['id'].lower()}(self):\n        self.fail('not built')\n")
        self.git("add", "-A")
        self.git("commit", "-qm", f"test: {s['id']} acceptance tests")
        sha = self.git("rev-parse", "HEAD").stdout.strip()
        self.write(f"docs/tickets/{name}.md", ticket_text(s, sha))
        if s["conflict"]:
            self.write("README.md", "branch side\n")
        self.git("add", "-A")
        self.git("commit", "-qm", f"docs: ticket {s['id']}")
        self.git("switch", "-q", "main")

    # ---- helpers
    def git(self, *a, check=True, root=None):
        return subprocess.run(["git", *a], cwd=root or self.root, capture_output=True, text=True, check=check,
                              env=self.env)

    def write(self, rel, text, root=None):
        p = (root or self.root) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def script(self, tid, role, *responses):
        path = self.fx / "script.json"
        data = json.loads(path.read_text()) if path.exists() else {}
        data.setdefault(tid, {})[role] = list(responses)
        path.write_text(json.dumps(data))

    def set_gh(self, name, value):
        (self.state / name).write_text(value)

    def gh_calls(self):
        f = self.state / "calls.log"
        return [json.loads(ln)["args"] for ln in f.read_text().splitlines()] if f.exists() else []

    def calls(self):
        f = self.fx / "calls.log"
        return [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []

    def started(self):
        """Ticket ids any agent ran for, in order of first call."""
        return list(dict.fromkeys(c["tid"] for c in self.calls()))

    def origin_git(self, *a):
        return subprocess.run(["git", "--git-dir", str(self.origin), *a], capture_output=True, text=True,
                              check=False, env=self.env)

    def on_origin(self, path):
        r = self.origin_git("show", f"refs/heads/main:{path}")
        return r.stdout if r.returncode == 0 else None

    def autorun(self, *args, env=None, root=None):
        return subprocess.run([sys.executable, str(WF), "autorun", str(root or self.root), *args], cwd=self.cwd,
                              capture_output=True, text=True, check=False, env=env or self.env, timeout=240,
                              stdin=subprocess.DEVNULL)

    def env_without_claude(self):
        return {**self.env, "PATH": str(self.stub)}

    @staticmethod
    def lines(r):
        return [x.rstrip() for x in r.stdout.splitlines() if x.strip()]

    def assertEnds(self, r, last, code):
        self.assertEqual(self.lines(r)[-1] if self.lines(r) else "", last, r.stdout + r.stderr)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def assertCleanMain(self):
        self.assertEqual(self.git("branch", "--show-current").stdout.strip(), "main")
        self.assertEqual(self.git("status", "--porcelain").stdout, "")

    def row_status(self, tid, ref="main"):
        text = self.git("show", f"{ref}:docs/backlog.md").stdout
        line = next(x for x in text.splitlines() if x.startswith(f"| {tid} "))
        return line.rstrip().rstrip("|").rsplit("|", 1)[1].strip()

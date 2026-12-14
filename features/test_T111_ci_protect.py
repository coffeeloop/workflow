"""T111 S1-S8: tools/ci_protect.py checks and applies required-`ci` protection on main."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "tools" / "ci_protect.py"
SKILL = REPO / "skills" / "init-project" / "SKILL.md"
FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
a = sys.argv[1:]
is_put = "PUT" in a
stdin = "" if sys.stdin.isatty() else sys.stdin.read()
with Path(os.environ["FAKE_GH_LOG"]).open("a") as f:
    f.write(json.dumps({"args": a, "stdin": stdin}) + "\n")
kind = "put" if is_put else "get"
seqfile = Path(os.environ["FAKE_GH_DIR"]) / (kind + ".json")
if not seqfile.exists():
    sys.stderr.write("fake gh: no sequence for " + kind + "\n")
    sys.exit(1)
seq = json.loads(seqfile.read_text())
cnt = Path(os.environ["FAKE_GH_DIR"]) / (kind + ".count")
n = int(cnt.read_text()) if cnt.exists() else 0
cnt.write_text(str(n + 1))
r = seq[min(n, len(seq) - 1)]
sys.stdout.write(r.get("out", ""))
sys.stderr.write(r.get("err", ""))
sys.exit(r.get("code", 0))
'''

NOT_FOUND = {"out": "", "err": 'gh: Branch not protected (HTTP 404)\n', "code": 1}
PLAN = {"out": "", "code": 1,
        "err": "gh: Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 403)\n"}


def prot(contexts=("ci",), admins=True, strict=False, **extra):
    d = {"required_status_checks": {"strict": strict, "contexts": list(contexts),
                                    "checks": [{"context": c, "app_id": None} for c in contexts]},
         "enforce_admins": {"enabled": admins}}
    d.update(extra)
    return {"out": json.dumps(d), "code": 0}


def contexts_of(body):
    rsc = body.get("required_status_checks") or {}
    out = list(rsc.get("contexts") or [])
    out += [c["context"] for c in rsc.get("checks") or []]
    return out


class Base(unittest.TestCase):
    def setup_run(self, get, put=None, path_has_gh=True):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        bindir = root / "bin"
        bindir.mkdir()
        if path_has_gh:
            (bindir / "gh").write_text(FAKE_GH)
            (bindir / "gh").chmod(0o755)
        (root / "get.json").write_text(json.dumps(get))
        (root / "put.json").write_text(json.dumps(put or [{"out": "{}", "code": 0}]))
        repo = root / "repo"
        repo.mkdir()
        self.log = root / "gh.log"
        path = f"{bindir}:{os.environ['PATH']}" if path_has_gh else str(bindir)
        self.env = {**os.environ, "PATH": path, "FAKE_GH_DIR": str(root), "FAKE_GH_LOG": str(self.log)}
        self.repo = repo

    def run_tool(self, *args):
        r = subprocess.run([sys.executable, str(TOOL), "--root", str(self.repo), *args], capture_output=True,
                           stdin=subprocess.DEVNULL, text=True, check=False, env=self.env, timeout=30)
        return r.returncode, r.stdout + r.stderr

    def calls(self):
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    def puts(self):
        return [c for c in self.calls() if "PUT" in c["args"]]

    def put_bodies(self):
        return [json.loads(c["stdin"]) for c in self.puts()]


class CiProtect(Base):
    def test_S1_check_passes_on_protected_main(self):
        """S1 Check passes on a protected main."""
        self.setup_run([prot()])
        code, out = self.run_tool()
        self.assertIn("PROTECT main: ok", out)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.puts(), [])
        self.assertTrue(any("branches/main/protection" in " ".join(c["args"]) for c in self.calls()))

    def test_S2_check_reports_missing_without_writing(self):
        """S2 Check reports what is missing without writing."""
        setups = [[NOT_FOUND], [prot(contexts=("lint",))], [prot(admins=False)]]
        for get in setups:
            self.setup_run(get)
            code, out = self.run_tool()
            self.assertIn("PROTECT main: missing", out)
            self.assertRegex(out, r"(?m)^REASON \S")
            self.assertNotIn("Traceback", out)
            self.assertEqual(code, 1, out)
            self.assertEqual(self.puts(), [])

    def test_S3_apply_protects_unprotected_main(self):
        """S3 Apply protects an unprotected main."""
        self.setup_run([NOT_FOUND, prot()])
        code, out = self.run_tool("--apply")
        self.assertIn("PROTECT main: applied", out)
        self.assertEqual(code, 0, out)
        puts = self.puts()
        self.assertEqual(len(puts), 1, self.calls())
        args = " ".join(puts[0]["args"])
        self.assertIn("repos/{owner}/{repo}/branches/main/protection", args)
        self.assertIn("--input", puts[0]["args"])
        body = self.put_bodies()[0]
        self.assertEqual(contexts_of(body).count("ci"), 1, body)
        self.assertIs(body["enforce_admins"], True)
        self.assertIs(body["required_status_checks"]["strict"], False)
        gets = [c for c in self.calls() if "PUT" not in c["args"]]
        self.assertGreaterEqual(len(gets), 2, "no re-check GET after the PUT")
        order = ["PUT" in c["args"] for c in self.calls()]
        self.assertTrue(order[-1] is False and True in order, "last call must be the re-check GET")

    def test_S4_apply_keeps_existing_and_adds_ci_once(self):
        """S4 Apply keeps existing protection and adds ci once."""
        existing = {"required_status_checks": {"strict": True, "contexts": ["lint"],
                                               "checks": [{"context": "lint", "app_id": 15368}]},
                    "enforce_admins": {"enabled": False},
                    "required_pull_request_reviews": {"required_approving_review_count": 1,
                                                      "dismiss_stale_reviews": False},
                    "required_linear_history": {"enabled": True}}
        self.setup_run([{"out": json.dumps(existing), "code": 0}, prot(contexts=("lint", "ci"))])
        code, out = self.run_tool("--apply")
        self.assertIn("PROTECT main: applied", out)
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.puts()), 1)
        body = self.put_bodies()[0]
        ctx = contexts_of(body)
        self.assertIn("lint", ctx)
        self.assertEqual(ctx.count("ci") >= 1, True)
        lint = [c for c in body["required_status_checks"].get("checks") or [] if c["context"] == "lint"]
        self.assertTrue(lint and lint[0]["app_id"] == 15368, body)
        self.assertEqual([c["context"] for c in body["required_status_checks"]["checks"]].count("ci"), 1)
        self.assertIs(body["required_status_checks"]["strict"], True)
        self.assertEqual(body["required_pull_request_reviews"]["required_approving_review_count"], 1)
        self.assertIs(body["required_linear_history"], True)
        self.assertIs(body["enforce_admins"], True)
        # second setup: ci already listed, admins off
        self.setup_run([prot(admins=False), prot()])
        code, out = self.run_tool("--apply")
        self.assertIn("PROTECT main: applied", out)
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.puts()), 1)
        body = self.put_bodies()[0]
        rsc = body["required_status_checks"]
        self.assertEqual([c["context"] for c in rsc.get("checks") or []].count("ci")
                         or list(rsc.get("contexts") or []).count("ci"), 1, body)
        self.assertLessEqual(list(rsc.get("contexts") or []).count("ci"), 1)
        self.assertIs(body["enforce_admins"], True)
        self.assertIs(rsc["strict"], False)

    def test_S5_apply_on_protected_main_writes_nothing(self):
        """S5 Apply on an already protected main writes nothing."""
        self.setup_run([prot()])
        code, out = self.run_tool("--apply")
        self.assertIn("PROTECT main: ok", out)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.puts(), [])

    def test_S6_free_private_repo_reports_unavailable(self):
        """S6 Free private repo reports unavailable."""
        for extra in ([], ["--apply"]):
            self.setup_run([PLAN])
            code, out = self.run_tool(*extra)
            self.assertIn("PROTECT main: unavailable", out)
            self.assertRegex(out, r"(?m)^REASON .*(?i:plan|pro|public|free|private)")
            self.assertNotIn("Traceback", out)
            self.assertEqual(code, 3, out)
            self.assertEqual(self.puts(), [])

    def test_S7_gh_failures_are_errors_never_ok(self):
        """S7 gh failures are errors, never ok."""
        cases = [
            ({"get": [NOT_FOUND], "path_has_gh": False}, []),
            ({"get": [{"out": "", "err": "gh: Server Error (HTTP 500)\n", "code": 1}]}, []),
            ({"get": [{"out": "not json", "code": 0}]}, []),
            ({"get": [prot(contexts=("lint",)), prot(contexts=("lint",))]}, ["--apply"]),
        ]
        for kwargs, extra in cases:
            self.setup_run(**kwargs)
            code, out = self.run_tool(*extra)
            self.assertIn("PROTECT main: error", out, out)
            self.assertRegex(out, r"(?m)^REASON \S")
            self.assertNotRegex(out, r"PROTECT main: (ok|applied)")
            self.assertNotIn("Traceback", out)
            self.assertEqual(code, 2, out)
        self.assertEqual(len(self.puts()), 1)
        self.assertRegex(out, r"(?m)^REASON .*not applied")


class InitProjectSkill(unittest.TestCase):
    def test_S8_init_project_offers_protection_and_applies_on_yes(self):
        """S8 /init-project asks before running ci_protect.py --apply, after the ci.yml step."""
        lines = SKILL.read_text().splitlines()
        call = [i for i, ln in enumerate(lines) if "ci_protect.py" in ln]
        self.assertTrue(call, "init-project never references ci_protect.py")
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/tools/ci_protect.py --apply", "\n".join(lines))
        ci = [i for i, ln in enumerate(lines) if "ci_gen.py --vendor" in ln]
        self.assertTrue(ci)
        self.assertGreater(call[0], ci[0], "protection step must come after the ci.yml step")
        text = "\n".join(lines[call[0] - 2:call[0] + 6])
        self.assertRegex(text, r"(?i)\bask")
        self.assertRegex(text, r"(?i)\byes\b")
        self.assertIn("unavailable", "\n".join(lines))
        self.assertTrue(re.search(r"(?i)unavailable", "\n".join(lines[call[0] - 2:call[0] + 8])))


if __name__ == "__main__":
    unittest.main()

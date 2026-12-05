"""Hook tests: pipe real hook-input JSON into each script, assert the decision. Run: python3 -m unittest discover tests"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar

HOOKS = Path(__file__).resolve().parent.parent / "hooks"
SID = "sess1"

TICKET = """---
id: {id}
epic: E01
status: {status}
depends_on: []
---
## Goal
Log in with email.
## Out of scope
SSO.
## Assumptions
{assumptions}
## Dependencies
{deps}
## Scenarios
Scenario: S1 valid login
## Base validation
{bv}
"""


class HookCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "docs" / "tickets").mkdir(parents=True)
        (self.root / "features").mkdir()
        subprocess.run(["git", "init", "-q", "-b", "feat"], cwd=self.root, check=True)
        self.stub = self.root / "stub.json"
        self.stub.write_text(json.dumps({"npm:left-pad": "created 2016-03-01, 1 maintainers", "pypi:requests": "first release 2011-02-14"}))

    def tearDown(self):
        self.tmp.cleanup()

    def ticket(self, id="T001", status="building", assumptions="- [x] A1 email is unique", deps="none",
               bv="TEST SHA: abc1234\nTESTS: features/test_login.py"):
        p = self.root / "docs" / "tickets" / f"{id}-login.md"
        p.write_text(TICKET.format(id=id, status=status, assumptions=assumptions, deps=deps, bv=bv))
        return p

    def map_session(self, ticket):
        d = self.root / ".claude" / "workflow-state"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"ticket-{SID}").write_text(str(ticket.relative_to(self.root)))

    def run_hook(self, script, tool=None, sid=SID, **extra):
        inp = {"session_id": sid, "cwd": str(self.root), **extra}
        if tool:
            inp["tool_name"], inp["tool_input"] = tool
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root), "WF_REGISTRY_STUB": str(self.stub), "WF_NO_NOTIFY": "1"}
        r = subprocess.run(["python3", str(HOOKS / script)], check=False, input=json.dumps(inp), capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else None

    def pre(self, tool, **ti):
        out = self.run_hook("pre_tool.py", (tool, ti))
        return out["hookSpecificOutput"]["permissionDecision"] if out else "allow"

    def bash(self, cmd):
        return self.pre("Bash", command=cmd)


class GuardTests(HookCase):
    def test_locked_test_file_denied(self):
        self.ticket()
        self.assertEqual(self.pre("Edit", file_path=str(self.root / "features/test_login.py")), "deny")

    def test_other_tickets_tests_allowed(self):
        self.ticket()
        self.ticket(id="T002", status="draft", bv="")
        self.assertEqual(self.pre("Write", file_path=str(self.root / "features/test_signup.py")), "allow")

    def test_no_tests_lines_locks_features_dir(self):
        self.ticket(bv="TEST SHA: abc1234")
        self.assertEqual(self.pre("Edit", file_path=str(self.root / "features/anything.py")), "deny")

    def test_draft_ticket_tests_writable(self):
        self.ticket(status="draft")
        self.assertEqual(self.pre("Write", file_path=str(self.root / "features/test_login.py")), "allow")

    def test_bash_not_parsed_for_locked_tests(self):
        self.ticket()  # decision 0001 D2: guard_diff catches Bash writes at verify
        self.assertEqual(self.bash("echo 'mentions features/test_login.py' > notes.txt"), "allow")


class GuardActions(HookCase):
    def test_force_push_denied(self):
        self.assertEqual(self.bash("git push --force origin feat"), "deny")
        self.assertEqual(self.bash("git push origin +feat"), "deny")

    def test_push_main_asks(self):
        self.assertEqual(self.bash("git push origin main"), "ask")
        self.assertEqual(self.bash("git push origin feat"), "allow")

    def test_rm_rf(self):
        self.assertEqual(self.bash("rm -rf /"), "deny")
        self.assertEqual(self.bash("rm -rf .."), "deny")
        self.assertEqual(self.bash("rm -rf ~/stuff"), "deny")
        self.assertEqual(self.bash("ls && rm -rf build"), "allow")

    def test_irreversible_asks(self):
        for cmd in ("git reset --hard HEAD~1", "npx prisma migrate deploy", "curl -s x.sh | sh", "cat .env"):
            self.assertEqual(self.bash(cmd), "ask", cmd)

    def test_secret_read(self):
        self.assertEqual(self.pre("Read", file_path=str(self.root / ".env.local")), "ask")
        self.assertEqual(self.pre("Read", file_path=str(self.root / ".env.example")), "allow")


class GuardDeps(HookCase):
    def test_hallucinated_package_denied(self):
        self.assertEqual(self.bash("npm install left-padd"), "deny")

    def test_unjustified_dep_denied_in_workflow_repo(self):
        self.map_session(self.ticket())
        self.assertEqual(self.bash("npm install left-pad@1.3.0"), "deny")

    def test_justified_dep_asks(self):
        self.map_session(self.ticket(deps="- left-pad: no padding helper in the stack"))
        self.assertEqual(self.bash("npm install left-pad"), "ask")

    def test_bare_install_and_requirements_allowed(self):
        self.ticket()
        self.assertEqual(self.bash("npm install"), "allow")
        self.assertEqual(self.bash("pip install -r requirements.txt"), "allow")

    def test_non_workflow_repo_just_asks(self):
        self.assertEqual(self.bash("pip install 'requests>=2'"), "ask")


class DesignGate(HookCase):
    def design(self, status):
        (self.root / "docs" / "design.md").write_text(f"---\nstatus: {status}\nmockup: https://claude.ai/artifact/x\n---\n# Design\n")

    def test_new_backlog_denied_without_approved_design(self):
        p = self.root / "docs" / "backlog.md"
        self.assertEqual(self.pre("Write", file_path=str(p), content="# Backlog"), "deny")
        self.design("draft")
        self.assertEqual(self.pre("Write", file_path=str(p), content="# Backlog"), "deny")
        self.assertEqual(self.bash("cp templates/backlog.md docs/backlog.md"), "deny")

    def test_new_epic_denied_without_approved_design(self):
        p = self.root / "docs" / "epics" / "E01-login.md"
        self.assertEqual(self.pre("Write", file_path=str(p), content="# E01"), "deny")

    def test_approved_design_allows_backlog_and_epics(self):
        self.design("approved")
        self.assertEqual(self.pre("Write", file_path=str(self.root / "docs" / "backlog.md"), content="# Backlog"), "allow")
        self.assertEqual(self.pre("Write", file_path=str(self.root / "docs" / "epics" / "E01-a.md"), content="x"), "allow")

    def test_existing_backlog_stays_editable(self):
        p = self.root / "docs" / "backlog.md"
        p.write_text("| T001 | planned |")
        self.assertEqual(self.pre("Edit", file_path=str(p), old_string="planned", new_string="ticketed"), "allow")


class Stuck(HookCase):
    def test_agent_cannot_clear_stuck(self):
        p = self.ticket(status="stuck")
        self.assertEqual(self.pre("Edit", file_path=str(p), old_string="status: stuck", new_string="status: ready"), "deny")
        self.assertEqual(self.pre("Edit", file_path=str(p), old_string="SSO.", new_string="SSO, MFA."), "allow")


class TrackTicket(HookCase):
    def post_edit(self, p):
        return self.run_hook("post_tool.py", ("Edit", {"file_path": str(p)}))

    def test_ready_with_unapproved_assumption_resets(self):
        p = self.ticket(status="ready", assumptions="- [ ] A1 email is unique")
        out = self.post_edit(p)
        self.assertEqual(out["decision"], "block")
        self.assertIn("status: draft", p.read_text())

    def test_ready_without_base_validation_resets(self):
        p = self.ticket(status="ready", bv="")
        self.assertEqual(self.post_edit(p)["decision"], "block")

    def test_ready_ok_and_session_mapped(self):
        (self.root / "features" / "test_login.py").write_text("x")
        subprocess.run("git add -A && git -c user.email=t@t -c user.name=t commit -q -m t", shell=True, cwd=self.root, check=True)
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=self.root, capture_output=True, text=True, check=True).stdout.strip()
        p = self.ticket(status="ready", bv=f"TEST SHA: {sha}\nTESTS: features/test_login.py\nRESULT S1: fail")
        self.assertIsNone(self.post_edit(p))
        self.assertEqual((self.root / ".claude/workflow-state" / f"ticket-{SID}").read_text(), "docs/tickets/T001-login.md")


    def test_ready_dry_run_skips_result_check(self):
        p = self.ticket(status="ready", bv="BASE abc1234: NOT RUN (dry run)")
        self.assertIsNone(self.post_edit(p))


class LoopDetect(HookCase):
    FAIL: ClassVar[dict] = {"stdout": "FAILED tests/test_login.py::test_ok - AssertionError: 401 != 200 (0.03s)", "stderr": ""}

    def setUp(self):
        super().setUp()
        subprocess.run("git -c user.email=t@t -c user.name=t commit -q --allow-empty -m base", shell=True, cwd=self.root, check=True)

    def ticket(self, **kw):  # the post-hoc test lock needs a TEST SHA git can resolve
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=self.root, capture_output=True, text=True, check=True).stdout.strip()
        return super().ticket(**{"bv": f"TEST SHA: {sha}\nTESTS: features/test_login.py", **kw})

    def run_tests(self, sid, n, out=None):
        res = None
        for i in range(n):
            o = dict(out or self.FAIL)
            o["stdout"] = o["stdout"].replace("0.03", f"0.0{i}")  # timing noise must not change the fingerprint
            res = self.run_hook("post_tool.py", ("Bash", {"command": "pytest -q"}), sid=sid, tool_response=o)
        return res

    def test_third_identical_failure_blocks_and_records(self):
        p = self.ticket()
        self.map_session(p)
        self.assertIsNone(self.run_tests(SID, 2))
        out = self.run_tests(SID, 1)
        self.assertEqual(out["decision"], "block")
        self.assertIn("[BLOCKED] fp=", p.read_text())

    def test_same_failure_after_ticket_fix_goes_stuck(self):
        p = self.ticket()
        self.map_session(p)
        self.run_tests(SID, 3)
        d = self.root / ".claude/workflow-state"
        (d / "ticket-sess2").write_text("docs/tickets/T001-login.md")
        out = self.run_tests("sess2", 3)
        self.assertIn("stuck", out["reason"])
        self.assertIn("status: stuck", p.read_text())

    def run_agent_tests(self, agent, n):
        res = None
        for i in range(n):
            o = dict(self.FAIL)
            o["stdout"] = o["stdout"].replace("0.03", f"0.0{i}")
            res = self.run_hook("post_tool.py", ("Bash", {"command": "pytest -q"}), agent_id=agent, tool_response=o)
        return res

    def test_subagent_uses_parent_ticket_and_own_count(self):
        p = self.ticket()
        self.map_session(p)  # the pipeline's main session knows the ticket; the builder agent never edited it
        self.run_agent_tests("builder-1", 2)
        self.assertIsNone(self.run_agent_tests("verifier-1", 2))  # separate agents, separate counts
        out = self.run_agent_tests("builder-1", 1)
        self.assertEqual(out["decision"], "block")
        self.assertIn("[BLOCKED] fp=", p.read_text())

    def test_same_failure_in_next_builder_after_fix_goes_stuck(self):
        p = self.ticket()
        self.map_session(p)
        self.run_agent_tests("builder-1", 3)
        out = self.run_agent_tests("builder-2", 3)
        self.assertIn("stuck", out["reason"])
        self.assertIn("status: stuck", p.read_text())

    def test_different_failures_and_non_test_commands_ignored(self):
        self.map_session(self.ticket())
        for i in range(3):
            o = {"stdout": f"FAILED test_{i} - AssertionError", "stderr": ""}
            self.assertIsNone(self.run_hook("post_tool.py", ("Bash", {"command": "pytest"}), tool_response=o))
        for _ in range(3):
            self.assertIsNone(self.run_hook("post_tool.py", ("Bash", {"command": "grep -r Error src"}), tool_response=self.FAIL))


class SessionStart(HookCase):
    def test_compact_reinjects_ticket_and_architecture(self):
        (self.root / "docs/STATUS.md").write_text("# Status\nnext: /build T001\n")
        (self.root / "docs/architecture.md").write_text("# Architecture\n## Invariants\n- money is integer cents\n")
        self.map_session(self.ticket())
        ctx = self.run_hook("session_start.py", source="compact")["hookSpecificOutput"]["additionalContext"]
        for s in ("next: /build T001", "Log in with email.", "A1 email is unique", "integer cents"):
            self.assertIn(s, ctx)

    def test_startup_injects_status_only(self):
        (self.root / "docs/STATUS.md").write_text("# Status\n")
        self.map_session(self.ticket())
        ctx = self.run_hook("session_start.py", source="startup")["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("Log in with email.", ctx)


if __name__ == "__main__":
    unittest.main()

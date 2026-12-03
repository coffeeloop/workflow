"""Runtime gates added after santa-tracker T006 shipped a map whose worker never loaded:
harness parsing, error-line scanning, run_verb.py, gate.py, the done/ready hooks, guard_diff's console-guard checks.
Run: python3 -m unittest discover tests"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
import wflib as wf

# T006's real Review line and the dev-server lines its Playwright runs printed.
T006_REVIEW = ('- src/map/map.ts:1 / vite.config.ts - Playwright webserver log shows maplibre "Worker failed to load" '
               "console errors; tests pass, but check the worker is bundled in the prod build")
T006_LOG = """Running 8 tests using 4 workers
[WebServer] 12:01:33 [vite] Pre-transform error: Failed to resolve import "maplibre-gl/dist/maplibre-gl-worker.mjs"
[WebServer] GET /node_modules/.vite/deps/maplibre-gl.js?v=1 504 (Outdated Optimize Dep)
CONSOLE S2 map follows santa: console.error: Error: Worker failed to load (http://localhost:5173/src/map/map.ts)
  8 passed (12.4s)
"""

TICKET = """---
id: T001
status: {status}
ui: {ui}
---
## Goal
Show the map.
## Scenarios
Scenario: S1 map renders
## Base validation
TEST SHA: {sha}
TESTS: tests/e2e/map.spec.ts
## Verify 2026-11-28
RESULT S1: pass
RUN test: pass
REVIEW T001: pass
{verify}
## Review
{review}
"""


def git(root, *a):
    return subprocess.run(["git", *a], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


class Repo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "docs/tickets").mkdir(parents=True)
        (self.root / ".claude").mkdir()
        (self.root / "src").mkdir()
        (self.root / "tests/e2e").mkdir(parents=True)
        (self.root / "src/map.ts").write_text("export const x = 1\n")
        (self.root / "tests/e2e/console-guard.ts").write_text("// guard\n")
        (self.root / "tests/e2e/map.spec.ts").write_text("import { test, expect } from './console-guard';\n")
        (self.root / "docs/backlog.md").write_text("| id | title |\n| T020 | worker bundling follow-up |\n")
        self.harness("verbs:\n  test: echo ok\ne2e_fixture: tests/e2e/console-guard.ts\n")
        git(self.root, "init", "-q", "-b", "feat")
        git(self.root, "-c", "user.email=t@t", "-c", "user.name=t", "add", ".")
        git(self.root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "base")
        self.sha = git(self.root, "rev-parse", "HEAD")

    def tearDown(self):
        self.tmp.cleanup()

    def harness(self, text):
        (self.root / ".claude/verify-harness.yaml").write_text(text)

    def ticket(self, status="verifying", ui="false", verify="", review="- src/map.ts:1 - fine"):
        p = self.root / "docs/tickets/T001-map.md"
        p.write_text(TICKET.format(status=status, ui=ui, sha=self.sha, verify=verify, review=review))
        return p

    def tool(self, name, *args):
        return subprocess.run([sys.executable, str(TOOLS / name), *args, "--root", str(self.root)],
                              capture_output=True, text=True, check=False, env={**os.environ, "WF_NO_GITHUB": "1"})

    def gate(self):
        return self.tool("gate.py", "docs/tickets/T001-map.md")

    def evidence(self):
        self.assertEqual(self.tool("run_verb.py", "test", "--ticket", "T001").returncode, 0)


class Harness(unittest.TestCase):
    def test_yaml_subset(self):
        d = wf.parse_yaml('verbs:\n  e2e: npx playwright test  # c\nports: [5173, 4173]\nsmoke: {}\n'
                          'console_allow:\n  - match: "favicon\\\\.ico"\n    ticket: T014\n    reason: no icon\n'
                          'auto_ship: true\nname: "a # b"\n')
        self.assertEqual(d["verbs"], {"e2e": "npx playwright test"})
        self.assertEqual(d["ports"], [5173, 4173])
        self.assertEqual(d["smoke"], {})
        self.assertEqual(d["console_allow"], [{"match": "favicon\\\\.ico", "ticket": "T014", "reason": "no icon"}])
        self.assertIs(d["auto_ship"], True)
        self.assertEqual(d["name"], "a # b")

    def test_template_parses(self):
        d = wf.parse_yaml((ROOT / "templates/.claude/verify-harness.yaml").read_text())
        self.assertEqual((d["ui_review"], d["console_allow"], d["auto_ship"]), ("ask", [], True))

    def test_t006_log_lines_are_errors_and_allow_splits_them(self):
        errs, allowed = wf.error_lines(T006_LOG)
        self.assertEqual(len(errs), 3)
        self.assertTrue(any("Worker failed to load" in e for e in errs))
        self.assertTrue(any("Outdated Optimize Dep" in e for e in errs))
        self.assertNotIn("8 passed", " ".join(errs))
        errs, allowed = wf.error_lines(T006_LOG, [(__import__("re").compile("Optimize Dep"), "T009: x")])
        self.assertEqual((len(errs), len(allowed)), (2, 1))


class RunVerb(Repo):
    def run_verb(self, cmd):
        self.harness(f"verbs:\n  e2e: {cmd}\n")
        r = self.tool("run_verb.py", "e2e", "--ticket", "T001")
        rec = json.loads((self.root / ".claude/workflow-state/logs/T001-e2e.json").read_text())
        return r, rec

    def test_passing_run_with_error_lines_is_unmatched(self):
        (self.root / "out.txt").write_text(T006_LOG)
        r, rec = self.run_verb("cat out.txt")
        self.assertEqual(r.returncode, 1)
        self.assertIn("UNMATCHED CONSOLE S2 map follows santa: console.error: Error: Worker failed to load", r.stdout)
        self.assertEqual(rec["result"], "unmatched")
        self.assertIn("Running 8 tests", (self.root / rec["log"]).read_text())  # full log kept, not the tail

    def test_clean_pass_and_failing_run(self):
        r, rec = self.run_verb("echo '3 passed'")
        self.assertEqual((r.returncode, rec["result"]), (0, "pass"))
        r, rec = self.run_verb("sh -c 'echo Error: boom; exit 1'")
        self.assertEqual((r.returncode, rec["result"]), (1, "fail"))

    def test_busy_port_refused(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            s.listen()
            port = s.getsockname()[1]
            self.harness(f"verbs:\n  e2e: echo ok\nports: [{port}]\n")
            r = self.tool("run_verb.py", "e2e", "--ticket", "T001")
        self.assertEqual(r.returncode, 1)
        self.assertIn(f"port {port} already has a server listening", r.stdout)

    def test_smoke_not_configured_exits_2(self):
        self.assertEqual(self.tool("smoke.py", "--ticket", "T001").returncode, 2)


class Gate(Repo):
    def test_t006_review_line_refused(self):
        self.ticket(review=T006_REVIEW)
        self.evidence()
        r = self.gate()
        self.assertEqual(r.returncode, 1)
        self.assertIn("Review reports an error", r.stdout)
        self.assertIn("Worker failed to load", r.stdout)

    def test_accepted_error_and_triaged_check_pass(self):
        self.ticket(review=T006_REVIEW + " [accepted by user 2026-11-28]\n"
                    "- vite.config.ts:3 - check that the build is fast enough -> T020")
        self.evidence()
        self.assertEqual(self.gate().returncode, 0, self.gate().stdout)

    def test_check_line_needs_a_real_backlog_row(self):
        self.ticket(review="- vite.config.ts:3 - check that the build is fast enough -> T099")
        self.evidence()
        self.assertIn("leaves something unchecked", self.gate().stdout)

    def test_code_description_is_not_an_error(self):
        self.ticket(review="- src/clock/clock.ts:82 - setSpeed/seek throw RangeError. Callers must pass valid values")
        self.evidence()
        self.assertEqual(self.gate().returncode, 0, self.gate().stdout)

    def test_missing_and_stale_evidence(self):
        self.ticket()
        self.assertIn("no evidence run for `test`", self.gate().stdout)
        self.evidence()
        self.assertEqual(self.gate().returncode, 0)
        (self.root / "src/map.ts").write_text("export const x = 2\n")
        self.assertIn("evidence is stale", self.gate().stdout)

    def test_smoke_required_when_configured(self):
        self.harness("verbs:\n  test: echo ok\nsmoke:\n  build: echo built\n  preview: echo serve\n")
        self.ticket()
        self.evidence()
        self.assertIn("built site never smoked", self.gate().stdout)
        wf.write_run(self.root, "T001", "smoke", {"result": "fail", "errors": ["/ console.error: Worker failed to load"]})
        self.assertIn("smoke failed: / console.error: Worker failed to load", self.gate().stdout)

    def test_new_app_entry_without_smoke(self):
        (self.root / "index.html").write_text("<div id=app></div>")
        self.ticket()
        self.evidence()
        self.assertIn("adds an app entry", self.gate().stdout)

    def test_ui_ticket_needs_looked(self):
        self.ticket(ui="true")
        self.evidence()
        self.assertIn("record `LOOKED <date>`", self.gate().stdout)
        self.ticket(ui="true", verify="LOOKED 2026-11-28: tests/shots/T001-_.png")
        self.assertEqual(self.gate().returncode, 0)
        self.harness("verbs:\n  test: echo ok\nui_review: off\n")
        self.ticket(ui="true")
        self.assertEqual(self.gate().returncode, 0)


class Hooks(Repo):
    def post(self, path):
        inp = {"session_id": "s", "cwd": str(self.root), "tool_name": "Edit", "tool_input": {"file_path": str(path)}}
        r = subprocess.run([sys.executable, str(ROOT / "hooks/post_tool.py")], input=json.dumps(inp), text=True,
                           capture_output=True, check=False,
                           env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.root), "WF_NO_NOTIFY": "1"})
        return json.loads(r.stdout) if r.stdout.strip() else None

    def commit(self):
        git(self.root, "-c", "user.email=t@t", "-c", "user.name=t", "add", ".")
        git(self.root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "wip")

    def test_moving_to_done_is_gated_and_reverted(self):
        self.ticket(status="verifying", review=T006_REVIEW)
        self.commit()
        self.evidence()
        p = self.ticket(status="done", review=T006_REVIEW)
        out = self.post(p)
        self.assertEqual(out["decision"], "block")
        self.assertIn("Worker failed to load", out["reason"])
        self.assertEqual(wf.read(p)[0]["status"], "verifying")

    def test_already_done_ticket_not_regated(self):
        self.ticket(status="done", review=T006_REVIEW)
        self.commit()
        self.assertIsNone(self.post(self.ticket(status="done", review=T006_REVIEW + "\n- more")))

    def test_ready_refuses_spec_that_bypasses_console_guard(self):
        (self.root / "tests/e2e/map.spec.ts").write_text("import { test, expect } from '@playwright/test';\n")
        p = self.ticket(status="ready")
        out = self.post(p)
        self.assertIn("imports `test` from @playwright/test", out["reason"])
        self.assertEqual(wf.read(p)[0]["status"], "draft")

    def test_ready_refuses_e2e_without_fixture(self):
        self.harness("verbs:\n  e2e: npx playwright test\n")
        out = self.post(self.ticket(status="ready"))
        self.assertIn("no `e2e_fixture`", out["reason"])

    def test_console_guard_locked_with_tests(self):
        self.ticket(status="building")
        self.assertIn("tests/e2e/console-guard.ts", wf.locked_tests(self.root))

    def test_guard_diff_fails_on_changed_console_guard(self):
        (self.root / "tests/e2e/console-guard.ts").write_text("// allow everything\n")
        r = self.tool("guard_diff.py", "docs/tickets/T001-map.md") if self.ticket() else None
        self.assertEqual(r.returncode, 1)
        self.assertIn("console guard changed", r.stdout)


if __name__ == "__main__":
    unittest.main()

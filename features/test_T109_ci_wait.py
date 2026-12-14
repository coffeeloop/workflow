"""T109 S1-S9: tools/ci_wait.py waits for PR checks; /ship step 7 merges only on pass."""
import json
import os
import re
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "tools" / "ci_wait.py"
SHIP = REPO / "skills" / "ship" / "SKILL.md"
FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
a = sys.argv[1:]
sub = a[1] if len(a) > 1 else ""
with Path(os.environ["FAKE_GH_LOG"]).open("a") as f:
    f.write(json.dumps(a) + "\n")
seqfile = Path(os.environ["FAKE_GH_SEQ"] if sub != "view" else os.environ["FAKE_GH_VIEW"])
if not seqfile.exists():
    sys.stderr.write("fake gh: no sequence for " + sub + "\n")
    sys.exit(1)
seq = json.loads(seqfile.read_text())
cnt = Path(os.environ["FAKE_GH_COUNT"] + "." + sub)
n = int(cnt.read_text()) if cnt.exists() else 0
cnt.write_text(str(n + 1))
r = seq[min(n, len(seq) - 1)]
sys.stdout.write(r["out"])
sys.stderr.write(r.get("err", ""))
sys.exit(r["code"])
'''


def chk(name, bucket, link=None):
    return {"name": name, "bucket": bucket, "link": link or f"https://x/run/{name}"}


def resp(checks, code=0):
    return {"out": json.dumps(checks), "code": code}


class Base(unittest.TestCase):
    def setup_run(self, seq, ci_yml=False, view=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        bindir = root / "bin"
        bindir.mkdir()
        (bindir / "gh").write_text(FAKE_GH)
        (bindir / "gh").chmod(0o755)
        (root / "seq.json").write_text(json.dumps(seq))
        if view is not None:
            (root / "view.json").write_text(json.dumps([{"out": json.dumps({"headRefOid": h}), "code": 0}
                                                        for h in view]))
        repo = root / "repo"
        repo.mkdir()
        if ci_yml:
            (repo / ".github" / "workflows").mkdir(parents=True)
            (repo / ".github" / "workflows" / "ci.yml").write_text("name: ci\n")
        self.log = root / "gh.log"
        self.env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}",
                    "FAKE_GH_SEQ": str(root / "seq.json"), "FAKE_GH_VIEW": str(root / "view.json"), "FAKE_GH_COUNT": str(root / "count"),
                    "FAKE_GH_LOG": str(self.log)}
        self.repo = repo

    def wait(self, *args):
        t = time.monotonic()
        r = subprocess.run(["python3", str(TOOL), "12", "--root", str(self.repo), *args], capture_output=True,
                           text=True, check=False, env=self.env, timeout=30)
        self.elapsed = time.monotonic() - t
        return r.returncode, r.stdout + r.stderr

    def calls(self):
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    def polls(self):
        return len([c for c in self.calls() if c[1:2] == ["checks"]])


class CiWait(Base):
    def test_S1_all_checks_pass(self):
        """S1 All checks pass, only after the pending check finishes."""
        self.setup_run([resp([chk("ci", "pending")], 8), resp([chk("ci", "pass")])])
        code, out = self.wait("--interval", "0.05")
        self.assertIn("CI pr 12: pass", out)
        self.assertEqual(code, 0, out)
        self.assertGreaterEqual(self.polls(), 2)
        self.assertIn("checks", self.log.read_text())

    def test_S2_fail_fast_with_names_and_links(self):
        """S2 Failed or cancelled check fails fast with names and links."""
        self.setup_run([resp([chk("lint", "fail", "https://x/run/1"), chk("test", "pending")], 8)])
        code, out = self.wait("--interval", "0.05", "--timeout", "5")
        self.assertIn("CI pr 12: fail", out)
        self.assertIn("FAIL lint https://x/run/1", out)
        self.assertEqual(code, 1, out)
        self.assertLess(self.elapsed, 1.5)
        self.setup_run([resp([chk("ci", "cancel")], 1)])
        code, out = self.wait("--interval", "0.05", "--timeout", "5")
        self.assertIn("CI pr 12: fail", out)
        self.assertRegex(out, r"(?m)^FAIL ci ")
        self.assertEqual(code, 1, out)
        self.assertLess(self.elapsed, 1.5)

    def test_S3_skipping_is_neutral_but_something_must_pass(self):
        """S3 Skipped checks are neutral; all-skipped is fail."""
        self.setup_run([resp([chk("ci", "pass"), chk("deploy", "skipping")])])
        code, out = self.wait("--interval", "0.05")
        self.assertIn("CI pr 12: pass", out)
        self.assertEqual(code, 0, out)
        self.setup_run([resp([chk("deploy", "skipping")])])
        code, out = self.wait("--interval", "0.05")
        self.assertIn("CI pr 12: fail", out)
        self.assertEqual(code, 1, out)

    def test_S4_never_finishing_checks_time_out(self):
        """S4 Checks that never finish time out."""
        self.setup_run([resp([chk("ci", "pending")], 8)])
        code, out = self.wait("--interval", "0.05", "--timeout", "0.5")
        self.assertIn("CI pr 12: timeout", out)
        self.assertRegex(out, r"(?m)^PENDING ci ")
        self.assertEqual(code, 3, out)
        self.assertLess(self.elapsed, 3)
        self.assertGreaterEqual(self.elapsed, 0.4)

    def test_S5_ci_yml_present_no_checks_is_failure_after_grace(self):
        """S5 With ci.yml, no checks fails after grace; late checks are accepted."""
        self.setup_run([resp([])], ci_yml=True)
        code, out = self.wait("--interval", "0.05", "--grace", "0.3", "--timeout", "5")
        self.assertIn("CI pr 12: fail", out)
        self.assertRegex(out, r"(?m)^REASON .*no checks reported")
        self.assertEqual(code, 1, out)
        self.assertLess(self.elapsed, 3)
        self.assertGreaterEqual(self.elapsed, 0.25)
        self.setup_run([resp([]), resp([chk("ci", "pass")])], ci_yml=True)
        code, out = self.wait("--interval", "0.05", "--grace", "0.3", "--timeout", "5")
        self.assertIn("CI pr 12: pass", out)
        self.assertEqual(code, 0, out)
        self.setup_run([{"out": "", "err": "no checks reported on the 'feat/x' branch\n", "code": 1},
                        resp([chk("ci", "pass")])], ci_yml=True)
        code, out = self.wait("--interval", "0.05", "--grace", "0.3", "--timeout", "5")
        self.assertIn("CI pr 12: pass", out)
        self.assertNotRegex(out, r"(?m)^REASON ")
        self.assertEqual(code, 0, out)

    def test_S6_no_ci_yml_no_checks_does_not_block(self):
        """S6 Without ci.yml, no checks prints none and exits 0."""
        self.setup_run([resp([])], ci_yml=False)
        code, out = self.wait("--interval", "0.05", "--grace", "0.3")
        self.assertIn("CI pr 12: none", out)
        self.assertEqual(code, 0, out)
        self.assertLess(self.elapsed, 5)

    def test_S7_gh_errors_are_reported_never_passed(self):
        """S7 gh errors and malformed JSON give REASON and exit 2."""
        self.setup_run([{"out": "", "err": "no pull requests found\n", "code": 1}])
        code, out = self.wait("--interval", "0.05")
        self.assertRegex(out, r"(?m)^REASON ")
        self.assertNotIn("CI pr 12: pass", out)
        self.assertNotIn("Traceback", out)
        self.assertEqual(code, 2, out)
        self.setup_run([{"out": "not json", "code": 0}])
        code, out = self.wait("--interval", "0.05")
        self.assertRegex(out, r"(?m)^REASON ")
        self.assertNotIn("CI pr 12: pass", out)
        self.assertNotIn("Traceback", out)
        self.assertEqual(code, 2, out)


    def test_S9_sha_waits_for_pr_head_before_reading_checks(self):
        """S9 With --sha, checks are only read once the PR head matches."""
        self.setup_run([resp([chk("ci", "pass")])], view=["aaa111" + "0" * 34, "bbb222" + "0" * 34])
        code, out = self.wait("--sha", "bbb222" + "0" * 34, "--interval", "0.05", "--timeout", "5")
        self.assertIn("CI pr 12: pass", out)
        self.assertEqual(code, 0, out)
        subs = [c[1] for c in self.calls() if len(c) > 1]
        self.assertGreaterEqual(subs.count("view"), 2, subs)
        self.assertIn("checks", subs)
        first_checks = subs.index("checks")
        self.assertGreaterEqual(first_checks, 2, f"checks read before head matched: {subs}")
        self.assertEqual(subs[:2], ["view", "view"], subs)
        view_call = next(c for c in self.calls() if c[1] == "view")
        self.assertIn("headRefOid", view_call)
        self.setup_run([resp([chk("ci", "pass")])], view=["aaa111" + "0" * 34])
        code, out = self.wait("--sha", "bbb222" + "0" * 34, "--interval", "0.05", "--timeout", "0.5")
        self.assertIn("CI pr 12: timeout", out)
        self.assertRegex(out, r"(?m)^REASON .*bbb222")
        self.assertNotIn("CI pr 12: pass", out)
        self.assertEqual(code, 3, out)
        self.assertLess(self.elapsed, 3)


class ShipSkill(unittest.TestCase):
    def test_S8_ship_merges_only_after_ci_wait(self):
        """S8 /ship step 7 runs ci_wait between pr create and pr merge, stops unless exit 0."""
        t = SHIP.read_text()
        m = re.search(r"(?ms)^7\. \*\*Merge\*\*.*?(?=^8\. )", t)
        self.assertTrue(m, "step 7 not found")
        s = m.group(0)
        create, wait, merge = s.find("gh pr create"), s.find("bin/wf ci-wait"), s.find("gh pr merge")
        self.assertTrue(0 <= create < wait < merge, "ci_wait must sit between pr create and pr merge")
        self.assertIn("--sha", s[wait:merge], "ci_wait call in step 7 must pass --sha")
        self.assertRegex(s, r"(?i)exit(s|ed)?\s*0|exit code 0")
        self.assertRegex(s, r"(?i)(stop|do not merge|don't merge|without merging)")


if __name__ == "__main__":
    unittest.main()

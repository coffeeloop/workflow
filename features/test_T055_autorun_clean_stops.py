"""T055 (amended by T126): autorun stops cleanly without a runnable claude, and on queued tickets that can never run."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t126_fixture import REPO, World, spec

SKILL = REPO / "skills" / "autorun" / "SKILL.md"
NO_CLAUDE = "SUMMARY: shipped 0 (); stopped: builder no claude binary"


class CleanStops(World):
    def assert_stdout(self, r, *needles):
        for n in needles:
            self.assertIn(n, r.stdout, (r.stdout, r.stderr))

    def test_s1_no_claude_on_path(self):
        self.build([spec("T101")])
        r = self.autorun(env=self.env_without_claude())
        self.assertNotIn("Traceback", r.stderr + r.stdout)
        self.assert_stdout(r, "STOP T101: builder no claude binary", NO_CLAUDE)
        self.assertEqual(r.returncode, 1, (r.stdout, r.stderr))

    def test_s1_claude_not_executable(self):
        self.build([spec("T101")])
        bad = self.tmp / "bad"
        bad.mkdir()
        (bad / "claude").write_text("#!/bin/sh\nexit 0\n")
        (bad / "claude").chmod(0o644)
        r = self.autorun(env={**self.env, "PATH": f"{bad}:{self.stub}"})
        self.assertNotIn("Traceback", r.stderr + r.stdout)
        self.assert_stdout(r, "STOP T101: builder no claude binary", NO_CLAUDE)
        self.assertEqual(r.returncode, 1, (r.stdout, r.stderr))

    def check_unmet(self, specs, listed):
        self.build(specs)
        r = self.autorun()
        self.assertEqual(self.calls(), [])
        self.assertNotIn("no queued tickets", r.stdout)
        self.assert_stdout(r, f"STOP: unmet deps ({listed})")
        self.assertRegex(r.stdout, r"SUMMARY: .*stopped: unmet deps\s*$")
        self.assertEqual(r.returncode, 1, (r.stdout, r.stderr))

    def test_s2_missing_dep(self):
        self.check_unmet([spec("T201", deps=["T999"])], "T201")

    def test_s2_cycle_and_self_dep(self):
        self.check_unmet([spec("T201", deps=["T202"]), spec("T202", deps=["T201"]), spec("T203", deps=["T203"])],
                         "T201 T202 T203")

    def test_s3_unmet_after_shipping(self):
        self.build([spec("T301"), spec("T302", deps=["T999"])])
        r = self.autorun()
        self.assertEqual(self.started(), ["T301"])
        self.assert_stdout(r, "SHIPPED T301", "STOP: unmet deps (T302)",
                           "SUMMARY: shipped 1 (T301); stopped: unmet deps")
        self.assertEqual(r.returncode, 1, (r.stdout, r.stderr))

    def test_s3_zero_queued_rows_stays_clean(self):
        self.build([spec("T301", row="done"), spec("T302", row="dropped")])
        r = self.autorun()
        self.assertEqual(self.calls(), [])
        self.assert_stdout(r, "STOP: no queued tickets", "SUMMARY: shipped 0 (); stopped: no queued tickets")
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))

    def test_s4_skill_maps_new_reasons(self):
        text = SKILL.read_text()
        m = re.search(r"no claude binary[^\n]*", text)
        self.assertTrue(m, "no `no claude binary` in skill")
        self.assertIn("PATH", m.group(0))
        m = re.search(r"unmet deps[^\n]*", text)
        self.assertTrue(m, "no `unmet deps` in skill")
        self.assertIn("Depends on", m.group(0))
        self.assertIn("docs/backlog.md", m.group(0))


if __name__ == "__main__":
    unittest.main()

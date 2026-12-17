"""T054 (amended by T126): `wf autorun` ships the queued tickets in order, honours --max, and the skills know the rules.

The old cases that drove a headless `claude -p "/workflow:ticket"` per planned row are gone (T126); their
behaviour that stays is ported here and in test_T126_autorun_on_wf_run.py.
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t126_fixture import REPO, World, spec

ROOT = REPO


class Autorun(World):
    def test_s1_ships_in_order_then_stops(self):
        self.build([spec("T101"), spec("T102")])
        r = self.autorun()
        out = self.lines(r)
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertEqual(self.started(), ["T101", "T102"])
        self.assertTrue(out.index("SHIPPED T101") < out.index("SHIPPED T102") < out.index("STOP: no queued tickets"), out)
        self.assertEqual(out[-1], "SUMMARY: shipped 2 (T101 T102); stopped: no queued tickets")
        before = len(self.calls())
        r = self.autorun()
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertEqual(len(self.calls()), before)
        self.assertIn("STOP: no queued tickets", self.lines(r))

    def test_s2_skips_unmet_dependencies(self):
        self.build([spec("T200", row="done"), spec("T201", deps=["T203"]), spec("T202"),
                    spec("T203", deps=["T200"])])
        r = self.autorun()
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertEqual(self.started(), ["T202", "T203", "T201"])
        self.assertEqual(self.lines(r)[-1], "SUMMARY: shipped 3 (T202 T203 T201); stopped: no queued tickets")

    def test_s5_agents_run_unattended(self):
        self.build([spec("T501")])
        r = self.autorun()
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertTrue(self.calls())
        self.assertEqual({c["wf"] for c in self.calls()}, {"1"})

    def test_s6_max_caps_the_run(self):
        self.build([spec("T601"), spec("T602"), spec("T603")])
        r = self.autorun("--max", "2")
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.assertEqual(self.started(), ["T601", "T602"])
        self.assertIn("STOP: max 2 reached", self.lines(r))
        self.assertEqual(self.lines(r)[-1], "SUMMARY: shipped 2 (T601 T602); stopped: max 2 reached")

    def test_s6_bad_max_refused(self):
        self.build([spec("T601")])
        for bad in ("0", "abc"):
            r = self.autorun("--max", bad)
            self.assertEqual(r.returncode, 2, (bad, r.stderr))
            self.assertIn("--max", r.stderr, bad)
            self.assertEqual(self.calls(), [], bad)

    def test_s7_dirty_tree_before_start(self):
        self.build([spec("T701"), spec("T702")])
        self.write("notes.txt", "scratch\n")
        r = self.autorun()
        self.assertEqual(r.returncode, 1, (r.stdout, r.stderr))
        self.assertEqual(self.calls(), [])
        self.assertIn("STOP: dirty tree", self.lines(r))

    def test_s7_dirty_tree_after_ship(self):
        self.build([spec("T701"), spec("T702")])
        self.script("T701", "builder", {"untracked": "docs/private.md"})
        r = self.autorun()
        out = self.lines(r)
        self.assertEqual(r.returncode, 1, (r.stdout, r.stderr))
        self.assertEqual(self.started(), ["T701"])
        self.assertLess(out.index("SHIPPED T701"), out.index("STOP: dirty tree"))

    def test_s8_skills_wired(self):
        auto = ROOT / "skills" / "autorun" / "SKILL.md"
        self.assertTrue(auto.exists(), "skills/autorun/SKILL.md missing")
        text = auto.read_text()
        fm = text.split("---")[1]
        self.assertRegex(fm, r"(?m)^disable-model-invocation:\s*true\s*$")
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/bin/wf autorun", text)
        for name in ("ticket", "build"):
            body = (ROOT / "skills" / name / "SKILL.md").read_text()
            hits = [m.start() for m in re.finditer("WF_AUTORUN", body)]
            self.assertTrue(hits, f"skills/{name} does not mention WF_AUTORUN")
            self.assertTrue(any("[CLARIFICATION NEEDED]" in body[h:h + 500] for h in hits),
                            f"skills/{name}: WF_AUTORUN rule lacks [CLARIFICATION NEEDED]")


if __name__ == "__main__":
    unittest.main()

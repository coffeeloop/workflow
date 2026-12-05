"""T013 S1-S6: a `## ` line inside a fenced code block is text, not a heading."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import wflib as wf

FM = "---\nid: T900\nstatus: building\n---\n"
F = "```"


class Fenced(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.p = self.root / "T900-x.md"

    def tearDown(self):
        self.tmp.cleanup()

    def log(self):
        f = self.root / "docs" / "logs" / "T900.md"
        return f.read_text() if f.exists() else ""

    def test_s1_fenced_verify_in_older_round(self):
        r1 = f"## Verify 2026-12-01\nnotes\n{F}\n## Verify fake\n## Other fake\nmore\n{F}\nafter\n\n"
        r2 = "## Verify 2026-12-02\nRESULT S1: pass\n"
        self.p.write_text(FM + "## Goal\ng\n\n" + r1 + r2)
        wf.rotate_verify(self.p, "T900", self.root)
        txt, log = self.p.read_text(), self.log()
        self.assertEqual(txt.count(F) % 2, 0)
        self.assertEqual(log.count(F), 2)
        self.assertNotIn("## Verify fake", txt)
        self.assertIn("## Verify fake", log)
        self.assertIn("after", log)
        self.assertIn("## Verify 2026-12-02", txt)
        self.assertNotIn("2026-12-02", log)

    def test_s2_fenced_verify_in_last_round(self):
        r1 = "## Verify 2026-12-01\nold\n\n"
        r2 = f"## Verify 2026-12-02\nbefore fence\n{F}\n## Verify fake\n{F}\n"
        self.p.write_text(FM + r1 + r2)
        wf.rotate_verify(self.p, "T900", self.root)
        txt, log = self.p.read_text(), self.log()
        self.assertIn("old", log)
        self.assertNotIn("before fence", log)
        self.assertNotIn(F, log)
        self.assertNotIn("## Verify fake", log)
        self.assertIn(f"before fence\n{F}\n## Verify fake\n{F}\n", txt)

    def test_s3_sections_ignores_fenced_headings(self):
        body = f"## Goal\ntext\n{F}\n## Verify\n## Files\n{F}\n## Scenarios\ns\n"
        out = wf.sections(body)
        self.assertEqual(set(out), {"goal", "scenarios"})
        self.assertIn("## Verify", out["goal"])
        self.assertIn("## Files", out["goal"])

    def test_s4_tilde_and_longer_fences(self):
        body = ("## A\n~~~\n## T\n~~~\n````\n```\n## U\n````\n"
                "x ```y``` z\n## B\nend\n")
        out = wf.sections(body)
        self.assertEqual(set(out), {"a", "b"})

    def test_s5_unclosed_fence(self):
        out = wf.sections(f"## A\n{F}\n## B\nx\n")
        self.assertEqual(set(out), {"a"})

    def test_s6_append_section_skips_fenced_target(self):
        orig = f"{FM}## Notes\n{F}\n## Blocked\n{F}\nafter\n"
        self.p.write_text(orig)
        wf.append_section(self.p, "Blocked", "X")
        txt = self.p.read_text()
        self.assertTrue(txt.startswith(orig.rstrip("\n")))
        self.assertTrue(txt.rstrip("\n").endswith("## Blocked\nX"), txt)
        self.assertEqual(txt.count("X"), 1)
        self.assertEqual(txt.count("## Blocked"), 2)


if __name__ == "__main__":
    unittest.main()

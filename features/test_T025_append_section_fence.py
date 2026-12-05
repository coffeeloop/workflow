"""T025 S1-S3: append_section closes an unclosed fence so the new section is a real heading."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import wflib as wf

FM = "---\nid: T900\nstatus: building\n---\n"


class AppendFence(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name).resolve() / "T900-x.md"

    def tearDown(self):
        self.tmp.cleanup()

    def secs(self):
        return wf.sections(wf.read(self.p)[1])

    def log_heads(self):
        lines = self.p.read_text().splitlines()
        mask = wf.heading_mask(lines)
        return [ln for ln, m in zip(lines, mask) if m and ln == "## Log"]

    def s1_file(self):
        self.p.write_text(FM + "## A\n```\nopen\n## Log\nold")

    def test_s1_new_section_after_unclosed_fence(self):
        self.s1_file()
        wf.append_section(self.p, "Log", "NEW")
        out = self.secs()
        self.assertIn("log", out)
        self.assertIn("NEW", out["log"])
        for want in ("open", "## Log", "old"):
            self.assertIn(want, out["a"])
        self.assertEqual(self.p.read_text().count("## Log"), 2)
        self.assertEqual(len(self.log_heads()), 1)

    def test_s2_longer_and_tilde_fences(self):
        self.p.write_text(FM + "## A\n````\nx\n```\n")
        wf.append_section(self.p, "Log", "NEW")
        out = self.secs()
        self.assertIn("log", out)
        self.assertIn("NEW", out["log"])
        self.assertIn("x", out["a"])
        self.assertIn("\n````\n\n## Log", self.p.read_text())

        self.p.write_text(FM + "## A\n~~~\ny\n")
        wf.append_section(self.p, "Log", "NEW")
        out = self.secs()
        self.assertIn("log", out)
        self.assertIn("NEW", out["log"])
        self.assertIn("y", out["a"])

    def test_s3_second_append_finds_section(self):
        self.s1_file()
        wf.append_section(self.p, "Log", "one")
        wf.append_section(self.p, "Log", "two")
        self.assertEqual(len(self.log_heads()), 1)
        log = self.secs().get("log", "")
        self.assertIn("one", log)
        self.assertIn("two", log)
        self.assertLess(log.index("one"), log.index("two"))


if __name__ == "__main__":
    unittest.main()

"""T104: trust boundary invariant + backlog.py BREAK via gate."""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "tools" / "backlog.py"
HEAD = "# Backlog\n\n| Id | Slug | Goal | Epic | Depends on | Est. lines | Layers | Status |\n| --- | --- | --- | --- | --- | --- | --- | --- |\n"
ROW = "| T004 | a | b | - | - | 1 | x | done |\n"


class Docs(unittest.TestCase):
    def test_S1_trust_boundary_invariant(self):
        text = (REPO / "docs/architecture.md").read_text()
        m = re.search(r"^## Invariants\n(.*?)(?=^## |\Z)", text, re.DOTALL | re.MULTILINE)
        self.assertIsNotNone(m, "no Invariants section")
        bullets = [b for b in re.split(r"\n(?=- )", m.group(1)) if b.startswith("- Trust boundary:")]
        self.assertEqual(len(bullets), 1, "need exactly one 'Trust boundary:' bullet")
        b = bullets[0].lower()
        self.assertIn("untrusted", b)
        self.assertIn("trusted", b.replace("untrusted", ""))
        for word in ("skills", "tools", "hooks", "hook json"):
            self.assertIn(word, b)
        self.assertIn("acceptance test", b)
        self.assertIn("github", b)
        self.assertIn("pipeline", b)

    def test_S3_breaker_via_form(self):
        text = (REPO / "agents/breaker.md").read_text()
        self.assertIn("via", text)
        for cat in ("real caller", "user command", "builder", "GitHub edit"):
            self.assertIn(cat, text)
        self.assertRegex(text, r"via <real caller \| user command \| builder \| GitHub edit> <source>")

    def test_S4_build_passes_whole_line(self):
        text = (REPO / "skills/build/SKILL.md").read_text()
        calls = re.findall(r"bin/wf\s+backlog\s+add[^\n]*", text)
        self.assertTrue(calls, "no bin/wf backlog add call")
        self.assertTrue(any("<BREAK line>" in c for c in calls), calls)
        self.assertFalse(any("<BREAK text>" in c for c in calls), calls)
        self.assertIn("-> no backlog", text)


class Gate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs/tickets").mkdir(parents=True)
        (self.root / "docs/tickets/T009-x.md").write_text("---\nid: T009\nstatus: building\n---\n")
        self.bl = self.root / "docs/backlog.md"
        self.bl.write_text(HEAD + ROW)

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, text):
        return subprocess.run(["python3", str(TOOL), "add", "docs/tickets/T009-x.md", text, "--root", str(self.root)],
                              check=False, capture_output=True, text=True)

    def rows(self):
        return [ln for ln in self.bl.read_text().splitlines() if ln.startswith("| T")]

    def test_S2_refuses_without_real_path(self):
        before = self.bl.read_bytes()
        for line in ["BREAK empty id: '' -> refused vs accepted",
                     "BREAK empty id via real caller: '' -> x vs y",
                     "BREAK empty id via builder",
                     "BREAK empty id via hunch tools/x.py: a -> b vs c",
                     "BREAK empty id via github edit ticket body: a -> b vs c"]:
            with self.subTest(line=line):
                r = self.add(line)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                out = r.stdout.strip().splitlines()
                self.assertEqual(len(out), 1, out)
                self.assertTrue(out[0].startswith("REASON") and "via" in out[0], out)
                self.assertEqual(self.bl.read_bytes(), before)

    def test_S2_accepts_each_category(self):
        lines = ["BREAK c1 via real caller tools/ship.py:12: a -> b vs c",
                 "BREAK c2 via user command /ticket T1x: a -> b vs c",
                 "BREAK c3 via builder test file path: a -> b vs c",
                 "BREAK c4 via GitHub edit ticket body: a -> b vs c"]
        for i, line in enumerate(lines, 1):
            with self.subTest(line=line):
                r = self.add(line)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertTrue(r.stdout.startswith("BACKLOG T"), r.stdout)
                self.assertTrue(r.stdout.strip().endswith(": " + line), r.stdout)
                self.assertEqual(len(self.rows()), 1 + i)
                self.assertIn(line.split(" vs ")[0], self.rows()[-1])

    def test_S2_plain_text_still_added(self):
        r = self.add("plain finding text")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(self.rows()), 2)


if __name__ == "__main__":
    unittest.main()

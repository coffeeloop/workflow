"""T029 S1-S6: backlog.py review/merge and /roadmap's Revising section."""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "tools" / "backlog.py"
HEAD = (
    "# Backlog\n\n| Id | Slug | Goal (one line) | Epic | Depends on | Est. lines | Layers | Status |\n"
    "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
)


def row(tid, goal, status="planned"):
    return f"| {tid} | s-{tid.lower()} | {goal} | - | - | 10 | tools | {status} |"


class Case(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "docs").mkdir()
        self.bl = self.root / "docs" / "backlog.md"

    def backlog(self, rows):
        self.bl.write_text(HEAD + "\n".join(rows) + "\n", encoding="utf-8")

    def run_tool(self, *args):
        p = subprocess.run([sys.executable, str(TOOL), *args, "--root", str(self.root)],
                           check=False, capture_output=True, text=True)
        return p.returncode, p.stdout.strip()

    def cells(self):
        out = []
        for ln in self.bl.read_text(encoding="utf-8").splitlines():
            if re.match(r"^\|\s*T\d{3,}\s*\|", ln):
                out.append([c.strip() for c in re.split(r"(?<!\\)\|", ln.strip())[1:-1]])
        return out


class Review(Case):
    def test_S1_groups_planned_rows_from_same_source(self):
        rows = [row(f"T{n:03d}", f"thing {n} (from T006)") for n in range(14, 19)]
        rows.append(row("T020", "unrelated work"))
        self.backlog(rows)
        code, out = self.run_tool("review")
        self.assertEqual(code, 0, out)
        self.assertIn("ALIKE T014 T015 T016 T017 T018: from T006", out.splitlines())
        self.assertNotIn("T020", out)

    def test_S2_groups_by_path_skips_non_planned(self):
        self.backlog([
            row("T041", "fix tools/ghproject.py sync", "done"),
            row("T057", "change tools/ghproject.py labels"),
            row("T060", "extend tools/ghproject.py again", "Planned"),
        ])
        code, out = self.run_tool("review")
        self.assertEqual(code, 0, out)
        self.assertIn("ALIKE T057 T060: tools/ghproject.py", out.splitlines())
        self.assertNotIn("T041", out)

    def test_S3_nothing_alike(self):
        self.backlog([row("T001", "alpha tools/a.py"), row("T002", "beta tools/b.py")])
        self.assertEqual(self.run_tool("review"), (0, "ALIKE none"))

    def test_S3_no_backlog_table(self):
        self.bl.write_text("# Backlog\n\nnothing\n", encoding="utf-8")
        self.assertEqual(self.run_tool("review"), (1, "REASON no backlog table in docs/backlog.md"))


class Merge(Case):
    def test_S4_merge_drops_rows_without_renumbering(self):
        self.backlog([row(f"T{n:03d}", f"goal {n}") for n in range(14, 19)])
        code, out = self.run_tool("merge", "T014", "T015", "T016", "T016", "--goal", "--window validation a|b")
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        self.assertEqual(lines.count("MERGED T015 -> T014"), 1, out)
        self.assertEqual(lines.count("MERGED T016 -> T014"), 1, out)
        self.assertIn("GOAL T014: --window validation a|b", lines)
        c = self.cells()
        self.assertEqual([r[0] for r in c], [f"T{n:03d}" for n in range(14, 19)])
        self.assertEqual(c[0][2], "--window validation a\\|b")
        self.assertEqual(c[0][7], "planned")
        for r in c[1:3]:
            self.assertEqual(r[7], "dropped")
            self.assertTrue(r[2].endswith("; merged into T014"), r[2])
        self.assertEqual(c[3][7], "planned")
        self.assertEqual(c[3][2], "goal 17")

    def test_S5_refuses_non_planned_rows(self):
        self.backlog([row("T014", "a"), row("T041", "b", "done"), row("T029", "c", "ticketed")])
        before = self.bl.read_bytes()
        for args in (("T014", "T041"), ("T029", "T014"), ("T014", "T999"), ("T014", "T014")):
            code, out = self.run_tool("merge", *args)
            self.assertEqual(code, 1, (args, out))
            self.assertTrue(any(ln.startswith("REASON ") for ln in out.splitlines()), (args, out))
            self.assertEqual(self.bl.read_bytes(), before, args)
        _, out = self.run_tool("merge", "T014", "T999")
        self.assertIn("T999", out)

    def test_S5_merge_no_backlog_table(self):
        self.bl.write_text("# Backlog\n", encoding="utf-8")
        self.assertEqual(self.run_tool("merge", "T001", "T002"), (1, "REASON no backlog table in docs/backlog.md"))


class Skill(unittest.TestCase):
    def test_S6_revising_runs_review_then_merge_after_ok(self):
        text = (REPO / "skills" / "roadmap" / "SKILL.md").read_text(encoding="utf-8")
        m = re.search(r"^## Revising.*?(?=^## |\Z)", text, re.DOTALL | re.MULTILINE)
        self.assertTrue(m, "no Revising section")
        sec = m.group(0)
        self.assertIn("bin/wf backlog review", sec)
        self.assertIn("bin/wf backlog merge", sec)
        self.assertRegex(sec, r"(?i)renumber")


if __name__ == "__main__":
    unittest.main()

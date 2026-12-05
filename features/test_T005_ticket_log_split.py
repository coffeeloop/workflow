"""T005 S1-S7: older ## Verify rounds rotate into docs/logs/<id>.md; guard_diff's budget ignores docs/."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / "hooks" / "post_tool.py"
GUARD = ROOT / "tools" / "guard_diff.py"

FM = "---\nid: T900\nstatus: building\n---\n"
V1 = "## Verify 2026-12-01\nRESULT S1: fail\nfirst round notes\n\n"
V2 = "## Verify 2026-12-02\nRESULT S1: pass\n\n"
V3 = "## Verify 2026-12-03 (after fix round 1)\nRESULT S1: pass again\n\n"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.sh("git init -q -b feat && git config user.email t@t && git config user.name t")

    def tearDown(self):
        self.tmp.cleanup()

    def sh(self, cmd):
        return subprocess.run(cmd, shell=True, cwd=self.root, capture_output=True, text=True, check=True).stdout

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    def hook(self, rel, tool="Edit"):
        inp = {"session_id": "s1", "cwd": str(self.root), "tool_name": tool,
               "tool_input": {"file_path": str(self.root / rel)}, "tool_response": {}}
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root), "WF_NO_NOTIFY": "1"}
        r = subprocess.run(["python3", str(HOOK)], check=False, input=json.dumps(inp),
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout) if r.stdout.strip() else None
        self.assertTrue(out is None or out.get("decision") != "block", out)

    def log(self, tid="T900"):
        p = self.root / "docs" / "logs" / f"{tid}.md"
        return p.read_text() if p.exists() else None


class Rotation(Base):
    def test_s1_second_round_moves_first_to_log_once(self):
        t = "docs/tickets/T900-x.md"
        p = self.write(t, FM + "## Goal\ng\n\n" + V1 + V2)
        self.hook(t)
        txt = p.read_text()
        self.assertNotIn("2026-12-01", txt)
        self.assertIn("## Verify 2026-12-02", txt)
        log = self.log()
        self.assertIsNotNone(log)
        self.assertEqual(log.count("## Verify 2026-12-01"), 1)
        self.assertNotIn("2026-12-02", log)
        self.hook(t)
        self.assertEqual(self.log().count("## Verify 2026-12-01"), 1)
        self.assertEqual(p.read_text(), txt)

    def test_s2_several_rounds_append_oldest_first(self):
        old = "# T900 verify log\n\n## Verify 2026-11-01\nancient\n"
        self.write("docs/logs/T900.md", old)
        t = "docs/tickets/T900-x.md"
        p = self.write(t, FM + V1 + V2 + V3)
        self.hook(t, "Write")
        log = self.log()
        self.assertTrue(log.startswith(old))
        self.assertIn("2026-12-01", log)
        self.assertIn("2026-12-02", log)
        self.assertLess(log.index("2026-12-01"), log.index("2026-12-02"))
        self.assertNotIn("2026-12-03", log)
        txt = p.read_text()
        self.assertIn("## Verify 2026-12-03", txt)
        self.assertNotIn("2026-12-01", txt)
        self.assertNotIn("2026-12-02", txt)

    def test_s3_one_or_none_untouched(self):
        a = self.write("docs/tickets/T900-x.md", FM + "## Goal\ng\n\n" + V2)
        b = self.write("docs/tickets/T901-y.md", FM.replace("T900", "T901") + "## Goal\ng\n")
        before = (a.read_bytes(), b.read_bytes())
        self.hook("docs/tickets/T900-x.md")
        self.hook("docs/tickets/T901-y.md")
        self.assertEqual((a.read_bytes(), b.read_bytes()), before)
        self.assertFalse((self.root / "docs" / "logs").exists() and any((self.root / "docs" / "logs").iterdir()))

    def test_s4_other_sections_keep_place(self):
        body = ("## Goal\ngoal body\n\n" + V1 + "## Build notes (revision 1)\nnotes body\n\n"
                + V2 + "## Review\nreview body\n")
        p = self.write("docs/tickets/T900-x.md", FM + body)
        self.hook("docs/tickets/T900-x.md")
        expect = FM + "## Goal\ngoal body\n\n## Build notes (revision 1)\nnotes body\n\n" + V2 + "## Review\nreview body\n"
        self.assertEqual(p.read_text(), expect)
        log = self.log()
        self.assertIn("2026-12-01", log)
        for s in ("goal body", "notes body", "review body", "2026-12-02"):
            self.assertNotIn(s, log)

    def test_s5_lookalike_and_non_ticket_ignored(self):
        t = self.write("docs/tickets/T900-x.md",
                       FM + "## Verification notes\nnotes\n\n## Verify 2026-12-02\nRESULT S1: pass\n")
        bl = self.write("docs/backlog.md", "# Backlog\n## Verify one\na\n## Verify two\nb\n")
        before = (t.read_bytes(), bl.read_bytes())
        self.hook("docs/tickets/T900-x.md")
        self.hook("docs/backlog.md")
        self.assertEqual((t.read_bytes(), bl.read_bytes()), before)
        self.assertIsNone(self.log())


class Budget(Base):
    def setUp(self):
        super().setUp()
        self.write("tools/x.py", "x = 0\n")
        self.sh("git add -A && git commit -qm A")
        a = self.sh("git rev-parse --short HEAD").strip()
        self.write("docs/tickets/T900-x.md",
                   f"---\nid: T900\nstatus: building\n---\n## Base validation\nTEST SHA: {a}\n\n"
                   "## Files\nbudget: 50\n- tools/x.py\n")
        self.write("docs/notes.md", "")
        self.sh("git add -A && git commit -qm B")

    def guard(self, src_lines):
        self.write("tools/x.py", "".join(f"x{i} = {i}\n" for i in range(src_lines)))
        self.write("docs/notes.md", "".join(f"line {i}\n" for i in range(300)))
        self.sh("git add -A && git commit -qm C")
        r = subprocess.run(["python3", str(GUARD), "docs/tickets/T900-x.md", "--root", str(self.root)],
                           capture_output=True, text=True, check=False)
        return r.stdout

    def test_s6_docs_churn_not_counted(self):
        out = self.guard(10)
        self.assertNotIn("changed lines in non-test files", out)

    def test_s7_non_docs_churn_still_counts(self):
        out = self.guard(60)
        # 60 added lines + 1 removed original line = 61 changed; docs/ must not add to it
        self.assertRegex(out, r"WARN \d+ changed lines in non-test files, budget 50")
        n = int(__import__("re").search(r"WARN (\d+) changed lines", out).group(1))
        self.assertTrue(60 <= n <= 61, out)


if __name__ == "__main__":
    unittest.main()

"""T007 acceptance: frontmatter trailing comments. Run: python3 -m unittest discover features"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import wflib as wf


class FrontmatterComments(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "docs" / "tickets").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", "-b", "feat"], cwd=self.root, check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, fm):
        p = self.root / "docs" / "t.md"
        p.write_text(f"---\n{fm}\n---\n## Goal\nx\n")
        return p

    def test_s1_design_gate_accepts_commented_approved(self):
        (self.root / "docs" / "design.md").write_text(
            "---\nstatus: approved     # draft | approved. /roadmap sets approved ...\n"
            "mockup: https://claude.ai/artifact/x\n---\n# Design\n")
        inp = {"session_id": "s1", "cwd": str(self.root), "tool_name": "Write",
               "tool_input": {"file_path": str(self.root / "docs" / "backlog.md"), "content": "# Backlog"}}
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root), "WF_NO_NOTIFY": "1"}
        r = subprocess.run(["python3", str(ROOT / "hooks" / "pre_tool.py")], input=json.dumps(inp),
                           capture_output=True, text=True, env=env, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout) if r.stdout.strip() else None
        decision = out["hookSpecificOutput"]["permissionDecision"] if out else "allow"
        self.assertEqual(decision, "allow", r.stdout)

    def test_s2_list_and_comment_only(self):
        p = self.write("id: T1\nrisk: [input]     # parses shell commands\nui:   # true when ...")
        meta, _ = wf.read(p)
        self.assertEqual(meta["risk"], ["input"])
        self.assertEqual(meta["ui"], "")

    def test_s3_hash_in_value_kept(self):
        p = self.write("mockup: https://claude.ai/artifact/abc#screen2   # list several as [url1, url2]")
        meta, _ = wf.read(p)
        self.assertEqual(meta["mockup"], "https://claude.ai/artifact/abc#screen2")

    def test_s4_set_field_keeps_comment(self):
        p = self.write("id: T1\nstatus: draft     # draft | approved")
        wf.set_field(p, "status", "approved")
        self.assertIn("status: approved     # draft | approved\n", p.read_text())
        meta, _ = wf.read(p)
        self.assertEqual(meta["status"], "approved")


if __name__ == "__main__":
    unittest.main()

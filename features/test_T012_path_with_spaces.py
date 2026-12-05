"""T012 S1-S3: backtick-quoted TESTS paths with spaces are one path; the ready gate refuses missing paths."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import wflib as wf
from test_T004_post_hoc_lock import EDIT, HOOK, ORIG, LockCase

SPACED = "features/te st.py"


class PathWithSpaces(LockCase):
    def commit_spaced(self):
        self.write(SPACED, ORIG)
        self.sh("git add -A && git commit -qm spaced")
        return self.sh("git rev-parse --short HEAD").strip()

    def test_s1_backtick_span_is_one_path(self):
        body = ("## Base validation\nTEST SHA: abc1234\n"
                f"TESTS: features/a.py `{SPACED}`, features/b.py\n")
        self.assertEqual(wf.test_paths(body), ["features/a.py", SPACED, "features/b.py"])
        self.assertEqual(wf.test_baselines(body),
                         {"features/a.py": "abc1234", SPACED: "abc1234", "features/b.py": "abc1234"})

    def test_s2_locked_spaced_test_restored(self):
        sha = self.commit_spaced()
        self.ticket(bv=f"TEST SHA: {sha}\nTESTS: `{SPACED}`\n")
        self.write(SPACED, EDIT)
        out = self.hook()
        self.assertEqual((self.root / SPACED).read_text(), ORIG)
        self.assertBlocked(out, SPACED, "T900")

    def test_s3_ready_gate_refuses_missing_path(self):
        sha = self.commit_spaced()
        self.ticket(status="ready", bv=f"TEST SHA: {sha}\nTESTS: {SPACED}\n")
        tpath = self.root / "docs/tickets/T900-x.md"
        inp = {"session_id": "s1", "cwd": str(self.root), "tool_name": "Write",
               "tool_input": {"file_path": str(tpath)}, "tool_response": {}}
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root), "WF_NO_NOTIFY": "1"}
        r = subprocess.run(["python3", str(HOOK)], check=False, input=json.dumps(inp),
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout) if r.stdout.strip() else None
        self.assertIn("status: draft", tpath.read_text())
        self.assertBlocked(out, "features/te")


if __name__ == "__main__":
    unittest.main()

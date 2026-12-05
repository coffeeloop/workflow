"""T004 S1-S7: the PostToolUse hook restores edited/deleted locked acceptance tests after a Bash call."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "hooks" / "post_tool.py"
ORIG = "def test_x():\n    assert True\n"
EDIT = "def test_x():\n    pass  # weakened\n"


class LockCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.sh("git init -q -b feat && git config user.email t@t && git config user.name t")
        self.write("features/test_x.py", ORIG)
        self.sh("git add -A && git commit -qm A")
        self.a = self.sh("git rev-parse --short HEAD").strip()

    def tearDown(self):
        self.tmp.cleanup()

    def sh(self, cmd):
        return subprocess.run(cmd, shell=True, cwd=self.root, capture_output=True, text=True, check=True).stdout

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def ticket(self, status="building", bv=None, tid="T900"):
        bv = f"TEST SHA: {self.a}\nTESTS: features/test_x.py\n" if bv is None else bv
        self.write(f"docs/tickets/{tid}-x.md", f"---\nid: {tid}\nstatus: {status}\n---\n## Base validation\n{bv}")

    def hook(self):
        inp = {"session_id": "s1", "cwd": str(self.root), "tool_name": "Bash",
               "tool_input": {"command": "true"}, "tool_response": {"stdout": "", "stderr": ""}}
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root), "WF_NO_NOTIFY": "1"}
        r = subprocess.run(["python3", str(HOOK)], check=False, input=json.dumps(inp),
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else None

    def events(self, name="test_lock"):
        f = self.root / ".claude" / "workflow-state" / "events.jsonl"
        if not f.exists():
            return []
        return [e for e in map(json.loads, f.read_text().splitlines()) if e["event"] == name]

    def assertBlocked(self, out, *needles):
        self.assertIsNotNone(out, "hook was silent")
        self.assertEqual(out.get("decision"), "block")
        for n in needles:
            self.assertIn(n, out["reason"])


class PostHocLock(LockCase):
    def test_s1_edit_restored_and_blocked(self):
        self.ticket()
        self.write("features/test_x.py", EDIT)
        out = self.hook()
        self.assertEqual((self.root / "features/test_x.py").read_text(), ORIG)
        self.assertBlocked(out, "features/test_x.py", "T900", "[CLARIFICATION NEEDED]")
        self.assertTrue(self.events())

    def test_s1_committed_edit_restored(self):
        self.ticket()
        self.write("features/test_x.py", EDIT)
        self.sh("git add -A && git commit -qm sneaky")
        out = self.hook()
        self.assertEqual((self.root / "features/test_x.py").read_text(), ORIG)
        self.assertBlocked(out, "features/test_x.py", "T900")

    def test_s2_deleted_restored(self):
        self.ticket()
        (self.root / "features/test_x.py").unlink()
        out = self.hook()
        self.assertEqual((self.root / "features/test_x.py").read_text(), ORIG)
        self.assertBlocked(out, "features/test_x.py")

    def test_s3_each_test_to_own_baseline(self):
        y1, y2 = "def test_y():\n    assert 1\n", "def test_y():\n    assert 2\n"
        self.write("features/test_y.py", y1)
        self.sh("git add -A && git commit -qm Y1")
        self.write("features/test_y.py", y2)
        self.sh("git add -A && git commit -qm Y2")
        b = self.sh("git rev-parse --short HEAD").strip()
        self.ticket(bv=f"TEST SHA: {self.a}\nTESTS: features/test_x.py\nTEST SHA: {b}\nTESTS: features/test_y.py\n")
        self.write("features/test_y.py", "def test_y():\n    pass\n")
        out = self.hook()
        self.assertEqual((self.root / "features/test_y.py").read_text(), y2)
        self.assertBlocked(out, "features/test_y.py")

    def test_s4_nothing_changed(self):
        self.ticket()
        self.sh("git add -A && git commit -qm t")
        out = self.hook()
        self.assertTrue(out is None or out.get("decision") != "block", out)
        self.assertEqual((self.root / "features/test_x.py").read_text(), ORIG)
        self.assertEqual(self.events(), [])

    def test_s4_no_locked_ticket(self):
        out = self.hook()
        self.assertTrue(out is None or out.get("decision") != "block", out)
        self.assertEqual(self.events(), [])

    def test_s5_unlocked_statuses_free(self):
        for status in ("draft", "ready", "done"):
            with self.subTest(status=status):
                self.ticket(status=status)
                self.write("features/test_x.py", EDIT)
                out = self.hook()
                self.assertEqual((self.root / "features/test_x.py").read_text(), EDIT)
                self.assertTrue(out is None or out.get("decision") != "block", out)
                self.assertEqual(self.events(), [])

    def test_s6_new_untracked_file_reported_not_deleted(self):
        self.ticket(bv=f"TEST SHA: {self.a}\n")
        self.write("features/test_new.py", ORIG)
        out = self.hook()
        self.assertTrue((self.root / "features/test_new.py").exists())
        self.assertBlocked(out, "features/test_new.py")

    def test_s7_unknown_sha_blocks(self):
        self.ticket(bv="TEST SHA: deadbeef\nTESTS: features/test_x.py\n")
        out = self.hook()
        self.assertBlocked(out, "T900", "deadbeef")


if __name__ == "__main__":
    unittest.main()

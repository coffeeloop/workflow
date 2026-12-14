"""T112 S1-S4: tools/ci_wait.py --sha needs a full SHA and compares it for equality with the PR head."""
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "tools" / "ci_wait.py"
H = "0123456789abcdef0123456789abcdef01234567"
K = "fedcba9876543210" * 4
FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
a = sys.argv[1:]
sub = a[1] if len(a) > 1 else ""
with Path(os.environ["FAKE_GH_LOG"]).open("a") as f:
    f.write(json.dumps(a) + "\n")
seqfile = Path(os.environ["FAKE_GH_SEQ"] if sub != "view" else os.environ["FAKE_GH_VIEW"])
if not seqfile.exists():
    sys.stderr.write("fake gh: no sequence for " + sub + "\n")
    sys.exit(1)
seq = json.loads(seqfile.read_text())
cnt = Path(os.environ["FAKE_GH_COUNT"] + "." + sub)
n = int(cnt.read_text()) if cnt.exists() else 0
cnt.write_text(str(n + 1))
r = seq[min(n, len(seq) - 1)]
sys.stdout.write(r["out"])
sys.stderr.write(r.get("err", ""))
sys.exit(r["code"])
'''
PASS = [{"out": json.dumps([{"name": "ci", "bucket": "pass", "link": "https://x/run/ci"}]), "code": 0}]


class Base(unittest.TestCase):
    def run_tool(self, head, *args):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        bindir = root / "bin"
        bindir.mkdir()
        (bindir / "gh").write_text(FAKE_GH)
        (bindir / "gh").chmod(0o755)
        (root / "seq.json").write_text(json.dumps(PASS))
        (root / "view.json").write_text(json.dumps([{"out": json.dumps({"headRefOid": head}), "code": 0}]))
        repo = root / "repo"
        repo.mkdir()
        self.log = root / "gh.log"
        env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}",
               "FAKE_GH_SEQ": str(root / "seq.json"), "FAKE_GH_VIEW": str(root / "view.json"),
               "FAKE_GH_COUNT": str(root / "count"), "FAKE_GH_LOG": str(self.log)}
        t = time.monotonic()
        r = subprocess.run(["python3", str(TOOL), "12", "--root", str(repo), *args], capture_output=True,
                           text=True, check=False, env=env, timeout=30)
        self.elapsed = time.monotonic() - t
        return r.returncode, r.stdout + r.stderr

    def calls(self):
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    def subs(self):
        return [c[1] for c in self.calls() if len(c) > 1]

    def assert_refused(self, code, out):
        self.assertEqual(code, 2, out)
        self.assertRegex(out, r"(?m)^REASON ")
        self.assertNotIn("CI pr 12: pass", out)
        self.assertNotIn("Traceback", out)


class ShaGuard(Base):
    def test_S1_empty_sha_is_refused(self):
        """S1 An empty --sha is refused, not ignored."""
        code, out = self.run_tool(H, "--sha", "", "--interval", "0.05", "--timeout", "1")
        self.assert_refused(code, out)
        self.assertRegex(out, r"(?m)^REASON .*--sha")
        self.assertNotIn("checks", self.subs())

    def test_S2_short_nonhex_overlong_sha_refused_before_gh(self):
        """S2 Short, non-hex or overlong --sha is refused before any gh call."""
        for v in (H[:1], H[:7], H[:39] + "g", H + "0"):
            with self.subTest(sha=v):
                code, out = self.run_tool(H, "--sha", v, "--interval", "0.05", "--timeout", "1")
                self.assert_refused(code, out)
                self.assertIn(v, out)
                self.assertEqual(self.calls(), [])

    def test_S3_only_the_full_sha_matches(self):
        """S3 Equality on full SHA; case-insensitive; 64-hex ok; near-miss times out."""
        for v in (H, H.upper()):
            with self.subTest(sha=v):
                code, out = self.run_tool(H, "--sha", v, "--interval", "0.05", "--timeout", "2")
                self.assertIn("CI pr 12: pass", out)
                self.assertEqual(code, 0, out)
        code, out = self.run_tool(K, "--sha", K, "--interval", "0.05", "--timeout", "2")
        self.assertIn("CI pr 12: pass", out)
        self.assertEqual(code, 0, out)
        near = H[:39] + ("0" if H[39] != "0" else "1")
        code, out = self.run_tool(H, "--sha", near, "--interval", "0.05", "--timeout", "0.5")
        self.assertIn("CI pr 12: timeout", out)
        self.assertRegex(out, r"(?m)^REASON .*" + near)
        self.assertNotIn("CI pr 12: pass", out)
        self.assertEqual(code, 3, out)

    def test_S4_empty_or_short_head_is_an_error(self):
        """S4 An empty or short PR headRefOid is an error, never a match."""
        for head in ("", H[:7]):
            with self.subTest(head=head):
                code, out = self.run_tool(head, "--sha", H, "--interval", "0.05", "--timeout", "1")
                self.assert_refused(code, out)
                self.assertNotIn("checks", self.subs())


if __name__ == "__main__":
    unittest.main()

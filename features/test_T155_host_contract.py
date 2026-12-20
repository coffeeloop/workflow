"""T155: one host contract (tools/hosts) runs a prompt headless; claude and codex are modules behind it."""
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import hosts


class HostContract(unittest.TestCase):
    def fake(self, name, body):
        d = Path(tempfile.mkdtemp())
        p = d / name
        p.write_text("#!/bin/sh\n" + body)
        p.chmod(p.stat().st_mode | stat.S_IEXEC)
        self.addCleanup(lambda: [f.unlink() for f in d.iterdir()] and d.rmdir())
        return {**os.environ, "PATH": f"{d}:{os.environ['PATH']}"}

    def test_claude_passes_model_cwd_and_usage(self):
        env = self.fake("claude", 'echo "RESULT $* $(pwd -P)"; cat >/dev/null')
        cwd = Path(tempfile.mkdtemp()).resolve()
        r = hosts.run("claude", "hi", model="sonnet", tier="standard", cwd=cwd, timeout=10, env=env)
        self.assertEqual(r.returncode, 0)
        self.assertIn("--model sonnet", r.text)
        self.assertIn(str(cwd), r.text)
        self.assertEqual({k: r.usage[k] for k in ("host", "model", "tier")},
                         {"host": "claude", "model": "sonnet", "tier": "standard"})
        self.assertGreaterEqual(r.usage["seconds"], 0)

    def test_codex_reads_last_message_file(self):
        env = self.fake("codex", 'while [ $# -gt 0 ]; do [ "$1" = -o ] && f=$2; shift; done; echo "RESULT ok" > "$f"; cat >/dev/null')
        r = hosts.run("codex", "hi", cwd=".", timeout=10, env=env)
        self.assertEqual(r.text.strip(), "RESULT ok")

    def test_timeout_and_missing_binary(self):
        env = self.fake("claude", "sleep 30")
        self.assertTrue(hosts.run("claude", "hi", timeout=1, env=env).timed_out)
        self.assertTrue(hosts.run("codex", "hi", timeout=1, env={"PATH": "/nonexistent"}).missing)

    def test_unknown_host(self):
        with self.assertRaises(ValueError):
            hosts.run("nope", "hi")


if __name__ == "__main__":
    unittest.main()

"""T123 S1-S4: skills, agents and hooks reach every tool through `bin/wf <verb>`, never a tools/ path."""
import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OLD = "CLAUDE_PLUGIN_ROOT}/tools"
NEW = "${CLAUDE_PLUGIN_ROOT}/bin/wf"
STEMS = sorted(p.stem for p in (REPO / "tools").glob("*.py") if p.stem != "wflib")

# Tool calls each skill made on base (tools/<stem>.py, `_` -> `-`).
EXPECTED = {
    "audit": {"audit", "backlog"},
    "autorun": {"autorun"},
    "build": {"backlog", "gate", "ghproject", "guard-diff", "render-status", "run-verb", "smoke"},
    "init-project": {"ci-gen", "ci-protect", "ghproject"},
    "retro": {"ledger", "replay"},
    "roadmap": {"backlog"},
    "ship": {"ci-wait", "ghproject", "ledger"},
    "ticket": {"enqueue", "ghproject"},
    "wrap": {"render-status"},
}


def caller_files():
    out = sorted((REPO / "skills").rglob("*.md")) + sorted((REPO / "agents").glob("*.md"))
    out += sorted((REPO / "hooks").glob("*.py")) + sorted((REPO / "hooks").glob("*.sh"))
    out.append(REPO / "hooks" / "hooks.json")
    return [p for p in out if p.is_file()]


def wf_verbs():
    r = subprocess.run([sys.executable, str(REPO / "bin" / "wf"), "--help"], capture_output=True, text=True,
                       check=False)
    return {ln.split()[1] for ln in r.stdout.splitlines() if ln.startswith("VERB ")}


class Callers(unittest.TestCase):
    def test_S1_no_caller_uses_plugin_tools_path(self):
        files = caller_files()
        self.assertTrue(files)
        left = [f"{p.relative_to(REPO)}:{i}" for p in files
                for i, ln in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if OLD in ln]
        self.assertEqual(left, [], f"{len(left)} leftover tools/ paths")

    def test_S2_skill_calls_are_real_verbs_and_none_lost(self):
        verbs = wf_verbs()
        self.assertIn("render-status", verbs)
        for skill, want in EXPECTED.items():
            with self.subTest(skill=skill):
                text = (REPO / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
                got = re.findall(re.escape(NEW) + r"\s+([A-Za-z0-9_-]+)", text)
                self.assertTrue(got, f"{skill} has no bin/wf calls")
                for v in got:
                    self.assertIn(v, verbs, f"{skill} names unknown or non-hyphenated verb {v!r}")
                self.assertEqual(set(got), want, f"{skill} verb set changed")

    def test_S3_hooks_spawn_tools_through_bin_wf(self):
        for name, verb in (("pre_tool", "ledger"), ("session_start", "ghproject"), ("post_tool", "gate")):
            with self.subTest(hook=name):
                text = (REPO / "hooks" / f"{name}.py").read_text(encoding="utf-8")
                self.assertRegex(text, r'"bin"\s*/\s*"wf"|bin/wf', f"{name} does not use bin/wf")
                self.assertIn(f'"{verb}"', text, f"{name} does not pass verb {verb}")
        for p in sorted((REPO / "hooks").glob("*.py")):
            text = p.read_text(encoding="utf-8")
            for stem in STEMS:
                with self.subTest(hook=p.name, tool=stem):
                    self.assertNotIn(f'"{stem}.py"', text)
                    self.assertNotRegex(text, rf'"tools"\s*/\s*"{stem}\.py"')

    def test_S4_architecture_states_bin_wf_rule(self):
        text = (REPO / "docs" / "architecture.md").read_text(encoding="utf-8")
        self.assertNotIn(OLD, text)
        layers = [ln for ln in text.splitlines() if "skills/*/SKILL.md" in ln]
        self.assertTrue(layers, "no skills Layers line")
        self.assertTrue(any(NEW in ln for ln in layers), layers)
        inv = [ln for ln in text.splitlines() if ln.startswith("- Plugin paths")]
        self.assertTrue(inv, "no plugin-path invariant")
        self.assertIn(NEW, inv[0])


if __name__ == "__main__":
    unittest.main()

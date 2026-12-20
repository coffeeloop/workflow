"""T154 (decision 0009 D1): prompts name tiers; .workflow/models.yaml maps tier -> model per host.

S1 the map decides the generated model. S2 a vendor model name in prompts/ fails gen. S3 this repo's prompts are
clean and its generated files are current. S4 bad tier/map input writes nothing. S5 host-run takes the model from the
map: a project override wins, a mapped codex tier becomes `-m`.
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_T127_codex_runner as t127  # stub hosts + runner helpers only

REPO = Path(__file__).resolve().parent.parent
WF = REPO / "bin" / "wf"
ROLE = "---\nname: demo\ndescription: Demo role.\ntier: standard\neffort: medium\nclaude:\n  omitClaudeMd: true\n---\nDo X.\n"
SKILL = "---\nname: sk\ndescription: Demo skill.\ntier: deep\n---\n# /sk\nBody.\n"


def gen(root, *args):
    r = subprocess.run([sys.executable, str(WF), "gen", "--host", "claude", "--root", str(root), *args],
                       capture_output=True, text=True, check=False)
    return r.returncode, r.stdout + r.stderr


class Gen(unittest.TestCase):
    def make(self, models="claude:\n  deep: big\n  standard: mid\n  fast: tiny\n", role=ROLE, skill=SKILL):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        (root / "prompts/roles").mkdir(parents=True)
        (root / "prompts/skills").mkdir()
        (root / "prompts/roles/demo.md").write_text(role)
        (root / "prompts/skills/sk.md").write_text(skill)
        if models is not None:
            (root / ".workflow").mkdir()
            (root / ".workflow/models.yaml").write_text(models)
        return root

    def tree(self, root):
        return {str(p.relative_to(root)): p.read_text() for p in sorted(root.rglob("*.md")) if "prompts" not in p.parts}

    def test_s1_map_decides_the_model(self):
        root = self.make()
        self.assertEqual(gen(root)[0], 0)
        agent = (root / "agents/demo.md").read_text()
        self.assertIn("\nmodel: mid\neffort: medium\nomitClaudeMd: true\n", agent)
        self.assertIn("\nmodel: big\n", (root / "skills/sk/SKILL.md").read_text())
        (root / ".workflow/models.yaml").write_text("claude:\n  deep: huge\n  standard: other\n")
        self.assertEqual(gen(root, "--check")[0], 1, "an edited map is drift until regenerated")
        self.assertEqual(gen(root)[0], 0)
        self.assertIn("\nmodel: other\n", (root / "agents/demo.md").read_text())
        self.assertIn("\nmodel: huge\n", (root / "skills/sk/SKILL.md").read_text())
        self.assertEqual(gen(root, "--check")[0], 0)

    def test_s1_unmapped_tier_leaves_the_host_default(self):
        root = self.make(models="claude:\n  deep: big\n")
        self.assertEqual(gen(root)[0], 0)
        agent = (root / "agents/demo.md").read_text()
        self.assertNotIn("model:", agent)
        self.assertIn("effort: medium", agent)

    def test_s2_vendor_name_fails_and_writes_nothing(self):
        for text in ("Run this on Opus.\n", "Use claude-sonnet-5-5 here.\n", "ask GPT-5 or Gemini\n"):
            with self.subTest(text=text):
                root = self.make(role=ROLE + text)
                code, out = gen(root)
                self.assertEqual(code, 2, out)
                self.assertRegex(out, r"(?m)^VENDOR prompts/roles/demo\.md:\d+ \S+")
                self.assertIn("REASON vendor model name in prompts/", out)
                self.assertEqual(self.tree(root), {})
                code, out = gen(root, "--check")
                self.assertEqual(code, 2, out)

    def test_s2_vendor_name_in_frontmatter_fails(self):
        root = self.make(role=ROLE.replace("tier: standard", "tier: standard\nclaude-model: claude-haiku-5-5"))
        self.assertEqual(gen(root)[0], 2)
        root = self.make(skill=SKILL.replace("Demo skill.", "Run on Opus."))
        self.assertEqual(gen(root)[0], 2)

    def test_s3_this_repos_prompts_are_clean_and_current(self):
        for f in (REPO / "prompts").rglob("*.md"):
            self.assertIsNone(re.search(r"(?i)\b(opus|sonnet|haiku|fable|gemini|gpt-?\d)", f.read_text()), f)
        code, out = gen(REPO, "--check")
        self.assertEqual(code, 0, out)
        models = (REPO / ".workflow/models.yaml").read_text()
        for tier in ("deep", "standard", "fast"):
            self.assertRegex(models, rf"(?m)^  {tier}: \S+")

    def test_s4_bad_input_writes_nothing(self):
        cases = {
            "unknown tier in source": {"role": ROLE.replace("standard", "medium")},
            "unknown effort": {"role": ROLE.replace("effort: medium", "effort: huge")},
            "unknown tier in map": {"models": "claude:\n  big: x\n"},
            "host maps to a string": {"models": "claude: opus\n"},
        }
        for label, kw in cases.items():
            with self.subTest(label):
                root = self.make(**kw)
                code, out = gen(root)
                self.assertEqual(code, 2, out)
                self.assertRegex(out, r"(?m)^REASON ")
                self.assertNotIn("Traceback", out)
                self.assertEqual(self.tree(root), {})

    def test_s4_tier_without_a_map_file_is_allowed(self):
        root = self.make(models=None)
        self.assertEqual(gen(root)[0], 0)
        self.assertNotIn("model:", (root / "agents/demo.md").read_text())


class HostRunTiers(unittest.TestCase):
    # stub hosts and runner helpers come from the T127 harness; its own tests are not inherited
    setUp, _reap, harness, mode, calls, run_wf = (t127.CodexRun.setUp, t127.CodexRun._reap, t127.CodexRun.harness,
                                                  t127.CodexRun.mode, t127.CodexRun.calls, t127.CodexRun.run_wf)

    def model_args(self, name):
        (call,) = self.calls(name)
        a = call["argv"]
        return [a[i + 1] for i, x in enumerate(a) if x in ("--model", "-m")]

    def test_s5_default_map_picks_the_claude_model(self):
        r = self.run_wf("builder", "--task", "T999", "--root", str(self.repo))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.model_args("claude"), ["sonnet"])

    def test_s5_project_override_wins(self):
        (self.repo / ".workflow").mkdir()
        (self.repo / ".workflow/models.yaml").write_text("claude:\n  standard: my-model\n")
        r = self.run_wf("builder", "--task", "T999", "--root", str(self.repo))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.model_args("claude"), ["my-model"])

    def test_s5_mapped_codex_tier_becomes_dash_m(self):
        self.harness("host: codex\n")
        (self.repo / ".workflow").mkdir()
        (self.repo / ".workflow/models.yaml").write_text("codex:\n  standard: cx-mid\n")
        r = self.run_wf("builder", "--task", "T999", "--root", str(self.repo))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.model_args("codex"), ["cx-mid"])
        self.assertEqual(self.calls("claude"), [])

    def test_s5_bad_map_stops_the_step(self):
        (self.repo / ".workflow").mkdir()
        (self.repo / ".workflow/models.yaml").write_text("claude:\n  big: x\n")
        r = self.run_wf("builder", "--task", "T999", "--root", str(self.repo))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"(?m)^STOP builder: models\.yaml: ")
        self.assertEqual(self.calls("claude"), [])


if __name__ == "__main__":
    unittest.main()

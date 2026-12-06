"""T086 acceptance: tools/wflib.py is a facade over the stdlib-only package tools/wfcore/."""
import ast
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOLS = REPO / "tools"
WFCORE = TOOLS / "wfcore"

# Snapshot of public module-level names defined in tools/wflib.py at base.
BASE_NAMES = [
    'STATUSES', 'LOCKED', 'FM', 'SC', 'RES', 'TESTS', 'TEST_SHA', 'DRY_RUN', 'BLOCKED', 'MARKERS', 'read',
    'FENCE', 'heading_mask', 'fence_scan', 'sections', 'design_input_problem', 'dry_run', 'base_not_failing',
    'set_field', 'VERIFY_HEAD', 'rotate_verify', 'append_section', 'tickets', 'parse', 'missing_at_sha',
    'test_paths', 'test_sha', 'test_baselines', 'locked_tests', 'is_under', 'state_dir', 'actor',
    'session_ticket', 'remember_ticket', 'log_event', 'load_json', 'hook_input', 'project_root', 'rel_to',
    'emit', 'pre_decision', 'notify', 'today', 'parse_yaml', 'harness', 'console_allow', 'ERROR_LINE',
    'error_lines', 'git_out', 'logs_dir', 'write_run', 'e2e_problems', 'port_busy', 'busy_ports',
    'CELL_SPLIT', 'table', 'FROM', 'findings',
]
ANCHORS = ["parse", "set_field", "parse_yaml", "git_out", "log_event", "table"]

BYPATH = r"""
import importlib.util, json, sys
p = sys.argv[1]
assert not any(x.rstrip('/').endswith('tools') for x in sys.path), sys.path
spec = importlib.util.spec_from_file_location("wflib_bypath", p)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
mods = {k: v for k, v in sys.modules.items() if k == "wfcore" or k.startswith("wfcore.")}
out = {}
for n in json.loads(sys.argv[2]):
    if not hasattr(m, n):
        out[n] = "MISSING"
        continue
    o = getattr(m, n)
    out[n] = [k for k, v in mods.items() if k != "wfcore" and getattr(v, n, None) is o]
print(json.dumps(out))
"""


def _audit_copy():
    tmp = Path(tempfile.mkdtemp(prefix="t086-"))
    ign = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(TOOLS, tmp / "tools", ignore=ign)
    shutil.copytree(REPO / "hooks", tmp / "hooks", ignore=ign)
    (tmp / "docs").mkdir()
    shutil.copy(REPO / "docs" / "architecture.md", tmp / "docs" / "architecture.md")
    g = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(g + ["init", "-q"], cwd=tmp, check=True)
    subprocess.run(g + ["add", "-A"], cwd=tmp, check=True)
    subprocess.run(g + ["commit", "-qm", "x"], cwd=tmp, check=True)
    r = subprocess.run([sys.executable, str(tmp / "tools" / "audit.py"), str(tmp)],
                       capture_output=True, text=True, check=False)
    return tmp, r


def _split_lines(r):
    return [ln for ln in (r.stdout + r.stderr).splitlines() if ln.startswith("FINDING")]


def _is_split_file(line):
    return re.search(r"tools/wflib\.py|tools/wfcore/", line) is not None


class SplitWflib(unittest.TestCase):
    def test_s1_every_name_from_wfcore_both_routes(self):
        self.assertTrue(WFCORE.is_dir(), "tools/wfcore missing")
        self.assertTrue(list(WFCORE.glob("*.py")), "tools/wfcore has no modules")
        # Route 1: import wflib with tools/ on sys.path (in a subprocess to keep this process clean).
        code = (  # noqa: UP031
            "import sys, json; sys.path.insert(0, %r); import wflib, wfcore\n"
            "mods = {k: v for k, v in sys.modules.items() if k.startswith('wfcore.')}\n"
            "out = {}\n"
            "for n in json.loads(%r):\n"
            "    if not hasattr(wflib, n): out[n] = 'MISSING'; continue\n"
            "    o = getattr(wflib, n)\n"
            "    out[n] = [k for k, v in mods.items() if getattr(v, n, None) is o]\n"
            "print(json.dumps(out))\n"
        ) % (str(TOOLS), json.dumps(BASE_NAMES))
        r1 = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd="/", check=False)
        self.assertEqual(r1.returncode, 0, r1.stderr)
        # Route 2: by path, fresh interpreter, tools/ not on sys.path.
        r2 = subprocess.run([sys.executable, "-I", "-c", BYPATH, str(TOOLS / "wflib.py"),
                             json.dumps(BASE_NAMES)], capture_output=True, text=True, cwd="/", check=False)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        for label, r in (("import", r1), ("by-path", r2)):
            res = json.loads(r.stdout.strip().splitlines()[-1])
            missing = [n for n, v in res.items() if v == "MISSING"]
            self.assertEqual(missing, [], f"{label}: missing names")
            orphan = [n for n, v in res.items() if v != "MISSING" and not v]
            self.assertEqual(orphan, [], f"{label}: not the same object as any wfcore attribute")
            homes = []
            for a in ANCHORS:
                homes.append(res[a])
            # six anchors live in six different modules: need a distinct-representative assignment
            self.assertTrue(self._distinct(homes), f"{label}: anchors share a module: {homes}")

    @staticmethod
    def _distinct(homes, used=()):
        if not homes:
            return True
        return any(SplitWflib._distinct(homes[1:], used + (m,)) for m in homes[0] if m not in used)

    def test_s2_no_size_findings_for_split_files(self):
        self.assertTrue(list(WFCORE.glob("*.py")), "tools/wfcore has no modules")
        tmp, r = _audit_copy()
        try:
            self.assertIn(r.returncode, (0, 1), r.stderr)
            bad = [ln for ln in _split_lines(r)
                   if re.match(r"FINDING (file-size|function-size) ", ln) and _is_split_file(ln)]
            self.assertEqual(bad, [])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_s3_stdlib_only_and_layer_rules(self):
        mods = sorted(WFCORE.glob("*.py"))
        self.assertTrue(mods, "tools/wfcore has no modules")
        tools = {p.stem for p in TOOLS.glob("*.py")}
        for p in mods:
            for node in ast.walk(ast.parse(p.read_text())):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom):
                    self.assertEqual(node.level, 0, f"{p.name}: relative import")
                    names = [node.module or ""]
                for n in names:
                    top = n.split(".")[0]
                    self.assertNotEqual(top, "wflib", f"{p.name} imports wflib")
                    self.assertFalse(top in tools and top != "wfcore", f"{p.name} imports tool {top}")
                    self.assertTrue(top == "wfcore" or top in sys.stdlib_module_names,
                                    f"{p.name} imports non-stdlib {n}")
        arch = (REPO / "docs" / "architecture.md").read_text()
        m = re.search(r"```layers\n(.*?)```", arch, re.DOTALL)
        self.assertIsNotNone(m, "no layers block")
        self.assertRegex(m.group(1), r"tools/wfcore/\*\.py", "layers block lacks wfcore rule")
        tmp, r = _audit_copy()
        try:
            self.assertIn(r.returncode, (0, 1), r.stderr)
            bad = [ln for ln in _split_lines(r) if ln.startswith("FINDING layer") and _is_split_file(ln)]
            self.assertEqual(bad, [])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()

"""T065 S1-S8: tools/audit.py measures code structure and writes docs/AUDIT.md."""
import subprocess
import tempfile
import unittest
from pathlib import Path

AUDIT = Path(__file__).resolve().parent.parent / "tools" / "audit.py"


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True)


def make_repo(base, name, files, extra_commits=()):
    """Create a git repo with `files` {path: text} committed; extra_commits = [{path: text}, ...]."""
    root = Path(base) / name
    root.mkdir(parents=True)
    git(root, "init", "-q")
    git(root, "config", "user.name", "t")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "commit.gpgsign", "false")
    for i, batch in enumerate([files, *extra_commits]):
        write(root, batch)
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", f"c{i}")
    return root


def write(root, files):
    for path, text in files.items():
        p = Path(root) / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


def lines(prefix, n):
    return "".join(f"{prefix}_{i} = {i}\n" for i in range(n))


def metric_row(audit_md, name):
    for line in audit_md.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.lstrip().startswith("|") and cells and cells[0] == name:
            return cells
    return None


def section(audit_md, heading):
    out, on = [], False
    for line in audit_md.splitlines():
        if line.startswith("## "):
            on = line.strip() == heading
            continue
        if on:
            out.append(line)
    return "\n".join(out)


class AuditMetrics(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def audit(self, root):
        return subprocess.run(["python3", str(AUDIT), str(root)], capture_output=True, text=True, check=False)

    def findings(self, r, metric=None):
        out = [x for x in r.stdout.splitlines() if x.startswith("FINDING ")]
        if metric:
            out = [x for x in out if x.split()[1] == metric]
        return out

    def test_s1_oversize_file(self):
        root = make_repo(self.base, "r", {"big.py": lines("big", 401), "ok.py": lines("ok", 400)})
        r = self.audit(root)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("FINDING file-size big.py:1 401", r.stdout.splitlines())
        self.assertEqual(self.findings(r, "file-size"), ["FINDING file-size big.py:1 401"])

    def test_s2_oversize_function(self):
        a = "import os\n\ndef long_one():\n" + "".join(f"    v{i} = {i}\n" for i in range(60))
        a += "\ndef short_one():\n" + "".join(f"    w{i} = {i}\n" for i in range(59))
        b = "function big() {\n" + "".join(f"  let q{i} = {i};\n" for i in range(59)) + "}\n"
        root = make_repo(self.base, "r", {"a.py": a, "b.js": b})
        r = self.audit(root)
        out = r.stdout.splitlines()
        self.assertIn("FINDING function-size a.py:3 61", out, r.stdout + r.stderr)
        self.assertIn("FINDING function-size b.js:1 61", out, r.stdout + r.stderr)
        self.assertEqual(len(self.findings(r, "function-size")), 2, r.stdout)

    def test_s3_duplicate_window(self):
        block = "".join(f"shared_line_{i} = compute({i})\n" for i in range(6))
        x = block + lines("xonly", 4)
        y = lines("yfill", 9) + block
        z = "".join(f"shared_line_{i} = compute({i})\n" for i in range(5)) + "zdifferent = 1\n" + lines("zonly", 3)
        root = make_repo(self.base, "r", {"x.py": x, "y.py": y, "z.py": z})
        r = self.audit(root)
        dups = self.findings(r, "duplicate")
        self.assertEqual(dups, ["FINDING duplicate y.py:10 x.py:1"], r.stdout + r.stderr)

    def test_s4_layer_breach(self):
        arch = ("# Architecture\n\n```layers\nhooks/*.py -> tools/lib.py\ntools/*.py -> tools/lib.py\n```\n")
        files = {
            "docs/architecture.md": arch,
            "hooks/h.py": "import lib\nimport cli\n\nvalue = 1\n",
            "tools/cli.py": "import lib\n\nrun = 2\n",
            "tools/lib.py": "helper = 3\n",
        }
        root = make_repo(self.base, "with", files)
        r = self.audit(root)
        self.assertEqual(self.findings(r, "layer"), ["FINDING layer hooks/h.py:2 tools/cli.py"], r.stdout + r.stderr)

        files2 = dict(files)
        del files2["docs/architecture.md"]
        root2 = make_repo(self.base, "without", files2)
        r2 = self.audit(root2)
        self.assertEqual(self.findings(r2, "layer"), [], r2.stdout + r2.stderr)
        md = (root2 / "docs" / "AUDIT.md").read_text()
        self.assertIn("not configured", md)

    def test_s5_hotspots_and_ratio(self):
        hot = lines("hot", 50)
        cold = lines("cold", 50)
        hot2 = hot.replace("hot_0 = 0", "hot_0 = 100")
        hot3 = hot2.replace("hot_1 = 1", "hot_1 = 101")
        root = make_repo(self.base, "r", {"hot.py": hot, "cold.py": cold, "tests/test_hot.py": lines("t", 25)},
                         extra_commits=[{"hot.py": hot2}, {"hot.py": hot3}])
        r = self.audit(root)
        md_path = root / "docs" / "AUDIT.md"
        self.assertTrue(md_path.exists(), r.stdout + r.stderr)
        md = md_path.read_text()
        hs = section(md, "## Hotspots")
        self.assertIn("hot.py", hs)
        self.assertIn("cold.py", hs)
        self.assertLess(hs.index("hot.py"), hs.index("cold.py"))
        self.assertNotIn("test_hot.py", hs.split("cold.py")[0])
        row = metric_row(md, "test:src")
        self.assertIsNotNone(row, md)
        self.assertEqual(row[1], "0.25")

    def test_s6_harness_checks(self):
        harness = 'checks:\n  dupes: "false"\n  sast: ""\n'
        root = make_repo(self.base, "r", {"a.py": "x = 1\n", ".claude/verify-harness.yaml": harness})
        r = self.audit(root)
        self.assertIn("FINDING check:dupes - exit 1", r.stdout.splitlines(), r.stdout + r.stderr)
        self.assertEqual([x for x in self.findings(r) if "sast" in x], [])
        md = (root / "docs" / "AUDIT.md").read_text()
        checks = section(md, "## Checks").lower().splitlines()
        dupes = [x for x in checks if "dupes" in x]
        sast = [x for x in checks if "sast" in x]
        self.assertTrue(dupes and "fail" in dupes[0], md)
        self.assertTrue(sast and "skipped" in sast[0] and "fail" not in sast[0], md)

    def test_s7_change_since_last_audit(self):
        root = make_repo(self.base, "r", {"one.py": lines("one", 401)})
        r1 = self.audit(root)
        md_path = root / "docs" / "AUDIT.md"
        self.assertTrue(md_path.exists(), r1.stdout + r1.stderr)
        row1 = metric_row(md_path.read_text(), "file-size")
        self.assertIsNotNone(row1)
        self.assertEqual(row1[1:3], ["1", "new"])
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "audit 1")
        write(root, {"two.py": lines("two", 401)})
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "second big file")
        r2 = self.audit(root)
        row2 = metric_row(md_path.read_text(), "file-size")
        self.assertIsNotNone(row2, r2.stdout + r2.stderr)
        self.assertEqual(row2[1:3], ["2", "+1"])

    def test_s8_errors_and_clean_repo(self):
        missing = Path(self.base) / "nope"
        r = self.audit(missing)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        errs = [x for x in r.stderr.splitlines() if x.strip()]
        self.assertEqual(len(errs), 1, r.stderr)
        self.assertTrue(errs[0].startswith("ERROR"), r.stderr)
        self.assertFalse((missing / "docs" / "AUDIT.md").exists())

        plain = Path(self.base) / "plain"
        plain.mkdir()
        r = self.audit(plain)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        errs = [x for x in r.stderr.splitlines() if x.strip()]
        self.assertEqual(len(errs), 1, r.stderr)
        self.assertTrue(errs[0].startswith("ERROR"), r.stderr)
        self.assertFalse((plain / "docs" / "AUDIT.md").exists())

        clean = make_repo(self.base, "clean", {"small.py": "x = 1\n"})
        r = self.audit(clean)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.findings(r), [])
        self.assertTrue((clean / "docs" / "AUDIT.md").exists())


if __name__ == "__main__":
    unittest.main()

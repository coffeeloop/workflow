"""Git helpers. Stdlib only."""
import subprocess

from wfcore.ticket import test_baselines


def missing_at_sha(root, body):
    """TESTS paths that do not exist at their own baseline SHA (`git cat-file -e`)."""
    return [p for p, sha in test_baselines(body).items()
            if subprocess.run(["git", "cat-file", "-e", f"{sha}:{p}"], cwd=root, capture_output=True,
                              check=False).returncode]


def git_out(root, *args):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    return r.stdout.strip() if r.returncode == 0 else ""

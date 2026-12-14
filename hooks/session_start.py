#!/usr/bin/env python3
"""SessionStart: inject docs/STATUS.md. After compaction, also re-inject this session's ticket constraints
and the architecture invariants, the things a summary drops first (P9)."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import wflib as wf

TICKET_KEEP = ("goal", "out of scope", "assumptions", "files", "blocked")
ARCH_KEEP = ("layers", "invariants", "don't")
CAP = 8000


def pick(path, keep):
    secs = wf.sections(wf.read(path)[1])
    return "".join(f"## {k}\n{secs[k].strip()}\n" for k in keep if secs.get(k, "").strip())


def pull_tickets(root):
    """Pull open tickets from GitHub; returns the lines to show. Never raises."""
    tool = Path(__file__).resolve().parent.parent / "bin" / "wf"
    try:
        r = subprocess.run([sys.executable, str(tool), "ghproject", str(root), "--pull", "--active"],
                           capture_output=True, text=True, timeout=30, check=False)
        lines = r.stdout.strip()
        if r.returncode and "using the local copy" not in lines:
            lines = (lines + "\n" if lines else "") + "WARN pull: failed, using the local copy"
        return lines
    except subprocess.TimeoutExpired:
        return "WARN pull: timed out, using the local copy"
    except (OSError, subprocess.SubprocessError):
        return "WARN pull: failed, using the local copy"


def main():
    inp = wf.hook_input()
    root = wf.project_root(inp)
    parts = []
    if pulled := pull_tickets(root):
        parts.append("GitHub pull:\n" + pulled)
    status = root / "docs" / "STATUS.md"
    if status.exists():
        parts.append("Resume point (docs/STATUS.md):\n" + status.read_text()[:CAP])
    if inp.get("source") == "compact":
        t = wf.session_ticket(root, inp.get("session_id", ""))
        if t:
            parts.append(f"Constraints for {t.name} (re-read after compaction; they still apply):\n" + pick(t, TICKET_KEEP))
        arch = root / "docs" / "architecture.md"
        if arch.exists() and (a := pick(arch, ARCH_KEEP)):
            parts.append("Architecture rules (docs/architecture.md):\n" + a)
    if parts:
        wf.emit({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                        "additionalContext": "\n\n".join(parts)[:CAP * 2]}})


if __name__ == "__main__":
    main()

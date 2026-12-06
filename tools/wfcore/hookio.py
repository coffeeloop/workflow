"""Per-session state, event logging, hook I/O. Stdlib only."""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from wfcore.ticket import read


def state_dir(root):
    d = Path(root) / ".claude" / "workflow-state"
    d.mkdir(parents=True, exist_ok=True)
    return d


def actor(inp):
    """State key for a hook call: the subagent's id inside a subagent, else the session id.
    Builder/verifier agents in one pipeline session each get their own ticket mapping and failure counts."""
    return inp.get("agent_id") or inp.get("session_id", "")


def session_ticket(root, sid, fallback=None):
    """Ticket remembered for `sid`; else for `fallback` (the parent session of a subagent)."""
    for key in (sid, fallback):
        f = state_dir(root) / f"ticket-{key}" if key else None
        if f and f.exists():
            p = Path(root) / f.read_text().strip()
            if p.exists():
                return p
    return None


def remember_ticket(root, sid, rel):
    (state_dir(root) / f"ticket-{sid}").write_text(rel)


def log_event(root, inp, event, message):
    """Append a hook intervention to .claude/workflow-state/events.jsonl; tools/ledger.py moves it into the ledger."""
    try:
        t = session_ticket(root, actor(inp), inp.get("session_id"))
        rec = {"ts": datetime.now().astimezone().isoformat(timespec="seconds"), "event": event,
               "session": inp.get("session_id", ""), "agent_id": inp.get("agent_id"), "tool": inp.get("tool_name"),
               "ticket": read(t)[0].get("id", t.stem.split("-")[0]) if t else None, "message": message[:200]}
        with open(state_dir(root) / "events.jsonl", "a") as f:
            f.write(json.dumps(rec) + "\n")
    except OSError:
        pass


def load_json(f, default):
    try:
        return json.loads(Path(f).read_text())
    except (OSError, ValueError):
        return default


# ---------- hook I/O
def hook_input():
    try:
        return json.load(sys.stdin)
    except ValueError:
        return {}


def project_root(inp):
    import os
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or inp.get("cwd") or ".").resolve()


def rel_to(root, path):
    try:
        return str(Path(path).resolve().relative_to(root))
    except ValueError:
        return None


def emit(obj):
    print(json.dumps(obj))
    sys.exit(0)


def pre_decision(decision, reason):
    emit({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                 "permissionDecision": decision, "permissionDecisionReason": reason}})


def notify(msg, title="workflow"):
    """Best-effort desktop notification; never fails the hook. WF_NO_NOTIFY=1 disables (tests)."""
    import os
    if os.environ.get("WF_NO_NOTIFY"):
        return
    for cmd in (["osascript", "-e", f"display notification {json.dumps(msg)} with title {json.dumps(title)}"],
                ["notify-send", title, msg]):
        try:
            subprocess.run(cmd, check=False, timeout=3, capture_output=True)
            return
        except (OSError, subprocess.SubprocessError):
            continue


def today():
    return datetime.now().strftime("%Y-%m-%d %H:%M")

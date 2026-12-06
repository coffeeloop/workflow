"""Runtime evidence: error lines in logs, run records, ports. Stdlib only."""
import json
import re
from pathlib import Path

from wfcore.gitio import git_out
from wfcore.hookio import state_dir, today
from wfcore.ticket import test_paths
from wfcore.yamlish import harness

ERROR_LINE = re.compile(
    r"\bUncaught\b|[Ff]ailed to (load|fetch|resolve|compile)|\bpageerror\b|console\.error|^CONSOLE |"
    r"\b(Type|Reference|Syntax|Range)Error\b|(^|\s)Error: |\bERR!|\bERR_[A-Z_]{3,}|Outdated Optimize Dep|"
    r"Internal [Ss]erver [Ee]rror|\b(GET|POST|PUT|DELETE) \S+ [45]\d\d\b|\bhttp [45]\d\d:|script served as HTML|"
    r"\[vite\].*\berror\b", re.MULTILINE)


def error_lines(text, allow=()):
    """-> (errors, allowed): error-looking lines, exact text; those matching a console_allow entry are split out."""
    errs, allowed = [], []
    for ln in text.splitlines():
        if ERROR_LINE.search(ln):
            hit = next((label for rx, label in allow if rx.search(ln)), None)
            (allowed if hit else errs).append(ln.strip()[:400] + (f"  [allowed: {hit}]" if hit else ""))
    return list(dict.fromkeys(errs)), list(dict.fromkeys(allowed))


def logs_dir(root):
    d = state_dir(root) / "logs"
    d.mkdir(exist_ok=True)
    return d


def write_run(root, ticket, verb, rec):
    """Record one evidence run (test verb or smoke) for the done gate, stamped with HEAD."""
    rec = {"ticket": ticket, "verb": verb, "head": git_out(root, "rev-parse", "HEAD"), "ts": today(), **rec}
    (logs_dir(root) / f"{ticket}-{verb}.json").write_text(json.dumps(rec, indent=1))
    return rec


def e2e_problems(root, body):
    """Acceptance e2e specs must take `test` from the console guard, not straight from @playwright/test."""
    if not harness(root).get("e2e_fixture"):
        return []
    out = []
    for p in test_paths(body):
        try:
            src = (Path(root) / p).read_text()
        except OSError:
            continue
        if re.search(r"import\s*\{[^}]*\btest\b[^}]*\}\s*from\s*['\"]@playwright/test['\"]", src):
            out.append(f"{p}: imports `test` from @playwright/test; import it from the console guard "
                       f"({harness(root)['e2e_fixture']}) so browser errors fail the test")
    return out


def port_busy(port):
    """Something listens on the port, over IPv4 or IPv6 (dev servers on macOS often bind only ::1)."""
    import socket
    for fam, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            with socket.socket(fam) as s:
                s.settimeout(0.3)
                if s.connect_ex((host, int(port))) == 0:
                    return True
        except OSError:
            continue
    return False


def busy_ports(h):
    """Harness `ports:` that already have a listener. Test runners that reuse an existing server (Playwright's
    reuseExistingServer) would test whatever stale build is there."""
    return [p for p in (h.get("ports") or []) if port_busy(p)]

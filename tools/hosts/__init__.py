"""Host contract: run one prompt headless on a host's model tier, in a dir, with a timeout. Stdlib only.

`run(host, prompt, model=, tier=, cwd=, timeout=)` -> Result(text, returncode, timed_out, missing, usage).
A host is one module here (claude.py, codex.py) with NAME, `command(model, last, opts) -> argv` and
`output(stdout, last) -> text` and `tokens(stdout, last) -> dict` (usage the host reports, else {}); its tier -> model map lives in .workflow/models.yaml. Add a host: add a module
and list it in HOSTS. The prompt goes to stdin. `usage` is the record T156 writes to the ledger.
"""
import importlib
import os
import signal
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

HOSTS = ("claude", "codex")


@dataclass
class Result:
    text: str = ""
    returncode: int = 0
    timed_out: bool = False
    missing: bool = False
    usage: dict = field(default_factory=dict)


def module(host):
    if host not in HOSTS:
        raise ValueError(f"unknown host {host}")
    return importlib.import_module(f"{__name__}.{host}")


def run(host, prompt, *, model=None, tier=None, cwd=".", timeout=1800, env=None, opts=None):
    mod = module(host)
    usage = {"host": host, "model": model, "tier": tier, "seconds": 0.0}
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        last = Path(tmp) / "last-message.txt"
        try:
            p = subprocess.Popen(mod.command(model, last, opts or {}), cwd=cwd, env=env or os.environ.copy(),
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                 text=True, start_new_session=True)
        except OSError:
            return Result(missing=True, returncode=1, usage=usage)
        timed_out = False
        try:
            out, _ = p.communicate(prompt, timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.communicate()
            out, timed_out = "", True
        except BrokenPipeError:
            out = ""
        text = "" if timed_out else mod.output(out or "", last)
        usage.update({} if timed_out else mod.tokens(out or "", last))
    usage["seconds"] = round(time.monotonic() - start, 3)
    return Result(text, p.returncode, timed_out, False, usage)

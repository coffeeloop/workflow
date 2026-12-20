"""Codex host: `codex exec`, prompt on stdin, answer read from the `-o` file."""
NAME = "codex"


def command(model, last, opts):
    cmd = ["codex", "exec", "--dangerously-bypass-approvals-and-sandbox", "-o", str(last), "-"]
    if model:
        cmd[2:2] = ["-m", model]
    return cmd


def output(stdout, last):
    return last.read_text(errors="replace") if last.is_file() else ""


def tokens(stdout, last):
    return {}

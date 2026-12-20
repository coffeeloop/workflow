"""Claude Code host: `claude -p`, prompt on stdin, answer on stdout."""
NAME = "claude"


def command(model, last, opts):
    cmd = ["claude", "-p", "--permission-mode", opts.get("permission_mode", "auto")]
    return cmd + ["--model", model] if model else cmd


def output(stdout, last):
    return stdout

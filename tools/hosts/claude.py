"""Claude Code host: `claude -p --output-format json`, prompt on stdin; the JSON carries the answer and token usage."""
import json

NAME = "claude"


def command(model, last, opts):
    cmd = ["claude", "-p", "--output-format", "json", "--permission-mode", opts.get("permission_mode", "auto")]
    return cmd + ["--model", model] if model else cmd


def parsed(stdout):
    try:
        d = json.loads(stdout)
    except ValueError:
        return None
    return d if isinstance(d, dict) and isinstance(d.get("result"), str) else None


def output(stdout, last):
    d = parsed(stdout)
    return d["result"] if d else stdout


def tokens(stdout, last):
    u = (parsed(stdout) or {}).get("usage") or {}
    return {k: u[k] for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens",
                              "cache_read_input_tokens") if isinstance(u.get(k), int)}

"""The small YAML subset of .claude/verify-harness.yaml. Stdlib only."""
import re
from pathlib import Path


def _scalar(v):
    v = v.strip()
    if v in ("", "~", "null"):
        return None
    if v == "{}":
        return {}
    if v == "[]":
        return []
    if v.startswith("[") and v.endswith("]"):
        return [_scalar(x) for x in v[1:-1].split(",") if x.strip()]
    if len(v) > 1 and v[0] == v[-1] and v[0] in "'\"":
        return v[1:-1]
    if v in ("true", "false"):
        return v == "true"
    return int(v) if re.fullmatch(r"-?\d+", v) else v


def _closes(line, i):
    """True if the quote at line[i] can close a span: end of line, whitespace or one of `,]}:` follows."""
    return i + 1 >= len(line) or line[i + 1] in " \t,]}:"


def _strip_comment(line):
    """Drop a trailing `# comment`. A quote opens a span only at a token start and only if a closing quote follows on the line."""
    out, q = [], None
    for i, ch in enumerate(line):
        if q:
            q = None if ch == q and _closes(line, i) else q
        elif ch in "'\"" and (i == 0 or line[i - 1] in " \t[{,") and any(line[j] == ch and _closes(line, j) for j in range(i + 1, len(line))):
            q = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            break
        out.append(ch)
    return "".join(out).rstrip()


def parse_yaml(text):
    """Maps, `- ` lists (of scalars or maps), inline [] {} and quoted scalars. No anchors or multi-line strings."""
    lines = [(len(ln) - len(ln.lstrip()), ln.strip()) for ln in map(_strip_comment, text.splitlines()) if ln.strip()]

    def block(i, ind):
        if lines[i][1].startswith("- "):
            out = []
            while i < len(lines) and lines[i][0] == ind and lines[i][1].startswith("- "):
                item = lines[i][1][2:]
                if re.match(r"[\w.-]+:(\s|$)", item):  # list of maps: re-read the item as a map indented by 2
                    lines[i] = (ind + 2, item)
                    val, i = block(i, ind + 2)
                else:
                    val, i = _scalar(item), i + 1
                out.append(val)
            return out, i
        out = {}
        while i < len(lines) and lines[i][0] == ind:
            k, _, v = lines[i][1].partition(":")
            i += 1
            if v.strip():
                out[k.strip()] = _scalar(v)
            elif i < len(lines) and lines[i][0] > ind:
                out[k.strip()], i = block(i, lines[i][0])
            else:
                out[k.strip()] = None
        return out, i

    return block(0, lines[0][0])[0] if lines else {}


def harness(root):
    """verify-harness.yaml merged with .local.yaml (one level deep)."""
    out = {}
    for name in ("verify-harness.yaml", "verify-harness.local.yaml"):
        f = Path(root) / ".claude" / name
        try:
            d = parse_yaml(f.read_text()) or {}
        except OSError:
            continue
        for k, v in d.items():
            out[k] = {**out[k], **v} if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def console_allow(h):
    """-> [(regex, label)] from `console_allow: [{match, ticket, reason}]`."""
    out = []
    for a in h.get("console_allow") or []:
        if isinstance(a, dict) and a.get("match"):
            out.append((re.compile(str(a["match"])), f"{a.get('ticket', '?')}: {a.get('reason', '')}"))
    return out

#!/usr/bin/env python3
"""Render docs/site/*.html and the STATUS.md board from tickets/epics. No model, stdlib only.

Ticket: docs/tickets/T*.md, frontmatter (id, epic, status, depends_on) + body (Goal, Scenarios, appended sections).
Scenarios:  lines `Scenario: <ID> ...` or `SCENARIO <ID>`   (epics: same, e.g. E01-S2)
Results:    lines `RESULT <ID>: pass|fail|not run` (last one per ID wins)
"""
import html, re, sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
docs = root / "docs"
STATUSES = ["draft", "ready", "building", "verifying", "uat", "done"]
SC = re.compile(r"^\s*(?:#+\s*)?(?:Scenario:?|SCENARIO)\s+([A-Za-z0-9_.@-]+)[:\s]*(.*)$")
RES = re.compile(r"^\s*RESULT\s+(\S+?):\s*(pass|fail|not run)", re.I)


def parse(path):
    text = path.read_text()
    meta, body = {}, text
    m = re.match(r"---\n(.*?)\n---\n?(.*)", text, re.S)
    if m:
        body = m.group(2)
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                v = v.strip()
                if v.startswith("["):
                    v = [x.strip() for x in v.strip("[]").split(",") if x.strip()]
                meta[k.strip()] = v
    scen, res = {}, {}
    for line in body.splitlines():
        if (r := RES.match(line)):
            res[r.group(1)] = r.group(2).lower()
        elif (s := SC.match(line)):
            scen.setdefault(s.group(1), s.group(2).strip())
    meta.setdefault("id", path.stem.split("-")[0])
    meta["file"] = path.stem
    meta["title"] = path.stem
    meta["scenarios"] = {k: (t, res.get(k, "not run")) for k, t in scen.items()}
    meta["clarify"] = "[CLARIFICATION NEEDED]" in body
    return meta


tickets = [parse(p) for p in sorted((docs / "tickets").glob("*.md"))]
epics = [parse(p) for p in sorted((docs / "epics").glob("*.md"))]
if not (docs / "tickets").exists():
    sys.exit("no docs/tickets; run /init-project")

e = html.escape
CSS = ("body{font:15px system-ui;max-width:1100px;margin:2rem auto;padding:0 1rem}"
       ".board{display:grid;grid-template-columns:repeat(6,1fr);gap:8px}"
       ".col{background:#f3f3f3;padding:8px;border-radius:6px;min-height:60px}.col h3{margin:0 0 6px;font-size:12px;text-transform:uppercase}"
       ".card{background:#fff;padding:6px 8px;margin:4px 0;border-radius:4px;font-size:13px}"
       ".pass{color:#0a7d2c}.fail{color:#c00}.not.run,.notrun{color:#888}"
       "table{border-collapse:collapse}td,th{padding:4px 10px;border-bottom:1px solid #ddd;text-align:left}"
       "@media(prefers-color-scheme:dark){body{background:#161616;color:#ddd}.col{background:#222}.card{background:#2c2c2c}}")


def page(title, body, extra=""):
    return (f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>{e(title)}</title><style>{CSS}</style>{extra}<body>{body}")


def counts(ts):
    sc = [r for t in ts for _, r in t["scenarios"].values()]
    return sum(1 for t in ts if t.get("status") == "done"), len(ts), sc.count("pass"), len(sc)


# --- per-ticket pages
site = docs / "site"
site.mkdir(parents=True, exist_ok=True)
for t in tickets:
    rows = "".join(f"<tr><td>{e(k)}</td><td>{e(ttl)}</td><td class='{r.replace(' ', '')}'>{r}</td></tr>"
                   for k, (ttl, r) in t["scenarios"].items()) or "<tr><td colspan=3>no scenarios parsed</td></tr>"
    (site / f"{t['file']}.html").write_text(page(
        t["file"], f"<p><a href=status.html>&larr; board</a></p><h1>{e(t['file'])}</h1>"
        f"<p>status: <b>{e(str(t.get('status', '?')))}</b> · epic: {e(str(t.get('epic', '-')))}"
        f"{' · <b class=fail>clarification needed</b>' if t['clarify'] else ''}</p>"
        f"<table><tr><th>ID<th>Scenario<th>Result</tr>{rows}</table>"))

# --- board page
cols = ""
for s in STATUSES:
    cards = "".join(f"<div class=card><a href='{e(t['file'])}.html'>{e(t['id'])}</a> {e(t['file'].split('-', 1)[-1])}"
                    f"{' ⚠' if t['clarify'] else ''}</div>" for t in tickets if t.get("status", "draft") == s)
    cols += f"<div class=col><h3>{s}</h3>{cards}</div>"
epic_cards = ""
for ep in epics:
    ts = [t for t in tickets if t.get("epic") == ep["id"]]
    d, n, p, m = counts(ts)
    epic_cards += f"<tr><td>{e(ep['file'])}<td>{d}/{n} tickets done<td>{p}/{m} scenarios passing</tr>"
edges = "".join(f"  {d} --> {t['id']}\n" for t in tickets for d in (t.get("depends_on") or []))
nodes = "".join(f"  {t['id']}[\"{t['id']} {t.get('status', '')}\"]\n" for t in tickets)
mer = f"graph LR\n{nodes}{edges}" if tickets else "graph LR\n  none"
extra = ("<script type=module>import m from 'https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.esm.min.mjs';"
         "m.initialize({startOnLoad:true,theme:matchMedia('(prefers-color-scheme:dark)').matches?'dark':'default'})</script>")
(site / "status.html").write_text(page(
    "Status", f"<h1>Status</h1><div class=board>{cols}</div><h2>Epics</h2><table>{epic_cards}</table>"
    f"<h2>Dependencies</h2><pre class=mermaid>{e(mer)}</pre>", extra))

# --- STATUS.md board region
d, n, p, m = counts(tickets)
lines = [f"Board: {d}/{n} tickets done, {p}/{m} scenarios passing.", ""]
for s in STATUSES:
    ids = [t["id"] + (" ⚠" if t["clarify"] else "") for t in tickets if t.get("status", "draft") == s]
    if ids:
        lines.append(f"- **{s}**: {', '.join(ids)}")
for ep in epics:
    dd, nn, pp, mm = counts([t for t in tickets if t.get("epic") == ep["id"]])
    lines.append(f"- {ep['id']}: {dd}/{nn} tickets, {pp}/{mm} scenarios")
sp = docs / "STATUS.md"
txt = sp.read_text() if sp.exists() else "# Status\nHandoff note: (none)\n\n<!-- BOARD:START -->\n<!-- BOARD:END -->\n"
block = "<!-- BOARD:START -->\n" + "\n".join(lines) + "\n<!-- BOARD:END -->"
if "<!-- BOARD:START -->" in txt:
    txt = re.sub(r"<!-- BOARD:START -->.*?<!-- BOARD:END -->", lambda _: block, txt, flags=re.S)
else:
    txt += "\n" + block + "\n"
sp.write_text(txt)
print(f"rendered {len(tickets)} tickets, {len(epics)} epics -> docs/site/, STATUS.md")

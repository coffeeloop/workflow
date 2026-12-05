#!/usr/bin/env python3
"""Mirror docs/backlog.md + docs/tickets/ onto a GitHub Project (one per repo). Stdlib + `gh` only.

  ghproject.py [root] --init   create the project, link it to the repo, set Status columns, add a Board view
  ghproject.py [root]          sync: one issue per backlog row / ticket, card Status = ticket stage,
                               label `needs-you` while a [CLARIFICATION NEEDED]/[BLOCKED] marker is open

Config (committed): .claude/github-project.json  {owner, repo, number, id, status_field, options, items}
Last pushed state (gitignored): .claude/workflow-state/github-sync.json, so a sync only calls gh for changes.
The files are the source of truth; edits made on the board are overwritten. WF_NO_GITHUB=1 disables sync.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wflib as wf

STAGES = [("Backlog", "GRAY"), ("Ticketing", "BLUE"), ("Ready", "PURPLE"), ("Building", "YELLOW"),
          ("Verifying", "ORANGE"), ("Done", "GREEN"), ("Stuck", "RED")]
BY_STATUS = {"planned": "Backlog", "ticketed": "Ticketing", "draft": "Ticketing", "ready": "Ready",
             "building": "Building", "verifying": "Verifying", "done": "Done", "stuck": "Stuck"}
LABEL = "needs-you"
BODY_LIMIT = 65536
T_START, T_END = "<!-- workflow:ticket:start -->\n", "\n<!-- workflow:ticket:end -->"
ROW = re.compile(r"^\|\s*(T\d+)\s*\|")


class GhError(Exception):
    pass


def gh(*args, json_out=False):
    r = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=60, check=False)
    if r.returncode:
        raise GhError(f"gh {' '.join(args[:3])}: {(r.stderr or r.stdout).strip()[:300]}")
    return json.loads(r.stdout) if json_out else r.stdout.strip()


def backlog_rows(root):
    """-> {id: {slug, goal, epic, status}} from the backlog table (header names, any column order)."""
    f = root / "docs" / "backlog.md"
    if not f.exists():
        return {}
    rows, cols = {}, None
    for line in f.read_text().splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and cells[0].lower() == "id":
            cols = [c.lower().split(" (")[0] for c in cells]
        elif cols and ROW.match(line):
            d = dict(zip(cols, cells))
            rows[cells[0]] = {"slug": d.get("slug", ""), "goal": d.get("goal", ""),
                              "epic": d.get("epic", "-"), "status": d.get("status", "planned").lower()}
    return rows


def desired(root):
    """-> {id: {title, body, stage, flag, closed}} merged from backlog rows and ticket files."""
    out = {}
    rows = backlog_rows(root)
    tix = {wf.read(p)[0].get("id", p.stem.split("-")[0]): p for p in wf.tickets(root)}
    for tid in list(rows) + [t for t in tix if t not in rows]:
        row = rows.get(tid, {"slug": "", "goal": "", "epic": "-", "status": "ticketed"})
        status, flag, goal, ticket = row["status"], False, row["goal"], tix.get(tid)
        if ticket:
            meta, body = wf.read(ticket)
            status = meta.get("status", status)
            flag = any(m in body for m in wf.MARKERS) and status != "done"
            if not goal and (g := wf.sections(body).get("goal", "").strip()):
                goal = g.splitlines()[0]
        if status == "obsolete":
            out[tid] = {"title": None, "stage": None, "flag": False, "closed": "not planned", "body": ""}
            continue
        name = goal or row["slug"] or tid
        title = f"{tid}: {name}" if len(name) <= 90 else f"{tid}: {name[:87]}..."
        where = f"`{ticket.relative_to(root)}`" if ticket else "`docs/backlog.md` (no ticket yet)"
        epic = f"\nEpic: {row['epic']}" if row["epic"] not in ("", "-") else ""
        body_text = (f"{goal}\n\nTicket: {where}{epic}\n\n_Managed by the workflow plugin from the repo's docs; "
                     f"edits on this issue's board card are overwritten._")
        if ticket:
            full = ticket.read_bytes().decode("utf-8")
            note = "\n\n_The text between the markers is the ticket file, managed by the workflow plugin._"
            if len(T_START + full + T_END + note) > BODY_LIMIT:
                print(f"WARN {tid}: ticket too large for issue body ({len(full)} chars)")
            else:
                body_text = T_START + full + T_END + note
        out[tid] = {"title": title, "stage": BY_STATUS.get(status, "Backlog"), "flag": flag,
                    "closed": "completed" if status == "done" else None,
                    "body": body_text}
    return out


def cfg_path(root):
    return root / ".claude" / "github-project.json"


def init(root):
    f = cfg_path(root)
    if f.exists():
        c = json.loads(f.read_text())
        print(f"already set up: {c.get('url') or 'project #' + str(c['number'])}")
        return c
    repo = gh("repo", "view", "--json", "nameWithOwner,owner,name", json_out=True)
    owner, full = repo["owner"]["login"], repo["nameWithOwner"]
    p = gh("project", "create", "--owner", owner, "--title", repo["name"], "--format", "json", json_out=True)
    gh("project", "link", str(p["number"]), "--owner", owner, "--repo", full)
    fields = gh("project", "field-list", str(p["number"]), "--owner", owner, "--format", "json", json_out=True)
    sf = next(x["id"] for x in fields["fields"] if x["name"] == "Status")
    opts = ",".join(f'{{name:"{n}",color:{c},description:""}}' for n, c in STAGES)
    res = gh("api", "graphql", "-f", "query=mutation($f:ID!){updateProjectV2Field(input:{fieldId:$f,singleSelectOptions:["
             + opts + "]}){projectV2Field{... on ProjectV2SingleSelectField{options{id name}}}}}", "-f", f"f={sf}",
             json_out=True)
    options = {o["name"]: o["id"] for o in res["data"]["updateProjectV2Field"]["projectV2Field"]["options"]}
    gh("api", "graphql", "-f", "query=mutation($p:ID!){createProjectV2View(input:{projectId:$p,name:\"Board\","
       "layout:BOARD_LAYOUT}){projectV2View{id}}}", "-f", f"p={p['id']}")
    gh("label", "create", LABEL, "--repo", full, "--color", "D93F0B", "--force",
       "--description", "Workflow is waiting on your answer")
    c = {"owner": owner, "repo": full, "number": p["number"], "id": p["id"], "url": p.get("url", ""),
         "status_field": sf, "options": options, "items": {}}
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(c, indent=2) + "\n")
    print(f"created {c['url'] or 'project #' + str(p['number'])}")
    return c


def sync(root):
    f = cfg_path(root)
    if not f.exists() or os.environ.get("WF_NO_GITHUB"):
        return
    c = json.loads(f.read_text())
    sf = wf.state_dir(root) / "github-sync.json"
    last = wf.load_json(sf, {})
    num, owner, repo = str(c["number"]), c["owner"], c["repo"]
    changed = []
    try:
        for tid, d in desired(root).items():
            item, prev = c["items"].get(tid), last.get(tid, {})
            if d["title"] is None and not item:
                continue
            if not item:
                url = gh("issue", "create", "--repo", repo, "--title", d["title"], "--body", d["body"])
                added = gh("project", "item-add", num, "--owner", owner, "--url", url, "--format", "json", json_out=True)
                item = c["items"][tid] = {"issue": int(url.rstrip("/").rsplit("/", 1)[1]), "item": added["id"]}
                f.write_text(json.dumps(c, indent=2) + "\n")
                prev = {"title": d["title"], "body": d["body"], "open": True}
            n = str(item["issue"])
            if d["title"] and (d["title"], d["body"]) != (prev.get("title"), prev.get("body")):
                gh("issue", "edit", n, "--repo", repo, "--title", d["title"], "--body", d["body"])
            if d["stage"] and d["stage"] != prev.get("stage"):
                gh("project", "item-edit", "--id", item["item"], "--project-id", c["id"], "--field-id",
                   c["status_field"], "--single-select-option-id", c["options"][d["stage"]])
            if d["flag"] != prev.get("flag", False):
                gh("issue", "edit", n, "--repo", repo, "--add-label" if d["flag"] else "--remove-label", LABEL)
            if d["closed"] and prev.get("open", True):
                state = gh("issue", "view", n, "--repo", repo, "--json", "state", json_out=True)["state"]
                if state == "OPEN":
                    gh("issue", "close", n, "--repo", repo, "--reason", d["closed"])
            elif not d["closed"] and prev.get("open") is False:
                gh("issue", "reopen", n, "--repo", repo)
            new = {k: d[k] for k in ("title", "body", "stage", "flag")} | {"open": not d["closed"]}
            if new != prev:
                last[tid] = new
                changed.append(tid)
    except (GhError, OSError, subprocess.SubprocessError) as e:
        print(f"github sync incomplete (will retry next render): {e}", file=sys.stderr)
    finally:
        sf.write_text(json.dumps(last, indent=2))
    if changed:
        print(f"github: synced {', '.join(changed)}")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = Path(args[0] if args else ".").resolve()
    if "--init" in sys.argv:
        try:
            init(root)
        except (GhError, StopIteration, KeyError) as e:
            sys.exit(f"github project setup failed: {e}")
    sync(root)


if __name__ == "__main__":
    main()

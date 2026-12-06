#!/usr/bin/env python3
"""Mirror docs/backlog.md + docs/tickets/ onto a GitHub Project (one per repo). Stdlib + `gh` only.

  ghproject.py [root] --init   create the project, link it to the repo, set Status columns, add a Board view
  ghproject.py [root]          sync: one issue per backlog row / ticket, card Status = ticket stage,
                               label `needs-you` while a [CLARIFICATION NEEDED]/[BLOCKED] marker is open
  ghproject.py [root] --pull [T<nnn>]  merge ticket edits made on GitHub back into docs/tickets/*.md
                               (per `##` section, three-way against the last-synced copy, GitHub wins conflicts;
                               `status:` and ## Base validation TEST SHA/TESTS pairs are never taken from GitHub)

Config (committed): .claude/github-project.json  {owner, repo, number, id, status_field, options, items}
Last pushed state (gitignored): .claude/workflow-state/github-sync.json, so a sync only calls gh for changes.
A ticket's GitHub issue is its record; docs/tickets/*.md is the local copy, refreshed by --pull. WF_NO_GITHUB=1 disables sync
(file-only mode).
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


class GhError(Exception):
    pass


def gh(*args, json_out=False):
    r = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=60, check=False)
    if r.returncode:
        raise GhError(f"gh {' '.join(args[:3])}: {(r.stderr or r.stdout).strip()[:300]}")
    return json.loads(r.stdout) if json_out else r.stdout.strip()


def backlog_rows(root):
    """-> {id: {slug, goal, epic, status}} from the backlog table (header names, any column order)."""
    _, table = wf.table(Path(root))
    rows = {}
    for tid, (_, cells, cols) in (table or {}).items():
        d = dict(zip(cols, cells))
        rows[tid] = {"slug": d.get("slug", ""), "goal": d.get("goal", ""),
                     "epic": d.get("epic", "-"), "status": d.get("status", "planned").lower()}
    return rows


def ticket_body(tid, full):
    """Issue body wrapping the whole ticket text in markers, or None (with a WARN) when over BODY_LIMIT."""
    note = "\n\n_The text between the markers is the ticket file, managed by the workflow plugin._"
    if len(T_START + full + T_END + note) > BODY_LIMIT:
        print(f"WARN {tid}: ticket too large for issue body ({len(full)} chars)")
        return None
    return T_START + full + T_END + note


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
        if status in ("obsolete", "dropped"):
            out[tid] = {"title": None, "stage": None, "flag": False, "closed": "not planned", "body": ""}
            continue
        name = goal or row["slug"] or tid
        title = f"{tid}: {name}" if len(name) <= 90 else f"{tid}: {name[:87]}..."
        where = f"`{ticket.relative_to(root)}`" if ticket else "`docs/backlog.md` (no ticket yet)"
        epic = f"\nEpic: {row['epic']}" if row["epic"] not in ("", "-") else ""
        body_text = (f"{goal}\n\nTicket: {where}{epic}\n\n_Generated from docs/backlog.md by the workflow plugin. "
                     f"Once /ticket writes the ticket, this issue becomes its record._")
        if ticket:
            body_text = ticket_body(tid, ticket.read_bytes().decode("utf-8")) or body_text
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


def marked_text(body):
    """Ticket text between the first start marker and the last end marker, or None."""
    i, j = body.find(T_START), body.rfind(T_END)
    return body[i + len(T_START):j] if i >= 0 and j >= i + len(T_START) else None


def units(text):
    """-> ordered [(key, bytes-exact text)]: the preamble (key None), then one unit per fence-aware `## ` heading."""
    lines = re.findall(r"[^\n]*\n|[^\n]+", text)
    out, seen = [[None, ""]], {}
    for ln, head in zip(lines, wf.heading_mask(lines)):
        if head:
            h = ln.rstrip("\r\n")[3:].strip()
            seen[h] = seen.get(h, 0) + 1
            out.append([(h, seen[h]), ""])
        out[-1][1] += ln
    return [(k, t) for k, t in out]


STATUS = re.compile(r"^status:[^\r\n]*", re.MULTILINE)
PAIR = re.compile(r"^\s*(?:TEST SHA|TESTS?):", re.MULTILINE)


def pairs(t):
    return [x.strip() for x in t.splitlines() if PAIR.match(x)]


def protected(k):
    """Unit key of a `## Base validation` section, normalized as wflib.sections does."""
    return k is not None and re.sub(r"\s+\d{4}-\d\d-\d\d.*$", "", k[0]).strip().lower() == "base validation"


def status(t):
    m = STATUS.search(t or "")
    return m.group(0) if m else None


def keep_status(tid, l, r, b):
    """Remote preamble r with the pipeline-owned local `status:` line restored (one line, local value)."""
    ls = status(l)
    if ls is None:
        return r
    found = STATUS.findall(r)
    if len(found) > 1 or (found[0] if found else None) != ls and (found[0] if found else None) != (status(b) if b is not None else ls):
        print(f"REFUSED {tid}: status is set by the pipeline, kept {ls[7:].strip()}")
    if wf.FM.match(l) and not wf.FM.match(r):
        return l
    rl = r.splitlines(keepends=True)
    hits = [i for i, x in enumerate(rl) if x.startswith("status:")]
    if hits:
        eol = rl[hits[0]][len(rl[hits[0]].rstrip("\r\n")):]
        rl[hits[0]] = ls + eol
        return "".join(x for i, x in enumerate(rl) if i not in hits[1:])
    ll = l.splitlines(keepends=True)
    i = next(i for i, x in enumerate(ll) if x.startswith("status:"))
    end = next((j for j, x in enumerate(rl) if j and x.rstrip("\r\n") == "---"), len(rl))
    rl.insert(min(i, end), ls + ll[i][len(ll[i].rstrip("\r\n")):])
    return "".join(rl)


def lift_frontmatter(local, remote):
    """Remote with a frontmatter block that GitHub moved under a heading put back at the top (T046 A4)."""
    m = wf.FM.match(local)
    ident = next((x.strip() for x in m.group(1).splitlines() if x.startswith("id:")), None) if m else None
    if not ident or re.match(r"---\r?\n", remote):
        return remote
    lines = re.findall(r"[^\n]*\n|[^\n]+", remote)
    for i, ln in enumerate(lines):
        if ln.rstrip("\r\n") != "---" or wf.fence_scan(lines[:i])[1]:
            continue
        j = next((j for j in range(i + 1, len(lines)) if lines[j].rstrip("\r\n") == "---"), None)
        if j is not None and any(x.strip() == ident for x in lines[i + 1:j]):
            block = "".join(lines[i:j + 1])
            return block + ("" if block.endswith("\n") else "\n") + "".join(lines[:i] + lines[j + 1:])
    return remote


def merge_ticket(tid, local, remote, base):
    """Three-way merge per unit (A4-A7). -> (merged text, [changed unit names]); prints REFUSED lines."""
    remote = lift_frontmatter(local, remote)
    L, R = dict(units(local)), dict(units(remote))
    B = dict(units(base)) if base is not None else None

    out = {}
    for k, r in R.items():
        l = L.get(k)
        b = B.get(k) if B is not None else None
        if l is None:
            out[k] = None if (b is not None and r == b) else r  # removed locally, untouched on GitHub
        elif l == r or (b is not None and r == b):
            out[k] = l
        else:
            out[k] = r  # GitHub changed it (alone, or both sides, or no base)
            if k is None:
                out[k] = keep_status(tid, l, r, B.get(None) if B is not None else None)
    for k, l in L.items():
        if k not in R and not (B is not None and l == B.get(k)):
            out[k] = l  # added locally, or changed locally while GitHub removed it
    if pairs("".join(t for k, t in R.items() if protected(k))) != pairs("".join(t for k, t in L.items() if protected(k))):
        print(f"REFUSED {tid}: ## Base validation TEST SHA/TESTS pairs are append-only, kept local")
        rp = [k for k in R if protected(k)]  # the preamble key is None, so test the list, not the key
        keep = {k: t for k, t in L.items() if protected(k)}
        new = {}
        for k, t in out.items():
            if rp and k == rp[0]:
                new.update(keep)
            if not protected(k):
                new[k] = t
        out = new if rp else {**new, **keep}
    parts = [t for t in out.values() if t]
    # a unit without a final newline must not swallow the next heading: break with its own line ending
    def brk(t):
        return t if t.endswith("\n") else t + ("\n" if t.endswith("\r") else "\r\n" if "\r\n" in t else "\n")
    merged = "".join(t if i == len(parts) - 1 else brk(t) for i, t in enumerate(parts))
    name = lambda k: "frontmatter" if k is None else k[0].lower()
    return merged, [name(k) for k in dict.fromkeys([*out, *L]) if out.get(k) != L.get(k)]


def pull(root, only=None, active=False):
    """Returns the exit code: 1 when any ticket's gh call failed."""
    f = cfg_path(root)
    if not f.exists():
        return 0
    if os.environ.get("WF_NO_GITHUB"):
        print("WARN pull: WF_NO_GITHUB=1, using the local copy")
        return 0
    c = json.loads(f.read_text())
    sf = wf.state_dir(root) / "github-sync.json"
    last, rc, dirty, failed = wf.load_json(sf, {}), 0, False, []
    for p in wf.tickets(root):
        meta = wf.read(p)[0]
        tid = meta.get("id", p.stem.split("-")[0])
        item = c["items"].get(tid)
        if not item or only not in (None, tid) or (active and str(meta.get("status", "")).strip() == "done"):
            continue
        n, repo = str(item["issue"]), c["repo"]
        try:
            body = gh("issue", "view", n, "--repo", repo, "--json", "body", json_out=True)["body"]
            remote = marked_text(body)
            if remote is None:
                print(f"WARN {tid}: issue body has no ticket markers, kept local")
                continue
            local = p.read_bytes().decode("utf-8")
            base = marked_text(last.get(tid, {}).get("body", ""))
            merged, changed = merge_ticket(tid, local, remote, base)
            if merged != local:
                p.write_bytes(merged.encode("utf-8"))
                print(f"PULLED {tid}: {', '.join(changed)}")
            if merged != remote and (pushed := ticket_body(tid, merged)):
                gh("issue", "edit", n, "--repo", repo, "--body", pushed)
                body = pushed
            elif merged != remote:
                continue
            if last.setdefault(tid, {}).get("body") != body:
                last[tid]["body"], dirty = body, True
        except (GhError, OSError, subprocess.SubprocessError, UnicodeDecodeError, KeyError) as e:
            print(f"WARN {tid}: pull failed: {e}")
            rc = 1
            failed.append(tid)
    if dirty:
        sf.write_text(json.dumps(last, indent=2))
    if failed:
        print(f"WARN pull: using the local copy for {', '.join(failed)}")
    return rc


TICKET_ID = re.compile(r"T[0-9]+[A-Za-z]*", re.ASCII)
FLAGS = ("--pull", "--init", "--active")


def _refuse(msg):
    print(f"ERROR args: {msg}", file=sys.stderr)
    sys.exit(2)


def parse_args(argv):
    """Validate the command line; return (root, mode, only, active). mode is "sync", "init" or "pull".
    Exits 2 with an ERROR args line on anything but [root], --init, --pull [id], --pull --active."""
    flags = [a for a in argv if a.startswith("-")]
    unknown = [a for a in flags if a not in FLAGS]
    if unknown:
        _refuse(f"unknown flag {unknown[0]!r}: expected only {', '.join(FLAGS)}")
    repeated = sorted({f for f in flags if flags.count(f) > 1})
    if repeated:
        _refuse(f"repeated flag {repeated[0]}")
    pulling, init, active = ("--pull" in flags, "--init" in flags, "--active" in flags)
    if pulling and init:
        _refuse("conflicting flags --pull and --init")
    if active and not pulling:
        _refuse("--active only works with --pull")
    args = [a for a in argv if not a.startswith("-")]
    if any(not a.strip() for a in args):
        _refuse(f"blank argument {args}: pass a ticket id or root directory, not an empty string")
    dirs = [a for a in args if Path(a).is_dir()]
    others = [a for a in args if not Path(a).is_dir()]
    if len(dirs) > 1 or len(others) > (1 if pulling else 0):
        _refuse(f"ambiguous arguments {args}: expected at most one root directory"
                + (" and one ticket id" if pulling else ""))
    only = others[0] if others else None
    if only is not None and not TICKET_ID.fullmatch(only):
        _refuse(f"{only!r} is not a ticket id (expected T<digits>[letters], e.g. T049)")
    if active and only:
        _refuse(f"--pull --active cannot take a ticket id ({only!r})")
    mode = "pull" if pulling else "init" if init else "sync"
    return Path(dirs[0] if dirs else ".").resolve(), mode, only, active


def main():
    root, mode, only, active = parse_args(sys.argv[1:])
    if mode == "pull":
        sys.exit(pull(root, only, active))
    if mode == "init":
        try:
            init(root)
        except (GhError, StopIteration, KeyError) as e:
            sys.exit(f"github project setup failed: {e}")
    sync(root)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Check or apply required-`ci` protection on a branch. Exit 0 ok/applied, 1 missing, 2 error, 3 unavailable (T111)."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

CHECK = "ci"
FLAGS = ("required_linear_history", "allow_force_pushes", "allow_deletions", "required_conversation_resolution",
         "block_creations", "lock_branch", "allow_fork_syncing")


class Unavailable(Exception):
    pass


class Missing(Exception):
    pass


def gh(args, root, stdin=None):
    try:
        p = subprocess.run(["gh", *args], cwd=root, input=stdin, capture_output=True, text=True,
                           timeout=60, check=False)
    except (OSError, subprocess.SubprocessError) as e:
        raise RuntimeError(f"gh failed: {e}")
    return p


def fetch(path, root):
    p = gh(["api", path], root)
    err = p.stderr.strip()
    if p.returncode != 0:
        if "(HTTP 404)" in err:
            raise Missing(err.splitlines()[-1][:200] if err else "branch not protected")
        if "(HTTP 403)" in err and "Upgrade to GitHub Pro" in err:
            raise Unavailable("private repo on a free plan: branch protection needs GitHub Pro or a public repo")
        raise RuntimeError(f"gh api failed (exit {p.returncode}): {(err or p.stdout.strip())[:200] or 'no output'}")
    try:
        data = json.loads(p.stdout)
    except ValueError:
        data = None
    if isinstance(data, dict):
        return data
    raise RuntimeError("gh api returned something that is not a JSON object")


def checks_of(prot):
    rsc = prot.get("required_status_checks") or {}
    found = {}
    for c in rsc.get("checks") or []:
        if isinstance(c, dict) and c.get("context"):
            found.setdefault(c["context"], c.get("app_id"))
    for c in rsc.get("contexts") or []:
        found.setdefault(c, None)
    return found


def admins_on(prot):
    return bool((prot.get("enforce_admins") or {}).get("enabled"))


def problems(prot):
    out = []
    if CHECK not in checks_of(prot):
        out.append(f"required check `{CHECK}` is not set")
    if not admins_on(prot):
        out.append("enforce_admins is off")
    return out


def names(items, key):
    return [i[key] if isinstance(i, dict) else i for i in items or []]


def restriction(r):
    return {"users": names(r.get("users"), "login"), "teams": names(r.get("teams"), "slug"),
            "apps": names(r.get("apps"), "slug")}


def reviews(r):
    if not isinstance(r, dict):
        return None
    out = {k: r[k] for k in ("dismiss_stale_reviews", "require_code_owner_reviews",
                             "required_approving_review_count", "require_last_push_approval") if k in r}
    if isinstance(r.get("dismissal_restrictions"), dict):
        out["dismissal_restrictions"] = restriction(r["dismissal_restrictions"])
    if isinstance(r.get("bypass_pull_request_allowances"), dict):
        out["bypass_pull_request_allowances"] = restriction(r["bypass_pull_request_allowances"])
    return out


def build_body(prot):
    prot = prot or {}
    rsc = prot.get("required_status_checks") or {}
    found = checks_of(prot)
    found.setdefault(CHECK, None)
    checks = [{"context": c, **({"app_id": a} if a is not None else {})} for c, a in found.items()]
    body = {"required_status_checks": {"strict": bool(rsc.get("strict", False)), "checks": checks},
            "enforce_admins": True,
            "required_pull_request_reviews": reviews(prot.get("required_pull_request_reviews")),
            "restrictions": restriction(prot["restrictions"]) if isinstance(prot.get("restrictions"), dict) else None}
    for f in FLAGS:
        v = prot.get(f)
        body[f] = bool(v.get("enabled")) if isinstance(v, dict) else bool(v)
    return body


def result(branch, word, reason=None, code=0):
    print(f"PROTECT {branch}: {word}" + (f"\nREASON {reason}" if reason else ""))
    sys.exit(code)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    b = a.branch
    path = f"repos/{{owner}}/{{repo}}/branches/{b}/protection"
    try:
        try:
            prot = fetch(path, root)
        except Missing as e:
            prot, missing = None, str(e)
        else:
            missing = "; ".join(problems(prot))
        if not missing:
            result(b, "ok")
        if not a.apply:
            result(b, "missing", missing, 1)
        body = json.dumps(build_body(prot))
        p = gh(["api", "--method", "PUT", path, "--input", "-"], root, stdin=body)
        if p.returncode != 0:
            raise RuntimeError(f"gh api PUT failed (exit {p.returncode}): {p.stderr.strip()[:200] or 'no output'}")
        try:
            after = fetch(path, root)
        except Missing:
            after = {}
        if problems(after):
            raise RuntimeError("not applied: " + "; ".join(problems(after)))
        result(b, "applied")
    except Unavailable as e:
        result(b, "unavailable", str(e), 3)
    except RuntimeError as e:
        result(b, "error", str(e), 2)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Build the app, serve the BUILT site, load it in a browser, fail on any browser error. Saves screenshots.

  smoke.py --ticket T006 [--root DIR]

Tests usually run against the dev server, so production-only failures (bundler asset resolution, workers,
wasm, dynamic imports, env vars, base paths) ship unseen. Harness:
  smoke:
    build: npm run build
    preview: npx vite preview --port {port} --strictPort
    port: 4173
    paths: [/]            # pages to load
    ready: "#map canvas"  # optional selector that must appear
    settle_ms: 3000       # wait after load for late errors (workers, tiles)
Prints the error lines verbatim, the screenshot paths, then `SMOKE <ticket>: pass|fail`. Writes
logs/<ticket>-smoke.json for tools/gate.py. Exit 0 pass, 1 fail, 2 not configured.
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wflib as wf


def fail(root, ticket, errors, log, shots=()):
    wf.write_run(root, ticket, "smoke", {"result": "fail", "errors": errors, "allowed": [], "shots": list(shots),
                                         "log": str(log.relative_to(root))})
    for e in errors:
        print(f"ERROR {e}")
    print(f"SMOKE {ticket}: fail")
    sys.exit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticket", required=True)
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    h = wf.harness(root)
    sm = h.get("smoke") or {}
    if not (sm.get("build") and sm.get("preview")):
        print("SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)")
        sys.exit(2)
    port = int(sm.get("port") or 4173)
    log = wf.logs_dir(root) / f"{a.ticket}-smoke.log"
    if wf.port_busy(port):
        fail(root, a.ticket, [f"port {port} already has a server listening; it would answer instead of a fresh "
                              "build. Stop it (lsof -i :%d) and re-run." % port], log)
    b = subprocess.run(sm["build"], shell=True, cwd=root, capture_output=True, text=True, check=False)
    out = f"$ {sm['build']}\n{b.stdout}{b.stderr}\n[exit {b.returncode}]\n"
    if b.returncode:
        log.write_text(out)
        fail(root, a.ticket, [f"build failed (exit {b.returncode}): " + (b.stdout + b.stderr).strip()[-300:]], log)
    cmd = sm["preview"].replace("{port}", str(port))
    srv = subprocess.Popen(cmd, shell=True, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                           start_new_session=True)
    try:
        deadline = time.time() + 60
        while not wf.port_busy(port) and time.time() < deadline and srv.poll() is None:
            time.sleep(0.3)
        if not wf.port_busy(port):
            fail(root, a.ticket, [f"preview server did not listen on :{port} within 60s: {cmd}"], log)
        shots = wf.state_dir(root) / "shots"
        shots.mkdir(exist_ok=True)
        cfg = {"base": f"http://localhost:{port}", "paths": sm.get("paths") or ["/"], "ready": sm.get("ready"),
               "settle_ms": int(sm.get("settle_ms") or 3000), "shots_dir": str(shots), "prefix": f"{a.ticket}-"}
        r = subprocess.run(["node", str(Path(__file__).with_name("smoke.mjs")), str(root), json.dumps(cfg)],
                           cwd=root, capture_output=True, text=True, timeout=300, check=False)
    finally:
        try:
            os.killpg(srv.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        srv_out = srv.communicate(timeout=10)[0] or ""
    log.write_text(out + f"$ {cmd}\n{srv_out}\n$ smoke.mjs\n{r.stdout}{r.stderr}\n")
    try:
        res = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        fail(root, a.ticket, [f"browser run failed: {(r.stderr or r.stdout).strip()[-300:]}"], log)
    if res.get("fatal"):
        fail(root, a.ticket, [res["fatal"]], log)
    allow = wf.console_allow(h)
    errs, allowed = [], []
    for pg in res["pages"]:
        for e in dict.fromkeys(e.strip().splitlines()[0] for e in pg["errors"] if e.strip()):  # stack stays in the log
            hit = next((lbl for rx, lbl in allow if rx.search(e)), None)
            (allowed if hit else errs).append(f"{pg['path']} {e}" + (f"  [allowed: {hit}]" if hit else ""))
    se, sa = wf.error_lines(srv_out, allow)  # the server's own log (e.g. a 500 while serving)
    errs += [f"server: {e}" for e in se]
    allowed += sa
    shots_rel = [str(Path(pg["shot"]).relative_to(root)) for pg in res["pages"]]
    result = "fail" if errs else "pass"
    wf.write_run(root, a.ticket, "smoke", {"result": result, "errors": errs, "allowed": allowed, "shots": shots_rel,
                                           "log": str(log.relative_to(root))})
    for e in errs:
        print(f"ERROR {e}")
    for e in allowed:
        print(f"ALLOWED {e}")
    for s in shots_rel:
        print(f"SHOT {s}")
    print(f"SMOKE {a.ticket}: {result}")
    sys.exit(0 if result == "pass" else 1)


if __name__ == "__main__":
    main()

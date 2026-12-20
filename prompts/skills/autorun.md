---
name: autorun
description: Ship queued tickets unattended with `wf run` then `wf ship`, one after the other, parking any that need you. Use for /autorun only.
argument-hint: "[--max N] [--host <name>] [--timeout <s>]"
claude:
  disable-model-invocation: true
---
# /autorun $ARGUMENTS

Ships the queued tickets: backlog rows `ticketed` on main (queue one with `/ticket --queue`) whose ticket is `ready` on its `feat/T<nnn>-*` branch and whose dependencies are done. For each one, in backlog order, it merges `main` into the branch, runs `wf run`, then `wf ship`. It starts no Claude session of its own. A ticket that passes but needs you (`auto_ship` off, or `ui: true` waiting for "looks right?") is parked as `PASSED` and the run goes on. A ticket that fails or is blocked stops the run.

1. Run in the background: `${CLAUDE_PLUGIN_ROOT}/bin/wf autorun . $ARGUMENTS`
2. When it ends, relay its `STOP` and `SUMMARY` lines in plain words, plus the one next step:
   - `PASSED T<nnn>`: look at it (`ui look`) or decide to merge (`auto_ship off`) with `/build T<nnn>`; autorun skips it from now on.
   - `blocked`/`clarification`/`stuck`: answer it with `/ticket T<nnn>`.
   - `fail`, `run ...` or `ship ...` stop: `/build T<nnn>` resumes it on its branch.
   - `merge conflict`: resolve it on the ticket's branch (merge `main`, fix the files), then run `/autorun` again.
   - `not on main` or `dirty tree`: switch to `main` / commit or stash first, then run `/autorun` again.
   - `main can't fast-forward`: reconcile local `main` with `origin/main` first.
   - `no claude binary`: install Claude Code or put `claude` on PATH.
   - `unmet deps`: fix those rows' `Depends on` in docs/backlog.md, or ship the tickets they wait on.
   - `no queued tickets`: nothing to do; queue more with `/ticket --queue`.

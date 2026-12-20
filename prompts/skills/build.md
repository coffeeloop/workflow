---
name: build
description: Runs a ready ticket through build -> verify -> review -> ship without the user switching sessions or models. Each step is a fresh subagent: a builder (implements the ticket), a verifier (independently checks it) and a breaker (probes for missed edge cases); use whatever your platform calls the equivalent roles. /ticket starts it automatically once the ticket is ready; run /build <ticket> to resume. Use for /build <ticket>.
argument-hint: <ticket id, e.g. T001>
---
# /build $ARGUMENTS

You orchestrate; the agents do the work in their own fresh context. Don't read src or the diff yourself (except the review hunks in step 6), and don't pass one agent's reasoning to another: pass only paths and the result lines named below. Ticket = `docs/tickets/$ARGUMENTS*.md`. Harness = `.claude/verify-harness.yaml` (`auto_ship` default true, `max_fix_rounds` default 3).

Each status change is mirrored on the repo's GitHub Project the next time `render_status.py` runs. Run it after each step below so the board shows the card moving.

**Headless (`WF_AUTORUN=1` set)**: no one to ask. Any question you would ask the user (an interview question, the `ui_review` look, a confirmation) becomes `[CLARIFICATION NEEDED] <question>` appended to the ticket; commit it and stop the session.

1. **Start**: first run `${CLAUDE_PLUGIN_ROOT}/bin/wf ghproject . --pull $ARGUMENTS` (a `WARN` line: tell the user in one line, go on with the local copy), then refuse on `draft` (-> `/ticket $ARGUMENTS`), on `stuck` (only the user clears it), or if a `depends_on` ticket isn't `done`. If a `feat/T<nnn>-*` branch for this ticket exists (queued or parked tickets live only there), switch to it and merge `main` into it. Else on `main`: `git switch -c feat/<ticket file stem>`. Resume by status: `ready`/`building` -> 2, `verifying` -> 3, `done` -> 6.
2. **Build**: spawn `builder` with the ticket path, `${CLAUDE_PLUGIN_ROOT}/skills/build/security.md`, and on a retry the failure lines from step 5. On anything but `BUILD ... done` go to 7.
3. **Verify**: spawn `verifier` with the ticket path and three commands: guard `${CLAUDE_PLUGIN_ROOT}/bin/wf guard-diff <ticket path>`, run_verb `${CLAUDE_PLUGIN_ROOT}/bin/wf run-verb`, smoke `${CLAUDE_PLUGIN_ROOT}/bin/wf smoke --ticket <id>`. `fail` -> 5 with its failure lines, `clarification` -> 7.
4. **Break** (only if verify passed; advisory, never blocks): spawn `breaker` with the ticket path and the `CHANGED:` list. For each `BREAK ...` line it returns, run `${CLAUDE_PLUGIN_ROOT}/bin/wf backlog add <ticket path> "<BREAK line>"` and append `<BREAK line> -> T<nnn>` (the id it printed) under the latest `## Verify`. A `REASON` from backlog.py: append the BREAK line with `-> no backlog` and mention it in step 6. Never filter or judge the findings yourself; go to 6.
5. **Fail**: set `status: building`, record `fix round <n>` under `## Verify`, and go to 2 with the failing lines. After `max_fix_rounds` failed rounds, stop at 7 with the latest failures.
6. **Pass**:
   - Append `## Review` to the ticket: a short list, highest risk first, each `file:line - why look`. Draw from `risk:` areas, layer-crossing imports or invariants (`docs/architecture.md`), `Least sure about`, off-plan edits, budget overruns, new dependencies, changed logic no test reaches. Use `git diff --stat` and the verifier's CHANGED list; read only those hunks.
   - **Gate**: `${CLAUDE_PLUGIN_ROOT}/bin/wf gate <ticket path>`. A hook runs it again when you set `done` and sets the status back if it fails, so handle every `REASON` first:
     - an error the Review or Verify reports (e.g. "Worker failed to load"): never park it. It's a failure of this ticket: go to 5 with the exact line. If it truly predates this ticket, stop and ask the user; only they can mark the line `[accepted by user <date>]`.
     - something left to check: resolve it (another round), or `backlog.py add <ticket path> "<line>"` and end the Review line with `-> T<nnn>`.
     - missing or stale evidence: re-run the verifier (3).
   - **Look** (frontmatter `ui: true`, harness `ui_review` not `off`): Read the `SHOT` screenshots yourself and compare them with the ticket's `SC<n>` screens in the `docs/design.md` mockup, then ask the user once, with the paths (`! open <path>`), the mockup link, any mismatch you saw, any `ALLOWED` lines, and one line on what the screenshot shows: "Looks right?" Yes: add `LOOKED <date>` under the latest `## Verify`. No: their answer is the failure for 5, or a clarification for 7. This question replaces nothing else; with `auto_ship` the yes also lets the merge go ahead.
   - Set `status: done`, set the backlog row to `done`, run `${CLAUDE_PLUGIN_ROOT}/bin/wf render-status` (also moves the GitHub card). Commit only what this ticket owns: `git add <ticket path> docs/backlog.md docs/STATUS.md docs/site .claude/github-project.json`, never `git add docs` (other uncommitted files there may be waiting on the user) (`docs: <id> done`).
   - Run /wrap now, on the ticket branch, with next step `/clear`, then `/ticket`, so the resume note ships inside the PR.
   - `auto_ship` true: invoke /ship with the ticket id. Else tell the user to run `/ship`.
7. **Stop for the user**: run /wrap. Then say in plain words what happened and the one next step: clarification or blocked -> answer it here via `/ticket $ARGUMENTS`; failures after max rounds -> the failing lines and `/build $ARGUMENTS` to retry; stuck -> the two blocked attempts and ask what to do.
8. **After ship**: don't run /wrap or commit on main; the note already shipped. Say: `/clear`, then `/ticket` for the next backlog row (STATUS.md reloads on its own).

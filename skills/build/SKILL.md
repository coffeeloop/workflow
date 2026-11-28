---
name: build
description: Runs a ready ticket through build -> verify -> break -> ship without the user switching sessions or models. Each step is a fresh subagent (builder, verifier, breaker on Sonnet). /ticket starts it automatically on approval; run /build <ticket> to resume. Use for /build <ticket>.
argument-hint: <ticket id, e.g. T001>
---
# /build $ARGUMENTS

You orchestrate; the agents do the work in their own fresh context. Don't read src or the diff yourself, and don't pass one agent's reasoning to another: pass only paths and the result lines named below. Ticket = `docs/tickets/$ARGUMENTS*.md`. Harness = `.claude/verify-harness.yaml` (`auto_ship` default true, `max_fix_rounds` default 2).

Each status change is mirrored on the repo's GitHub Project the next time `render_status.py` runs. Run it after each step below so the board shows the card moving.

1. **Start**: refuse on `draft` (-> `/ticket $ARGUMENTS`), on `stuck` (only the user clears it), or if a `depends_on` ticket isn't `done`. On `main`: `git switch -c feat/<ticket file stem>`. Resume by status: `ready`/`building` -> 2, `verifying` -> 3, `done` -> 6.
2. **Build**: spawn `builder` with the ticket path, `${CLAUDE_PLUGIN_ROOT}/skills/build/security.md`, and on a retry the failure lines from step 5. On anything but `BUILD ... done` go to 7.
3. **Verify**: spawn `verifier` with the ticket path and `python3 ${CLAUDE_PLUGIN_ROOT}/tools/guard_diff.py <ticket path>`. `clarification` -> 7.
4. **Break** (only if verify passed): spawn `breaker` with the ticket path and the `CHANGED:` list. Append its lines under the ticket's latest `## Verify`. Each `BREAK` fails unless the ticket rules it out; `OUT` is report only. A BREAK that shows a missing requirement, not a code bug -> 7 as clarification.
5. **Fail**: set `status: building`, record `fix round <n>` under `## Verify`, and go to 2 with the failing lines. After `max_fix_rounds` failed rounds, stop at 7 with the latest failures.
6. **Pass**:
   - Append `## Review` to the ticket: max 6 lines, highest risk first, each `file:line - why look`. Draw from `risk:` areas, layer-crossing imports or invariants (`docs/architecture.md`), `Least sure about`, off-plan edits, budget overruns, new dependencies, changed logic no test reaches. Use `git diff --stat` and the verifier's CHANGED list; read only those hunks.
   - Set `status: done`, set the backlog row to `done`, run `python3 ${CLAUDE_PLUGIN_ROOT}/tools/render_status.py` (also moves the GitHub card), commit `docs/` and `.claude/github-project.json` (`docs: <id> done`).
   - Run /wrap now, on the ticket branch, with next step `/clear`, then `/ticket`, so the resume note ships inside the PR.
   - `auto_ship` true: invoke /ship with the ticket id. Else tell the user to run `/ship`.
7. **Stop for the user**: run /wrap. Then say in 2-3 plain lines what happened and the one next step: clarification or blocked -> answer it here via `/ticket $ARGUMENTS`; failures after max rounds -> the failing lines and `/build $ARGUMENTS` to retry; stuck -> the two blocked attempts and ask what to do.
8. **After ship**: don't run /wrap or commit on main; the note already shipped. Say: `/clear`, then `/ticket` for the next backlog row (STATUS.md reloads on its own).

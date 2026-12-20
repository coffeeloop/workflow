---
name: ticket
description: Write a ticket whose acceptance tests prove it is complete. Interviews, writes docs/tickets/T<nnn>-*.md, has the base-validator commit failing tests, then reviews them (run on the deep tier). Also resolves [CLARIFICATION NEEDED] and [BLOCKED]. Use for /ticket.
argument-hint: "[--queue] [ticket id]"
tier: deep
claude:
  disable-model-invocation: true
---
# /ticket $ARGUMENTS

Read only `docs/product.md`, `docs/architecture.md`, the ticket's row in `docs/backlog.md`, its epic's `## Journeys` in `docs/epics/` (if any), relevant `docs/decisions/`. The breakdown comes from /roadmap.

**Start clean**: if this session already shipped or worked a different ticket, tell the user to run `/clear` and then `/ticket` again (STATUS.md reloads on its own), and stop. Skills can't clear context themselves. Before a new ticket: `git switch main && git pull --ff-only` (local commits ahead of `origin/main` are expected and fine; they go out in this ticket's PR), then `git switch -c feat/T<nnn>-<slug>` so the base-validator's test commit lands on the ticket's branch.

**Existing branch**: if a `feat/T<nnn>-*` branch for this ticket already exists (queued or parked tickets live only there), switch to it first (`git switch feat/T<nnn>-*`) instead of creating one.

**Queue mode (`--queue`)**: write the ticket as below, but stop once it is `ready`: leave the backlog row alone on the ticket branch, run `${CLAUDE_PLUGIN_ROOT}/bin/wf enqueue T<nnn>` (it puts the row on main as `ticketed` and leaves you on `main`), and do not start /build. Say in one line that `/autorun` will ship it. Plain `/ticket` still builds and merges straight away.

**Which ticket**: `/ticket` alone takes the first `planned` backlog row whose `depends_on` are all done; `/ticket T<nnn>` takes that row, or revises the ticket if its file exists. No backlog (one-off change): interview from scratch and suggest /roadmap if it grows past one ticket.

**Rule: a ticket is not ready until its assumptions are approved, its acceptance tests exist and fail on base for the right reason, and every scenario is shown failing on base. Done = every scenario passes.**

**Headless (`WF_AUTORUN=1` set)**: no one to ask. Any question you would ask the user (an interview question, the `ui_review` look, a confirmation) becomes `[CLARIFICATION NEEDED] <question>` appended to the ticket; commit it and stop the session. Design input is never self-resolved: each design-input question becomes a `[CLARIFICATION NEEDED]`.

## New ticket
1. **Interview**, one question at a time, until each outcome is testable. Check for conflicts with existing scenarios, `docs/architecture.md` invariants, and decisions.
   Design input is anything the goal names but doesn't define, or any choice between valid behaviours the repo doesn't settle: a rubric, thresholds, priority/severity rules, policy, user-facing wording, automatic vs asks. Rule of thumb: two reasonable people could choose differently and the repo can't break the tie. Ask each one to the user, one question at a time, and record the answer as `- D<n> <question>: <answer> (user <date>)` in `## Design input`. Never self-resolve it. End the interview with one line: `DESIGN INPUT: <items asked>` or `DESIGN INPUT: none (<reason>)`.
2. **Reuse search**: spawn `explore` with the nouns/verbs of the goal ("find existing helpers for X, Y"). Record what it found in `## Reuse`.
3. **Write** `docs/tickets/T<nnn>-<slug>.md` from `${CLAUDE_PLUGIN_ROOT}/templates/ticket.md`. Fill every section:
   - `## Design input`: the `DESIGN INPUT:` line and the user's recorded answers from step 1 (the ready hook refuses `ready` without a valid section when the harness sets `design_input: required`).
   - `## Assumptions`: every gap you filled, as `- [ ]`. Resolve each yourself with the best-supported answer and tick it `- [x]`; never put assumptions to the user.
   - `## Edge cases`: list the failure modes (empty, boundary, duplicate, concurrent, unauthorized, malformed). Each one maps to a scenario or is ruled out with a reason.
   - `## Files` + `budget:`: files you expect to change and a line budget (default 400). Too big? Split the ticket: add the new row to `docs/backlog.md` with the next free id and tell the user.
   - `ui: true` frontmatter when any scenario changes what the user sees; /build then shows them a screenshot of the built site before merge.
   - `risk:` frontmatter for auth, input handling, file/network I/O, serialization, crypto, migrations.
   - `## Scenarios`: `Scenario: S<n> <title>`, Given/When/Then as observable behavior, plus a `Fails if:` line. Tag epic journeys `@E01-S2` (reference, don't copy). More than ~8 scenarios, or independent outcomes: split.
4. **Base validation**: spawn `base-validator` with the ticket path and `.claude/verify-harness.yaml`.
5. **Review** its tests: each fails on base *exactly* on its `Fails if:`, asserts behavior not construction, covers every scenario. Reject tests that pass on base or fail for another reason. Browser specs import `test` from the console guard (the ready check refuses otherwise); any `expectConsole` opt-in must match a scenario about error handling.
6. Every scenario has `RESULT S<n>: fail` on base and all assumptions are ticked -> `status: ready`, no question. (A hook resets it to draft if any `- [ ]` remains, `## Base validation` lacks `TEST SHA:`/`TESTS:`, or a scenario's last RESULT is not `fail`; on that mismatch stop and ask the user.) Set the backlog row's status to `ticketed` (not in queue mode: `wf enqueue` does it on main). Commit the ticket.
7. Queue mode: run `wf enqueue` and stop here. Otherwise say in one line that build -> verify -> ship starts on its own, without asking (and merges to main when `auto_ship` is on), then invoke `/build T<nnn>` in this session. No /clear, no model switch.

## Revising (`/ticket T<nnn>`)
First run `${CLAUDE_PLUGIN_ROOT}/bin/wf ghproject . --pull T<nnn>` before reading the ticket (a `WARN` line: tell the user in one line, go on with the local copy). A new ticket has nothing to pull.
- `[CLARIFICATION NEEDED]`: answer it with the user, update scenarios/assumptions, re-run base validation if tests change; the new tests get a new `TEST SHA:` + `TESTS:` pair appended to `## Base validation` (never edit or remove earlier pairs). Then `ready` again and invoke `/build T<nnn>`.
- `[BLOCKED] fp=...`: read the `## Blocked` summary. Change the approach (scenario, assumption, files, or split), not just the wording; the same failure after this fix sets the ticket `stuck` and stops the loop. Then invoke `/build T<nnn>`.
- `status: stuck`: only the user can clear it. Present the two blocked attempts and ask what to do.

No harness yet: tests still get written; record `BASE <SHA>: NOT RUN (dry run)`.

---
name: roadmap
description: Record the approved /design mockup in docs/design.md, then break it into an ordered list of tickets (small vision) or epics with tickets (large vision). Writes docs/backlog.md and, when needed, docs/epics/E<nn>-*.md. No scenarios or tests; /ticket does those. Run on Opus after /design. Use for /roadmap.
model: opus
disable-model-invocation: true
argument-hint: "[link to the /design artifact]"
---
# /roadmap $ARGUMENTS

Read only: `docs/design.md` and the mockup it links, `docs/product.md`, `docs/architecture.md`, `docs/decisions/`, and any existing `docs/backlog.md` / `docs/epics/`. No codebase exploration beyond `ls src/` to see what exists.

**Rule: the roadmap is a plan, not a spec.** Each ticket gets one line of goal. No scenarios, assumptions, or acceptance tests; those belong to /ticket. Existing rows are never renumbered.

0. **Record the design.** Skip if `docs/design.md` has `status: approved` and no new link was given. Otherwise:
   - Get the /design artifact link (`$ARGUMENTS`, else ask; no UI at all: `mockup: none`). Read it with the Artifact tool's `read` action.
   - Fill `docs/design.md` from `${CLAUDE_PLUGIN_ROOT}/templates/docs/design.md` (keep an existing one and revise it): users and needs, one `SC<n>` row per screen, flows, decisions, out of scope. Take these from the mockup and the /design conversation summary the user gives. Don't invent screens the mockup doesn't show; ask.
   - Show it, ask one question at a time about gaps, and set `status: approved` only when the user approves. Commit: `docs: record design`.
   A hook refuses a new backlog or epic file until this is done.
1. **Size it.**
   - **Small**: one user journey and about 6 tickets or fewer -> `docs/backlog.md` only.
   - **Large**: several independent journeys, or more than ~6 tickets -> one `docs/epics/E<nn>-<slug>.md` per journey group, and `docs/backlog.md` becomes an index of epics plus the combined ticket order.
   Say which and why in one line. The user can override.
2. **Break it down.** Each ticket:
   - one observable outcome a test can prove; estimated under the 400-line budget (configs and fixtures count; tests don't). Bigger: split.
   - touches as few `docs/architecture.md` layers as possible; foundation layers first.
   - lists `depends_on` by ticket id. No cycles.
   - order: riskiest or most foundational first, so its invariants are tested before anything builds on them.
   - first ticket in an empty repo carries the minimal toolchain its tests need, nothing more.
   - a ticket that changes what the user sees names its screen ids in the goal (`... (SC2)`). Every `SC<n>` in `docs/design.md` is covered by some ticket, or listed as out of scope.
   For large visions, each epic lists 1-4 journeys as `Scenario: E<nn>-S<n> <title>` (one line each, end-to-end outcome) that tickets tag as `@E<nn>-S<n>`.
3. **Propose** the table in chat. Ask one question at a time about anything that changes the split. Iterate until the user approves.
4. **Write** from `${CLAUDE_PLUGIN_ROOT}/templates/backlog.md` (and `templates/epic.md` for each epic). Ticket ids are global (`T001`...), not per epic. Status column starts `planned`; /ticket sets it to `ticketed` once the ticket file exists (the ticket's own frontmatter owns its status from then on).
5. **Commit**: `docs: add roadmap`. Next: `/ticket` (it picks the first unblocked `planned` row).

## Revising (`/roadmap` again)
Re-read the backlog, mark done/obsolete rows instead of deleting, append new rows with the next free id, re-check dependencies. Never change a row whose ticket file is past `draft` without telling the user.
Then review the planned rows: run `python3 ${CLAUDE_PLUGIN_ROOT}/tools/backlog.py review` (groups of planned rows sharing a source `(from T<id>)` or a file path). Propose merges, drops and a new order in chat; run `python3 ${CLAUDE_PLUGIN_ROOT}/tools/backlog.py merge <survivor> <id>... --goal "<widened goal>"` only after the user's OK. Merged rows become `dropped` with "merged into T<nnn>"; rows are never renumbered. Move rows by hand for a new order. Drop an obsolete, non-alike row by editing its status to `dropped` with a reason.

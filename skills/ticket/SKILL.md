---
name: ticket
description: Write a ticket whose acceptance tests prove it is complete. Interviews, writes docs/tickets/T<nnn>-*.md, has the base-validator commit failing tests, then reviews them (run on Opus). Use for /ticket.
model: opus
disable-model-invocation: true
---
# /ticket

Read only `docs/product.md`, the target epic in `docs/epics/`, relevant `docs/decisions/`. The idea usually arrives from superpowers:brainstorming.

**Rule: a ticket is not ready until its acceptance tests exist, fail on base for the right reason, and a human has approved them. A ticket is done only when every scenario passes.**

## Steps
1. **Interview**, one question at a time, until each outcome can be checked by a test. Check for conflicts with existing scenarios and decisions.
2. **Write** `docs/tickets/T<nnn>-<slug>.md`:
   - Frontmatter: `id, epic, status: draft, depends_on: []`
   - `## Goal` (1-3 lines), `## Out of scope`
   - `## Scenarios`: one block per outcome, each starting `Scenario: S<n> <title>` with Given/When/Then written as observable behavior (what a user or caller sees), never implementation, and a `Fails if:` line naming the exact wrong behavior the test must catch.
   - Tag scenarios that serve an epic journey: `@E01-S2` (reference, don't copy).
   - Too many scenarios (>~8) or independent outcomes: split into more tickets.
3. **Base validation**: spawn `base-validator` with the ticket path and `.claude/verify-harness.yaml`. It writes real automated tests under `features/`, runs them on the current commit, commits them, and appends `## Base validation` (test SHA + per-scenario result).
4. **Review** (you): each test must fail on base *exactly* on its `Fails if:`, assert behavior not construction, and cover every scenario. Reject tests that pass on base or fail for another reason.
5. User approves -> `status: ready`. Next: fresh session, `/build T<nnn>`.

No harness yet: tests still get written; record `BASE <SHA>: NOT RUN (dry run)`.
`[CLARIFICATION NEEDED]` sections left by /build or /verify are resolved here.

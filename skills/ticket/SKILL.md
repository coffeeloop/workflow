---
name: ticket
description: Ticket phase (run on Opus). Turns a brainstormed idea or epic into a verifiable ticket (VT/2) in docs/tickets/, has base validation write and commit the tests, then plays them back for approval. Use for /ticket.
model: opus
disable-model-invocation: true
---
# /ticket

Context to read: `docs/product.md`, the target epic in `docs/epics/`, relevant `docs/decisions/`. Nothing else.

Format, hard rules, verb vocabulary, DELEGATEs, splitting rules: see [vt2.md](vt2.md). Follow it exactly.

## Workflow
1. **Interview** (one question at a time). Resolve conflicts with existing scenarios/decisions before writing.
2. **Write ticket** `docs/tickets/T<nnn>-<slug>.md`: frontmatter (`id, epic, status: draft, depends_on: []`) then the VT/2 block. `PARENT:` is the epic ID. Tag scenarios to epic scenarios (`@E01-S2`); never copy them.
3. **Base validation**: spawn the `base-validator` subagent with only the ticket path and `.claude/verify-harness.yaml`. It writes real tests under `features/`, commits them, appends `## Base validation` (test SHA + BASE results) to the ticket.
4. **Playback** (you, Opus): read ticket + generated tests. Check each test fails exactly on its `FAILS IF`, steps use the closed vocabulary, tests assert contract not construction. Fix via the validator or ask the user.
5. Approved -> set `status: ready`. Tell the user: start a fresh session, run `/build T<nnn>`.

Missing harness: validator writes `BASE <SHA>: NOT RUN (dry run)`.
Conflicts/ambiguity found later arrive as `[CLARIFICATION NEEDED]` sections in the ticket; resolve them here.

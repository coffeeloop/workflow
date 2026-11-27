---
name: build
description: Build phase (run on Sonnet in a fresh session). Implements a ticket in src/ so its scenarios pass. Use for /build <ticket>.
model: sonnet
disable-model-invocation: true
argument-hint: <ticket id, e.g. T001>
---
# /build $ARGUMENTS

Read only `docs/tickets/$ARGUMENTS*.md`, `docs/architecture.md`, and the files under its `## Files` (Grep to locate symbols). Acceptance tests in `TESTS:` are locked by a hook; don't try to work around it.

1. Refuse unless `status: ready` and deps are done (`stuck` -> tell the user; only they clear it). Set `status: building`.
2. Plan against the ticket: use everything marked `use` in `## Reuse`. Before writing any new function, Grep for an existing one with the same job; extend or extract instead of copying. No block of 5+ lines that duplicates existing code.
3. `risk:` non-empty: apply `security.md` (next to this file) to every touched line in those areas.
4. Implement in small diffs that respect `docs/architecture.md` layers and invariants. Narrowest test target first, then the ticket's scenarios. Stay inside `## Files` and the `budget:`; if you must go outside, note the file and reason under `## Build notes` > `Off-plan edits`.
5. Ambiguous or conflicting scenario, or a test that seems wrong: STOP. Append `[CLARIFICATION NEEDED]` with the scenario ID and the exact question. Don't force a pass. Tell the user to run `/ticket $ARGUMENTS`.
6. A hook stops you after 3 identical failures (`[BLOCKED]`). Write the 3-line summary it asks for under `## Blocked`, /wrap, and send the user to `/ticket $ARGUMENTS`. Don't try a fourth time.
7. Commit at each green checkpoint (conventional commits). Run lint/typecheck.
8. Done: under `## Build notes` write `Least sure about:` (max 3 items: the lines a reviewer should read first, and why). Set `status: verifying`, run /wrap, tell the user to start a fresh session with `/verify $ARGUMENTS`.

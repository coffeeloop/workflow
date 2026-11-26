---
name: build
description: Build phase (run on Sonnet in a fresh session). Implements a ticket in src/ so its scenarios pass. Use for /build <ticket>.
model: sonnet
disable-model-invocation: true
argument-hint: <ticket id, e.g. T001>
---
# /build $ARGUMENTS

Read only `docs/tickets/$ARGUMENTS*.md` and the files it names (plus `git ls`/Grep to locate them). `features/` is read-only: never edit it.

1. Confirm ticket `status: ready` and deps done. Set `status: building`.
2. Implement in small diffs, matching existing patterns. Narrowest test target first, then the ticket's scenarios.
3. Record `## Bindings` ([BINDINGS]: delegate name -> concrete command/function) in the ticket if the ticket has DELEGATEs.
4. Ambiguous or conflicting scenario, or a test that seems wrong: STOP. Append `[CLARIFICATION NEEDED]` with the scenario ID and the exact question to the ticket. Do not edit tests, do not force a pass. Tell the user to go back to /ticket.
5. Commit at each green checkpoint (conventional commits). Run lint/typecheck.
6. Done: set `status: verifying`, run /wrap, tell the user to start a fresh session and run `/verify $ARGUMENTS`.

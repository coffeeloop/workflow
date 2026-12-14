---
id: E03
---
# E03 Host-neutral orchestrator
`wf run` takes a ready ticket through build -> verify -> break. Each step is its own headless agent process on the
configured host, so each step starts with a fresh context without relying on subagents. autorun.py is the seed. Claude's /build moves
onto it too, so all hosts share one pipeline.

## Journeys
End-to-end outcomes. Tickets tag these as `@E03-S1` (reference, don't copy).
Scenario: E03-S1 `wf run T<nnn> --host claude` takes a ready ticket to one verdict (pass, fail after 3 rounds, or stopped), each step in a separate process that gets only paths and result lines
Scenario: E03-S2 The same command with `--host codex` runs the same pipeline through `codex exec`

## Tickets
See `docs/backlog.md` rows with epic `E03`.

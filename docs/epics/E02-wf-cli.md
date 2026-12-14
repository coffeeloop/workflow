---
id: E02
---
# E02 One `wf <verb>` entry point
Every workflow tool runs as `wf <verb>`, installed from a clone, with no plugin and no `${CLAUDE_PLUGIN_ROOT}`.
One epic because every host adapter and the CI and pre-push checks call tools through this one entry point.

## Journeys
End-to-end outcomes. Tickets tag these as `@E02-S1` (reference, don't copy).
Scenario: E02-S1 In a repo on a machine without Claude Code, `wf <verb>` runs every workflow tool from a standalone install

## Tickets
See `docs/backlog.md` rows with epic `E02`.

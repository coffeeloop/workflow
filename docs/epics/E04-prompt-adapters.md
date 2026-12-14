---
id: E04
---
# E04 Prompts written once, per-host adapters generated
Role prompts and phase procedures live in one host-neutral source. `wf gen` renders the Claude plugin (agents, skills)
and an AGENTS.md for Codex, and drift fails CI the way `ci_gen --check` does. Ends with the Codex end-to-end proof.

## Journeys
End-to-end outcomes. Tickets tag these as `@E04-S1` (reference, don't copy).
Scenario: E04-S1 Editing one prompt source regenerates both the Claude plugin files and AGENTS.md; a hand edit to a generated file fails `--check` and CI
Scenario: E04-S2 In a scratch repo with only Codex, a ready ticket goes through `wf run --host codex`, the CI gate and branch protection to merged

## Tickets
See `docs/backlog.md` rows with epic `E04`.

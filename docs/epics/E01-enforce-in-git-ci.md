---
id: E01
---
# E01 Enforcement in git and CI
The test lock, gate.py and guard_diff run where any host's work ends up: in CI and in a git pre-push hook.
Claude hooks stay as a fast path. One epic because each check only counts once main refuses a merge that skips it
(builds on decision 0007, T108-T109).

## Journeys
End-to-end outcomes. Tickets tag these as `@E01-S1` (reference, don't copy).
Scenario: E01-S1 A PR that changes a locked acceptance test, or marks a ticket done without passing its gate, fails `ci` and cannot merge into main, whichever host wrote it
Scenario: E01-S2 A git push carrying the same change is refused locally by the pre-push hook before CI runs

## Tickets
See `docs/backlog.md` rows with epic `E01`.

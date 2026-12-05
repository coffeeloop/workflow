---
id: T059
epic: -
status: done
depends_on: []
ui: false
risk: []
---
## Goal
GitHub sync closes the issue of a `dropped` backlog row as "not planned", exactly as it does for `obsolete`, so merged/dropped rows (T003, T009, T053, ...) leave the board's open set.

## Out of scope
- New board columns or labels for dropped rows.
- Changing how `done` or `obsolete` rows sync.
- Renumbering or editing backlog rows.

## Assumptions
- [x] A1 `dropped` is treated identically to `obsolete` in `desired()`: no title/body edit, no stage move, flag off, closed with reason "not planned" (tools/ghproject.py:87).
- [x] A2 A dropped row that was never synced (no item in .claude/github-project.json) gets no issue created, same as obsolete (sync skips `title is None` without an item).
- [x] A3 Status comes from the ticket file when one exists, else the backlog row (existing precedence in `desired()`); the backlog status is already lowercased by `backlog_rows`.
- [x] A4 A row moved from `dropped` back to `planned` reopens its issue through the existing reopen branch (prev `open: False`).
- [x] A5 An issue already closed on GitHub is not closed again: the existing `issue view` state check covers it; no new scenario.

## Edge cases
- dropped row with an open synced issue -> S1
- dropped row never synced -> S2
- dropped then revived to planned -> S3
- issue already closed on GitHub -> out of scope: existing `issue view` state check (A5), unchanged
- mixed case `Dropped` in backlog -> covered: backlog_rows lowercases status (A3)
- concurrent sync runs -> out of scope: sync is single-process per render

## Files
budget: 60
tools/ghproject.py

## Reuse
- tools/ghproject.py:87 obsolete branch in `desired()` -> extend the condition to `dropped`
- tools/ghproject.py:149 skip of `title is None` rows without an item -> reuse unchanged
- tools/ghproject.py:165-170 close/reopen branches -> reuse unchanged
- tests/test_ghproject.py Sync fake-gh harness -> reuse for the acceptance tests

## Dependencies
none

## Scenarios
Scenario: S1 Dropped row closes its open issue as not planned
  Given a backlog row T002 synced while `planned`, so issue 2 is open
  When the row's status becomes `dropped` and sync runs
  Then gh is called to close issue 2 with `--reason not planned`
  And no `item-edit` or `issue edit --title` call is made for T002
  Fails if: no `issue close` call for T002 is made (today only `obsolete` closes)

Scenario: S2 Never-synced dropped row creates no issue
  Given a backlog row T002 with status `dropped` and no item in .claude/github-project.json
  When sync runs
  Then no `issue create` call carries a title starting with `T002:`
  And T002 is not added to the items map
  Fails if: an issue is created for T002

Scenario: S3 Reviving a dropped row reopens its issue
  Given T002 synced while `planned`, then synced again as `dropped`
  When its status becomes `planned` and sync runs
  Then gh is called to reopen issue 2
  Fails if: no `issue reopen` call for issue 2 is made

## Base validation
TEST SHA: d945ee9064bfe3a6bfa2e75e8469cedbd1b7219d
TESTS: features/test_T059_sync_closes_dropped.py
RESULT S1: fail   (base; no issue close call for T002)
RESULT S2: fail   (base; issue created for T002)
RESULT S3: fail   (base; no issue reopen call for issue 2)

## Build notes
Least sure about:
- tools/ghproject.py:87 one-line change; relies on backlog status being lowercased.

## Verify 2026-12-05
GUARD: 0 fail, 0 warn
CHANGED: .claude/github-project.json tools/ghproject.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RUN test: pass (72 tests)
features: 164 tests OK; uvx ruff check: pass
SMOKE: not configured
checks.*: all empty, skipped. risk empty, security skipped.
NOTE: .claude/github-project.json diff is only the T059 sync item entry (state file, not code).
BREAK: none (8 probes held: mixed case, ticket-file status, flag removal, idempotent resync, close retry, revive, obsolete->dropped, dropped->done)

## Review
- tools/ghproject.py:87 - dropped now skips title/body/stage updates too; reviving a row relies on prev state to re-push them (breaker probe held)
- features/test_T059_sync_closes_dropped.py:8 - subclasses tests/test_ghproject.py Sync, so the 5 inherited sync tests also run under the lock

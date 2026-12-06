---
id: T088
epic: -
status: done
depends_on: []
ui: false
risk: [input]
---
## Goal
When docs/backlog.md has two rows with the same id, the last row wins everywhere: its values and its position in the order. tools/autorun.py
warns about each duplicate once per run instead of silently starting a ticket from the earlier row's position. Today `wf.table()` keeps the last row's
cells but the first row's position, so T101 done, T102 planned, T101 planned makes autorun start T101 before T102 (from T085).

## Out of scope
- Refusing or repairing duplicate ids in backlog.py or ghproject.py (they get the new order silently, A3).
- Duplicate ids in docs/tickets/ file names.

## Design input
DESIGN INPUT: D1, D2 asked
- D1 Which row counts when two backlog rows share an id: last row wins, since it is the later, better version of that ticket (user 2026-12-06)
- D2 Should autorun say anything about a duplicate: a WARN line on stderr, run carries on, exit code unchanged (user 2026-12-06)

## Assumptions
- [x] A1 "Last row wins" covers position too: the earlier row is ignored completely, so the id sits where its last row is in the order. Follows from D1, since an ignored row shouldn't affect what gets picked.
- [x] A2 WARN format, following the tools' `WORD <id>: value` style: `WARN backlog: duplicate id T101, using line 7 (ignoring line 5)`. Line numbers are 1-based lines of docs/backlog.md, and several ignored rows are listed as `ignoring lines 3, 5`. One line per duplicated id, on stderr.
- [x] A3 The fix lives in the shared parser (`table()` in tools/wfcore/tables.py), so backlog.py, ghproject.py and `findings()` also use the last row's position. Only autorun prints the WARN (D2 was asked about autorun). For ghproject the order doesn't matter; backlog.py review only groups rows.
- [x] A4 autorun warns once per run, before its first pick, even though `backlog()` is re-read after every session.
- [x] A5 Exit codes and the STOP/SUMMARY lines are unchanged (D2).

## Edge cases
- duplicate whose later row is planned, behind another planned row -> S1
- WARN printed, and only once across several sessions -> S2
- duplicate whose last row is done (T101 planned, T102 planned, T101 done) -> already correct on base (the last row's cells are used); A1 keeps it that way. No scenario, because it passes on base.
- three rows with one id -> A2 format; same code path as S2
- no duplicates -> no WARN; covered by the existing T054/T055 output tests
- concurrent edits of backlog.md -> out of scope: it is read once per pick

## Files
budget: 80
- tools/wfcore/tables.py
- tools/wflib.py (facade export, if a new helper is added)
- tools/autorun.py

## Reuse
Searched inline, since the area is small: table, backlog, duplicate, WARN.
- tools/wfcore/tables.py:8 `table(root)` -> change: row order follows the last occurrence; expose the duplicate line numbers (via the return value or a sibling helper)
- tools/autorun.py:29 `backlog()` -> keep; it already iterates `table()` order
- features/test_T054_autorun.py, features/test_T085_shared_backlog_parser.py -> repo and fake-claude fixture pattern for the tests

## Dependencies
none

## Scenarios
Scenario: S1 A duplicate id takes the position of its last row
  Given a backlog with rows in this order: T101 done, T102 planned, T101 planned, with no dependencies
  When autorun runs with --max 1 (fake claude, as in the T054 tests)
  Then the one session it starts is for T102
  Fails if: autorun starts T101 first, because the id keeps the earlier row's position

Scenario: S2 autorun warns once per duplicated id
  Given the backlog from S1, with T101's rows on file lines 5 and 7 of docs/backlog.md
  When autorun runs until it stops (fake claude shipping each ticket)
  Then stderr contains exactly one line `WARN backlog: duplicate id T101, using line 7 (ignoring line 5)`
  Fails if: no WARN line is printed (the duplicate is dropped silently), or it is printed more than once in the run

## Base validation
TEST SHA: e04fb231e4184ccf68f18d202e48f46c47cebeef
TESTS: features/test_T088_duplicate_id_rows.py
RESULT S1: fail   (base; expected: autorun starts T101 first, because the id keeps the earlier row's position)
RESULT S2: fail   (base; expected: no WARN line is printed)

TEST SHA: b80071c1dac5236ffb9783cc9526e76d2e856fba
TESTS: features/test_T088_duplicate_id_rows.py
RESULT S1: fail   (base 6c1dfcf; expected: autorun starts T101 first, because the id keeps the earlier row's position)
RESULT S2: fail   (base 6c1dfcf; expected: no WARN line is printed)

## Verify 2026-12-06
RESULT S1: pass
RESULT S2: pass
GUARD: 0 fail, 0 warn
CHANGED: tools/autorun.py tools/wfcore/tables.py tools/wflib.py
RUN test: pass (tests/ , 72 tests OK; log .claude/workflow-state/logs/T088-test.log)
features/ unittest discover: 232 tests OK
RUN lint (uvx ruff check features/ tools/): fail
ERROR F401 [*] `re` imported but unused --> features/test_T088_duplicate_id_rows.py:4:8
SMOKE: not configured (exit 0)
checks.*: all empty, skipped
Security (risk: input): no concrete issue found in diff review of CHANGED files

fix round 1: F401 in locked test fixed via base-validator revision (TEST SHA b80071c, user approved reset to ready 2026-12-06); build unchanged

## Verify 2026-12-06 (verifier)
RESULT S1: pass
RESULT S2: pass
GUARD: 0 fail, 0 warn
CHANGED: tools/autorun.py tools/wfcore/tables.py tools/wflib.py
RUN test: pass (tests/ via run_verb; log .claude/workflow-state/logs/T088-test.log)
RUN features: pass (unittest discover -s features, 232 tests OK)
RUN lint: pass (uvx ruff check features/ tools/: All checks passed)
SMOKE T088: not configured (exit 0)
CHECKS: sast/boundaries/dupes/mutate empty in harness, skipped
SECURITY (risk: input): backlog read locally, ids regex-gated (^T\d{3,}$), printed to stderr only; no issue
BREAK: none (breaker held 6: 3+ duplicates, two tables, empty/missing backlog, CRLF, padded and compact cells)

## Review
- tools/wfcore/tables.py:38 - `del rows[...]` changes row order for every `table()` caller (backlog.py, ghproject.py, findings), not only autorun (A3); existing suites pass, no caller depends on first-occurrence order
- tools/wfcore/tables.py:52 - new `duplicates()` re-scans the file separately from `table()`; both go through `_scan`, so they agree
- tools/autorun.py:82 - the plural `ignoring lines 3, 5` branch is reached by no acceptance test; the breaker checked the line numbers through `duplicates()` only
- backlog.py set/merge on a duplicated id edit only the last row (follows from last-wins; the earlier row stays as written)

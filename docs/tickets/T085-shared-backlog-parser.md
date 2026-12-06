---
id: T085
epic: -
status: done
depends_on: []
ui: false
risk: [input]
---
## Goal
tools/autorun.py and tools/ghproject.py read docs/backlog.md through the shared `wf.table()` parser (tools/wflib.py:536) that backlog.py already uses, instead of their own copies. Today both copies split cells on every `|`, including escaped `\|` inside a goal, so live rows T068 and T069 get a garbage status: autorun never picks them and the board shows a wrong stage (audit 2026-12-05, P0).

## Out of scope
- Changing `wf.table()` itself (its rules are the reference).
- gate.py:96, which reads backlog.md as plain text, not as a table.
- Other duplicate findings from the audit (T078, T080, T081).

## Design input
DESIGN INPUT: none (the target behaviour is the existing `wf.table()` parser, already authoritative for backlog.py writes; each caller keeps its own default for a blank status cell, so no behaviour choice is left open)

## Assumptions
- [x] A1 Row rules come from `wf.table()`: a row is a line starting with `|` (after leading whitespace), cells split on unescaped `|` only, header-keyed by the `id` row, id must match `T\d{3,}`. backlog.py writes ids with 3+ digits, so dropping `T\d+` (1-2 digit) ids matches every real backlog.
- [x] A2 Callers keep their blank-status defaults: ghproject treats a missing/blank status as `planned`, autorun as empty (not eligible). Only the parsing is shared.
- [x] A3 A goal cell keeps its escaped `\|` text as written (`wf.table()` does not unescape); the GitHub issue title for such a row shows `\|`. Unescaping titles is out of scope.
- [x] A4 Missing docs/backlog.md: `wf.table()` returns `(None, None)`; autorun treats it as no rows (STOP: no planned rows, as today) and ghproject as an empty backlog, as today. Covered by existing T054/T055 and tests/test_ghproject.py behaviour, not a new scenario.
- [x] A5 autorun's `depends on` cell is read from the same `wf.table()` row, so dependency ids are not shifted by an escaped pipe in the goal.

## Edge cases
- goal with escaped `\|` (the live bug) -> S1, S2
- dependency row whose goal has `\|` (status of the dependency misread) -> S3
- missing backlog.md -> A4, covered by existing tests
- empty status cell -> A2, caller defaults unchanged
- 1-2 digit ids (`T12`) -> ruled out: backlog.py never writes them (A1)
- concurrent edits of backlog.md -> out of scope: tools read once per call
- malformed row (fewer cells than header) -> `wf.table()` zips to the shorter list, same as both copies today; no new behaviour

## Files
budget: 120
- tools/autorun.py
- tools/ghproject.py

## Reuse
- tools/wflib.py:536 `table(root)` -> use for both parsers
- tools/wflib.py:533 `CELL_SPLIT` escaped-pipe split -> used through `table()`
- tools/backlog.py:63, :80 already call `wf.table()` -> pattern to follow

## Dependencies
none

## Scenarios
Scenario: S1 autorun picks a planned row whose goal contains an escaped pipe
  Given a repo whose backlog has one row, T101, status planned, goal containing `a \| b \| c`, no dependencies
  When autorun runs (fake claude, as in the T054 tests)
  Then it starts a session for T101
  Fails if: autorun reads T101's status from a shifted cell and stops with `STOP: no planned rows` without running T101

Scenario: S2 ghproject reads the status of an escaped-pipe row correctly
  Given a repo whose backlog has T101 (status planned, goal containing `x \| y \| z`) and no ticket file
  When ghproject syncs the board (gh stubbed, as in tests/test_ghproject.py)
  Then T101's issue is titled `T101: x \| y \| z` (whole goal cell, A3) and its item gets the stage for `planned` (Backlog)
  Fails if: cells are split on the escaped pipe, so the title is cut to `T101: x \` (and status comes from a shifted cell; on base that garbage status still lands on Backlog, so the title is the observable)

Scenario: S3 autorun reads a dependency's status through escaped pipes
  Given T201 done with goal containing `p \| q`, and T202 planned with `depends on` T201
  When autorun runs
  Then it starts a session for T202
  Fails if: T201's status is misread as not done, so T202 is never eligible and autorun stops without running it

## Base validation
TEST SHA: 1afd0019e06b1ba0edf9711dd04779948882a250
TESTS: features/test_T085_shared_backlog_parser.py
RESULT S1: fail   (base; expected: STOP: no planned rows without running T101; got exactly that)
RESULT S2: fail   (base; expected: shifted cell; got title 'T101: x \' instead of 'T101: x \| y \| z')
RESULT S3: fail   (base; expected: T202 never eligible; got 'STOP: unmet deps (T202)')

## Build notes
Least sure about:
- tools/autorun.py:29 backlog(): 1-2 digit ids now dropped (A1); ID regex still used for deps.

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
GUARD: 0 fail, 0 warn
CHANGED: tools/autorun.py tools/ghproject.py
RUN test: pass (72 tests OK, incl. features/test_T085_shared_backlog_parser.py 3/3)
RUN lint: pass
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
Checks: sast/boundaries/dupes/mutate all empty, skipped.
Security (risk: input): no concrete issue; parsing only, no new I/O, shell or path use on changed lines.
BREAK duplicate id rows: wf.table() collapses duplicate ids (last wins), autorun drops the earlier row -> T088

## Review
- tools/autorun.py:30 - rows now come from wf.table(): ids need 3+ digits (A1) and duplicate ids collapse to the last row (T088); autorun's eligibility depends on both
- tools/ghproject.py:48 - board status/title come from the shared parser; escaped `\|` stays in issue titles (A3)
- tools/wflib.py:536 - not changed, but now the single backlog parser for backlog.py, autorun and ghproject: a change there moves all three

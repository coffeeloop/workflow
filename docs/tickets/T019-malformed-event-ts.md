---
id: T019
epic: -
status: done
depends_on: []
ui: false
risk: [input]
---
## Goal
/retro (`tools/ledger.py`) no longer crashes on an event with a malformed timestamp: such an event counts in the
all-time `Count` column only and is left out of the `Last N tickets` window, as T006's edge cases promised.

## Out of scope
- Malformed `ts`/`end` on run records: ledger.py builds them from Claude Code transcript timestamps itself.
- Warning lines about bad timestamps: the report stays silent, like `entries()` skipping bad JSONL lines.

## Assumptions
- [x] A1 "Malformed" means any `ts` that `datetime.fromisoformat` can't read as a string: garbage text (`"garbage"`) and non-string values (a number, a list). Missing or empty `ts` already counts all-time only (tools/ledger.py:367 guard) and stays that way.
- [x] A2 A malformed-ts event still counts in the all-time `Count` of its control and never in `Last N tickets`, with no warning output (T006 edge case; `entries()` skips bad lines silently).
- [x] A3 Well-formed events in the same ledger keep their window counts; one bad event changes nothing else in the report.
- [x] A4 The report still exits 0 and writes docs/RETRO.md.

## Edge cases
- garbage string ts -> S1
- non-string ts (number) -> S2
- malformed event alongside a valid in-window event -> S1 (window counts the valid one)
- missing/empty ts -> already handled by the guard at tools/ledger.py:367; covered by T006 tests
- malformed run ts/end -> out of scope: ledger.py writes run records itself from transcripts
- duplicate/concurrent -> out of scope: report reads a static ledger file

## Files
budget: 40
- tools/ledger.py

## Reuse
- tools/ledger.py:367 `inwin` guard `bool(r.get("ts"))` -> extend it so unparseable ts is also out of window
- tools/ledger.py:49 `entries()` skip-on-ValueError pattern -> same silent-skip style
- no lenient ISO parser exists in tools/ or hooks/ (searched: fromisoformat, instant, datetime parse)

## Dependencies
none

## Scenarios
Scenario: S1 Garbage event ts counts all-time only
  Given five done tickets with runs, a `dep_deny` event with a valid in-window ts and a `dep_deny` event with ts `"garbage"` in docs/ledger.jsonl
  When `tools/ledger.py <root>` runs
  Then it exits 0 and the `dep_deny` row in docs/RETRO.md shows Count 2 and `Last 5 tickets` 1
  Fails if: the report raises ValueError (non-zero exit, no RETRO.md), or the garbage event is counted in the window or dropped from Count

Scenario: S2 Non-string event ts counts all-time only
  Given five done tickets with runs and a `dep_deny` event whose ts is the number `12345`
  When `tools/ledger.py <root>` runs
  Then it exits 0 and the `dep_deny` row shows Count 1 and `Last 5 tickets` 0
  Fails if: the report raises TypeError (non-zero exit), or the event is counted in the window

## Base validation
TEST SHA: c8cfe8d6d62360f37a6935a7bfd4d4e87857bfd8
TESTS: features/test_T019_malformed_event_ts.py
RESULT S1: fail   (base; expected: report raises ValueError, non-zero exit)
RESULT S2: fail   (base; expected: report raises TypeError, non-zero exit)

## Build notes
Least sure about:
- tools/ledger.py:367 inwin now swallows KeyError/TypeError/ValueError; also applies to run records (same as before for missing ts).

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
GUARD: 0 fail, 0 warn
CHANGED: tools/ledger.py
RUN test: pass
RUN lint: pass
RUN typecheck: not configured (no verbs.typecheck)
Acceptance: python3 -m unittest discover -s features -p "test_*.py" -> Ran 102 tests OK
SMOKE: not configured (exit 2 acceptable)
Checks: sast/boundaries/dupes/mutate all empty in harness, skipped
Security (risk: input): diff is one try/except in inwin, no new input sink; no concrete issue.
Breaker: HELD 15 malformed/non-string event ts probes; no BREAK.

## Review
- tools/ledger.py:367 - risk: input; `inwin` also filters run records, so a malformed run ts now drops out of the window silently instead of raising (run records are ledger-written; ruled out of scope)
- tools/ledger.py:362,366 - `done` sort and `start = min(instant(...))` still raise on a malformed run ts/end (out of scope per ticket; ledger.py builds runs from transcripts)

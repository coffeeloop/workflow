---
id: T006
epic: E00
status: done
depends_on: []
ui: false
risk: []
---
## Goal
`/retro` shows, per control, how often it fired across the last N done tickets, and lists controls that never fired
in that window as removal candidates (decision 0001 D4). Flag only; the user decides what to remove.

## Out of scope
- Removing or disabling any control: D4 is flag-only.
- New event types or new controls: only the existing `CONTROL` list in tools/ledger.py is judged.
- Hooks/tools that never write a ledger event (no control row): can't be judged from data; D3 (count of things) is deferred.

## Assumptions
- [x] A1 "Done tickets" are `ticket` rows with `status: done` that have at least one `run` row. They are ordered by their latest run `end`; the last N are the N most recent. Done tickets with no runs are skipped.
- [x] A2 The window runs from the earliest run `ts` of those N tickets to now. A control fired in the window if any of its events/runs has a timestamp inside it, whether or not it carries a ticket id. Timestamps with `Z` and with offsets (`-06:00`) compare as instants.
- [x] A3 Ticket-derived controls (`break`, `clarification`, `off_plan`, `blocked` from ticket rows) count only from the N window tickets. `guard_fail` counts runs whose `ts` is in the window.
- [x] A4 N defaults to 5; `tools/ledger.py --window N` overrides it. /retro calls it without the flag.
- [x] A5 "## Problems controlled" gains a third column `Last N tickets` (header shows the number, e.g. `Last 5 tickets`); the existing `Count` column (all-time) is unchanged.
- [x] A6 A new `## Removal candidates` section follows "Problems controlled". With at least N done tickets it lists each control with 0 in the window as `- <label>: 0 fires in the last N tickets (<all-time count> all-time)`, under the line `Flag only: you decide whether to remove these.`; if none qualify it says `None: every control fired in the last N tickets.` With fewer than N done tickets it says `Not enough data (k of N done tickets).` and lists none.
- [x] A7 agents/retro.md tells the retro agent to relay removal candidates (or "not enough data") when answering "what problems did the workflow control". No scenario: prose, checked in review.

## Edge cases
- fewer than N done tickets -> S4
- exactly N done tickets (boundary) -> S1 (fixture uses exactly N)
- control fired only before the window -> S3
- untagged event (ticket: null) inside the window -> S2
- mixed timestamp formats (`Z` vs `-06:00`) at the window edge -> S5
- ticket-derived count on a ticket older than the window -> S6
- `--window` override -> S7
- done ticket with no runs -> A1 (skipped; covered by S4's count `k`)
- empty ledger -> S4 (0 of N)
- malformed/missing ts on an event -> out of scope: ledger.py writes every event ts itself; such an event counts all-time only.

## Files
budget: 150
- tools/ledger.py
- agents/retro.md
- tests/test_ledger.py (existing tests only if a fixture needs the new section)

## Reuse
- tools/ledger.py:271 `CONTROL` list + counts loop in `report()` (~:338-346) -> extend; the window count reuses the same per-key logic over filtered rows
- tools/ledger.py:106 `aggregate()` run rows carry `ts` (first call) and `end` (last call) -> use for ticket ordering and window start
- tools/ledger.py:222 `ticket_record()` ticket rows (status, breaks, clarifications, off_plan, blocked) -> use; they have no ts, so window membership comes from runs
- tools/ledger.py:359 `main()` flag style (`"--ship" in sys.argv`) -> follow for `--window N`
- tests/test_ledger.py setUp/`run_ledger()` subprocess fixtures -> use for acceptance tests
- timestamp parsing: none found (searched fromisoformat, strptime, "Z"); write_ledger sorts ts as strings -> new small helper (`datetime.fromisoformat` after `Z`->`+00:00`)

## Dependencies
none

## Scenarios
Scenario: S1 Zero-fire control is listed as a removal candidate
  Given a ledger with exactly 5 done tickets with runs, no `action_deny` events at all, and one `test_lock` event inside the window
  When `report()` writes docs/RETRO.md with the default window
  Then `## Removal candidates` lists `Destructive actions refused` with `0 fires in the last 5 tickets` and does not list `Tried to edit a locked acceptance test`
  Fails if: the section is missing, a fired control is listed, or a zero-fire control is omitted

Scenario: S2 Untagged event inside the window counts as a fire
  Given 5 done tickets, and one `ask` event with `ticket: null` whose ts falls between the oldest window run and now
  When the report is written
  Then the `Risky actions held for your OK` row shows 1 in `Last 5 tickets` and it is not a removal candidate
  Fails if: untagged events are ignored for the window

Scenario: S3 Control that fired only before the window is still a candidate
  Given 6 done tickets, and a `dep_deny` event timestamped before the earliest run of the 5 most recent
  When the report is written
  Then the `dep_deny` row shows all-time Count 1 and `Last 5 tickets` 0, and the candidate line reads `(1 all-time)`
  Fails if: the window count includes the old event, or the control is not flagged

Scenario: S4 Fewer than N done tickets: no candidates
  Given 3 done tickets with runs (and one done ticket with no runs)
  When the report is written
  Then `## Removal candidates` says `Not enough data (3 of 5 done tickets).` and lists no control
  Fails if: candidates are listed, the count includes the run-less ticket, or the section is missing

Scenario: S5 Mixed timestamp formats compare as instants
  Given the earliest window run has ts `2026-12-02T10:00:00.000Z`, and an `action_deny` event at `2026-12-02T05:00:00-06:00` (11:00Z, inside) and a `stuck` event at `2026-12-02T03:00:00-06:00` (09:00Z, outside)
  When the report is written
  Then `action_deny` counts 1 in the window and `stuck` counts 0
  Fails if: timestamps are compared as strings or the offset is ignored

Scenario: S6 Ticket-derived controls count only window tickets
  Given 6 done tickets where only the oldest (outside the window) has `breaks: 4`
  When the report is written
  Then the breaker row shows Count 4 and `Last 5 tickets` 0, and it is a removal candidate
  Fails if: ticket-row counts from tickets outside the window leak in

Scenario: S7 --window overrides N
  Given 3 done tickets with runs
  When `tools/ledger.py <root> --window 3` runs
  Then RETRO.md has a `Last 3 tickets` column and the candidates section does not say `Not enough data`
  Fails if: the flag is ignored or rejected

## Base validation
TEST SHA: 5cea2a5
TESTS: features/test_T006_retro_prune_flag.py
RESULT S1: fail   (base; expected: section missing)
RESULT S2: fail   (base; expected: untagged events ignored for the window; no Last 5 tickets column)
RESULT S3: fail   (base; expected: no window count / candidate line)
RESULT S4: fail   (base; expected: section missing)
RESULT S5: fail   (base; expected: no window count, instants not compared)
RESULT S6: fail   (base; expected: no window count / candidate line)
RESULT S7: fail   (base; expected: --window ignored, no Last 3 tickets column)

## Build notes
Off-plan edits: none
Least sure about:
- tools/ledger.py `report()` window block: window start = min run ts of last N done tickets; no upper bound (future events count).
- tools/ledger.py `count()`: refactored from inline loop; blocked logic kept as-is.

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
GUARD: 0 fail, 1 warn
WARN 188 changed lines in non-test files, budget 150
CHANGED: agents/retro.md tools/ledger.py
RUN test: pass (71 tests OK)
RUN lint: fail
FURB162 Unnecessary timezone replacement with zero offset --> tools/ledger.py:283:32
UP017 [*] Use `datetime.UTC` alias --> tools/ledger.py:284:48
SMOKE: not configured (exit 2, fine)
Checks: sast/boundaries/dupes/mutate all empty in harness, skipped.
Security: risk is empty, skipped.
VERIFY T006: fail (lint errors on lines added by this ticket; fix: use datetime.UTC / fromisoformat handles Z on py3.11+)
fix round 1

## Verify 2026-12-05 (fix round 1)
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
GUARD: 0 fail, 1 warn
WARN 209 changed lines in non-test files, budget 150
CHANGED: agents/retro.md tools/ledger.py
RUN test: pass (71 tests OK)
RUN lint: pass (All checks passed!)
typecheck/e2e: not configured
SMOKE: not configured (exit 2, fine)
Checks: all empty, skipped. Security: risk empty, skipped.
VERIFY T006: pass
BREAK --window 0: `--window 0` -> error or ignored vs actual: exit 0, `done[-0:]` selects ALL done tickets, header "Last 0 tickets" -> T014
BREAK --window -2: `--window -2` -> rejected vs actual: exit 0, nonsense window, no validation -> T015
BREAK --window abc: `--window abc` -> clean error vs actual: ValueError traceback at ledger.py main() int() -> T016
BREAK --window (no value): `ledger.py <root> --window` -> clean error vs actual: IndexError traceback -> T017
BREAK --window=3: `--window=3` -> override (A4) vs actual: silently ignored, default 5 used -> T018

## Review
- tools/ledger.py:283 `instant()` - malformed event ts raises and crashes the whole report; edge cases promised all-time-only counting -> T019
- tools/ledger.py:289-310 - window selection (latest run `end` orders tickets, earliest run `ts` starts window); builder's least-sure spot, no upper bound so future-dated events count
- tools/ledger.py main() `--window` parsing - unvalidated int, see T014-T018
- tools/ledger.py `count()` - refactor of the old counts loop; `blocked` max(...) quirk carried over unchanged
- budget WARN 209 vs 150 - real code is 65 lines (tools/ledger.py +50/-14, agents/retro.md +1); guard counts features/ test as code -> T020

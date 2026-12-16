---
id: T144
epic: E03
status: verifying
depends_on: [T125]
ui: false
risk: []
---
## Goal
`wf run` never reports `pass` (or moves on to the next step) when host-run ended the builder or verifier step with a `STOP` line, even if the agent printed `BUILD <id>: done` / `VERIFY <id>: pass` / `VERIFY <id>: fail` before it crashed. A caller such as autorun (T126) must not treat a crashed step as a pass.

## Out of scope
- Breaker STOP: stays advisory (T125 A6), unchanged.
- T145 (ticket id with trailing newline), T146 (backlog next id).
- Review notes on tools/run.py:75 (`ensure_branch`) and :104 (non-numeric `max_fix_rounds`).

## Design input
DESIGN INPUT: none (T125 A4 already settles it: any host-run STOP on a step -> `stopped <role> <host-run reason>`; this ticket makes the code match it)

## Assumptions
- [x] A1 The STOP check comes before the result-line verdict for the builder and verifier steps: a STOP line from host-run means `TICKET <id>: stopped <role> <reason>`, exit 1, whatever result line preceded it (done, pass, fail, clarification, blocked, stuck). Per T125 A4 ("A host-run STOP line ... -> stopped <role> <host-run reason>").
- [x] A2 A verifier `fail` followed by STOP is a stop, not a fix round: no `fix round <n>` is appended, status is not set to `building`, the builder is not re-run. A crashed verifier's failure lines are not trustworthy findings.
- [x] A3 The step's result lines are still printed before the `TICKET` line (T125 A9), so the caller sees what the agent said before it crashed.
- [x] A4 Breaker unchanged: its STOP prints `WARN breaker: <reason>`, BREAK lines are still filed, verdict stays `pass` (T125 A6; covered by features/test_T125_wf_run.py S5).
- [x] A5 Change limited to tools/run.py's main loop (the `step()` helper already returns the stop reason); no new helper needed.

## Edge cases
- verifier pass then STOP -> S1
- builder done then STOP -> S2
- verifier fail then STOP (would start a fix round) -> S3
- verifier/builder clarification|blocked|stuck then STOP -> follows from A1 (same branch of code as S1/S2); not a separate scenario
- breaker BREAK lines then STOP -> unchanged, advisory (A4); existing T125 S5 tests
- STOP with no result line -> already `stopped <role> <reason>` (T125 S4)
- timeout STOP after a pass line -> same code path as exit STOP; S1 uses exit 3

## Files
budget: 120
- tools/run.py
- features/test_T144_verifier_stop_after.py (base-validator)

## Reuse
- tools/run.py:40 `step()` -> use: already returns `(lines, stop)`; the loop ignores `stop` when a verdict word is found
- tools/host_run.py:32 `stop()` -> source of the `STOP <role>: <reason>` line (no change)
- features/test_T125_wf_run.py:17-45 fake `claude` with `{"out": [...], "exit": n}` -> test fixture pattern
- none else found (searched: `STOP ` in tools/*.py; only autorun.py prints its own STOP lines, unrelated)

## Dependencies
none

## Scenarios
Scenario: S1 Verifier pass followed by a host-run STOP stops the run
  Given a ready ticket T999 whose builder prints `BUILD T999: done`
  And whose verifier prints `VERIFY T999: pass` and `CHANGED: tools/x.py` and then exits 3
  When the user runs `wf run T999`
  Then the last line is `TICKET T999: stopped verifier exit 3` and the exit code is 1
  And the breaker is never spawned
  Fails if: the run ignores the STOP, spawns the breaker and ends `TICKET T999: pass` with exit 0

Scenario: S2 Builder done followed by a host-run STOP stops the run
  Given a ready ticket T999 whose builder prints `BUILD T999: done` and then exits 3
  When the user runs `wf run T999`
  Then the last line is `TICKET T999: stopped builder exit 3` and the exit code is 1
  And neither the verifier nor the breaker is spawned
  Fails if: the run spawns the verifier after the crashed builder

Scenario: S3 Verifier fail followed by a host-run STOP stops instead of starting a fix round
  Given a ready ticket T999 whose verifier prints `VERIFY T999: fail` and `FAIL S1 x.py:1 boom` and then exits 3
  When the user runs `wf run T999`
  Then the last line is `TICKET T999: stopped verifier exit 3` and the exit code is 1
  And the builder ran once only, and the ticket has no `fix round` line and its status is not `building`
  Fails if: the builder is re-run with the crashed verifier's lines as findings, or `fix round 1` is appended

## Base validation
TEST SHA: 1a471e677e5f96f44b9b04cd19ee04978244ec75
TESTS: features/test_T144_verifier_stop_after.py
RESULT S1: fail   (base; expected: run ignores the STOP, spawns breaker, ends TICKET T999: pass exit 0; got 'TICKET T999: pass')
RESULT S2: fail   (base; expected: verifier spawned after crashed builder; got 'TICKET T999: pass')
RESULT S3: fail   (base; expected: builder re-run with crashed verifier's lines; got 'TICKET T999: fail (3 rounds)')

## Build notes
Least sure about:
- tools/run.py:114-120 STOP check now precedes verdict for builder and verifier

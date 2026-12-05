---
id: T055
epic: -
status: done
depends_on: []
ui: false
risk: [io, input]
---
## Goal
`tools/autorun.py` never ends in a traceback or a misleading clean stop: a `claude` it can't start gives `STOP T<nnn>: no claude binary` plus SUMMARY, exit 1; planned rows that remain but can never run (deps missing, cyclic, or not done) give `STOP: unmet deps (<ids>)` plus SUMMARY, exit 1, instead of `STOP: no planned rows`, exit 0.

## Out of scope
- Diagnosing which dep is missing vs cyclic per row (the row ids are enough; the user fixes `Depends on` in the backlog).
- Retrying, or searching for `claude` outside PATH (T054 A9).
- Rows with other statuses (`ticketed`, `building`, `stuck`) as the next pick: autorun only starts `planned` rows.

## Assumptions
- [x] A1 "Can't start claude" = any OSError from starting the process (not on PATH -> FileNotFoundError; on PATH but not executable -> PermissionError). Both give reason `no claude binary (<strerror>)`; SUMMARY shows `stopped: no claude binary` (existing ` (` split).
- [x] A2 The failed start names the row it was for (`STOP T101: ...`), shipped rows before it stay in SUMMARY, and the row is not counted as SHIPPED.
- [x] A3 "Unmet deps" = no eligible row, but at least one row is `planned`. Reason `unmet deps (<planned ids, backlog order, space separated>)`, exit 1. `no planned rows` (exit 0) is kept only when zero rows are `planned`.
- [x] A4 A dep is met only by `done` or `dropped` (T054 A4, unchanged). A dep on an id not in the backlog, on itself, in a cycle, or on a row in any other status is unmet; all fall under A3.
- [x] A5 The `--max` check keeps its place after the eligibility check, so `max <n> reached` still needs an eligible row (T054 S6 unchanged).
- [x] A6 skills/autorun/SKILL.md step 2 maps the new reasons to one next step each: `no claude binary` -> install Claude Code or put `claude` on PATH; `unmet deps` -> fix those rows' `Depends on` in docs/backlog.md.

## Edge cases
- claude not on PATH -> S1
- claude on PATH but not executable -> S1
- claude missing after earlier rows shipped -> ruled out: PATH is fixed for the run; S1 covers the stop shape, A2 the summary
- all planned rows depend on a missing id -> S2
- planned rows in a dep cycle / self-dep -> S2
- planned row depending on a `ticketed` row -> S2
- some rows shipped, then the rest unmet -> S3
- zero planned rows (all done/dropped) -> S3 (still `no planned rows`, exit 0)
- malformed Depends on cell -> ruled out: T054 parser ignores non-id tokens; unchanged here

## Files
budget: 120
- tools/autorun.py
- skills/autorun/SKILL.md
- features/test_T055_autorun_clean_stops.py

## Reuse
- tools/autorun.py:46 `next_eligible()`, :29 `backlog()` -> reuse for the planned-row list
- tools/autorun.py:89 `finish()` -> both new stops go through it (STOP + SUMMARY + exit code)
- features/test_T054_autorun.py:16 FAKE_CLAUDE PATH shim and :62 `row()` -> same pattern in the new test

## Dependencies
none

## Scenarios
Scenario: S1 No runnable claude stops with a reason, not a traceback
  Given a clean repo on main with planned T101 and a PATH whose only dirs hold no `claude` (git still on PATH)
  When `python3 tools/autorun.py <repo>` runs
  Then stdout has `STOP T101: no claude binary` and `SUMMARY: shipped 0 (); stopped: no claude binary`, stderr has no `Traceback`, exit 1
  And with a `claude` file on PATH that is not executable, the same STOP and SUMMARY lines, no traceback, exit 1
  Fails if: a traceback is printed, exit is 0, or the STOP/SUMMARY line is missing or names another reason

Scenario: S2 Planned rows that can never run stop as unmet deps
  Given planned rows only: T201 depending on missing T999 (case b: T201 <-> T202 cycle plus T203 depending on itself; case c: T201 depending on `ticketed` T200) and a fake `claude`
  When autorun runs
  Then no session starts, stdout has `STOP: unmet deps (T201)` (b: `STOP: unmet deps (T201 T202 T203)`; c: `STOP: unmet deps (T201)`) and a SUMMARY line ending `stopped: unmet deps`, exit 1
  Fails if: output says `no planned rows`, exit is 0, a session starts, or the listed ids are wrong or out of backlog order

Scenario: S3 Unmet deps after shipping; zero planned rows stay a clean stop
  Given planned T301 (no deps) and T302 depending on missing T999, with a fake that ships every row it gets
  When autorun runs
  Then one session runs (T301), output has `SHIPPED T301`, `STOP: unmet deps (T302)`, `SUMMARY: shipped 1 (T301); stopped: unmet deps`, exit 1
  And with every row `done` or `dropped`, output is `STOP: no planned rows` and its SUMMARY, exit 0, no session
  Fails if: T302 starts, the run ends `no planned rows`, or the all-done backlog exits non-zero

Scenario: S4 /autorun relays the new reasons with a next step
  Given skills/autorun/SKILL.md
  When reading its relay step
  Then it maps `no claude binary` to putting `claude` on PATH and `unmet deps` to fixing `Depends on` in docs/backlog.md
  Fails if: either reason has no next step in the skill

## Base validation
TEST SHA: 10d3acf09eaa4690ee78974f270517718f1244ba
TESTS: features/test_T055_autorun_clean_stops.py
RESULT S1: fail   (base; traceback FileNotFoundError / PermissionError, no STOP T101 line; expected: traceback printed / STOP missing)
RESULT S2: fail   (base; printed `STOP: no planned rows`, exit 0; expected: output says no planned rows)
RESULT S3: fail   (base; `STOP: no planned rows` after SHIPPED T301 instead of unmet deps; the zero-planned-rows half passes on base as a regression guard; expected: run ends no planned rows)
RESULT S4: fail   (base; skill has no `no claude binary` next step; expected: reason has no next step)

## Build notes
Least sure about:
- tools/autorun.py:98 unmet-deps branch re-reads backlog; planned list includes any `planned` row regardless of cause.
- tools/autorun.py:109 OSError catch wraps only subprocess.run; row counted as started.

## Verify 2026-12-05
GUARD: 0 fail, 0 warn
CHANGED: skills/autorun/SKILL.md tools/autorun.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RUN test: pass (72 tests, tests/)
features: python3 -m unittest discover -s features: 191 tests OK
lint: uvx ruff check features/ tools/: All checks passed
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
checks: sast/boundaries/dupes/mutate all empty in harness, none run
SECURITY: io/input diff reviewed against checklist; no issue (command is a fixed argv list, no shell; ids come from backlog and are only printed)

## Review
- tools/autorun.py:108 - OSError catch wraps only the claude start; a missing `git` still raises in `git()` (breaker: out of scope)
- tools/autorun.py:98 - unmet-deps lists every `planned` row, not only the blocked ones' causes; exit 1 replaces the old exit 0
- skills/autorun/SKILL.md:12 - relay step now maps `no claude binary` and `unmet deps`; keep reason and next step on one line (S4 test reads it per line)

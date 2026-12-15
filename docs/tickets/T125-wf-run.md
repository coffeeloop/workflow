---
id: T125
epic: E03
status: done
depends_on: [T124]
ui: false
risk: [io, input]
---
## Goal
`wf run T<nnn>` takes a ready ticket through build -> verify -> break, each step its own `wf host-run <role>` process
with fresh context that gets only paths and result lines, retries failed verifies up to `max_fix_rounds`, files breaker
findings into the backlog, and ends with one `TICKET T<nnn>: pass|fail (<n> rounds)|stopped <reason>` line (0008 D3, @E03-S1).

## Out of scope
- Gate, `status: done`, /wrap and ship: stay in /build until T132 moves /build onto `wf run`.
- autorun.py using `wf run` (T126); Codex host (T127: `--host codex` is passed through and host-run refuses it today).
- Committing: like /build, wf run leaves its ticket/backlog edits uncommitted for the done step (builder commits its own work).
- The `## Review` section and the `ui_review` look (stay in /build).

## Design input
DESIGN INPUT: D1, D2 asked
- D1 Wording of the final line that tells the caller how the pipeline ended: `TICKET T<nnn>: pass` / `TICKET T<nnn>: fail (<n> rounds)` / `TICKET T<nnn>: stopped <reason>` (user 2026-12-14)
- D2 Who files breaker `BREAK ...` findings: wf run itself, via `wf backlog add`, as /build does today; the BREAK lines are also printed (user 2026-12-14)

## Assumptions
- [x] A1 Interface: `tools/run.py` (mode 0755), reached as `wf run T<nnn> [--root DIR] [--host H] [--timeout S]`; `--host`/`--timeout` are passed through to every `wf host-run` call unchanged (host-run owns host resolution and timeout defaults). No `run` verb exists today (`run-verb` is distinct).
- [x] A2 Each step is a subprocess `<clone>/bin/wf host-run <role> --root <root> --task <text>` (tools may not import each other; same for `wf backlog add`). Clone = `Path(__file__).resolve().parent.parent`.
- [x] A3 Task texts, paths and result lines only (architecture invariant): builder = `Ticket: <ticket path>` + `Security checklist: <clone>/skills/build/security.md` + on a retry `Verify findings:` and the failing verifier lines (lines after its `VERIFY` line, excluding `CHANGED:`); verifier = `Ticket: <path>` + `Guard: <clone>/bin/wf guard-diff <path>`, `Run_verb: <clone>/bin/wf run-verb`, `Smoke: <clone>/bin/wf smoke --ticket <id>`; breaker = `Ticket: <path>` + the verifier's `CHANGED:` line. Never another step's non-result output.
- [x] A4 Step outcomes come from the first matching line: `BUILD <id>: done` -> verify; `BUILD <id>: clarification ...|blocked|stuck` -> `stopped clarification|blocked|stuck`; `VERIFY <id>: pass` -> break; `fail` -> fix round; `clarification` -> `stopped clarification`. A host-run STOP line or missing/unknown first line -> `stopped <role> <host-run reason>` (e.g. `stopped builder exit 3`, `stopped verifier no result lines`).
- [x] A5 Fix rounds: on `VERIFY fail` wf run sets `status: building`, appends `fix round <n>` under the latest `## Verify` (`wf.append_section`), and re-runs the builder with the failure lines. `max_fix_rounds` from the harness (`wf.harness`, default 3) counts failed verifies; reaching it -> `TICKET <id>: fail (<n> rounds)`, exit 1, no further builder.
- [x] A6 Breaker is advisory: each `BREAK ...` line is printed, filed with `wf backlog add <ticket path> "<line>"`, and appended under the latest `## Verify` as `<line> -> T<nnn>` (`-> no backlog` when backlog prints a REASON). A breaker STOP prints `WARN breaker: <reason>`; the verdict stays `pass`.
- [x] A7 Start checks (as /build step 1), nothing spawned on refusal: no `docs/tickets/<id>-*.md` -> `TICKET <id>: stopped unknown ticket`, exit 2; `draft` / `stuck` -> `stopped draft` / `stopped stuck`, exit 1; a `depends_on` ticket not `done` -> `stopped unmet deps (<ids>)`, exit 1. On `main`, switch to `feat/<ticket file stem>` first.
- [x] A8 Resume by status: `ready`/`building` -> builder first; `verifying` -> verifier first; `done` -> `TICKET <id>: pass` without spawning.
- [x] A9 Output: every result line a step returns is printed (prefix-free, in order), then exactly one final `TICKET` line. Exit 0 on pass, 1 on fail/stopped, 2 on unknown ticket or bad arguments.
- [x] A11 host-run keeps only ALL-CAPS-led lines (T124 D2), so the verifier's failure lines must start with a result word: agents/verifier.md's return format becomes `FAIL <what failed>, file:line, evidence` (one line per failure). Without it the retry builder would get no findings.
- [x] A10 Ticket id must match `^T\d+$`; anything else is an argparse/usage error, exit 2, nothing spawned.

## Edge cases
- happy path order, separate processes, verdict -> S1
- one agent's prose leaking into the next task -> S2
- verify fails then passes; fails every round; harness max_fix_rounds 1 -> S3
- builder clarification/blocked/stuck, verifier clarification, host-run STOP (exit, timeout, no result lines) -> S4
- breaker findings filed; breaker crash -> S5
- draft, stuck, unmet dep, unknown ticket, bad id, on main -> S6
- resume from verifying / done -> S7
- concurrent `wf run` on one ticket -> ruled out: single user, caller runs one at a time (autorun loops sequentially)
- huge agent output -> ruled out: host-run already filters to result lines

## Files
budget: 300
- tools/run.py (new, mode 0755)
- agents/verifier.md (failure lines start with `FAIL`, A11)
- features/test_T125_wf_run.py (base-validator)

## Reuse
- tools/host_run.py: spawn point -> use via `bin/wf host-run` subprocess (A2)
- tools/wfcore/ticket.py:120 `wf.read` -> use for status/depends_on
- tools/wfcore/edit.py:9 `wf.set_field` -> use for `status: building`
- tools/wfcore/edit.py `wf.append_section` -> use for `fix round <n>` / BREAK lines under `## Verify`
- tools/wfcore/yamlish.py:73 `wf.harness` -> use for `max_fix_rounds`
- tools/wfcore/gitio.py:14 `git_out` -> use for branch check/switch
- tools/autorun.py:57 `not_shipped_reason` (stuck/blocked/clarification) -> pattern only (tools may not import each other)
- tools/backlog.py:40 `add` -> via `bin/wf backlog add` subprocess, not import
- features/test_T124_host_runner.py:12-45 stub `claude` on PATH -> test fixture pattern
- tools/gate.py `last_section` -> not used: the verifier's VERIFY line is the decision, not the ticket text

## Dependencies
none

## Scenarios
Scenario: S1 A ready ticket goes build -> verify -> break in separate processes @E03-S1
  Given a tmp repo on a feat branch with ready ticket T999 and a stub `claude` that answers the builder `BUILD T999: done`, the verifier `VERIFY T999: pass` + `CHANGED: tools/x.py`, the breaker `HELD 2`, recording one call per process
  When `bin/wf run T999 --root <repo>` runs
  Then the stub was called 3 times, builder then verifier then breaker, each its own process; stdout ends with `TICKET T999: pass`; exit 0
  Fails if: steps run out of order, in one process, a step is skipped, the last line differs, or exit is non-zero

Scenario: S2 Steps get only paths and result lines @E03-S1
  Given the builder stub also prints prose `I edited x carefully` and the verifier stub prints `VERIFY T999: pass`, `CHANGED: tools/x.py` and prose
  When `bin/wf run T999` runs
  Then the builder's prompt has the ticket path and security.md path; the verifier's prompt has the ticket path and the guard-diff, run-verb and smoke commands; the breaker's prompt has the ticket path and `CHANGED: tools/x.py`; no prompt contains any stub prose
  Fails if: any prose line reaches a later step, or a required path/command/CHANGED line is missing

Scenario: S3 Failed verifies retry the builder up to max_fix_rounds
  Given (a) a verifier that answers `VERIFY T999: fail` + `FAIL S1 failed tools/x.py:3` once then `pass`; (b) one that always fails; (c) as (b) with harness `max_fix_rounds: 1`
  When `bin/wf run T999` runs in each
  Then (a) the second builder prompt contains `S1 failed tools/x.py:3`, the ticket has `fix round 1` under `## Verify`, last line `TICKET T999: pass`, exit 0; (b) builder called 3 times, last line `TICKET T999: fail (3 rounds)`, exit 1; (c) builder called once, `TICKET T999: fail (1 rounds)`, exit 1; breaker never called in (b)/(c)
  Fails if: failure lines don't reach the retry, rounds exceed or fall short of the limit, the harness value is ignored, or the breaker runs after a fail

Scenario: S4 Clarification, blocked, stuck and agent failures stop the run
  Given the builder answers (a) `BUILD T999: clarification S2`, (b) `BUILD T999: blocked`, (c) `BUILD T999: stuck`, (d) exits 3; or (e) the verifier answers `VERIFY T999: clarification`
  When `bin/wf run T999` runs in each
  Then the last line is (a) `TICKET T999: stopped clarification`, (b) `stopped blocked`, (c) `stopped stuck`, (d) `stopped builder exit 3`, (e) `stopped clarification`; exit 1; no step after the stopping one is called; no traceback
  Fails if: a later step runs, the reason differs, exit is 0, or a traceback appears

Scenario: S5 Breaker findings go to the backlog and never block
  Given the breaker answers `BREAK empty id via user command wf run: "" -> usage vs traceback` and `HELD 1`
  When `bin/wf run T999` runs, and again with a breaker that exits 3
  Then the first adds a planned backlog row for the finding, the ticket's latest `## Verify` has the BREAK line followed by `-> T<new id>`, the BREAK line is printed, last line `TICKET T999: pass`; the second prints `WARN breaker: exit 3` and still `TICKET T999: pass`, exit 0
  Fails if: no backlog row is added, the Verify line is missing, or a breaker failure changes the verdict

Scenario: S6 Tickets that can't run are refused before any spawn
  Given tickets with status (a) draft, (b) stuck, (c) ready but `depends_on: [T998]` where T998 is not done; (d) no T997 ticket file; (e) id `x1`; (f) a ready ticket while on main
  When `bin/wf run <id>` runs in each
  Then (a) `TICKET T999: stopped draft`, (b) `stopped stuck`, (c) `stopped unmet deps (T998)`, all exit 1; (d) `TICKET T997: stopped unknown ticket`, exit 2; (e) exit 2; none of (a)-(e) calls the stub; (f) runs the pipeline on branch `feat/T999-<slug>`
  Fails if: the stub is called for (a)-(e), a reason or exit code differs, or (f) runs on main

Scenario: S7 Runs resume by ticket status
  Given ticket T999 with status (a) verifying, (b) done
  When `bin/wf run T999` runs
  Then (a) the first call is the verifier and the builder is never called; (b) no stub call and `TICKET T999: pass`, exit 0
  Fails if: a verifying ticket is rebuilt, or a done ticket spawns any step

## Base validation
TEST SHA: 8b1d94a2056ffe269513c514c21a319d0b488961
TESTS: features/test_T125_wf_run.py
RESULT S1: fail   (base; expected: wf run unknown verb, no steps run)
RESULT S2: fail   (base; expected: no prompts reach steps)
RESULT S3: fail   (base; expected: no builder/verifier calls, no TICKET line)
RESULT S4: fail   (base; expected: no TICKET stop line)
RESULT S5: fail   (base; expected: no backlog row, no WARN)
RESULT S6: fail   (base; expected: no TICKET refusal lines)
RESULT S7: fail   (base; expected: verifier not run / no pass line)

TEST SHA: 97cf86f5e3081edc6f81b7178664d9fb86c2e925
TESTS: features/test_T125_wf_run.py
RESULT S1: fail   (base 8b1d94a; same 19 failures as the first pair; change is lint-only: FAIL1: ClassVar[dict], user 2026-12-14)
RESULT S2: fail   (base 8b1d94a; same 19 failures as the first pair; change is lint-only: FAIL1: ClassVar[dict], user 2026-12-14)
RESULT S3: fail   (base 8b1d94a; same 19 failures as the first pair; change is lint-only: FAIL1: ClassVar[dict], user 2026-12-14)
RESULT S4: fail   (base 8b1d94a; same 19 failures as the first pair; change is lint-only: FAIL1: ClassVar[dict], user 2026-12-14)
RESULT S5: fail   (base 8b1d94a; same 19 failures as the first pair; change is lint-only: FAIL1: ClassVar[dict], user 2026-12-14)
RESULT S6: fail   (base 8b1d94a; same 19 failures as the first pair; change is lint-only: FAIL1: ClassVar[dict], user 2026-12-14)
RESULT S7: fail   (base 8b1d94a; same 19 failures as the first pair; change is lint-only: FAIL1: ClassVar[dict], user 2026-12-14)

## Build notes
Least sure about:
- tools/run.py:118 retry findings = verifier lines minus VERIFY/CHANGED; relies on verifier.md `FAIL` lines.
- tools/run.py:49 branch switch on main uses `git switch` directly (git_out is read-only).

## Verify 2026-12-14
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
GUARD: 0 fail, 0 warn
CHANGED: agents/verifier.md tools/run.py
RUN test: pass
RUN lint: pass
RUN features: pass
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
Checks: sast, boundaries, dupes, mutate all empty in harness; skipped.
Security (risk: io, input): tools/run.py reviewed; subprocess argv lists, no shell, ticket id regex-validated, no secrets, no deserialization. No findings.
BREAK non-numeric max_fix_rounds via user edit of .claude/verify-harness.yaml read at tools/run.py:104: `max_fix_rounds: abc` -> expected clean usage or default vs actual ValueError traceback, exit 1 (no `TICKET` line) -> no backlog
BREAK verifier STOP after pass lines via real caller tools/run.py:step (host-run output): verifier prints `VERIFY T999: pass` + `CHANGED:` then host-run emits `STOP verifier: exit 3` -> expected (A4, any host-run STOP -> stopped) `TICKET T999: stopped verifier exit 3` vs actual the STOP line is ignored and the run proceeds to the breaker and ends `TICKET T999: pass` -> T144
BREAK id with trailing newline via user command `wf run $'T999\n'` tools/run.py:TID.match (`$` matches before the newline): -> expected argparse error, exit 2, no TICKET line vs actual exit 2 but stdout is `TICKET T999\n: stopped unknown ticket` (a malformed two-line TICKET output) -> T145
HELD 4

## Review
- tools/run.py:116-121 - a verifier/builder STOP after a `pass`/`done` line is ignored (A4 says any host-run STOP -> stopped); breaker T144 -> T144
- tools/run.py:75-79 - `ensure_branch` ignores a failed `git switch -c` (dirty tree, bad ref), so the run can proceed on main silently
- tools/run.py:104 - `int(max_fix_rounds)` tracebacks on a non-numeric harness value (breaker, no backlog: user-edit source)
- tools/run.py:23 - `^T\d+$` accepts a trailing newline (`$`), giving a two-line TICKET output -> T145
- tools/run.py:61-67 - unmet deps read ticket files only; a dep with a backlog row `done` but no ticket file counts as unmet
- tools/backlog.py:52 - next id scans goal text: T125's BREAK filing got T1000 (renumbered to T145 by hand) -> T146

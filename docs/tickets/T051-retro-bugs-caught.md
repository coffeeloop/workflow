---
id: T051
epic: -
status: done
depends_on: []
ui: false
risk: [io]
---
## Goal
`/retro` shows how many bugs the workflow caught that plain Claude would likely have missed. RETRO.md gets a
`## Bugs caught` section: breaker findings from backlog rows (fixed = confirmed, open = likely, merged/dropped not
counted) and verify fix rounds, labelled a lower bound. `replay.py` records a per-scenario RESULT and re-runs the
ticket's fixed breaker findings against plain Claude's code; once a replay exists the section shows the measured miss count.

## Out of scope
- Classifying findings by severity, or judging whether plain Claude "would" have found a bug some other way.
- Running a replay in tests against the real `claude` binary (tests use a fake `claude` on PATH).
- Changing the existing `## Problems controlled` table or the replay cost table.

## Assumptions
- [x] A1 A breaker finding is a backlog row whose goal contains `(from T<nnn>)`; T<nnn> is its source ticket. Rows without it (planned features, user feedback) are not findings.
- [x] A2 Status `done` = confirmed (fixed); `planned`, `ticketed`, `building`, `stuck` = likely (open); `dropped` = not counted (merged duplicate, false positive or already fixed). Any other status counts as likely.
- [x] A3 Verify fix rounds = the sum of `fix_rounds` over the ledger's `ticket` rows (already computed by `ticket_record`), with the count of tickets that had at least one.
- [x] A4 Section lines, fixed text so /retro's agent and tests can parse them:
  `- Breaker findings: <c> confirmed (fixed), <l> likely (open); <x> merged or dropped not counted`
  `- Verify fix rounds: <n> (in <k> tickets)`
  `Lower bound: counts only what the workflow recorded.`
  then per replay with findings: `- Replay <ticket>: plain Claude missed <m> of <n> fixed breaker findings`, or `- No replay with findings yet (/retro replay).`
  and, when a replay line is shown: `Caveat: replay gives plain Claude the workflow's scenarios, so it under-counts misses.`
- [x] A5 `## Bugs caught` sits right after `## Problems controlled` in RETRO.md.
- [x] A6 Backlog table parsing moves from `tools/backlog.py` `table()` into `tools/wflib.py` so ledger.py can use it (tools may not import each other); backlog.py calls the wflib version.
- [x] A7 `--test-cmd` may contain `{tests}`; replay.py replaces it with the shell-quoted, space-joined test paths for each run. A command without `{tests}` runs as today for the ticket's own tests; findings are then recorded `not run`.
- [x] A8 Per-scenario RESULT: replay.py reads the ticket's own test run output for verbose test lines naming a scenario (`test_s<n>...` / `test_S<n>...`, case-insensitive) with `ok`/`PASSED` (pass) or `FAIL`/`FAILED`/`ERROR` (fail), and records `"scenarios": {"S<n>": "pass"|"fail"}`. A scenario of the ticket with no matching line is recorded `unknown`. Any failing test for a scenario makes it `fail`.
- [x] A9 Fixed findings replayed = done backlog rows `(from <ticket>)` whose ticket file has a TEST SHA and TESTS. For each, replay.py checks out that finding's TESTS at its TEST SHA into the worktree (after plain Claude ran), runs the test command with `{tests}` = those paths, and records `"findings": {"T<m>": "missed"|"handled"|"not run"}`: tests fail = missed, pass = handled. Findings without a ticket file or TEST SHA are left out.
- [x] A10 A replay ledger line written before this ticket (no `findings` key) is ignored by the Bugs caught section, no crash.
- [x] A11 The /retro skill tells the model to pass a verbose test command with `{tests}` (e.g. `python3 -m unittest -v {tests}`); the retro agent reads the new section for the "what did the workflow catch" question.

## Edge cases
- no backlog.md, or no finding rows -> S3 (zeros, no crash)
- duplicate findings merged into a survivor -> S1 (dropped rows not counted)
- status other than the known ones -> A2 (likely); covered by S1 with `ticketed`
- old replay line without findings -> S6
- test command without `{tests}` -> S5 (findings `not run`)
- test paths with spaces -> A7 shell-quoting; ruled into S5 only as quoting, no separate scenario (T012 covers path parsing)
- scenario without a matching test line -> S4 (`unknown`)
- fake/failed `claude` run -> out of scope: existing error recording unchanged
- concurrent /retro runs -> out of scope: single-user tool

## Files
budget: 250
tools/ledger.py
tools/replay.py
tools/wflib.py
tools/backlog.py
skills/retro/SKILL.md
agents/retro.md

## Reuse
- tools/backlog.py:57 `table()` -> move to wflib, reuse in ledger.py (A6)
- tools/ledger.py:224 `ticket_record()` fix_rounds -> reuse for fix-round totals
- tools/wflib.py:197 `test_paths()`, :203 `test_sha()`, :155 `tickets()` -> reuse in replay.py for finding tests
- tools/replay.py:68-87 worktree + test run flow -> extend, don't duplicate

## Dependencies
none

## Scenarios
Scenario: S1 Breaker findings counted by status
  Given docs/backlog.md with rows `(from T006)`: two `done`, one `planned`, one `ticketed`, one `dropped` "merged into T014", one `dropped` "Dropped: already fixed", and one `planned` row without `(from T...)`
  When `ledger.py <root>` runs
  Then RETRO.md has a `## Bugs caught` section after `## Problems controlled` with `- Breaker findings: 2 confirmed (fixed), 2 likely (open); 2 merged or dropped not counted` and the `Lower bound:` line
  Fails if: the section is missing, dropped rows or the non-finding row are counted, or open statuses are not counted as likely

Scenario: S2 Verify fix rounds summed
  Given three ticket files: one with `fix round 1` and `fix round 2`, one with `fix round 1`, one with none
  When `ledger.py <root>` runs
  Then `## Bugs caught` has `- Verify fix rounds: 3 (in 2 tickets)`
  Fails if: the line is missing or the numbers differ

Scenario: S3 No findings, no backlog
  Given a project with ticket files but no docs/backlog.md
  When `ledger.py <root>` runs
  Then it exits 0 and `## Bugs caught` shows `- Breaker findings: 0 confirmed (fixed), 0 likely (open); 0 merged or dropped not counted` and `- No replay with findings yet (/retro replay).`
  Fails if: it crashes, or the section is missing

Scenario: S4 Replay records a per-scenario RESULT
  Given a shipped ticket T001 with scenarios S1, S2, S3 and a TEST SHA, a fake `claude` on PATH, and a `--test-cmd` that prints `test_s1_x (m.C.test_s1_x) ... ok` and `test_s2_y (m.C.test_s2_y) ... FAIL`
  When `replay.py <root> T001 --test-cmd "<cmd> {tests}"` runs
  Then its new ledger.jsonl `replay` line has `"scenarios": {"S1": "pass", "S2": "fail", "S3": "unknown"}`
  Fails if: no `scenarios` key, or any value differs

Scenario: S5 Replay re-runs fixed breaker findings
  Given T001 as in S4, and backlog rows T002 `done` `(from T001)` and T003 `done` `(from T001)` with ticket files and TEST SHAs, T004 `planned` `(from T001)`; the test command fails when given T002's test file and passes for T003's
  When `replay.py <root> T001 --test-cmd "<cmd> {tests}"` runs
  Then the replay line has `"findings": {"T002": "missed", "T003": "handled"}` (no T004), and the command received each finding's test path in place of `{tests}`
  And with a `--test-cmd` lacking `{tests}`, the findings are `"not run"`
  Fails if: findings are missing, open rows are replayed, the result is inverted, or the paths are not substituted

Scenario: S6 Measured miss count shown once a replay exists
  Given ledger.jsonl with a replay line for T001 with `"findings": {"T002": "missed", "T003": "handled", "T005": "not run"}` and an older replay line for T007 without `findings`
  When `ledger.py <root>` runs
  Then `## Bugs caught` has `- Replay T001: plain Claude missed 1 of 2 fixed breaker findings` and the `Caveat: replay gives plain Claude the workflow's scenarios` line, and no Replay line for T007
  Fails if: the count includes `not run`, the old line crashes the report or gets a Replay line, or the caveat is missing

## Base validation
TEST SHA: 7c7dfde5b20a3fed2aa3ede9c6dc98cf148b6cf7
TESTS: features/test_T051_retro_bugs_caught.py
RESULT S1: fail   (base; expected: section missing)
RESULT S2: fail   (base; expected: line missing)
RESULT S3: fail   (base; expected: section missing, no crash)
RESULT S4: fail   (base; expected: no scenarios key)
RESULT S5: fail   (base; expected: findings missing, both with and without {tests})
RESULT S6: fail   (base; expected: section/Replay line missing)

## Build notes
Least sure about:
- tools/replay.py:scenario_results: line-based ok/FAIL matching on verbose output; other runners' formats may not match.
- tools/ledger.py `## Bugs caught` block: a replay line with only `not run` findings shows neither a Replay line nor the caveat.

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
GUARD: 0 fail, 0 warn
RUN test: pass (72 tests, tests/)
features: 183 tests OK; ruff: All checks passed
SMOKE: not configured (exit 0)
checks.*: all empty, skipped
Security (risk io): replay.py test paths are shlex-quoted into --test-cmd; no concrete issue.
BREAK finding with unreachable TEST SHA: backlog row done `(from T001)` whose ticket TEST SHA is not in the repo -> left out or `not run` vs actual: the unchecked `git checkout` in tools/replay.py main() fails, the test command fails, finding recorded `missed`, inflating the RETRO.md miss count -> T062
BREAK scenario_results docstring/skip formats: unittest -v with docstrings (`test_s1_a (m.C)` then `Doc ... ok` on the next line) -> pass vs actual `unknown`; `test_s1_a ... skipped 'ok'` -> not pass vs actual `pass` (tools/replay.py scenario_results) -> T063

## Review
- tools/replay.py:132 - finding test checkout is unchecked; a missing TEST SHA records `missed` -> T062
- tools/replay.py:42 - scenario_results matches one line per test; docstring/skip formats misread -> T063
- tools/replay.py:129 - `{tests}` substitution into a shell command (risk io); paths are shlex-quoted
- tools/wflib.py:503 - backlog table() moved here from backlog.py; backlog.py review/merge now call it
- tools/ledger.py:377 - Bugs caught block: a replay with zero measured findings is omitted, by design (no count to show)

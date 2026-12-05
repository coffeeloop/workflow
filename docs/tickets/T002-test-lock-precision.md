---
id: T002
epic: E00
status: done
depends_on: []
ui: false
risk: [input]     # parses ## Base validation; a parse slip lets an edited acceptance test pass guard_diff
---
## Goal
guard_diff checks each acceptance test against the TEST SHA it was committed under, so tests added in a ticket
revision get their own baseline instead of forcing a re-baseline of the whole ticket (found while shipping T001).

## Out of scope
- The test-lock hook / Bash write parser (old A5-A7, S4-S8): dropped per decision 0002; T004 replaces it with a
  post-hoc lock. hooks/pre_tool.py is not touched.
- Changing which tickets/statuses lock tests or what the lock covers.
- Rewriting T001's already re-baselined `## Base validation`.
- guard_diff budget counting docs/ churn (T005).

## Assumptions
- [x] A1 Format (approved 2026-12-02, carried over): `## Base validation` may hold several `TEST SHA:` lines. Each `TESTS:` line binds to the nearest `TEST SHA:` above it; a `TESTS:` line before any `TEST SHA:` binds to the first one. A file listed under several SHAs uses the latest. A ticket with one pair behaves exactly as today.
- [x] A2 (carried over) Each acceptance file is checked against its own SHA ("changed since <its sha>"). Everything else (scope, budget, non-acceptance tests, deleted tests, `features/` files not listed in any `TESTS:`, CHANGED line) keeps diffing from the first TEST SHA.
- [x] A3 (carried over) A `TEST SHA:` git can't resolve gives `FAIL <sha>: unknown TEST SHA` (exit 1), never a traceback or a pass.
- [x] A4 (carried over) `wf.test_sha()` keeps returning the first SHA (gate.py, replay.py, post_tool.py unchanged). New `wf.test_baselines(body) -> {path: sha}` feeds guard_diff.
- [x] A5 (was A8) base-validator and /ticket's Revising section say: on a revision that adds or changes tests, append a new `TEST SHA:` + `TESTS:` pair; never edit or remove earlier pairs.
- [x] A6 Fresh branch from main (user choice 2026-12-04); the old branch is kept as `archive/T002-test-lock-precision-v1`. The builder starts from its verified guard_diff/wflib/base-validator/SKILL diff (incl. 7a4b1f9: a test added after the first SHA, then deleted, is still reported) instead of rewriting.
- [x] A7 This ticket's own verify needs a multi-SHA-aware guard only if base validation is re-run on a revision; on the first pass `## Base validation` has one pair, so the installed guard_diff works.

## Edge cases
- single-pair ticket (all existing tickets) -> tests/test_guard_diff.py stays green (regression)
- file listed under two SHAs -> A1, S1
- first-group test edited after the second SHA -> S2
- revision-added test edited after its own SHA, committed or not -> S2
- TESTS line before any TEST SHA -> A1, S1
- unknown / typo SHA -> S3
- revision-added test deleted -> A6 (salvaged check), ruled out as a scenario: covered by the existing "test file deleted" path once the salvage lands; breaker may probe it
- concurrent edits -> out of scope: guard_diff is a stateless read of git

## Files
budget: 150
- tools/wflib.py
- tools/guard_diff.py
- agents/base-validator.md
- skills/ticket/SKILL.md

## Reuse
Searched inline (archived branch diff + code read).
- archive/T002-test-lock-precision-v1: `git diff main...archive/T002-test-lock-precision-v1 -- tools/guard_diff.py tools/wflib.py agents/base-validator.md skills/ticket/SKILL.md` -> apply; verified in 4 rounds there
- tools/wflib.py `test_paths()`, `test_sha()`, `TESTS`/`TEST_SHA` regexes -> extend with `_split_paths()`, `test_baselines()`
- tools/guard_diff.py `git()` -> reuse; catch CalledProcessError for A3
- archive branch features/test_t002_guard_baselines.py -> base-validator may reuse for S1-S3

## Dependencies
none

## Scenarios
Scenario: S1 Tests added in a revision are checked against their own TEST SHA
  Given a ticket whose ## Base validation has `TEST SHA: A` / `TESTS: features/test_a.py` and, below it, `TEST SHA: B` / `TESTS: features/test_b.py`, where test_b.py was added in commit B after src changes
  And neither test file changed since its own SHA, and src changed within ## Files
  When guard_diff.py runs on the ticket
  Then it prints no FAIL line and exits 0
  Fails if: features/test_b.py is reported as "acceptance test changed since A"

Scenario: S2 Each acceptance test stays locked from its own SHA
  Given the two-pair ticket from S1
  When features/test_b.py is edited after B, or features/test_a.py is edited after B
  Then guard_diff prints a FAIL naming that file and its own SHA, and exits 1
  Fails if: an edit to either file after its baseline passes, or the FAIL names the wrong SHA

Scenario: S3 Unknown TEST SHA fails loudly
  Given a ticket whose second `TEST SHA:` is a hex string git can't resolve
  When guard_diff.py runs
  Then it prints `FAIL <sha>: unknown TEST SHA` and exits 1
  Fails if: it exits 0, or crashes with a Python traceback

## Base validation
TEST SHA: 110f7f0
TESTS: features/test_T002_guard_baselines.py
RESULT S1: fail   (base; expected: features/test_b.py reported as "acceptance test changed since A")
RESULT S2: fail   (base; expected: edit of test_b.py after B names the wrong SHA; the test_a edit cases pass on base, regression guards)
RESULT S3: fail   (base; expected: no "unknown TEST SHA" line, only the wrong-SHA FAIL on test_b.py)

## Build notes
Applied verified diff from archive/T002-test-lock-precision-v1 (guard_diff, wflib, base-validator, ticket SKILL).
Least sure about:
- tools/guard_diff.py:78 own-baseline hit logic for untracked files (ls-tree check)
- tools/wflib.py test_baselines: TEST_SHA.match vs search on line start

## Verify 2026-12-04
RESULT S1: pass (features/test_T002_guard_baselines.py: 2 tests ok)
RESULT S2: pass (3 tests ok)
RESULT S3: pass (1 test ok)
GUARD: 0 fail, 0 warn
CHANGED: agents/base-validator.md skills/ticket/SKILL.md tools/guard_diff.py tools/wflib.py
RUN test: pass (71 tests OK)
RUN lint: pass
SMOKE: not configured (exit 2)
Checks: sast/boundaries/dupes/mutate not configured
NOTE security: TEST SHA regex restricts to hex; git called with list args (no shell); ticket paths only used for read-only git/exists calls. No concrete issue.
BREAKER: HELD 12 (no BREAK lines)

## Review
- tools/guard_diff.py:75 - own-baseline hit for untracked files uses ls-tree of that SHA; a path present at SHA but untracked now relies on own_changed instead (risk: input)
- tools/wflib.py:122 - test_baselines line-by-line binding (A1); TEST_SHA is IGNORECASE while git output is lowercase, breaker probed uppercase SHA: held
- tools/guard_diff.py:52 - unknown SHA returns early, skipping all other checks for that run (fail closed, exit 1)
- tools/guard_diff.py:62 - test added after first SHA then deleted is synthesized as "D" (salvaged 7a4b1f9, no acceptance test; breaker probed: held)

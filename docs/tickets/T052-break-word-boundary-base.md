---
id: T052
epic: -
status: done
depends_on: []
ui: false
risk: [input]
---
## Goal
Only a real dry-run line, `BASE <sha>: NOT RUN` on one line (optionally followed by a non-word char such as ` (dry run)`), counts as a dry run. `NOT RUNNING`, `NOT RUNNABLE`, or `BASE` and `<sha>: NOT RUN` split across lines no longer switch off the ready checks or the acceptance-test lock (absorbs T053).

## Out of scope
- What a ready ticket must contain otherwise (assumption ticks, e2e checks, RESULT lines): unchanged.
- The base-validator's or /ticket's wording for a dry run (`BASE <SHA>: NOT RUN (dry run)` stays the documented form).
- Other regexes in tools/wflib.py.

## Assumptions
- [x] A1 A dry-run line is `BASE`, spaces or tabs, a sha token, `:`, spaces or tabs, `NOT RUN`, then end of line or a non-word character. Case-insensitive, leading indentation allowed, as today. Matches both documented forms (skills/ticket/SKILL.md:41, agents/base-validator.md:12).
- [x] A2 "One line" means no newline anywhere between `BASE` and `RUN`; a tab between tokens is still allowed (`[ \t]+`).
- [x] A3 The fix is in `DRY_RUN` (tools/wflib.py:20); both callers (hooks/post_tool.py ready check and lock_entries) go through `wf.dry_run()`, so they change together with no edits of their own.
- [x] A4 A non-dry-run ticket that lacks `TEST SHA:`/`TESTS:` is reset to draft by the existing ready check; that reset is the observable proof the line no longer counts.

## Edge cases
- `NOT RUNNING on CI` -> S1
- `NOT RUNNABLE` -> S2
- `BASE` and `<sha>: NOT RUN` on separate lines -> S3
- locked (building) ticket whose only "dry run" line is a lookalike -> S4
- genuine `NOT RUN (dry run)` and bare `NOT RUN` at end of line still accepted -> S1 (control ticket)
- lowercase `not run` -> covered by A1 (case-insensitive kept); not a separate scenario
- `NOT RUN-ish` / `NOT RUN_x`: `-` is a non-word char so it still counts; `_` is a word char so it does not -> ruled out: no caller writes these
- empty `## Base validation` -> unchanged existing behavior (reset for missing TEST SHA)

## Files
budget: 15
- tools/wflib.py

## Reuse
- tools/wflib.py:81 `dry_run()` -> keep; only the `DRY_RUN` pattern changes
- hooks/post_tool.py:37 lock_entries and :111 ready check -> unchanged callers
- features/test_T024_not_run_match.py (dry-run tests from T024) -> follow its fixture pattern

## Dependencies
none

## Scenarios
Scenario: S1 `NOT RUNNING` is not a dry run
  Given three tickets set to `status: ready` with no `TEST SHA:` and no `TESTS:` line: one whose ## Base validation is `BASE abc1234: NOT RUNNING on CI`, one whose is `BASE abc1234: NOT RUN (dry run)`, and a third with bare `BASE abc1234: NOT RUN`
  When the post-tool hook runs on each ticket edit
  Then the first is reset to `draft` with a reason naming the missing `TEST SHA:`, and the other two stay `ready`
  Fails if: the `NOT RUNNING` ticket stays `ready`

Scenario: S2 `NOT RUNNABLE` is not a dry run
  Given a `status: ready` ticket with no `TEST SHA:`/`TESTS:` whose ## Base validation is `BASE abc1234: NOT RUNNABLE`
  When the post-tool hook runs on its edit
  Then it is reset to `draft` with a reason naming the missing `TEST SHA:`
  Fails if: the ticket stays `ready`

Scenario: S3 A dry-run line split across lines is not a dry run
  Given a `status: ready` ticket with no `TEST SHA:`/`TESTS:` whose ## Base validation has `BASE` on one line and `abc1234: NOT RUN` on the next
  When the post-tool hook runs on its edit
  Then it is reset to `draft` with a reason naming the missing `TEST SHA:`
  Fails if: the ticket stays `ready`

Scenario: S4 Lookalike line does not unlock acceptance tests
  Given a `status: verifying` ticket with a valid `TEST SHA:` and `TESTS:` path committed at that SHA, and a `BASE abc1234: NOT RUNNABLE` line in ## Base validation
  When its acceptance test file is modified and the post-tool hook runs
  Then the hook blocks and restores the test file to its TEST SHA content
  Fails if: the modified test file is left as edited (lock skipped)

## Base validation
TEST SHA: eaf0c5a
TESTS: features/test_T052_dry_run_line.py
RESULT S1: fail   (base; expected: the NOT RUNNING ticket stays ready)
RESULT S2: fail   (base; expected: the ticket stays ready)
RESULT S3: fail   (base; expected: the ticket stays ready)
RESULT S4: fail   (base; expected: the modified test file is left as edited)

## Build notes
Least sure about:
- tools/wflib.py:20 `(?!\w)` rejects `NOT RUN_x` by design (A1/edge cases).

## Verify 2026-12-05
GUARD: 0 fail, 0 warn
CHANGED: tools/wflib.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RUN test: pass (72 tests)
RUN lint: pass (ruff, all checks passed)
RUN features suite: pass (156 tests, incl. 4 in test_T052_dry_run_line.py)
RUN typecheck/e2e: not in harness
SMOKE: not configured (exit 0)
Checks: sast/boundaries/dupes/mutate all empty in harness, skipped
Security (risk: input): tools/wflib.py:20 regex uses `[ \t]` and `(?!\w)`, no nested quantifiers, no ReDoS; no issue.
BREAK: none (breaker held 6 probes: CRLF, NOT RUN_X/NOT RUN1/NOT RUNé, split BASE/sha, indented lowercase, trailing nbsp/-)

## Review
- tools/wflib.py:20 - `(?!\w)` is Unicode-aware: `NOT RUNé` and `NOT RUN_x` are no longer dry runs; intended per edge cases
- tools/wflib.py:20 - double-space and bulleted dry-run lines behave as on base (breaker probed); callers write the documented single-space form
- hooks/post_tool.py:37,111 - unchanged callers; lock and ready check now apply to lookalike lines (S2, S4)

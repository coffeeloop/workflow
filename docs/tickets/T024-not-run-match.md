---
id: T024
epic: E00
status: done
depends_on: []
ui: false
risk: [input]     # the hook decides from free text in ## Base validation whether to skip the lock and the ready checks
---
## Goal
Only a real dry run (`BASE <sha>: NOT RUN ...` line in ## Base validation) skips the ready checks and the test
lock. "NOT RUN" anywhere else in the section (a RESULT value, a note, prose) no longer switches them off: the
ready hook still resets a ticket whose scenarios don't all fail on base, and locked tests are still restored.

## Out of scope
- tools/gate.py's `NOT RUN` flagging of untriaged lines (a different check; it already wants any NOT RUN line).
- Changing the dry-run record format written by base-validator and /ticket.

## Assumptions
- [x] A1 A dry run is a line in ## Base validation matching `BASE <non-space>: NOT RUN` (leading space allowed,
      case-insensitive), the form agents/base-validator.md:12 and skills/ticket/SKILL.md:39 tell agents to write.
      Nothing else in the section or elsewhere in the ticket counts.
- [x] A2 One helper in tools/wflib.py (e.g. `dry_run(body)`) replaces all five `"NOT RUN" in ...` checks in
      hooks/post_tool.py (lock_entries ~L37 and the ready checks ~L112-122), so the lock and the ready gate agree.
- [x] A3 `RESULT S<n>: NOT RUN` (any case) is a non-`fail` RESULT, so the ready hook resets the ticket naming that
      scenario (base_not_failing already lowercases it); this is T033's case, absorbed here.
- [x] A4 tests/test_hooks.py `test_ready_dry_run_skips_result_check` uses a bare `NOT RUN (dry run)` section; it
      moves to the documented `BASE <sha>: NOT RUN (dry run)` form and must still pass (real dry runs keep skipping).

## Edge cases
- `NOT RUN` inside a RESULT note (`RESULT S2: pass (NOT RUN on CI)`) on a ready ticket -> S1
- `RESULT S2: NOT RUN` uppercase while S1 fails -> S2
- ready ticket without TESTS lines whose section mentions NOT RUN in prose -> S3
- locked (building) ticket whose section mentions NOT RUN in a note, test edited -> S4
- real dry run `BASE abc1234: NOT RUN (dry run)` -> keeps skipping; passes on base, so guarded by the A4 test, not a
  scenario
- lowercase `base abc1234: not run` -> A1 treats it as a dry run (same intent); no scenario
- `NOT RUN` outside ## Base validation (e.g. in Goal) -> never counted on base either; no scenario

## Files
Expected to change. Edits elsewhere are reported by the verifier.
budget: 40
- hooks/post_tool.py
- tools/wflib.py
- tests/test_hooks.py
- docs/backlog.md

## Reuse
- tools/wflib.py:19 `TEST_SHA` regex style (MULTILINE | IGNORECASE, section-scoped via `sections()`) -> model the dry-run regex on it
- tools/wflib.py:75 `base_not_failing()` -> unchanged; already treats `not run` as non-fail
- features/test_T030_auto_approve.py `ReadyHook` / features/test_T004_post_hoc_lock.py `LockCase` -> fixtures
- explore skipped: the only NOT RUN consumers are the five sites in hooks/post_tool.py (grep of tools, hooks, agents, skills)

## Dependencies
none

## Scenarios
Scenario: S1 NOT RUN inside a RESULT note no longer skips the RESULT check
  Given a ready ticket with TEST SHA, TESTS, `RESULT S1: fail` and `RESULT S2: pass (NOT RUN on CI)`
  When the PostToolUse hook runs after the ticket is edited
  Then the ticket is reset to draft and the hook blocks naming S2 as not failing on base
  Fails if: the ticket stays ready and the hook emits nothing

Scenario: S2 Uppercase `RESULT S2: NOT RUN` is a mismatch, not a dry run
  Given a ready ticket with TEST SHA, TESTS, `RESULT S1: fail` and `RESULT S2: NOT RUN`
  When the hook runs after the ticket is edited
  Then the ticket is reset to draft and the hook blocks naming S2
  Fails if: the ticket stays ready and the hook emits nothing

Scenario: S3 Prose NOT RUN no longer waives the TESTS lines
  Given a ready ticket with a TEST SHA, no `TESTS:` line, every RESULT `fail`, and a note "e2e NOT RUN locally"
  When the hook runs after the ticket is edited
  Then the ticket is reset to draft and the hook blocks citing missing `TESTS:` lines
  Fails if: the ticket stays ready and the hook emits nothing

Scenario: S4 A locked ticket whose section mentions NOT RUN still locks its tests
  Given a building ticket with TEST SHA, TESTS: features/test_x.py and a RESULT note containing "NOT RUN",
        and features/test_x.py edited after the TEST SHA
  When the hook runs after a Bash call
  Then features/test_x.py holds its TEST SHA content again and the hook blocks naming it
  Fails if: features/test_x.py keeps the edit and the hook emits nothing

## Base validation
TEST SHA: c336cb0
TESTS: features/test_T024_not_run_match.py
RESULT S1: fail   (base; ticket stays ready, hook emits nothing)
RESULT S2: fail   (base; ticket stays ready, hook emits nothing)
RESULT S3: fail   (base; ticket stays ready, hook emits nothing)
RESULT S4: fail   (base; features/test_x.py keeps the edit, hook emits nothing)

## Build notes
Least sure about:
- tools/wflib.py:21 DRY_RUN regex: requires `BASE <sha>:` at line start inside ## Base validation only.

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
GUARD: 0 fail, 0 warn
RUN test: pass (tests/ 72 OK; features/ 112 OK)
RUN lint: pass
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
Checks: sast/boundaries/dupes/mutate all empty in harness, skipped.
Security (risk: input): DRY_RUN regex is anchored, line-scoped, no ReDoS shape; no issue on changed lines.
BREAK word boundary: `BASE abc1234: NOT RUNNING on CI` (or `NOT RUNNABLE`) -> not a dry run vs actual dry_run()=True; add \b after NOT RUN (tools/wflib.py:20) -> T052
BREAK newline span: `BASE\nabc: NOT RUN` -> not a dry run vs actual True, `\s+` after BASE crosses newlines (tools/wflib.py:20) -> T053
BREAK held 6: bullet-prefixed and bold-wrapped lines, `BASE abc: pass (NOT RUN on CI)`, NOT RUN outside the section, empty body, CRLF line

## Review
- tools/wflib.py:20 - DRY_RUN is now the single switch for lock + ready checks; `\s` spans lines and no word boundary after the marker; T053 covers the line span -> T052
- hooks/post_tool.py:37 - lock skip now depends on dry_run(); a false positive here unlocks acceptance tests (architecture invariant)
- hooks/post_tool.py:111-122 - four ready checks share one `dry` flag; behavior otherwise unchanged
- tests/test_hooks.py:200 - existing dry-run fixture moved to the documented BASE-line dry-run form (A4); passes

---
id: T012
epic: E00
status: done
depends_on: []
ui: false
risk: [input]     # TESTS: lines are parsed into the set of files the lock hook protects
---
## Goal
An acceptance test whose path contains spaces is locked like any other: a backtick-quoted span on a `TESTS:` line
is one path. A `TESTS:` path that does not exist at its TEST SHA (e.g. an unquoted spaced path split into
fragments) makes the ready gate refuse, so a mis-split never leaves a test silently unlocked.

## Out of scope
- Other quoting styles (single/double quotes, backslash escapes).
- Re-checking tickets already past ready (the gate fires on the edit that sets `status: ready`).

## Assumptions
- [x] A1 A backtick-quoted span is one path, spaces and commas included; outside backticks, paths still split on whitespace and commas (current behavior, so existing tickets parse unchanged).
- [x] A2 An unbalanced backtick has no quoting effect: the line splits as today and stray backticks are stripped; the gate (S3) then catches the fragments.
- [x] A3 "Exists at its TEST SHA" = `git cat-file -e <sha>:<path>` succeeds, where sha is the path's own baseline from `test_baselines` (latest pair wins); a directory counts as existing.
- [x] A4 The ready gate's existence check is skipped for `NOT RUN` dry runs, like the other base-validation checks.
- [x] A5 base-validator is told to backtick any `TESTS:` path containing whitespace (one line in agents/base-validator.md).

## Edge cases
- spaced path in backticks, mixed with unquoted paths on one line -> S1
- spaced path under a later TEST SHA pair -> S1 (test_baselines binds it to that SHA)
- locked spaced test edited by a Bash call -> S2
- unquoted spaced path (fragments missing at SHA) -> S3
- typo'd path, missing at its SHA -> S3 (same check)
- unbalanced backtick -> A2, then S3
- empty backticks `` -> ignored (no empty path); covered by S1's exact-list assertion
- dry run (NOT RUN) -> A4, existing behavior
- concurrent edits -> out of scope: hooks run per tool call, single session

## Files
budget: 120
- tools/wflib.py (`_split_paths`)
- hooks/post_tool.py (`track_ticket` ready gate)
- agents/base-validator.md (one line)

## Reuse
- tools/wflib.py:133 `_split_paths` -> extend in place; both `test_paths` and `test_baselines` already go through it
- tools/wflib.py:148 `test_baselines` -> per-path SHA for the gate check
- tools/wflib.py:386 `git_out` -> run `cat-file -e` (returns "" on failure; use returncode via subprocess if needed)
- hooks/post_tool.py:95 `track_ticket` problems list -> add the missing-path problem; reset/block path already exists

## Dependencies
none

## Scenarios
Scenario: S1 Backtick-quoted path with spaces parses as one path
  Given a ticket whose ## Base validation has the lines
    TEST SHA: <sha>
    TESTS: features/a.py `features/te st.py`, features/b.py
  When wflib.test_paths and wflib.test_baselines read it
  Then test_paths returns exactly [features/a.py, features/te st.py, features/b.py] and test_baselines maps each to <sha>
  Fails if: the spaced path comes back as fragments (`features/te`, `st.py`) or with backticks attached

Scenario: S2 Locked test with spaces in its path is restored
  Given a repo where `features/te st.py` was committed at TEST SHA and a ticket past ready lists it as: TESTS: `features/te st.py`
  When the file is edited and the PostToolUse hook runs after a Bash call
  Then the file is restored to its baseline content and the hook blocks with a reason naming `features/te st.py`
  Fails if: the edit survives and the hook does not block

Scenario: S3 Ready gate refuses a TESTS path missing at its TEST SHA
  Given a repo where `features/te st.py` exists at TEST SHA and a ticket lists it unquoted: TESTS: features/te st.py
  When the ticket is edited to `status: ready` and the PostToolUse hook runs
  Then the ticket is reset to `status: draft` and the block reason names the missing path (`features/te`)
  Fails if: the ticket stays ready

## Base validation
TEST SHA: 0958868
TESTS: features/test_T012_path_with_spaces.py
RESULT S1: fail   (base; expected: spaced path comes back as fragments `features/te`, `st.py`)
RESULT S2: fail   (base; expected: edit survives and hook does not block)
RESULT S3: fail   (base; expected: ticket stays ready)

## Build notes
Off-plan edits: tests/test_hooks.py (test_ready_ok_and_session_mapped used a fake TEST SHA; now commits the test file so the new existence gate passes).
Least sure about:
- tools/wflib.py:133 `_split_paths` regex split with backticks; unbalanced-backtick handling.
- hooks/post_tool.py:116 gate skips existence check only when `NOT RUN` appears anywhere in base validation.

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
GUARD: 0 fail, 0 warn
CHANGED: agents/base-validator.md hooks/post_tool.py tools/wflib.py
RUN test: pass
RUN lint: pass
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
typecheck/e2e: no verb configured. checks.*: all empty, skipped.
SECURITY (risk: input): git invoked with list args, no shell; path used as `<sha>:<path>` rev spec, cannot parse as an option. No issues.

## Review
- tools/wflib.py:133 - `_split_paths` decides which files the lock protects (risk: input); stray-backtick stripping per A2
- hooks/post_tool.py:113 - per A4, `NOT RUN` anywhere in Base validation exempts the existence check (matches the other gate checks) -> T024
- tools/wflib.py:146 - `missing_at_sha` spawns one git process per TESTS path on every ready edit
- tests/test_hooks.py:190 - off-plan: existing ready test now commits a real file/SHA because the new gate rejects fake SHAs

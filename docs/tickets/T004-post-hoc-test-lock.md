---
id: T004
epic: E00
status: done
depends_on: [T002]
ui: false
risk: [io]        # the hook rewrites files in the working tree from git; a slip restores the wrong content or deletes work
---
## Goal
After every Bash call, a PostToolUse hook checks each locked acceptance test against its own TEST SHA (decision
0001 D2). A changed or deleted one is restored from that SHA and the agent is blocked with a reason, so a sloppy
builder's shell write never survives to /verify.

## Out of scope
- hooks/pre_tool.py: the up-front deny for Edit/Write/MultiEdit/NotebookEdit stays as is; the Bash command-text
  parser was already removed in 0.10.1.
- guard_diff.py: stays the verify-time guarantee; unchanged.
- Which statuses lock tests, and what `wf.locked_tests()` covers.
- A sandbox against a malicious builder (0001 non-goal).

## Assumptions
- [x] A1 Runs on Bash calls only (the existing PostToolUse matcher already includes Bash). Write tools are denied up front, so they never reach it.
- [x] A2 Locked = tickets in `building`/`verifying`/`stuck` (`wf.locked_tests`). Each listed acceptance file is compared with `git show <its sha>:<path>` from `wf.test_baselines()`; the console guard (`e2e_fixture`) uses the first TEST SHA. The comparison is against the SHA, not HEAD, so a committed edit is caught too.
- [x] A3 A changed or deleted locked file is overwritten with its baseline content (working tree only; nothing is staged or committed). The hook then returns `decision: block` with: `<path> is an acceptance test for T<id>, which is past ready; restored it from <sha>. Tests are read-only; if a test is wrong, add [CLARIFICATION NEEDED] to T<id> and stop.` One ledger event `test_lock` per call (same event name the pre_tool deny uses).
- [x] A4 A new, untracked file inside a locked directory (the `features/` fallback) is reported in the block reason but never deleted.
- [x] A5 A locked ticket without a resolvable TEST SHA (none, or git can't resolve it) gets a block reason naming the ticket and the problem; the hook never raises and never treats it as unlocked silently (architecture: hooks must not fail open). A ticket with `NOT RUN` base validation is skipped (dry run, nothing to compare).
- [x] A6 Cost: with no locked tickets the hook does no git calls; otherwise one `git diff --name-only <sha> -- <paths>` per distinct SHA plus one `git show` per restored file.
- [x] A7 The restore runs before `loop_detect` in the same PostToolUse process; both may block, the lock reason comes first.

## Edge cases
- locked test edited by Bash -> S1
- locked test deleted -> S2
- edit committed (working tree == HEAD, != SHA) -> S1 (`Fails if`)
- test added in a revision under a second TEST SHA -> S3
- no change / no locked ticket -> S4
- ticket in draft/ready/done -> S5
- new untracked file in locked `features/` -> S6
- unknown TEST SHA -> S7
- console guard (`e2e_fixture`) changed -> A2; same restore path as S1, breaker may probe
- concurrent Bash calls from parallel subagents -> out of scope: restore is idempotent (writes the same baseline bytes)
- path with spaces -> breaker may probe; paths go to git as argv, never through a shell

## Files
budget: 200
- hooks/post_tool.py
- tools/wflib.py
- docs/architecture.md

## Reuse
- tools/wflib.py:136 `locked_tests()`, :152 `is_under()` -> which files/dirs are locked, by ticket -> use
- tools/wflib.py:122 `test_baselines()`, :117 `test_sha()` -> per-test SHA, first SHA for unlisted/fixture -> use
- tools/wflib.py:359 `git_out()` (never raises) -> use for show/diff; check SHA resolution explicitly (A5)
- tools/wflib.py:188 `log_event()`, hooks/post_tool.py:25 `block()` -> ledger event + block output -> use
- hooks/pre_tool.py:226 `LEDGER_EVENT` `test_lock` name and the guard_tests deny wording -> match
- tools/guard_diff.py:31 `git()` -> not reused (tools may not import each other; raises)
- tests: features/test_T002_guard_baselines.py:11-30 temp repo + ticket() helper; tests/test_hooks.py:58 run_hook()

## Dependencies
none

## Scenarios
Scenario: S1 Bash edit to a locked test is restored and blocked
  Given ticket T900 is `building` with `TEST SHA: <a>` and `TESTS: features/test_x.py`
  And a Bash call has rewritten features/test_x.py (optionally committed)
  When the PostToolUse hook runs for that Bash call
  Then features/test_x.py again has its content at <a>
  And the hook output is `decision: block` with a reason naming features/test_x.py, T900 and `[CLARIFICATION NEEDED]`
  And the ledger has a `test_lock` event
  Fails if: the edit survives, the hook is silent, or a committed edit (tree == HEAD) is not restored

Scenario: S2 Deleted locked test is restored
  Given T900 is `building` and a Bash call deleted features/test_x.py
  When the hook runs
  Then features/test_x.py exists with its content at <a> and the hook blocks naming it
  Fails if: the file stays deleted or the hook crashes on the missing path

Scenario: S3 Each test is restored to its own baseline
  Given T900 lists features/test_x.py under `TEST SHA: <a>` and features/test_y.py under a later `TEST SHA: <b>`
  And features/test_y.py changed between <a> and <b>, and a Bash call then edits it again
  When the hook runs
  Then features/test_y.py has its content at <b>, not at <a>
  Fails if: test_y.py is restored from <a> or left edited

Scenario: S4 Nothing changed, nothing happens
  Given T900 is `building` and its tests match their baselines (or no ticket is locked)
  When the hook runs after a Bash call
  Then the hook prints no block decision and no file in the working tree changes
  Fails if: the hook blocks, writes a file, or logs a `test_lock` event

Scenario: S5 Tests of unlocked tickets are free to change
  Given T900 is `ready` (or `draft` or `done`) and a Bash call edits features/test_x.py
  When the hook runs
  Then the edit stays and the hook does not block
  Fails if: the file is restored or the hook blocks

Scenario: S6 New file in a locked directory is reported, not deleted
  Given T900 is `building` with a TEST SHA but no `TESTS:` lines (all of `features/` locked)
  And a Bash call creates the untracked file features/test_new.py
  When the hook runs
  Then features/test_new.py still exists and the block reason names it
  Fails if: the file is deleted or not reported

Scenario: S7 Unknown TEST SHA does not fail open
  Given T900 is `building` with `TEST SHA: deadbeef` that git cannot resolve
  When the hook runs after a Bash call
  Then the hook exits without a traceback and blocks with a reason naming T900 and the unknown SHA
  Fails if: the hook crashes, or stays silent as if nothing were locked

## Base validation
TEST SHA: 954481a
TESTS: features/test_T004_post_hoc_lock.py
RESULT S1: fail   (base; expected: edit survives, hook silent, committed edit not restored)
RESULT S2: fail   (base; expected: file stays deleted; test errors reading the missing file)
RESULT S3: fail   (base; expected: test_y.py left edited)
RESULT S4: pass   (base; hook is already silent, so this guards against regressions, not a defect)
RESULT S5: pass   (base; hook is already silent, so this guards against regressions, not a defect)
RESULT S6: fail   (base; expected: hook silent, new file not reported)
RESULT S7: fail   (base; expected: hook silent, does not fail open)

## Build notes
Off-plan edits: tests/test_hooks.py (LoopDetect fixture now commits and uses a resolvable TEST SHA; the old fake `abc1234` correctly blocks under A5).
Least sure about:
- hooks/post_tool.py:lock_restore: `git diff --name-only <sha> -- <paths>` for dir locks (features/) also reports tracked files added after the SHA as "new", never deleted.
- hooks/post_tool.py:lock_entries: e2e_fixture is locked only when the ticket has explicit TESTS lines (matches wf.locked_tests via first sha).

## Verify 2026-12-04
GUARD: 0 fail, 0 warn
CHANGED: hooks/post_tool.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
(acceptance: `python3 -m unittest features/test_T004_post_hoc_lock.py` Ran 9 tests OK; the harness test verb only discovers tests/, so features/ was run directly)
RUN test: pass (71 tests OK)
RUN lint: pass (All checks passed!)
typecheck, e2e: no verb in harness
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
checks.*: all empty, skipped
SECURITY (risk: io): no issue. Restore paths come from `git diff --name-only` against the baseline SHA (repo-relative), written via git-show bytes, no shell. NOTE: none.
BREAK symlink escape: locked test replaced by a symlink to an outside file -> write_bytes follows it and overwrites the outside file -> T011
BREAK path with spaces in TESTS: never locked (wflib._split_paths splits on whitespace; predates T004) -> T012
HELD 17

## Review
- hooks/post_tool.py:71 - `write_bytes` follows a symlinked test path out of the repo (risk: io; BREAK -> T011)
- hooks/post_tool.py:65 - any `git show` failure counts as "new file": a transient git error reports instead of restoring (no delete, so fails safe)
- hooks/post_tool.py:47 - `e2e_fixture` locked only when the ticket has `TESTS:` lines; the `features/` fallback leaves it unlocked (builder: least sure)
- hooks/post_tool.py:32 - runs on every Bash call: one ticket parse per ticket, git calls only when a ticket is locked (A6)
- tests/test_hooks.py:203 - off-plan: LoopDetect fixture now commits a real TEST SHA, since a fake one now blocks per A5
- features/ acceptance tests sit outside the harness `test` verb (`discover tests`); the verifier ran them directly

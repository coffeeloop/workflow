---
id: T022
epic: E00
status: done
depends_on: []
ui: false
risk: [io]        # lock_restore writes files after every Bash call; a hardlink shares its inode with another file
---
## Goal
Restoring a locked acceptance test never changes any other file: when the test path is a hard link to another
file (inside or outside the repo), the restore gives the test a fresh file holding the baseline and leaves the
other file's content untouched.

## Out of scope
- Symlinks at the test path and symlinked parents (T011; in-repo symlinked parent is T023).
- Other writers in hooks/ and tools/ (set_field, rotate_verify, log_event).
- Race between the check and the write (single local user; the hook runs synchronously).

## Assumptions
- [x] A1 Whatever sits at a locked test's path (regular file, hard link, symlink) is unlinked before the baseline is
      written, so the test always gets a fresh inode. No link-count check; one rule for all cases.
- [x] A2 The restored file gets default permissions (umask); the old file's mode is not carried over. Acceptance
      tests are plain non-executable files.
- [x] A3 The architecture invariant clause widens from "except a symlink at a locked path" to "except the entry at a
      locked path itself, replaced by a fresh file; no other path or inode is touched".
- [x] A4 Tests create the "outside" file in a directory on the same filesystem as the temp repo (hard links cannot
      cross filesystems), and skip with a reason if `os.link` fails.

## Edge cases
- hard link to a file outside the repo -> S1
- hard link to another tracked file in the repo (src/x.py) -> S2
- plain edit, deleted test, symlink at the path -> already covered by T004 S1 / T011 S1-S3; must keep passing
- read-only edited test file -> now restorable (unlink needs only dir write access); no scenario, improvement only
- directory at the test path -> unlink raises OSError -> existing "could not be restored" message; no scenario
- hard link whose content equals the baseline -> git sees no diff, nothing written; no scenario

## Files
Expected to change. Edits elsewhere are reported by the verifier.
budget: 30
- hooks/post_tool.py
- docs/architecture.md
- docs/backlog.md

## Reuse
- hooks/post_tool.py:73 `lock_restore()` -> replace `if dest.is_symlink(): dest.unlink()` with an unconditional
  `dest.unlink(missing_ok=True)` (symlinks still covered)
- features/test_T011_symlink_escape.py `SymlinkEscape` / features/test_T004_post_hoc_lock.py `LockCase` -> fixture pattern
- no new helpers needed (explore skipped: same code path as T011, whose reuse search found none)

## Dependencies
none

## Scenarios
Scenario: S1 Hard link to an outside file is replaced, the outside file is untouched
  Given a locked ticket whose test features/test_x.py is replaced by a hard link to an edited file outside the repo
  When the PostToolUse hook runs after a Bash call
  Then the outside file keeps its edited content, features/test_x.py holds the baseline content and no longer
       shares an inode with the outside file, and the hook blocks naming features/test_x.py and the ticket
  Fails if: the outside file now holds the baseline

Scenario: S2 Hard link to another repo file is replaced, that file is untouched
  Given a locked ticket whose test features/test_x.py is replaced by a hard link to the tracked file src/x.py
  When the hook runs
  Then src/x.py keeps its content and features/test_x.py holds the baseline content on its own inode
  Fails if: src/x.py now holds the baseline

## Base validation
TEST SHA: 8286a9b
TESTS: features/test_T022_hardlink_at_test.py
RESULT S1: fail   (base; expected: the outside file now holds the baseline)
RESULT S2: fail   (base; expected: src/x.py now holds the baseline)

## Build notes
Least sure about:
- hooks/post_tool.py:73 unconditional unlink before write; if write_bytes fails after unlink the test is left missing (next Bash call retries).

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
GUARD: 0 fail, 1 warn
WARN 97 changed lines in non-test files, budget 30
RUN test: pass (71 tests, OK)
RUN lint: pass
typecheck/e2e: not configured
SMOKE: not configured (exit 0)
checks.*: all empty, skipped
SECURITY (risk: io): hooks/post_tool.py:73 unlink at locked path only; parent-resolution check precedes it; no issue.
BREAK: none (held 4: dir at test path, plain edit, hardlink to 0444 outside file, read-only features/)

## Review
- hooks/post_tool.py:73 - unconditional unlink before write; if the write then fails the test is missing until the next Bash call restores it
- docs/architecture.md:17 - "never deletes files" invariant widened (A3)
- guard WARN 97 lines vs budget 30 counts docs/STATUS/site churn; real code diff is 3 lines (known guard_diff counting, cf. T020)

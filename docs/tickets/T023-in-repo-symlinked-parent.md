---
id: T023
epic: E00
status: verifying
depends_on: []
ui: false
risk: [io]        # lock_restore unlinks and writes files after every Bash call; a symlinked parent redirects both
---
## Goal
Restoring a locked acceptance test never touches a file outside the test's own path: when a directory on the way to
the test (e.g. features/) is a symlink, even to a directory inside the repo, the hook does not restore through it and
reports the test as not restorable, leaving the link target's files untouched.

## Out of scope
- Symlinks at the test path itself and symlinked parents leading outside the repo (T011), hard links (T022).
- Replacing the symlinked directory with a real one (the hook never deletes or rewrites a directory a user made).
- Race between the check and the write (single local user; the hook runs synchronously).

## Assumptions
- [x] A1 Rule: restore only when the test's parent directory, resolved, equals the repo root resolved joined with the
      test's relative parent path. Any symlinked component between the repo root and the test refuses the restore,
      whether it points inside or outside the repo. One rule for all cases.
- [x] A2 The repo root itself may be reached through a symlink (macOS /tmp -> /private/tmp, a symlinked checkout);
      only components below the root count. The comparison uses the resolved root on both sides.
- [x] A3 The refusal reuses the T011 shape: "<rel> (<tid>) differs from <sha> and could not be restored: ..." and the
      hook blocks. The outside-repo case keeps its "outside the repo" wording (T011 S4 asserts it); the in-repo case
      says its directory is a symlink.
- [x] A4 A symlink pointing at another test directory inside the repo is refused too: the hook cannot tell a test
      location from any other, and git tracks features/test_x.py at the unresolved path.

## Edge cases
- features/ symlinked to src/ holding an edited test_x.py -> S1
- features/ symlinked to an in-repo dir without test_x.py (write would create a file there) -> S2
- features/ symlinked outside the repo -> T011 S4; must keep passing
- repo root reached via a symlinked path, plain edit -> must still restore (T004 S1 passes on macOS where the temp
  dir is under a symlinked /var); no new scenario, it passes on base (regression guard is existing tests)
- nested symlinked component (features/sub -> src/) -> same rule as S1; no separate scenario
- symlink loop at features/ -> resolve() raises or yields a non-matching path -> refused; no scenario

## Files
Expected to change. Edits elsewhere are reported by the verifier.
budget: 30
- hooks/post_tool.py
- docs/architecture.md
- docs/backlog.md

## Reuse
- hooks/post_tool.py:69 existing outside-repo parent check in `lock_restore()` -> extend it with the A1 comparison
- tools/wflib.py:295 `rel_to()` -> keep for the outside-repo message
- features/test_T011_symlink_escape.py `SymlinkEscape` / features/test_T004_post_hoc_lock.py `LockCase` -> fixtures
- explore skipped: same code path as T011/T022, whose reuse searches found no other helper

## Dependencies
none

## Scenarios
Scenario: S1 Parent symlinked into the repo: the target file is untouched and the hook reports it
  Given a locked ticket whose features/ is replaced by a symlink to src/, and src/test_x.py holds edited content
  When the PostToolUse hook runs after a Bash call
  Then src/test_x.py keeps its edited content, features/ is still a symlink, and the hook blocks naming
       features/test_x.py with "could not be restored"
  Fails if: src/test_x.py now holds the baseline

Scenario: S2 Parent symlinked to an in-repo dir without the test: nothing is created there
  Given a locked ticket whose features/ is replaced by a symlink to src/, which has no test_x.py
  When the hook runs
  Then src/test_x.py does not exist and the hook blocks naming features/test_x.py with "could not be restored"
  Fails if: src/test_x.py is created holding the baseline

## Base validation
TEST SHA: 958904a
TESTS: features/test_T023_in_repo_symlinked_parent.py
RESULT S1: fail   (base; expected: src/test_x.py now holds the baseline)
RESULT S2: fail   (base; expected: src/test_x.py is created holding the baseline)

## Build notes
Least sure about:
- hooks/post_tool.py:69 resolve-failure path (symlink loop) is untested; relies on the except branch

---
id: T011
epic: E00
status: done
depends_on: []
ui: false
risk: [io]        # lock_restore writes files after every Bash call; a symlink can redirect the write
---
## Goal
Restoring a locked acceptance test never writes outside it: a symlink at the test's path is replaced by a
regular file holding the baseline, and a test whose parent directory resolves outside the repo is reported,
not written. Files the links point to stay untouched.

## Out of scope
- Symlinks committed in the baseline itself (acceptance tests are regular files).
- Other writers in hooks/ and tools/ (set_field, rotate_verify, log_event).
- Race between the check and the write (single local user; the hook runs synchronously).

## Assumptions
- [x] A1 A symlink at a locked test's path is unlinked (the link only, never its target), then the baseline is
      written as a regular file. The block message is the usual "restored it from <sha>" one.
- [x] A2 Same rule whether the link points outside the repo, to another repo file (e.g. `src/x.py`), or nowhere
      (dangling).
- [x] A3 If the test's parent directory resolves outside the repo root (e.g. `features/` -> `/elsewhere`), nothing
      is written or unlinked; the hook blocks with `<rel> (<tid>) ... could not be restored: ... outside the repo`.
      (User choice: refuse + report.)
- [x] A4 The architecture invariant "it never deletes files" gets one clause: removing a symlink at a locked
      path is allowed; its target is never touched.

## Edge cases
- file symlink to a file outside the repo -> S1
- file symlink to another file inside the repo -> S2
- dangling file symlink to a path outside the repo -> S3
- parent directory symlinked outside the repo -> S4
- plain edit (no symlink) -> already covered by T004 S1; must keep passing
- symlinked parent that resolves inside the repo -> treated as inside; write goes to the real in-repo dir (no escape), no scenario
- untracked new file under a symlinked dir -> unchanged: new files are reported, never written

## Files
Expected to change. Edits elsewhere are reported by the verifier.
budget: 60
- hooks/post_tool.py
- docs/architecture.md
- docs/backlog.md

## Reuse
- hooks/post_tool.py:54 `lock_restore()` -> change the write step in place
- tools/wflib.py:247 `rel_to(root, path)` -> use for the "parent stays inside root" check (resolve + relative_to)
- features/test_T004_post_hoc_lock.py `LockCase` -> fixture pattern (tmp git repo, ticket, run hook)
- no symlink/lstat or safe-write helpers exist (searched hooks/, tools/)

## Dependencies
none

## Scenarios
Scenario: S1 Symlink to an outside file is replaced, the outside file is untouched
  Given a locked ticket whose test features/test_x.py is replaced by a symlink to a file outside the repo
  When the PostToolUse hook runs after a Bash call
  Then the outside file keeps its content, features/test_x.py is a regular file with the baseline content,
       and the hook blocks naming features/test_x.py and the ticket
  Fails if: the outside file now holds the baseline, or features/test_x.py is still a symlink

Scenario: S2 Symlink to another repo file is replaced, that file is untouched
  Given a locked ticket whose test features/test_x.py is replaced by a symlink to src/x.py in the repo
  When the hook runs
  Then src/x.py keeps its content and features/test_x.py is a regular file with the baseline content
  Fails if: src/x.py now holds the baseline, or features/test_x.py is still a symlink

Scenario: S3 Dangling symlink creates nothing outside the repo
  Given a locked ticket whose test features/test_x.py is replaced by a symlink to a nonexistent path outside the repo
  When the hook runs
  Then no file exists at that outside path and features/test_x.py is a regular file with the baseline content
  Fails if: a file was created at the outside path, or features/test_x.py is still a symlink

Scenario: S4 Parent directory symlinked outside the repo is reported, not written
  Given a locked ticket whose features/ directory is replaced by a symlink to an outside directory holding an
        edited test_x.py
  When the hook runs
  Then the outside test_x.py keeps its edited content, the symlink stays, and the hook blocks with a reason
       naming features/test_x.py, "could not be restored" and "outside the repo"
  Fails if: the outside test_x.py now holds the baseline, or the hook does not block, or the reason lacks those words

## Base validation
TEST SHA: 46727d9
TESTS: features/test_T011_symlink_escape.py
RESULT S1: fail   (base; expected: outside file now holds the baseline, or test still a symlink)
RESULT S2: fail   (base; expected: src/x.py now holds the baseline, or test still a symlink)
RESULT S3: fail   (base; expected: file created at the outside path, or test still a symlink)
RESULT S4: fail   (base; expected: outside test_x.py now holds the baseline)

## Build notes
Least sure about:
- hooks/post_tool.py:62 parent-escape check uses rel_to on dest.parent; the final component is not resolved, so only directory links matter.

## Verify 2026-12-05
GUARD: 0 fail, 1 warn
WARN 109 changed lines in non-test files, budget 60
CHANGED: hooks/post_tool.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RUN test: pass
RUN lint: fail
ERROR RUF100 [*] Unused `noqa` directive (non-enabled: `E402`) --> features/test_T011_symlink_escape.py:9:59
SMOKE T011: not configured (exit 2)
CHECKS: sast/boundaries/dupes/mutate not configured
SECURITY: no concrete issue in hooks/post_tool.py diff (symlink unlinked, never target; parent resolved against root). 
Lint failure is in the locked acceptance test file, which the verifier and builder cannot edit; needs /ticket to fix.

## Clarification
Resolved 2026-12-05 (user): dropped the noqa; TEST SHA 9c6f092 -> 46727d9. Was: lint fails only in the locked test: features/test_T011_symlink_escape.py:9 RUF100 unused `# noqa: E402`
(E402 is not enabled in this repo's ruff config). The builder cannot edit locked tests. Proposed fix: drop the `# noqa: E402`
comment, re-commit the test, and update TEST SHA in ## Base validation.

## Verify 2026-12-05 (re-verify after TEST SHA 46727d9)
GUARD: 0 fail, 0 warn
CHANGED: hooks/post_tool.py (branch diff also: docs/architecture.md, docs/backlog.md)
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RUN test: pass
RUN lint: pass
typecheck, e2e: no verb configured
SMOKE: not configured
CHECKS: sast/boundaries/dupes/mutate not configured
SECURITY: no concrete issue in hooks/post_tool.py diff (link unlinked never target; parent resolved against root before write).
BREAK hardlink at test path: outside hard-linked file overwritten via shared inode -> T022
BREAK in-repo symlinked parent: features/ -> src/ overwrites src/test_x.py -> T023

## Review
- hooks/post_tool.py:69 - parent containment uses resolve(); in-repo symlinked parents still pass (T023)
- hooks/post_tool.py:73 - only symlinks are unlinked; hardlinks still write through (T022)
- hooks/post_tool.py:73 - unlink is a new delete path in a hook that "never deletes files"; limited to the link itself
- docs/architecture.md - invariant wording changed (A4)

---
id: T118
epic: E00
status: done
depends_on: []
ui: false
risk: []
---
## Goal
The done-gate treats new untracked code as a change since the evidence ran. A file added after verify (or never
committed) makes `test`/`e2e` and smoke evidence stale, so `tools/gate.py` refuses `done` until the code is committed
and the evidence is re-run (audit 2026-12-13, P0).

## Out of scope
- Moving freshness into a shared wfcore helper used by both gate.py and guard_diff.py (T078 owns shared git helpers).
- Snapshotting the tree at evidence time (hashes of untracked files). Freshness stays "nothing outside docs/ and
  .claude/ differs from the recorded HEAD".
- Changing the stale REASON wording.

## Design input
DESIGN INPUT: none (the backlog row states the fix; which untracked files count is already settled by guard_diff.py:57, `git ls-files --others --exclude-standard`)

## Assumptions
- [x] A1 "Untracked" means `git ls-files --others --exclude-standard`, the same set guard_diff.py:57 counts as changed code. Gitignored files never count.
- [x] A2 The existing exclusions apply to untracked files too: anything under `docs/` or `.claude/` does not make evidence stale (evidence logs live in `.claude/workflow-state/`).
- [x] A3 An untracked code file that already existed when the evidence ran still makes it stale. That matches today's rule for tracked files: fresh() compares the working tree to the recorded HEAD, so uncommitted edits present at run time are already stale. The builder commits before the verifier runs evidence (agents/builder.md:15-16), so the normal pipeline is unaffected.
- [x] A4 Untracked test files (e.g. `features/test_new.py`) count like any other code: only docs/ and .claude/ are exempt.
- [x] A5 A git failure in the untracked check counts as not fresh (fail closed), as a failing `git diff` already does.
- [x] A6 The fix is in `fresh()`, so `test`/`e2e` and smoke evidence all get it; REASON lines stay `` `<verb>` evidence is stale: ... `` and `smoke evidence is stale: ...`.

## Edge cases
- untracked src file added after the evidence run -> S1
- untracked files only under docs/ or .claude/, or gitignored -> S1 (gate passes once the src file is gone)
- smoke evidence with an untracked file -> S2
- untracked file present when the evidence ran -> S3
- untracked test file -> A4, covered by the same check as S1 (no path special-casing)
- empty untracked directory -> ruled out: git does not list empty directories, and they hold no code
- file names with spaces/unicode -> ruled out: only whether the list is empty matters, not parsing it
- not a git repo / git missing -> A5, fail closed like the existing diff check

## Files
budget: 40
- tools/gate.py

## Reuse
- tools/gate.py:92 already runs `wf.git_out(root, "ls-files", "--others", "--exclude-standard")` for the app-entry check -> same command, with the docs/.claude excludes as pathspecs
- tools/guard_diff.py:57 untracked = changed code -> same definition (A1)
- tools/gate.py:54 pathspec excludes `:(exclude)docs :(exclude).claude` -> reuse in the ls-files call
- tests/test_runtime.py:179 `test_missing_and_stale_evidence` temp-repo + `evidence()` helper -> pattern for the acceptance tests

## Dependencies
none

## Scenarios
Scenario: S1 New untracked code after the test run makes the evidence stale
  Given a committed ticket with passing `test` evidence recorded at HEAD, an untracked `docs/notes.md`, an untracked
    `.claude/scratch.txt` and a gitignored untracked `build/out.js`
  When an untracked `src/new.py` is added and gate.py runs
  Then it exits 1 with `REASON `test` evidence is stale` and `GATE T<nnn>: fail`
  And after `src/new.py` is deleted, gate.py exits 0 with `GATE T<nnn>: pass`
  Fails if: gate passes while `src/new.py` is untracked, or fails after it is removed (docs/, .claude/ or gitignored files counted)

Scenario: S2 New untracked code makes smoke evidence stale
  Given a harness with `smoke:` configured and passing `test` and smoke evidence recorded at HEAD
  When an untracked `src/new.py` is added and gate.py runs
  Then it exits 1 and prints `REASON smoke evidence is stale`
  Fails if: no `smoke evidence is stale` REASON while `src/new.py` is untracked

Scenario: S3 Untracked code present when the evidence ran is still stale
  Given an untracked `src/new.py` in the working tree
  When passing `test` evidence is recorded at HEAD and gate.py runs
  Then it exits 1 with `REASON `test` evidence is stale`
  Fails if: gate passes because the untracked file was already there when the evidence ran

## Base validation
TEST SHA: 80b6feebfd79c1c1f7131799717095f970f2dac5
TESTS: features/test_T118_gate_fresh_untracked.py
RESULT S1: fail   (base; expected: gate passes while src/new.py is untracked)
RESULT S2: fail   (base; expected: no smoke evidence is stale REASON while src/new.py is untracked)
RESULT S3: fail   (base; expected: gate passes because the untracked file was already there when the evidence ran)

## Build notes
Least sure about:
- tools/gate.py:50 untracked check uses text=True stdout; any untracked non-docs/.claude file (incl. tests) marks stale

## Verify 2026-12-13
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
GUARD: 0 fail, 0 warn
CHANGED: tools/gate.py
RUN test: pass
RUN features: pass
RUN lint: pass
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
Checks: sast/boundaries/dupes/mutate not configured. Security: risk empty, skipped.

## Review
- tools/gate.py:56 - untracked check shells out to git ls-files; any untracked non-docs/.claude file (tests included) now marks evidence stale, so commit before verify
- tools/gate.py:54 - a missing git binary raises FileNotFoundError from fresh(), same as the existing git diff call (breaker OUT, not new)

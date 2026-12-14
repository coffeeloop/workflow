---
id: T121
epic: E01
status: done
depends_on: [T120]
ui: false
risk: [io, input]
---
## Goal
A git pre-push hook runs the test lock (`guard_diff.py --base`) and the done gate (`gate.py --base`) on the pushed
commits and refuses the push when either fails, so a host without Claude hooks is stopped before CI runs.
/init-project installs it (decision 0008 D1, @E01-S2).

## Out of scope
- Bypass via `git push --no-verify`: git's own escape hatch; CI and branch protection stay the guarantee.
- Running the verbs (tests) on push (D1: local records are the evidence).
- Installing into repos that set `core.hooksPath` to a versioned dir: the hook goes wherever `git rev-parse --git-path hooks` points; managing that dir is the user's.
- Two tickets in one push false-failing the test lock (T139).
- Checking a pushed ref that isn't the checked-out HEAD (A4: skipped, CI gates it).

## Design input
DESIGN INPUT: D1, D2, D3 asked
- D1 What evidence the pre-push gate uses for each ticket the push marks done: the local pipeline's own `T<nnn>-<verb>.json` records, with the same freshness rules as the local done gate, smoke included; a push without fresh records is refused (user 2026-12-13)
- D2 How /init-project installs the hook and what happens to an existing one: write `.git/hooks/pre-push` (a small script calling the vendored tools); if a different pre-push hook already exists, leave it untouched and print a line saying ours was not installed; re-running is idempotent (user 2026-12-13)
- D3 What the hook does when there is no `<remote>/main` ref locally: print `SKIP pre-push: no <remote>/main to compare against` and let the push through; CI still gates the PR (user 2026-12-13)

## Assumptions
- [x] A1 New tool `tools/prepush.py`. Hook mode: `prepush.py <remote> [<url>]` reads git's pre-push stdin lines (`<local ref> <local sha> <remote ref> <remote sha>`). Base is `refs/remotes/<remote>/main`. For each checked line it runs `guard_diff.py --base <base>` then `gate.py --base <base> --local` from its own directory and prints their lines; any non-zero exit -> `PREPUSH: fail`, exit 1 (push refused); else `PREPUSH: pass`, exit 0.
- [x] A2 `gate.py --base REF --local`: same range and newly-done rule as CI mode, but evidence is `T<nnn>-<verb>.json` and smoke is checked as in ticket mode (D1); no `SKIP ... smoke` line, no GitHub pull. `--local` without `--base` -> usage error, exit 2.
- [x] A3 Install mode: `prepush.py --install [--root DIR]` writes the path from `git rev-parse --git-path hooks/pre-push` (handles worktrees), a `#!/bin/sh` script that `exec`s `python3 <tools dir>/prepush.py "$@"`, mode 0755. Tools dir follows ci_gen's rule: `.claude/wf` when `.claude/wf/run_verb.py` exists, else `tools`. Prints `PREPUSH hook: installed` (written), `current` (our identical script already there), or `kept (existing pre-push hook)` (anything else there, untouched, exit 0) (D2).
- [x] A4 Skipped lines (printed, push allowed): delete pushes (local sha all zeros) -> `SKIP pre-push: <remote ref> deleted`; no `<remote>/main` ref -> `SKIP pre-push: no <remote>/main to compare against` (D3); local sha not equal to HEAD (gate and guard read HEAD and the working tree) -> `SKIP pre-push: <local ref> is not checked out`. Empty stdin -> `PREPUSH: pass`, exit 0.
- [x] A5 `prepush.py` joins the vendor set (ci_gen `VENDOR_TOP`), so `ci_gen.py --vendor` copies it to `.claude/wf/`; existing vendored repos report `CI vendor: drift` until regenerated (as T120 A8).
- [x] A6 /init-project step 6 runs `python3 .claude/wf/prepush.py --install` after `ci_gen.py --vendor` and reports its line; `kept` is said in one line, not a failure.
- [x] A7 A guard/gate exit 2 (e.g. base ref without common history) refuses the push too: the hook fails closed once a base exists.

## Edge cases
- push with a changed locked test -> S1
- push marking a ticket done with a failing gate -> S2
- clean push with fresh local records, no ci-*.json -> S3
- local record missing (only ci-test.json present) -> S4 (D1)
- no `<remote>/main`, delete push, ref not checked out -> S5
- existing foreign hook, re-install idempotent -> S6 (D2)
- vendored repo -> S7
- `--local` without `--base` -> A2 usage error, covered by argparse; ruled out as a scenario (no behavior beyond exit 2)
- worktree git dir -> A3 (`--git-path`), ruled out as a scenario: same git call path
- concurrent pushes -> ruled out: each push runs its own hook process

## Files
budget: 200
- tools/prepush.py (new: hook + install)
- tools/gate.py (`--local` with `--base`)
- tools/ci_gen.py (vendor set)
- skills/init-project/SKILL.md (install step)
- README.md (usage line)

## Reuse
- tools/gate.py:79 `check(root, ticket, ci=False)` -> local evidence + smoke already; `--local` reuses `run_base` with `ci=False` and no SKIP line (:180-199), not a copy
- tools/gate.py:159 `newly_done` -> unchanged range rule
- tools/guard_diff.py:139 `run_base` -> called as a subprocess (`--base`), tools may not import each other
- tools/ci_gen.py:116 `VENDOR_TOP`, :159 vendored-mode rule -> same tools-dir rule for the hook script
- tools/wfcore/gitio.py:14 `git_out` -> `rev-parse --git-path hooks/pre-push`, `rev-parse --verify refs/remotes/<remote>/main`, `rev-parse HEAD`
- features/test_T120_ci_gate.py:20-30 temp-repo fixture + gate ticket template -> test pattern; add a bare remote (`git init --bare`, `remote add origin`)

## Dependencies
none

## Scenarios
Scenario: S1 A push that changes a locked acceptance test is refused @E01-S2
  Given a repo with a bare remote `origin` holding main, the hook installed via `prepush.py --install`, and a branch that modifies a ticket's locked `features/test_*.py` after its TEST SHA
  When `git push origin HEAD` runs
  Then the push exits non-zero, prints a `FAIL features/...` line and `PREPUSH: fail`, and the branch does not exist on `origin`
  Fails if: the push succeeds or the branch appears on the remote

Scenario: S2 A push that marks a ticket done with a failing gate is refused @E01-S2
  Given the same setup and a branch that sets T900 from `building` to `done` with `## Verify` containing `RESULT S1: fail`, and a fresh passing `T900-test.json` record (harness `gate_verbs: [test]`)
  When `git push origin HEAD` runs
  Then the push exits non-zero, prints `REASON RESULT S1: fail`, `GATE T900: fail` and `PREPUSH: fail`, and the branch does not exist on `origin`
  Fails if: the push succeeds, or no `GATE T900: fail` line

Scenario: S3 A clean push judged on local records goes through
  Given the S2 branch with `## Verify` containing only `RESULT S1: pass`, a fresh passing `T900-test.json`, and no `ci-test.json`
  When `git push origin HEAD` runs
  Then it exits 0, prints `GATE T900: pass` and `PREPUSH: pass`, and the branch exists on `origin` at HEAD
  Fails if: the push is refused, or a REASON asks for `ci-test.json` evidence

Scenario: S4 Local gate uses the ticket's own records, not CI's
  Given the S3 branch with no `T900-test.json` but a passing fresh `ci-test.json`
  When `git push origin HEAD` runs
  Then it is refused with a REASON naming the `test` verb, `GATE T900: fail` and `PREPUSH: fail`
  Fails if: the push succeeds on CI's record

Scenario: S5 Pushes the hook cannot judge pass with a SKIP line
  Given the hook installed and (a) no `refs/remotes/origin/main` (fresh remote, never pushed main), (b) a delete push `git push origin :somebranch`, (c) a push of a branch other than the checked-out one
  When each push runs
  Then each prints its `SKIP pre-push: ...` line (`no origin/main to compare against`, `... deleted`, `... is not checked out`) and the push succeeds
  Fails if: any case is refused, or no `SKIP pre-push:` line

Scenario: S6 Install keeps a foreign hook and is idempotent
  Given (a) a repo with no pre-push hook, (b) the same repo after one install, (c) a repo whose `.git/hooks/pre-push` holds another script
  When `prepush.py --install` runs
  Then (a) prints `PREPUSH hook: installed` and writes an executable hook, (b) prints `PREPUSH hook: current` and leaves it byte-identical, (c) prints `PREPUSH hook: kept (existing pre-push hook)`, exits 0, and the other script is unchanged
  Fails if: the foreign hook is overwritten, a second install rewrites or reports `installed`, or the written hook is not executable

Scenario: S7 Vendored repos get the hook from `.claude/wf/`
  Given a repo rendered with `ci_gen.py --vendor`
  When `.claude/wf/prepush.py --install` runs and then a push changing a locked test runs
  Then `.claude/wf/prepush.py` exists, `ci_gen.py --check` reports `CI vendor: current`, the hook script calls `.claude/wf/prepush.py`, the push is refused; and `skills/init-project/SKILL.md` runs `prepush.py --install`
  Fails if: the vendored copy is missing, the hook points at `tools/`, the push succeeds, or the skill doesn't install the hook

## Base validation
TEST SHA: 2c8778a96111468ad7a70fc3a7e77403d0835cf7
TESTS: features/test_T121_pre_push_hook.py
RESULT S1: fail   (base; expected: push succeeds, branch on remote; observed: push exit 0, no PREPUSH line)
RESULT S2: fail   (base; expected: push succeeds / no GATE T900: fail; observed: push exit 0)
RESULT S3: fail   (base; expected: refused or ci-test REASON; observed: push goes through but no GATE/PREPUSH lines because no hook exists)
RESULT S4: fail   (base; expected: push succeeds on CI record; observed: push exit 0)
RESULT S5: fail   (base; expected: no SKIP pre-push line; observed: pushes succeed, no SKIP lines)
RESULT S6: fail   (base; expected: install does not work; observed: tools/prepush.py missing, exit 2)
RESULT S7: fail   (base; expected: vendored copy missing and skill lacks install; observed: .claude/wf/prepush.py missing, SKILL.md has no prepush.py --install)

## Build notes
Least sure about:
- tools/prepush.py:61 both guard and gate always run (no short-circuit) so one push shows all failures
- tools/prepush.py:36 hook text uses a repo-relative tools path (git runs hooks from the work tree root)

## Verify 2026-12-13
GUARD: 0 fail, 0 warn
CHANGED: README.md skills/init-project/SKILL.md tools/ci_gen.py tools/gate.py tools/prepush.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RUN test: pass
RUN features: pass
RUN lint: fail
ERROR EXE001 Shebang is present but file is not executable --> tools/prepush.py:1:1 (log .claude/workflow-state/logs/T121-lint.log)
SMOKE: not configured (exit 2)
CHECKS: sast/boundaries/dupes/mutate all empty, skipped
SECURITY: no concrete issue (subprocess list args, no shell; hook text static). 
VERIFY T121: fail (lint: tools/prepush.py has shebang but mode 0644; other tools/*.py are 0755; chmod +x)
fix round 1

## Verify 2026-12-13
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
GUARD: 0 fail, 0 warn
CHANGED: README.md skills/init-project/SKILL.md tools/ci_gen.py tools/gate.py tools/prepush.py
RUN test: pass (72 tests OK)
RUN lint: pass
RUN typecheck: not configured
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
CHECKS: sast/boundaries/dupes/mutate all empty, skipped
SECURITY: no findings (prepush.py subprocess calls use list args, no shell; paths from git rev-parse)
BREAK idempotent re-install leaves hook non-executable via user command /init-project step 6 (python3 .claude/wf/prepush.py --install) tools/prepush.py:35: pre-push file with identical text but mode 0644 -> expected `installed`/mode 0755 so git runs it (A3 says mode 0755) vs actual `PREPUSH hook: current`, mode stays 0644, git silently skips the hook -> T140
BREAK install crashes on dangling pre-push symlink via user command tools/prepush.py:35-40: .git/hooks/pre-push is a broken symlink -> expected installed or `kept` with exit 0 (A3) vs actual FileNotFoundError traceback, exit 1 (path.exists() is False, write_text follows the link) -> T141
HELD 5 (no-remote-main skip, URL remote skip, short/blank stdin lines, empty-repo pass, --root subdir install)

## Review
- tools/prepush.py:69 - checks only run when the pushed sha is HEAD; any other ref is skipped and left to CI (A4)
- tools/prepush.py:36 - `current` compares text only, not mode; a 0644 copy is never re-chmodded -> T140; broken symlink crashes -> T141
- tools/prepush.py:26 - hook calls a repo-relative tools path; relies on git running hooks from the work-tree root
- tools/gate.py:190 - `--local` flips evidence to `T<nnn>-<verb>.json` and re-enables smoke; CI mode unchanged
- tools/ci_gen.py:116 - vendor set adds prepush.py; existing vendored repos report `CI vendor: drift` until regenerated
- tools/prepush.py:62 - malformed stdin lines (<4 fields) are ignored silently, not failed

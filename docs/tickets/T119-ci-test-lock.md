---
id: T119
epic: E01
status: done
depends_on: [T110]
ui: false
risk: [io]
---
## Goal
CI runs the test lock: on a pull request, `guard_diff.py --base <PR base sha>` runs the full guard for every ticket
built in the PR, and the `ci` check fails when one of them changed a locked acceptance test (or other test theater)
since its own TEST SHA. The Claude hook stays the fast path; this holds for any host (decision 0008 D1, @E01-S1).

## Out of scope
- The done gate in CI (T120) and the pre-push hook (T121, @E01-S2).
- Detecting a TEST SHA line rewritten inside the same PR (needs a record outside the PR, e.g. the GitHub issue; follow-up).
- Running the lock on `push` to main (the PR run already guarded the same content; see A6).
- Regenerating vendored copies in other repos (they show `CI vendor: drift` and regenerate through the gate's message).

## Design input
DESIGN INPUT: D1, D2 asked
- D1 Which tickets' acceptance tests CI holds to their own TEST SHA on a PR: the tickets in the PR (every ticket file the PR adds or changes vs the merge-base with main), not every ticket ever (user 2026-12-13)
- D2 Full guard_diff in CI (lock + assertions removed, skip/only markers, deleted tests, mocking the code under test, console guard) rather than the lock alone; WARNs never fail (user 2026-12-13)

## Assumptions
- [x] A1 CLI: `guard_diff.py --base REF [--root DIR]`, used instead of the ticket path (the ticket mode is unchanged). The range is `merge-base(REF, HEAD)..HEAD`. An unknown REF or no merge-base -> `REASON <text>`, exit 2.
- [x] A2 "Ticket in the PR" (D1) = a `docs/tickets/T*.md` file added or modified in that range whose TEST SHA (any baseline SHA) is not an ancestor of the merge-base, i.e. it was base-validated in this PR. A ticket file only touched by a status note (its tests were locked before the PR) is reported `skipped`: running the guard on it against an old TEST SHA would flag every later features/ change. Deleted ticket files are ignored.
- [x] A3 A ticket in range with no `TEST SHA:`: `fail` when its status is in LOCKED or `done` (a built ticket must carry its lock), `skipped` otherwise (draft/ready, or a `NOT RUN` dry run).
- [x] A4 Output: one line per ticket in range, `LOCK T<nnn>: ok|fail|skipped`, a `REASON <text>` after each fail/skipped, the guard's own `FAIL`/`WARN` lines for checked tickets, then `GUARD: <n> fail, <m> warn`. No ticket in range -> `LOCK: none` and exit 0. Exit 1 when any ticket fails.
- [x] A5 Each checked ticket runs the same `check()` the verifier uses (D2); WARN lines never change the exit code.
- [x] A6 ci_gen renders a `test-lock` step before the verb steps: `if: github.event_name == 'pull_request'`, `run: python3 <tools dir>/guard_diff.py --base ${{ github.event.pull_request.base.sha }}`. The tools dir is the runner's directory (`tools/` here, `.claude/wf/` vendored, the `--runner` path's directory otherwise).
- [x] A7 Vendored mode copies `guard_diff.py` into `.claude/wf/` with run_verb.py/wflib.py/wfcore; `vendor_state` counts it, so existing vendored repos report drift until regenerated.
- [x] A8 This repo's `.github/workflows/ci.yml` is regenerated and committed, so `ci_gen.py --check` (and the gate) stays current.

## Edge cases
- acceptance test of a ticket built in the PR changed after its TEST SHA -> S1
- PR with only source changes after the TEST SHA -> S2
- no ticket files changed in the PR -> S3
- old ticket touched by a status note while the PR adds features/ files -> S3 (skipped, no false fail)
- built ticket with its TEST SHA missing; draft/dry-run ticket -> S4
- test theater on a non-acceptance test (assertion removed) -> S5
- unknown/malformed base ref -> S6
- ci.yml step, PR-only, vendored copy -> S7, S8
- two tickets in one PR, one failing -> S1 (exit 1 if any fails)
- TEST SHA unreachable in CI -> guard's existing `unknown TEST SHA` FAIL; checkout uses fetch-depth 0 and /ship merges with merge commits
- concurrent PRs -> ruled out: each run is its own checkout

## Files
budget: 150
- tools/guard_diff.py (--base mode)
- tools/ci_gen.py (test-lock step, vendor set)
- .github/workflows/ci.yml (regenerated)
- README.md (usage line)

## Reuse
- tools/guard_diff.py:42 `check(root, ticket)` -> use unchanged per ticket (D2)
- tools/guard_diff.py:34 `git()` -> use for merge-base, diff, `merge-base --is-ancestor`
- tools/wfcore/ticket.py:156,161 `test_sha`, `test_baselines`; :103 `dry_run`; :8 `LOCKED` -> use
- tools/ci_gen.py:78 `render()` step blocks; :113 `vendor_files`, :119 `vendor_state`, :131 `vendor_write` -> extend
- tests/test_guard_diff.py, features/test_T002_guard_baselines.py: temp git repo + ticket fixtures -> pattern for tests
- features/test_T108_ci_gen.py, features/test_T110_init_project_ci.py: ci_gen render/vendor fixtures -> pattern

## Dependencies
none

## Scenarios
Scenario: S1 A PR that changes a ticket's locked acceptance test fails the lock @E01-S1
  Given a repo with main at commit B, and a branch where ticket T900 is base-validated (TEST SHA in the branch, TESTS: tests/test_a.py) and a later commit edits tests/test_a.py
  When `python3 tools/guard_diff.py --base B` runs on the branch head
  Then it prints `LOCK T900: fail` and a `FAIL tests/test_a.py: acceptance test changed since <sha>` line and exits 1
  Fails if: exit 0, no `LOCK T900: fail` line, or `--base` is rejected as an unknown argument

Scenario: S2 A PR whose later commits only change source passes
  Given the same branch, but the commits after the TEST SHA only change src/a.py
  When `guard_diff.py --base B` runs
  Then it prints `LOCK T900: ok`, `GUARD: 0 fail, ...` and exits 0
  Fails if: exit non-zero or no `LOCK T900: ok` line

Scenario: S3 Tickets locked before the PR are skipped, not re-guarded
  Given main at B already holds ticket T800 (TEST SHA an ancestor of B), and the branch edits T800's ticket file (status note) and adds features/test_new.py but changes no ticket test
  When `guard_diff.py --base B` runs
  Then it prints `LOCK T800: skipped` with a REASON and exits 0; with no ticket file changed at all it prints `LOCK: none` and exits 0
  Fails if: T800 is guarded (features/ change reported as FAIL) or the exit code is non-zero

Scenario: S4 A built ticket without a TEST SHA fails; a draft one is skipped
  Given a branch adding ticket T901 with `status: done` and no `TEST SHA:`, and ticket T902 with `status: draft` and no `TEST SHA:`
  When `guard_diff.py --base B` runs
  Then it prints `LOCK T901: fail` and `LOCK T902: skipped`, each with a REASON, and exits 1
  Fails if: T901 passes or is skipped, or T902 fails

Scenario: S5 CI runs the full guard, not only the lock
  Given a branch where ticket T900 is base-validated and a later commit removes an assertion from tests/test_other.py (not an acceptance test)
  When `guard_diff.py --base B` runs
  Then it prints `LOCK T900: fail` and a `FAIL tests/test_other.py: assertions removed` line and exits 1
  Fails if: exit 0 or the assertions-removed FAIL is missing

Scenario: S6 An unknown base ref is a config error
  Given any repo
  When `guard_diff.py --base no-such-ref` runs
  Then it prints a `REASON` line and exits 2, with no traceback
  Fails if: exit 0, exit 1, or a Python traceback on stderr

Scenario: S7 The generated ci.yml runs the lock on pull requests before the verbs @E01-S1
  Given a harness with verbs test and lint
  When `ci_gen.py` writes ci.yml (and this repo's committed ci.yml is checked with `--check`)
  Then the workflow has a step named `test-lock`, guarded by `if: github.event_name == 'pull_request'`, running `python3 tools/guard_diff.py --base ${{ github.event.pull_request.base.sha }}`, placed before the first verb step; this repo's `ci_gen.py --check` prints `CI ci.yml: current`
  Fails if: the step is missing, runs on push, comes after a verb step, or this repo's ci.yml drifts

Scenario: S8 Vendored CI carries its own guard
  Given a repo generated with `ci_gen.py --vendor`
  When ci.yml and `.claude/wf/` are written
  Then `.claude/wf/guard_diff.py` exists, the test-lock step runs `python3 .claude/wf/guard_diff.py --base ...`, `--check` prints `CI vendor: current`, and running that vendored guard with `--base` on a branch like S1 exits 1 with `LOCK T900: fail`
  Fails if: the vendored copy is missing, the step points at tools/, or the vendored guard cannot run on its own

## Base validation
TEST SHA: cf2c536
TESTS: features/test_T119_ci_test_lock.py
RESULT S1: fail   (base; expected: --base rejected as unknown argument)
RESULT S2: fail   (base; expected: no LOCK T900: ok line, --base rejected)
RESULT S3: fail   (base; expected: --base rejected, no LOCK line)
RESULT S4: fail   (base; expected: no LOCK T901: fail line, --base rejected)
RESULT S5: fail   (base; expected: no assertions-removed FAIL, --base rejected)
RESULT S6: fail   (base; expected: no REASON line, argparse error)
RESULT S7: fail   (base; expected: test-lock step missing)
RESULT S8: fail   (base; expected: test-lock step missing, no vendored guard)

## Build notes
Least sure about:
- tools/guard_diff.py:run_base: `skipped` rule uses is_ancestor of every baseline SHA; a missing/unreachable SHA falls through to check() and reports `unknown TEST SHA`.
- tools/ci_gen.py:render: tools dir derived from the runner path's directory.

## Verify 2026-12-13
GUARD: 0 fail, 0 warn
CHANGED: .github/workflows/ci.yml README.md tools/ci_gen.py tools/guard_diff.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass (ci_gen.py --check: CI ci.yml: current)
RESULT S8: pass
RUN test: pass
RUN lint: pass
RUN features: pass
SMOKE: not configured (exit 2 ok)
Checks: sast/boundaries/dupes/mutate all empty in harness, none run.
Security (risk: io): no concrete issue. The only interpolated value in ci.yml is github.event.pull_request.base.sha (a SHA, not attacker-controlled text); guard_diff uses list-form subprocess calls, no shell.
BREAK two tickets in one PR via real caller .github/workflows/ci.yml:24 (test-lock step -> tools/guard_diff.py run_base): earlier ticket fails on the later ticket's new features/ test (check() at tools/guard_diff.py:77) -> T139

## Review
- tools/guard_diff.py:173 - run_base reuses check() per ticket; two tickets built in one PR false-fail the earlier one on the later one's features/ test -> T139
- tools/guard_diff.py:164 - skip rule: all TEST SHAs ancestors of merge-base -> skipped; an unreachable SHA falls through to check(), which reports `unknown TEST SHA` FAIL (fail closed, as intended)
- tools/guard_diff.py:158 - built ticket without TEST SHA fails only for LOCKED/done; a `ready` ticket with tests edited and no SHA is skipped (D1/A3)
- tools/ci_gen.py:96 - tools dir derived from the runner path; a custom `--runner` dir must also hold guard_diff.py
- tools/ci_gen.py:116 - guard_diff.py added to the vendor set: existing vendored repos report `CI vendor: drift` until regenerated

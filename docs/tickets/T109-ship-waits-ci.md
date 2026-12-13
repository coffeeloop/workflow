---
id: T109
epic: E00
status: done
depends_on: [T108]
ui: false
risk: [io]
---
## Goal
`tools/ci_wait.py <pr>` waits for the PR's checks and reports pass, fail or timeout. /ship step 7 merges only on
pass. On anything else it stops and shows the failing check names and URLs. A repo with ci.yml whose PR reports no
checks counts as a failure (decision 0007 D4).

## Out of scope
- Writing ci.yml for other projects, gate `--check` (T110). Branch protection (T111).
- Retrying or re-running failed CI jobs. /ship stops and the user decides what to do.
- Live proof on a real PR (0007 E2/E3). That is checked by hand on this ticket's PR, under Build notes.

## Design input
DESIGN INPUT: D1, D2, D3 asked
- D1 How long /ship waits for checks before timeout: 10 minutes (user 2026-12-12)
- D2 With ci.yml present, how long zero checks may persist before it counts as fail: 60 seconds (user 2026-12-12)
- D3 How skipping/cancel buckets count: cancel = fail, skipping = neutral; at least one check must pass (user 2026-12-12)

## Assumptions
- [x] A1 CLI: `ci_wait.py <pr> [--root DIR] [--timeout SEC] [--grace SEC] [--interval SEC]`. The defaults are 600 (D1), 60 (D2) and 10. The flags let tests run in well under a second. `gh` runs with cwd `--root`.
- [x] A2 Each poll runs `gh pr checks <pr> --json name,bucket,link`. Exit codes 0, 1 (some check failed) and 8 (pending) are normal answers when stdout is a JSON list, and that JSON is parsed. Any other exit code, or stdout that isn't a JSON list, is an error. So exit 1 with `no pull requests found` and empty stdout is an error. Exception: exit 1 whose stderr contains `no checks reported` means zero checks so far (real gh, right after `gh pr create`, on PR #158), and falls under A7's grace rule.
- [x] A3 Result line `CI pr <pr>: pass|fail|timeout|none`. Each failing check gets a line `FAIL <name> <link>`. On timeout, each still-pending check gets a line `PENDING <name> <link>`. Errors print `REASON <text>`, following the ci_gen.py convention.
- [x] A4 Exit codes: 0 for pass or none, 1 for fail, 2 for an error (gh missing, not authenticated, PR unknown, bad JSON), 3 for timeout. /ship merges only on exit 0.
- [x] A5 Fail fast. As soon as any check is in bucket `fail` or `cancel`, the result is fail, even while other checks are still pending. This matches `gh pr checks --fail-fast`.
- [x] A6 Pass means at least one check exists, none are pending, none failed or were cancelled, and at least one is `pass` (D3). All `skipping` with no pass is fail.
- [x] A7 "ci.yml present" means `<root>/.github/workflows/ci.yml` exists on disk. With it present, zero checks for longer than `--grace` is fail with `REASON no checks reported`. Without it, zero checks after `--grace` gives `CI pr <pr>: none` and exit 0, so a repo without CI merges as before. 0007 D4 scopes the failure rule to repos with ci.yml. Once T110 lands, every project gets ci.yml.
- [x] A8 Time is measured with `time.monotonic()` from the start of the run. The tool sleeps `--interval` between polls and never sleeps past the deadline.
- [x] A9 /ship step 7 becomes: push, create the PR, `python3 ${CLAUDE_PLUGIN_ROOT}/tools/ci_wait.py <pr>`, and then `gh pr merge` only when it exits 0. Otherwise /ship shows the tool's output in plain words and stops without merging. This applies to every /ship run, not only ticket branches.
- [x] A10 `--sha SHA` (optional): before reading checks, poll `gh pr view <pr> --json headRefOid` until it equals SHA (full or prefix match), then read checks. A mismatch past `--timeout` prints `CI pr <pr>: timeout` with `REASON PR head <head> is not <sha>` and exits 3. Found live on PR #158: right after a push, `gh pr checks` still showed the previous commit's passing run. /ship always passes `--sha $(git rev-parse HEAD)`. Without `--sha` the behaviour is unchanged.

## Edge cases
- all checks pass -> S1
- one check fails while others are still pending -> S2 (fail fast)
- cancelled check -> S2
- skipped checks next to a pass; only skipped checks -> S3
- checks never finish -> S4
- ci.yml present, no checks ever -> S5; checks show up within grace -> S5
- no ci.yml and no checks -> S6
- gh error (unknown PR, auth) or malformed JSON -> S7
- /ship merging without waiting -> S8
- concurrent /ship runs on the same PR -> ruled out: single user, read-only polling

## Files
budget: 250
- tools/ci_wait.py (new)
- skills/ship/SKILL.md (step 7)
- README.md (one line, if tools are listed there)

## Reuse
- tools/ghproject.py:39-43 `gh()` raises on any non-zero exit, but `gh pr checks` exits 8 when checks are pending -> pattern only; ci_wait gets its own call that accepts 8
- tools/ci_gen.py:72-83, tools/smoke.py:35-36,109 result-line / `REASON` / exit-code conventions -> follow
- tests/test_ghproject.py:10-52 fake `gh` on PATH with a call log -> tests reuse the pattern
- features/test_T108_ci_gen.py:1-34 feature-test layout (REPO, TOOL, temp repo, run via subprocess) -> follow
- no polling, sleep or clock helper exists in tools/ (searched time.sleep, monotonic, timeout) -> new loop
- skills/ship/SKILL.md:26 is the only `gh pr merge` call in the repo -> the one place to gate

## Dependencies
none

## Scenarios
Scenario: S1 All checks pass
  Given a fake `gh` whose `pr checks` returns `pending` for check `ci`, then `pass` on the next poll
  When `ci_wait.py 12 --interval 0.05` runs
  Then it prints `CI pr 12: pass` and exits 0
  Fails if: exit not 0, no pass line, or it returns before the pending check finishes

Scenario: S2 A failed or cancelled check fails fast with names and links
  Given a fake `gh` returning check `lint` as `fail` with link `https://x/run/1` and check `test` still `pending` (exit 8), and a second setup where `ci` is `cancel`
  When `ci_wait.py 12 --interval 0.05 --timeout 5` runs on each
  Then each prints `CI pr 12: fail` and exits 1 within a second, the first prints `FAIL lint https://x/run/1`, and the second prints a `FAIL ci` line
  Fails if: exit 0, it waits for the pending check, cancel counts as pass, or the failing name or link is missing

Scenario: S3 Skipped checks are neutral, but something must pass
  Given checks `ci` = `pass` and `deploy` = `skipping`, and a second setup where the only check `deploy` is `skipping`
  When `ci_wait.py 12` runs on each
  Then the first prints `CI pr 12: pass` and exits 0, and the second prints `CI pr 12: fail` and exits 1
  Fails if: skipping blocks a pass, or all-skipped counts as pass

Scenario: S4 Checks that never finish time out
  Given a fake `gh` that always returns `ci` as `pending` with exit 8
  When `ci_wait.py 12 --interval 0.05 --timeout 0.5` runs
  Then it prints `CI pr 12: timeout` and `PENDING ci`, exits 3, and finishes in under 3 seconds
  Fails if: exit 0 or 1, no timeout line, or it runs far past the timeout

Scenario: S5 With ci.yml, no checks is a failure after grace; late checks are accepted
  Given a repo with `.github/workflows/ci.yml` and a fake `gh` that always returns `[]`
  When `ci_wait.py 12 --interval 0.05 --grace 0.3 --timeout 5` runs
  Then it prints `CI pr 12: fail` and a `REASON` line containing `no checks reported`, and exits 1
  And with a fake `gh` returning `[]` on the first poll and then `ci` = `pass`, it prints `CI pr 12: pass` and exits 0
  And with a fake `gh` that first exits 1 with stderr `no checks reported on the 'feat/x' branch` and empty stdout, then returns `ci` = `pass`, it prints `CI pr 12: pass` and exits 0
  Fails if: no checks counts as pass, it waits the whole timeout, or one empty first poll is already a fail, or gh's `no checks reported` exit is an error

Scenario: S6 Without ci.yml, no checks does not block
  Given a repo with no `.github/workflows/ci.yml` and a fake `gh` that always returns `[]`
  When `ci_wait.py 12 --interval 0.05 --grace 0.3` runs
  Then it prints `CI pr 12: none` and exits 0
  Fails if: exit not 0, or it waits until the timeout

Scenario: S7 gh errors are reported, never passed
  Given a fake `gh` that exits 1 with `no pull requests found`, and a second fake that prints `not json` with exit 0
  When `ci_wait.py 12` runs on each
  Then each prints a `REASON` line and exits 2, and neither prints `CI pr 12: pass`
  Fails if: exit 0, or a traceback without a REASON line

Scenario: S8 /ship merges only after ci_wait passes
  Given `skills/ship/SKILL.md`
  When step 7 is read
  Then it runs `tools/ci_wait.py` with `--sha` after `gh pr create` and before `gh pr merge`, and says to merge only when it exits 0 and otherwise stop without merging
  Fails if: `gh pr merge` comes before ci_wait or without it, or there is no stop-on-failure rule

Scenario: S9 With --sha, checks from an older commit never count
  Given a fake `gh` whose `pr view` returns `headRefOid` `aaa111` on the first call and `bbb222` after that, and whose `pr checks` returns `ci` = `pass`
  When `ci_wait.py 12 --sha bbb222 --interval 0.05 --timeout 5` runs
  Then it prints `CI pr 12: pass` and exits 0, and the log shows a `pr view` call with `headRefOid` before any `pr checks` call that the result is based on
  And with `pr view` always returning `aaa111`, `ci_wait.py 12 --sha bbb222 --interval 0.05 --timeout 0.5` prints `CI pr 12: timeout` and a `REASON` line containing `bbb222`, never prints `CI pr 12: pass`, and exits 3
  Fails if: checks are read and passed while the PR head is still the old commit, or the mismatch exits 0

## Base validation
TEST SHA: 8a8cee4
TESTS: features/test_T109_ci_wait.py
RESULT S1: fail   (base; expected: tools/ci_wait.py absent, no pass line)
RESULT S2: fail   (base; expected: tools/ci_wait.py absent, no fail/FAIL lines)
RESULT S3: fail   (base; expected: tools/ci_wait.py absent, no pass line)
RESULT S4: fail   (base; expected: tools/ci_wait.py absent, no timeout line)
RESULT S5: fail   (base; expected: tools/ci_wait.py absent, no fail line)
RESULT S6: fail   (base; expected: tools/ci_wait.py absent, no none line)
RESULT S7: fail   (base; expected: tools/ci_wait.py absent, no REASON line)
RESULT S8: fail   (base; expected: SKILL.md step 7 lacks ci_wait between pr create and pr merge)

## Base validation
TEST SHA: fdacd0c
TESTS: features/test_T109_ci_wait.py
RESULT S1: fail   (base main; expected: tools/ci_wait.py absent, no pass line)
RESULT S2: fail   (base main; expected: tools/ci_wait.py absent, no fail/FAIL lines)
RESULT S3: fail   (base main; expected: tools/ci_wait.py absent, no pass line)
RESULT S4: fail   (base main; expected: tools/ci_wait.py absent, no timeout line)
RESULT S5: fail   (base main; expected: tools/ci_wait.py absent, no fail line; new clause also confirmed failing on branch HEAD: `CI pr 12: error`, exit 2)
RESULT S6: fail   (base main; expected: tools/ci_wait.py absent, no none line)
RESULT S7: fail   (base main; expected: tools/ci_wait.py absent, no REASON line)
RESULT S8: fail   (base main; expected: old SKILL.md step 7 lacks ci_wait between pr create and pr merge)

## Base validation
TEST SHA: 4f25199
TESTS: features/test_T109_ci_wait.py
RESULT S1: fail   (base main; expected: tools/ci_wait.py absent, no pass line)
RESULT S2: fail   (base main; expected: tools/ci_wait.py absent, no fail/FAIL lines)
RESULT S3: fail   (base main; expected: tools/ci_wait.py absent, no pass line)
RESULT S4: fail   (base main; expected: tools/ci_wait.py absent, no timeout line)
RESULT S5: fail   (base main; expected: tools/ci_wait.py absent, no fail line)
RESULT S6: fail   (base main; expected: tools/ci_wait.py absent, no none line)
RESULT S7: fail   (base main; expected: tools/ci_wait.py absent, no REASON line)
RESULT S8: fail   (base main; expected: old SKILL.md step 7 lacks ci_wait; on branch HEAD also fails: ci_wait call has no --sha)
RESULT S9: fail   (base main; expected: tools/ci_wait.py absent; on branch HEAD also fails: `unrecognized arguments: --sha bbb222`, no pass line; S1-S7 still pass on HEAD)
Least sure about: tools/ci_wait.py main loop --sha branch (sha prefix match, timeout path); skills/ship/SKILL.md:26.

## Build notes
Off-plan edits: none
Live proof on the real PR (0007 E2/E3): to be checked by hand.
Least sure about:
- tools/ci_wait.py:72 sleep bound while zero checks (min of deadline and grace end) so grace is not overshot
- tools/ci_wait.py:17 gh exit 1 + empty stdout + stderr "no checks reported" returns zero checks (match is a substring on stderr)

## Verify 2026-12-12
GUARD: 0 fail, 0 warn
CHANGED: README.md skills/ship/SKILL.md tools/ci_wait.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RESULT S8: pass
RUN test: pass (72 tests)
RUN features: pass (259 tests)
RUN lint: fail
ERROR EXE001 Shebang is present but file is not executable --> tools/ci_wait.py:1:1
ERROR PLW1510 `subprocess.run` without explicit `check` argument --> tools/ci_wait.py:13:13
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
CHECKS: sast/boundaries/dupes/mutate all empty, skipped
SECURITY (risk: io): subprocess uses list args, no shell, timeout=60 present. NOTE: `pr` is passed to gh unvalidated (a value starting with `-` would be read as a flag); caller is /ship, no concrete exploit.
VERIFY T109: fail (lint)
fix round 1

## Verify 2026-12-12 (round 2)
GUARD: 0 fail, 0 warn
CHANGED: README.md skills/ship/SKILL.md tools/ci_wait.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RESULT S8: pass
RUN test: pass
RUN features: pass
RUN lint: pass
SMOKE: not configured (exit 2)
CHECKS: sast/boundaries/dupes/mutate all empty, skipped
SECURITY (risk: io): subprocess list args, no shell, timeout=60. NOTE: `pr` passed to gh unvalidated (leading `-` read as flag); caller is /ship, no concrete exploit.
VERIFY T109: pass
BREAK null link prints literal "None": gh check {"name":"a","bucket":"fail","link":null} -> expected `FAIL a` vs actual `FAIL a None` -> no backlog
BREAK ci.yml present, zero checks, --timeout below --grace: ci_wait.py 1 --timeout 0.3 --grace 5 -> expected fail / REASON no checks reported vs actual `CI pr 1: timeout` exit 3 -> no backlog
BREAK unknown or missing bucket next to a pass: [{pass},{bucket:"weird"}] -> expected not silently ignored vs actual pass exit 0 -> no backlog

## Review
- tools/ci_wait.py --sha head-match loop - prefix match both ways: empty headRefOid or empty/short --sha weakens the stale-check guard -> T112, T113, T114
- skills/ship/SKILL.md:26 - `--sha $(git rev-parse HEAD)` is what makes stale runs not count (found live on PR #158)
- tools/ci_wait.py:17 - gh exit 1 + stderr substring `no checks reported` = zero checks (found live on PR #158); a gh wording change brings back exit 2 (fails safe, no merge)
- tools/ci_wait.py:11-24 - exit 1 with a JSON list is a normal answer (failed checks); a wrong parse here would turn gh errors into a pass or a fail into an error
- tools/ci_wait.py:50-60 - pass rule (D3): cancel = fail, skipping neutral, at least one pass; unknown buckets next to a pass are ignored (BREAK, no backlog)
- tools/ci_wait.py:13 - `pr` goes to gh unvalidated (leading `-` read as a flag); caller is /ship only

## Verify 2026-12-12 (live, PR #158)
LIVE ci_wait.py 158 right after gh pr create: `CI pr 158: error` / `REASON gh pr checks failed (exit 1): no checks reported on the 'feat/T109-ship-waits-ci' branch`, exit 2. Real gh reports zero checks as exit 1 + stderr, not `[]`. Not merged.
fix round 2: A2 amended, S5 extended; new test pair below.

## Verify 2026-12-12 (round 3)
GUARD: 0 fail, 2 warn
WARN .claude-plugin/plugin.json: not in ## Files
WARN CHANGELOG.md: not in ## Files
CHANGED: .claude-plugin/plugin.json CHANGELOG.md README.md skills/ship/SKILL.md tools/ci_wait.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass (incl. no-checks exit 1 clause)
RESULT S6: pass
RESULT S7: pass
RESULT S8: pass
RUN test: pass (72 tests)
RUN features: pass (259 tests)
RUN lint: pass
SMOKE: not configured (exit 2)
CHECKS: sast/boundaries/dupes/mutate all empty, skipped
SECURITY (risk: io): subprocess list args, no shell, timeout=60. New clause tools/ci_wait.py:17 requires exit 1 + empty stdout + stderr substring, returns [] only then; no concrete issue. NOTE: `pr` unvalidated to gh (as before).
VERIFY T109: pass

## Verify 2026-12-12 (live 2, PR #158)
LIVE ci_wait.py 158 right after `git push`: `CI pr 158: pass` exit 0 in seconds, but PR head 05edd68 had no run yet (only ff1ba8f success). Stale pass. Not merged. User chose to fix in T109 (2026-12-12): A10 + S9, S8 extended.
fix round 3

## Verify 2026-12-12 (round 4, --sha)
GUARD: 0 fail, 2 warn
WARN .claude-plugin/plugin.json: not in ## Files
WARN CHANGELOG.md: not in ## Files
CHANGED: .claude-plugin/plugin.json CHANGELOG.md README.md skills/ship/SKILL.md tools/ci_wait.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RESULT S8: pass (step 7 passes --sha)
RESULT S9: pass
RUN test: pass (72 tests)
RUN features: pass (260 tests)
RUN lint: pass
SMOKE: not configured (exit 2)
CHECKS: sast/boundaries/dupes/mutate all empty, skipped
SECURITY (risk: io): list args, no shell, timeout=60; --sha is only compared locally, never passed to gh. NOTE: `pr` unvalidated to gh (as before).
VERIFY T109: pass
BREAK empty headRefOid matches any --sha via real caller skills/ship/SKILL.md:26 (ci_wait.py <pr> --sha $(git rev-parse HEAD)): gh pr view returns headRefOid "" -> expected timeout/error vs actual "CI pr 1: pass", exit 0 (a.sha.startswith("") is True) -> T112
BREAK empty --sha disables guard via real caller skills/ship/SKILL.md:26 (git rev-parse HEAD yields empty): --sha "" with PR head "zzz" -> expected error/refusal vs actual guard skipped, pass exit 0 -> T113
BREAK short --sha accepted as match via real caller skills/ship/SKILL.md:26: --sha a vs head abc123def -> expected reject or min length vs actual pass (prefix both ways, no minimum length) -> T114
BREAK uppercase --sha never matches (no real caller: git emits lowercase): --sha ABC123DEF vs head abc123def -> expected match vs actual timeout exit 3 -> no backlog

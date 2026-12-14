---
id: T112
epic: E01
status: done
depends_on: [T109]
ui: false
risk: [input]
---
## Goal
`tools/ci_wait.py --sha` refuses an empty, short or non-hex SHA, and refuses an empty or malformed PR `headRefOid`, instead
of reporting pass. A head counts as matched only when it equals the full SHA. Today `--sha ""` skips the guard, and
`--sha a` matches any head that starts with `a`. The real caller is `skills/ship/SKILL.md:26`. Absorbs T113 and T114.

## Out of scope
- Changing /ship's call (`--sha $(git rev-parse HEAD)` already passes a full SHA; an empty substitution leaves `--sha`
  without a value, which argparse already rejects with exit 2).
- Behaviour without `--sha`. It stays as in T109.

## Design input
DESIGN INPUT: D1 asked
- D1 Which `--sha` values ci_wait.py accepts: full hex only, exactly 40 (or 64 for SHA-256 repos), compared for equality with headRefOid, with no prefix matching; anything else is refused with exit 2 (user 2026-12-13)

## Assumptions
- [x] A1 A valid SHA is `^[0-9a-fA-F]{40}$` or `^[0-9a-fA-F]{64}$` (D1). Both sides are compared lowercased, because git and gh print lowercase but a pasted SHA may be uppercase.
- [x] A2 An invalid `--sha` is checked before any `gh` call. It prints `CI pr <pr>: error` and `REASON --sha <value> is not a full commit SHA`, then exits 2. This follows the T109 A3/A4 error convention.
- [x] A3 An empty `--sha ""` is invalid, not "no guard". Only omitting the flag disables the guard. Today `if a.sha:` treats `""` as absent.
- [x] A4 A `headRefOid` from `gh pr view` that is not 40 or 64 hex (empty, short, non-hex) is a gh error. It prints `CI pr <pr>: error` and `REASON PR head ... is not a commit SHA`, then exits 2. It is not a mismatch to wait out, because a malformed answer from gh is treated like S7 of T109 (bad JSON is an error).
- [x] A5 A valid head that differs from `--sha` keeps the T109 behaviour: it polls until `--timeout`, then prints `timeout` and `REASON PR head <head> is not <sha>` and exits 3. A 40-hex SHA against a different 40-hex head that shares its first 39 characters is a mismatch.
- [x] A6 T109's locked S9 test uses 6-character SHAs (`aaa111`, `bbb222`), and those are now refused. The base-validator rewrites those fixtures to full 40-hex SHAs in `features/test_T109_ci_wait.py`. The test's intent and assertions stay the same. This change lands in T112's test commit, so it sits before T112's TEST SHA.

## Edge cases
- `--sha ""` -> S1
- `--sha` short prefix (1 char, 7 chars), non-hex, 41 chars -> S2
- full SHA equal to the head, uppercase, 64-hex -> S3
- full SHA that differs from the head only in its last character -> S3 (mismatch, timeout)
- `headRefOid` empty or short -> S4
- `headRefOid` that is a prefix of `--sha` (the reverse prefix match today) -> S4 (short head is an error)
- `--sha` with no value -> out of scope: argparse already exits 2
- concurrent runs -> ruled out: read-only polling, single user

## Files
budget: 60
- tools/ci_wait.py
- features/test_T109_ci_wait.py (S9 fixtures to full SHAs, base-validator only)

## Reuse
- tools/ci_wait.py:61-63 inline prefix compare -> replace with equality on validated, lowercased SHAs
- tools/wfcore/ticket.py:13 `TEST_SHA` regex `[0-9a-f]{7,40}` -> not reused: it allows 7-40 chars, and D1 needs exactly 40 or 64
- features/test_T109_ci_wait.py:15-66 fake `gh` with a `view=` head list -> new tests reuse it
- no 40/64 exact-length SHA validator exists in tools/ or hooks/ (searched hex regex, rev-parse, headRefOid) -> new one-line regex in ci_wait.py

## Dependencies
none

## Scenarios
Scenario: S1 An empty --sha is refused, not ignored
  Given a fake `gh` whose `pr view` returns `headRefOid` `H` (40 hex) and whose `pr checks` returns `ci` = `pass`
  When `ci_wait.py 12 --sha "" --interval 0.05 --timeout 1` runs
  Then it exits 2, prints a `REASON` line containing `--sha`, never prints `CI pr 12: pass`, and the gh log shows no `pr checks` call
  Fails if: exit 0, a pass line, or checks are read (the guard was skipped)

Scenario: S2 A short, non-hex or overlong --sha is refused before any gh call
  Given the same fake `gh` with head `H` (40 hex)
  When `ci_wait.py 12 --sha <v>` runs for each of `H[:1]`, `H[:7]`, `H[:39] + "g"`, `H + "0"`
  Then each exits 2, prints a `REASON` line naming the value, never prints `CI pr 12: pass`, and the gh log is empty
  Fails if: any of them exits 0 or 3, prints pass, or calls gh first

Scenario: S3 Only the full SHA matches the head
  Given a fake `gh` with head `H` (40 lowercase hex) and `ci` = `pass`
  When `ci_wait.py 12 --sha H` and `--sha H.upper()` run
  Then each prints `CI pr 12: pass` and exits 0
  And with a 64-hex head `K`, `--sha K` prints `CI pr 12: pass` and exits 0
  And with `--sha H[:39] + x` (x a different hex char than H[39]) and `--timeout 0.5`, it prints `CI pr 12: timeout` and a `REASON` line containing that SHA, never prints pass, and exits 3
  Fails if: a valid full SHA is refused, case decides the match, 64-hex is refused, or a near-miss SHA passes

Scenario: S4 An empty or short PR headRefOid is an error, never a match
  Given `--sha H` (40 hex) and a fake `gh` whose `pr view` returns `headRefOid` `""`, and a second setup where it returns `H[:7]`
  When `ci_wait.py 12 --sha H --interval 0.05 --timeout 1` runs on each
  Then each exits 2 with a `REASON` line, never prints `CI pr 12: pass`, and the gh log shows no `pr checks` call
  Fails if: exit 0 (today `H.startswith(H[:7])` and `""` prefix-match, so it passes), exit 3, or checks are read

## Base validation
TEST SHA: 719c6e6cee5f454dd1970f738dc4f29376cd3d42
TESTS: features/test_T112_ci_wait_sha.py features/test_T109_ci_wait.py
RESULT S1: fail   (base; expected: exit 0, a pass line, or checks read; got guard skipped)
RESULT S2: fail   (base; expected: any value exits 0/3 or calls gh; all 4 values fail)
RESULT S3: fail   (base; expected: case decides the match; uppercase SHA does not match)
RESULT S4: fail   (base; expected: exit 0 or checks read; both "" and short head fail)
T109 S1-S9: pass on base after the A6 fixture rewrite

## Build notes
Least sure about:
- tools/ci_wait.py:main SHA guard placement and lowercase compare; head_oid now validates hex (raises RuntimeError -> exit 2).

## Verify 2026-12-13
GUARD: 0 fail, 0 warn; CHANGED: tools/ci_wait.py
RESULT S1: pass (features suite 278 ok, includes test_T112_ci_wait_sha.py)
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RUN test: pass
RUN features: pass
RUN lint: fail
ERROR I001 [*] Import block is un-sorted or un-formatted --> tools/ci_wait.py:3:1 (two blank lines after imports before SHA_RE; log .claude/workflow-state/logs/T112-lint.log)
SMOKE: not configured (exit 2, fine)
Checks: sast/boundaries/dupes/mutate all empty, skipped
Security (risk: input): --sha validated before any gh call, regex anchored; no concrete issue.
VERIFY T112: fail (lint)
fix round 1

## Verify 2026-12-13 (round 2)
GUARD: 0 fail, 0 warn; CHANGED: tools/ci_wait.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RUN test: pass
RUN features: pass
RUN lint: pass
SMOKE: not configured (exit 2, fine)
Checks: sast/boundaries/dupes/mutate empty, skipped
Security (risk: input): no concrete issue; --sha validated before any gh call.
VERIFY T112: pass
BREAK trailing newline in --sha via user command tools/ci_wait.py:15: `--sha "<40 hex>\n"` -> expected exit 2 REASON before any gh call (A1/A2/D1) vs actual accepted (SHA_RE ends in `$`, re.match allows a trailing newline; same for headRefOid); fix with re.fullmatch or \Z -> T137

## Review
- tools/ci_wait.py:11 - `SHA_RE` uses `$` with `re.match`: a trailing newline passes validation (breaker) -> T137
- tools/ci_wait.py:59-62 - `--sha` refused before any gh call; `""` now refused because the check is `is not None`, not truthiness
- tools/ci_wait.py:41-43 - malformed `headRefOid` raises RuntimeError -> exit 2 via the existing error path, never a match
- tools/ci_wait.py:72 - equality on lowercased SHAs replaces the two-way prefix match
- features/test_T109_ci_wait.py:174-187 - T109's locked S9 fixtures rewritten to 40-hex in T112's test commit (A6), assertions unchanged

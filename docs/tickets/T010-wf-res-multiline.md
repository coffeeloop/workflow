---
id: T010
epic: E00
status: done
depends_on: []
ui: false
risk: [input]     # the done gate parses ## Verify text to decide whether a ticket may ship
---
## Goal
The done gate (`tools/gate.py`) reads every `RESULT` line in the latest `## Verify`, wherever it sits in the
section. A Verify that opens with `GUARD:` still counts its RESULT lines, and a later `RESULT S2: fail` blocks done.

## Out of scope
- Changing the RESULT line format or what the verifier writes.
- Re-ordering existing tickets' Verify sections (T007's reordered lines stay as they are).
- `wf.parse()` rendering behavior (already matches line by line).

## Assumptions
- [x] A1 A RESULT line counts when it starts a line (after optional whitespace) anywhere in the latest `## Verify`.
      A `RESULT` mention inside prose mid-line does not count (unchanged).
- [x] A2 Any non-pass RESULT line (`fail`, `not run`) in the latest Verify blocks done, even if another line in the
      same section says that scenario passed. No last-line-wins.
- [x] A3 Fix lives in `tools/wflib.py` (`RES` gets `re.MULTILINE`); `wf.parse()` matches per line, so it is unaffected.

## Edge cases
- Verify starts with a non-RESULT line (GUARD, CHANGED) -> S1
- RESULT fail/not run after a passing RESULT line -> S2
- Verify with no RESULT lines at all -> unchanged ("has no RESULT lines"), covered by existing tests/test_runtime.py
- `RESULT` mentioned mid-line in prose -> ruled out: regex stays line-anchored, behavior unchanged on base
- duplicate RESULT for one scenario (pass then fail) -> S2 (A2)
- concurrent / unauthorized / malformed -> n/a: local file parse; malformed lines simply don't match

## Files
Expected to change. Edits elsewhere are reported by the verifier.
budget: 30
- tools/wflib.py

## Reuse
Searched inline (two call sites; no explore agent needed):
- tools/wflib.py:17 `RES` -> add re.MULTILINE in place
- tools/gate.py:65 `wf.RES.findall(verify)` -> consumer, no change expected
- tools/wflib.py:96 `RES.match(line)` in `parse()` -> per-line, unaffected

## Dependencies
none

## Scenarios
Scenario: S1 RESULT lines after a GUARD line are seen
  Given a verifying ticket whose latest `## Verify` starts with `GUARD: 0 fail, 0 warn` followed by `RESULT S1: pass`
    and fresh passing test evidence
  When gate.py checks the ticket
  Then it does not report "latest ## Verify has no RESULT lines" and exits 0
  Fails if: gate.py reports "latest ## Verify has no RESULT lines"

Scenario: S2 A later failing RESULT line blocks done
  Given a verifying ticket whose latest `## Verify` reads `RESULT S1: pass` then `RESULT S2: fail` then `RESULT S3: not run`
    and fresh passing test evidence
  When gate.py checks the ticket
  Then it exits non-zero and reports `RESULT S2: fail` and `RESULT S3: not run`
  Fails if: gate.py exits 0 or omits the S2 or S3 line

## Base validation
TEST SHA: 560add86c2d4972baf9fb8891e32825a999b0abe
TESTS: features/test_T010_wf_res_multiline.py
RESULT S1: fail   (base; expected: gate.py reports "latest ## Verify has no RESULT lines"; observed: exactly that REASON)
RESULT S2: fail   (base; expected: gate.py exits 0 or omits the S2 or S3 line; observed: exit 1 but only S3 reported (via the unchecked-line rule), "RESULT S2: fail" omitted)

## Build notes
Least sure about:
- tools/wflib.py:17 `^\s*` under MULTILINE can match across blank lines; harmless for findall since RESULT still must start a line.

## Verify 2026-12-04
RESULT S1: pass
RESULT S2: pass
GUARD: 0 fail, 1 warn
WARN 81 changed lines in non-test files, budget 30
RUN test: pass (71 tests OK)
RUN lint: pass
SMOKE T010: not configured (exit 2 path; no smoke in harness)
checks: sast/boundaries/dupes/mutate all empty, skipped
SECURITY: risk [input]; diff is one flag on RES regex (tools/wflib.py:17), no new input path, no ReDoS-prone nesting. No issues.
BREAKER: 0 BREAK, 1 OUT (bullet-prefixed `- RESULT` not matched; predates T010, format out of scope), 6 HELD

## Review
- tools/wflib.py:17 - RES gains re.MULTILINE; gate.py:65 findall now sees every line-start RESULT (risk: input, decides done)
- tools/wflib.py:96 - parse() uses RES.match per line; MULTILINE is a no-op there (render path)

---
id: T041
epic: -
status: done
depends_on: []
ui: false
risk: [serialization, io]
---
## Goal
`ghproject.py --pull` never glues a `## ` heading onto the previous line: when a merged section that lacks a final newline is followed by another section, the merged ticket keeps both sections on their own lines, locally and in the issue body pushed back (breaker finding from T038).

## Out of scope
- Protected-part bypasses (status line deleted, Base validation removed/recased/added): T042.
- When pull runs and offline wording: T039.
- Adding a final newline to a ticket whose last section has none (T038 S7 keeps those bytes exact).

## Assumptions
- [x] A1 Only the join changes: when a unit in the merged output does not end in `\n` and another unit follows it, one line break is inserted between them. No other bytes change; `units()` and the A4-A7 merge rules of T038 stay as they are.
- [x] A2 The inserted break matches the unit's own line endings: `\r\n` if that unit contains `\r\n`, else `\n` (T038 A3 keeps CRLF verbatim).
- [x] A3 The last unit of the merged text is never given a newline: if it had none, the merged text ends without one (T038 S7).
- [x] A4 The changed-section list in `PULLED T<nnn>: ...` names what the merge changed per T038; the inserted break does not by itself name the unit before it. The file is still written and pushed back when the joined text differs from local or remote (T038 A8).
- [x] A5 Applies whichever side the unit came from: a remote unit without final newline followed by a local-only unit (breaker case), or a kept local unit without final newline followed by a remote unit.
- [x] A6 A second `--pull` right after the fix's pull changes nothing: no PULLED line, no `gh issue edit` (merged text is now the stored base and the remote).

## Edge cases
- remote last section without final newline + local-only section appended -> S1
- local section without final newline kept (GitHub left it untouched) while GitHub adds a section after it -> S2
- CRLF ticket with the same shape -> S3
- merged text whose last section has no final newline stays without one -> S1 (asserted on the output's tail), S3
- second pull is a no-op (idempotence) -> S1
- preamble without final newline followed by a heading -> impossible in a single source text (a heading after it means the preamble ends in a newline); covered by the same join rule anyway
- empty unit text -> impossible: every unit holds at least its heading line, the preamble may be empty and then ends in nothing; an empty unit is skipped by the rule (it "ends" in nothing but adding a break would create a blank line) -> A1 applies only to non-empty units
- concurrent pulls -> out of scope: single-user tool, T038

## Files
budget: 40
- tools/ghproject.py

## Reuse
- tools/ghproject.py:186 `units()` and :205 `merge_ticket()` -> fix in the join at :239
- tools/wflib.py:48 line-ending handling (`rstrip("\r\n")`) -> pattern only; no join helper exists (searched: endswith newline, join units, line ending helpers in tools/)
- features/test_T038_issue_pull.py `Pull` fixture (fake gh, sync, set_remote, pull) -> base tests on it

## Dependencies
none

## Scenarios
Scenario: S1 Remote section without final newline followed by a local-only section
  Given T001 synced, then on GitHub its last section `## Notes` is edited so the issue text ends `## Notes\nremote` with no final newline, and locally a new last section `## Extra\nlocal` (no final newline) is added
  When `ghproject.py --pull` runs, then runs again
  Then the ticket file contains `remote\n## Extra\nlocal` with `## Extra` at the start of its own line, ends with `local` and no final newline, the pushed issue body carries the same text, and the second pull prints no PULLED line and makes no `gh issue edit`
  Fails if: the file contains `remote## Extra` (heading glued onto the previous line), or a newline is appended after `local`, or the second pull edits the file or issue

Scenario: S2 Kept local section without final newline followed by a GitHub-added section
  Given T001 synced while its file ends `## Notes\nkeep\n## Tail\nt\n`; then locally `## Tail` is deleted so the file ends `## Notes\nkeep` with no final newline, and on GitHub `## Added\nnew\n` is appended after `## Tail` (Notes and Tail untouched on GitHub)
  When `ghproject.py --pull` runs
  Then the ticket file has `## Notes` holding `keep`, no `## Tail`, and `## Added` holding `new` starting on its own line
  Fails if: the file contains `keep## Added`, or `## Tail` comes back, or `## Added` is missing

Scenario: S3 CRLF ticket gets a CRLF break
  Given the S1 shape with every line ending `\r\n` (GitHub's `## Notes` ends `remote` with no final line break)
  When `ghproject.py --pull` runs
  Then the file contains `remote\r\n## Extra` and no bare `\n` that is not preceded by `\r`, and still ends without a final line break
  Fails if: the heading is glued (`remote## Extra`), or a bare `\n` is inserted, or a final line break is added

## Base validation
TEST SHA: a32da19
TESTS: features/test_T041_no_final_newline.py
RESULT S1: fail   (base; expected: heading glued as remote## Extra)
RESULT S2: fail   (base; expected: keep## Added)
RESULT S3: fail   (base; expected: remote## Extra glued)

## Build notes
Least sure about:
- tools/ghproject.py:239 join drops empty units (`if t`) and breaks only non-last units lacking a newline; CRLF detected via `\r\n in t`.

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
GUARD: 0 fail, 0 warn
CHANGED: tools/ghproject.py
RUN test: pass
RUN lint: pass
(features/test_T041_no_final_newline.py + test_T038_issue_pull.py run directly via unittest: 11 tests OK; the configured test verb covers tests/ only, 72 OK)
SMOKE: not configured (exit 0)
Checks: sast/boundaries/dupes/mutate all empty in harness; skipped.
Security (risk: serialization, io): diff is a pure string join in merge_ticket; no new input sink, path, or command. No issues.
BREAK lone-CR line ending: CRLF unit ending in a bare `\r` (`...x\r` then `## Z`) -> `x\r\r\n## Z`; tools/ghproject.py merge_ticket join -> T046

## Review
- tools/ghproject.py:239 - join now drops empty units (`if t` vs `is not None`); harmless since an empty unit adds no bytes, but it is a semantic change no test targets
- tools/ghproject.py:241 - CRLF detected per unit, not per file: an LF unit inside a CRLF file gets `\n` (per A2); bare trailing `\r` gets `\r\r\n` -> T046
- tools/ghproject.py:244 - changed-section list still compares `out` vs local units, so the inserted break doesn't name the unit (A4); second-pull idempotence asserted in S1

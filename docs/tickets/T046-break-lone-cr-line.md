---
id: T046
epic: -
status: ready
depends_on: []
ui: false
risk: [serialization, io]
---
## Goal
`ghproject.py --pull` writes clean line breaks and a single, leading frontmatter whatever shape the GitHub copy has: a section ending in a bare `\r` gets one line break before the next heading (breaker finding from T041), and a frontmatter block that a GitHub edit moved under a heading is lifted back to the top instead of being duplicated inside that section (breaker finding from T042; absorbs T048).

## Out of scope
- LF unit inside a CRLF file getting `\n` at the join: accepted per T041 A2.
- Bare `\r` anywhere other than the very end of a unit (mid-line or mid-section): bytes kept verbatim (T038 A3).
- CRLF frontmatter detection (`wflib.FM` is LF-only): unchanged here; the lift only runs on the shape described in A4.
- Section order after the lift: remote unit order is trusted (T038), only the frontmatter position is fixed.

## Assumptions
- [x] A1 Join rule (T041 A1) gains one case: a non-last unit whose text ends in `\r` (no `\n`) gets only `\n` appended, completing a CRLF ending. Units ending in `\n` or without any trailing line ending keep the T041 behavior unchanged.
- [x] A2 The bare-`\r` case applies whichever side the unit came from (remote unit followed by a local-only unit, or a kept local unit followed by a remote unit), as in T041 A5.
- [x] A3 A second `--pull` right after either fix's pull changes nothing: no PULLED line, no `gh issue edit` (T041 A6).
- [x] A4 Frontmatter lift: applies when the local text starts with a frontmatter block and the remote text does not start with a `---` line. The remote is scanned, outside fenced code blocks (`wflib.fence_scan`), for the first block that opens with a line exactly `---`, closes with the next line exactly `---`, and contains the local frontmatter's `id:` line (compared with line endings stripped). That block (its lines, verbatim bytes) is removed from the unit holding it and becomes the start of the remote preamble, before any remote preamble text. Then the T038/T042 merge runs unchanged.
- [x] A5 A `---` line that does not open such a block (a horizontal rule, or a block without the local `id:` line) is ordinary section text and stays where it is.
- [x] A6 After the lift, status is handled by T042 A3/A5 as usual: an unchanged status prints no REFUSED line; a status changed inside the moved block prints the one usual `REFUSED T<nnn>: status is set by the pipeline, kept <local value>` and the local value is kept.
- [x] A7 No frontmatter-like block found in the remote: behavior unchanged (T042 A4 keeps the local preamble whole).
- [x] A8 The merged text is written locally if it differs from local and pushed to the issue if it differs from remote (T038 A8); the pushed body therefore starts with the frontmatter again.

## Edge cases
- remote CRLF unit ending in bare `\r`, local-only section after it -> S1
- kept local unit ending in bare `\r`, GitHub adds a section after it -> S2
- bare `\r` unit as the last unit -> no join happens (T041 A3); covered by A1, not a new scenario
- second pull is a no-op -> S1, S3
- `## Base validation` moved above the frontmatter on GitHub (T048 breaker case) -> S3
- status changed inside the moved frontmatter -> S4
- horizontal rule `---` in a section before the moved frontmatter -> S5
- `---` block inside a fenced code block that contains the id line -> A4 (fence-aware scan); ruled out as its own scenario: same scan as S5, fence_scan already tested by T038/T041
- frontmatter deleted entirely on GitHub -> T042 S3, unchanged (A7)
- duplicate frontmatter blocks in the remote -> only the first matching block is lifted (A4); the second is ordinary text, same as any remote text edit
- concurrent pulls -> out of scope: single-user tool, T038

## Files
budget: 60
- tools/ghproject.py

## Reuse
- tools/ghproject.py:189 `units()` -> unchanged; lift runs on the remote text before it
- tools/ghproject.py:243 `merge_ticket()` join at :276 -> add the bare-`\r` case
- tools/ghproject.py:219 `keep_status()` -> unchanged; gets a remote preamble with frontmatter after the lift
- tools/wflib.py:50 `fence_scan()` -> fence-aware line scan for A4
- tools/wflib.py:15 `FM` -> local frontmatter detection (as keep_status already does)

## Dependencies
none

## Scenarios
Scenario: S1 Remote CRLF section ending in a bare CR, local section after it
  Given a synced CRLF ticket T001 whose `## Notes` section on GitHub now ends in `remote\r` (no `\n`)
  And locally a new `## Extra\r\nlocal\r\n` section was appended
  When `ghproject.py <root> --pull T001` runs
  Then the local file contains `remote\r\n## Extra\r\n` and no `\r\r` anywhere
  And the issue body pushed back holds the same text
  And a second `--pull` prints no PULLED line and makes no `gh issue edit`
  Fails if: the join produces `remote\r\r\n## Extra` (a doubled CR) or glues `## Extra` onto the `remote` line

Scenario: S2 Kept local section ending in a bare CR, GitHub adds a section after it
  Given a synced CRLF ticket T001 whose last section is `## Notes\r\nbase\r\n`
  And locally that section was edited to end in `local\r` (no `\n`)
  And on GitHub (Notes untouched) a `## Added\r\nnew\r\n` section was appended after `## Notes`
  When `ghproject.py <root> --pull T001` runs
  Then the local file contains `local\r\n## Added\r\nnew\r\n` and no `\r\r` anywhere
  Fails if: the merged text contains `local\r\r\n## Added` or `local\r## Added`

Scenario: S3 Frontmatter moved under a heading on GitHub is lifted back
  Given a synced LF ticket T001 with frontmatter (`status: ready`), `## Goal` and `## Base validation` holding a TEST SHA/TESTS pair
  And on GitHub `## Base validation` was moved above the `---` frontmatter, nothing else changed
  When `ghproject.py <root> --pull T001` runs
  Then the local file starts with the local frontmatter block, contains exactly one `status:` line and exactly one `id: T001` line
  And the `## Base validation` section holds no `---` line
  And no `REFUSED` line is printed
  And the issue body pushed back starts (inside the markers) with the frontmatter
  And a second `--pull` prints no PULLED line and makes no `gh issue edit`
  Fails if: the frontmatter appears twice, appears inside `## Base validation`, the file does not start with `---`, or a status REFUSED line is printed

Scenario: S4 Moved frontmatter with a changed status keeps the local status
  Given the S3 ticket, and on GitHub the moved frontmatter's `status: ready` was also changed to `status: done`
  When `ghproject.py <root> --pull T001` runs
  Then exactly one line `REFUSED T001: status is set by the pipeline, kept ready` is printed
  And the local file starts with the frontmatter, has exactly one `status:` line, and it is `status: ready`
  And `status: done` appears nowhere in the local file
  Fails if: `status: done` survives anywhere in the file, the frontmatter is duplicated, or the REFUSED line is missing or printed more than once

Scenario: S5 A horizontal rule before the moved frontmatter stays in its section
  Given a synced LF ticket T001 with frontmatter, `## Goal` and `## Notes` whose text is `a\n---\nb\n`
  And on GitHub the frontmatter block was moved to the end of `## Notes` (after `b`), nothing else changed
  When `ghproject.py <root> --pull T001` runs
  Then the local file starts with the frontmatter, contains exactly one `id: T001` line
  And `## Notes` still reads `a\n---\nb\n`
  And no `REFUSED` line is printed
  Fails if: the frontmatter stays inside `## Notes` or is duplicated, or the `---` rule between `a` and `b` is removed or moved

## Base validation
TEST SHA: 9166a76
TESTS: features/test_T046_lone_cr_and_moved_frontmatter.py
RESULT S1: fail   (base; expected: join produces remote\r\r\n## Extra; got \r\r\n)
RESULT S2: fail   (base; expected: local\r## Added glued; got `local\r## Added`)
RESULT S3: fail   (base; expected: frontmatter duplicated; got 2 status lines)
RESULT S4: fail   (base; expected: status: done survives; got status lines ['status: ready','status: done'])
RESULT S5: fail   (base; expected: frontmatter duplicated in ## Notes; got 2 id lines)
TEST SHA: b7d5752
TESTS: features/test_T046_lone_cr_and_moved_frontmatter.py
RESULT S1: fail   (base: `remote\r\r\n## Extra`)
RESULT S2: fail   (base: `local\r\r\n## Added`; S2 Given revised to a shape GitHub can hold)
RESULT S3: fail   (base: frontmatter duplicated inside ## Base validation, 2 status lines)
RESULT S4: fail   (base: `status: done` survives in the moved block)
RESULT S5: fail   (base: frontmatter left inside ## Notes, 2 id lines)
TEST SHA: 28eefa8
TESTS: features/test_T046_lone_cr_and_moved_frontmatter.py
RESULT S1: fail   (base b7d5752: `remote\r\r\n## Extra`; lint-only test change)
RESULT S2: fail   (base b7d5752: `local\r\r\n## Added`)
RESULT S3: fail   (base b7d5752: 2 status lines)
RESULT S4: fail   (base b7d5752: `status: done` survives)
RESULT S5: fail   (base b7d5752: 2 id lines)

## Build notes
Least sure about:
- tools/ghproject.py:lift_frontmatter: closing `---` is the next `---` line, not fence-aware; opener fence check is O(n^2) per remote text.
- tools/ghproject.py:merge_ticket brk(): bare-`\r` case only appends `\n`.

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
GUARD: 0 fail, 0 warn
RUN test: pass
RUN lint: fail (6 errors, all in features/test_T046_lone_cr_and_moved_frontmatter.py: FURB167 re.M at :181,:182,:200,:212 plus 2 more at :176,:192; tools/ clean)
features unittest: 147 OK
SMOKE: not configured
checks.*: none configured
Security (serialization, io): no concrete issue found in tools/ghproject.py

Clarification resolved 2026-12-05 (user approved via /ticket T046): test lint fixed (`re.M` -> `re.MULTILINE`, `old` -> `_old`), behavior-neutral; new TEST SHA 28eefa8.

## Verify 2026-12-05 (re-verify after lint fix, test SHA 28eefa8)
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
GUARD: 0 fail, 0 warn
CHANGED: tools/ghproject.py
RUN test: pass
RUN lint: pass
features unittest: OK (T046 module included)
SMOKE: not configured
checks.*: none configured
Security (serialization, io): previous review stands, no concrete issue (tools/ghproject.py unchanged)

## Review
- tools/ghproject.py:243 lift_frontmatter - serialization (risk): rewrites the remote before merge; closing `---` match is not fence-aware (Least sure about).
- tools/ghproject.py:243 lift_frontmatter - a remote that starts with a `---` horizontal rule skips the lift and duplicates the frontmatter (breaker OUT, per A4 as written).
- tools/ghproject.py:294 brk() - bare-`\r` join appends only `\n`; both sides covered by S1/S2.
- tools/ghproject.py:262 merge_ticket - lift runs on every pull; A7 no-match path relies on T042 tests.

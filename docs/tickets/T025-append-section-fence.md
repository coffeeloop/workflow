---
id: T025
epic: -
status: done
depends_on: []
ui: false
risk: [serialization, io]
---
## Goal
`wflib.append_section()` on a ticket that ends inside an unclosed code fence creates a real `## <name>` section that `sections()` and later `append_section()` calls can see, instead of writing the heading as text inside the fence (breaker finding from T013, follows T013 A2). Callers: the loop-detect hook's `## Blocked` lines.

## Out of scope
- How `heading_mask()` treats an unclosed fence (T013 A2 stays: it runs to EOF).
- Appending to an existing section whose body holds an unclosed fence: the line lands in that section either way.
- CRLF and trailing-blank-line normalization that `append_section` already does (unchanged).

## Assumptions
- [x] A1 Only the "section missing" path changes: when the file ends inside an unclosed fence, a closing fence line is written before the blank line and the new `## <name>` heading. Files that end outside a fence get byte-identical output to today.
- [x] A2 The closing line is the opening fence's run exactly (same character, same length, no indent), which closes it under CommonMark (T013 A1). The fence's existing content lines are kept.
- [x] A3 The fence state at EOF comes from the same scan `heading_mask()` does (one shared scan in tools/wflib.py), not a second fence parser.
- [x] A4 Once closed, the section is visible, so a second `append_section` with the same name finds it and appends under it; no duplicate heading.

## Edge cases
- unclosed backtick fence, section missing -> S1
- longer / tilde opening fence (```` or ~~~~) must be closed by a matching run -> S2
- second append to the same name (duplicate heading) -> S3
- target heading present only inside the unclosed fence -> S1 (that `## Log` is text; T013 S6 behavior kept)
- file ending without a final newline inside the fence -> S1 fixture has none
- no fence / closed fence -> unchanged output (A1); covered by existing tests/ and features/test_T013 suites
- empty file -> not a fence case; unchanged
- concurrent writers -> out of scope: single-writer hook

## Files
budget: 30
- tools/wflib.py

## Reuse
- tools/wflib.py:43 `heading_mask()` fence scan + `FENCE` regex -> expose the EOF fence state from it (A3)
- tools/wflib.py:130 `append_section()` -> fix its missing-section branch
- features/test_T013_fenced_heading.py tmp-file fixture -> base tests on its pattern
- none else found (searched: fence, close fence, append_section, sections in tools/ and hooks/)

## Dependencies
none

## Scenarios
Scenario: S1 New section after an unclosed backtick fence
  Given a ticket whose body ends `## A\n```\nopen\n## Log\nold` (fence never closed, no final newline)
  When `append_section(path, "Log", "NEW")` runs
  Then `sections()` of the file has a `log` entry containing `NEW`, the `a` entry still contains `open` and `## Log` and `old`, and the file holds exactly one `## Log` line that is a heading per `heading_mask()`
  Fails if: `sections()` has no `log` key (heading written inside the fence), or `open`/`old` are lost

Scenario: S2 Longer and tilde fences get a matching close
  Given one ticket ending `## A\n````\nx\n```\n` (4-backtick fence, the 3-backtick line does not close it) and one ending `## A\n~~~\ny\n`
  When `append_section(path, "Log", "NEW")` runs on each
  Then `sections()` of each has `log` containing `NEW`, and `a` still contains `x` (resp. `y`)
  Fails if: either file's `sections()` lacks `log`, or a 3-backtick close is used for the 4-backtick fence

Scenario: S3 Second append finds the section
  Given the S1 ticket
  When `append_section(path, "Log", "one")` then `append_section(path, "Log", "two")` run
  Then the file has exactly one heading `## Log` per `heading_mask()`, and `sections()["log"]` contains `one` then `two`
  Fails if: `heading_mask()` marks zero or more than one `## Log` heading, or `sections()` lacks `log`, or either line is missing

## Base validation
TEST SHA: 6a6fc2c
TESTS: features/test_T025_append_section_fence.py
RESULT S1: fail   (base; expected: sections() has no log key. got: 'log' not found in {'a': ...})
RESULT S2: fail   (base; expected: sections() lacks log. got: 'log' not found in {'a': ...})
RESULT S3: fail   (base; expected: heading_mask() marks zero ## Log headings. got: 0 != 1)

## Build notes
Least sure about:
- tools/wflib.py:130 append_section: rstrip then fence close; closing run is the opener run verbatim.

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
GUARD: 0 fail, 0 warn
RUN test: pass (72 tests)
RUN lint: pass
RUN acceptance (features/, 115 tests): pass
typecheck/e2e: not in harness
SMOKE: not configured (exit 2)
checks (sast/boundaries/dupes/mutate): all empty, skipped
Security: no concrete issue in tools/wflib.py (fence run comes from the file itself, written back verbatim).
BREAKER: HELD 10, no BREAK lines

## Review
- tools/wflib.py:143 - closing run is the opener verbatim; `rstrip()` before it drops trailing blank lines inside the fence (pre-existing normalization, out of scope)
- tools/wflib.py:50 - `fence_scan` now backs `heading_mask`, which `sections()`, `rotate_verify` and the hooks use; output unchanged per full suites (72 + 115)

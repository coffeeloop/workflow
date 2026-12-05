---
id: T007
epic: E00
status: done
depends_on: []
ui: false
risk: [input]     # frontmatter status decides the design gate and which tickets lock tests
---
## Goal
Frontmatter values ignore a trailing `# comment`, as the shipped templates write them. A `docs/design.md` with
`status: approved     # draft | approved ...` passes the design gate; `risk: [input]  # ...` reads as `["input"]`.

## Out of scope
- Full YAML in frontmatter (quotes, multi-line values, nested maps).
- Changing the templates' comments.
- Callers that read frontmatter without `wf.read()`.

## Assumptions
- [x] A1 A comment starts at a `#` that begins the value or follows a space or tab, outside quotes (same rule as
      `wflib._strip_comment`, used for verify-harness.yaml). A `#` inside a word (`https://x/a#b`) is part of the value.
- [x] A2 A value that is only a comment (`ui:   # x`) reads as an empty string.
- [x] A3 `wf.set_field()` keeps a line's trailing comment: `status: draft     # c` -> `status: approved     # c`.
      Otherwise the first status change erases the template's guidance.
- [x] A4 Lines without a comment read exactly as today.

## Edge cases
- trailing comment on a scalar -> S1
- trailing comment after a list -> S2
- comment-only value -> S2
- `#` inside a value (URL anchor) -> S3
- set_field on a commented line -> S4
- `#` inside quotes -> covered by reusing `_strip_comment` (already handles quotes); no frontmatter uses quotes
- malformed frontmatter (no closing `---`) -> unchanged behavior, out of scope

## Files
Expected to change. Edits elsewhere are reported by the verifier.
budget: 60
- tools/wflib.py

## Reuse
- tools/wflib.py:256 `_strip_comment()` -> use for each frontmatter line in `read()` and to split value/comment in `set_field()`
- tools/wflib.py:25 `read()`, :52 `set_field()` -> change in place

## Dependencies
none

## Scenarios
Scenario: S1 Design gate accepts an approved design with a template comment
  Given docs/design.md frontmatter `status: approved     # draft | approved. /roadmap sets approved ...`
  When a tool call writes docs/backlog.md through the pre_tool hook
  Then the hook does not deny it for a missing design
  Fails if: the hook denies with "No approved design yet" because status reads as `approved     # ...`

Scenario: S2 List and comment-only values drop the comment
  Given a ticket with `risk: [input]     # parses shell commands` and `ui:   # true when ...`
  When wf.read() parses it
  Then risk is ["input"] and ui is ""
  Fails if: risk holds comment text (e.g. `input]     # parses ...`) or ui holds the comment

Scenario: S3 A hash inside a value is kept, the trailing comment is not
  Given frontmatter `mockup: https://claude.ai/artifact/abc#screen2   # list several as [url1, url2]`
  When wf.read() parses it
  Then mockup is `https://claude.ai/artifact/abc#screen2`
  Fails if: the value is cut at the anchor `#` or still holds the comment

Scenario: S4 set_field keeps the trailing comment
  Given a ticket line `status: draft     # draft | approved`
  When wf.set_field(path, "status", "approved") runs
  Then the line reads `status: approved     # draft | approved` and wf.read() returns status "approved"
  Fails if: the comment is dropped or the value read back is not exactly "approved"

## Base validation
TEST SHA: f82c8d4
TESTS: features/test_T007_frontmatter_comments.py
RESULT S1: fail   (base; expected: hook denies with "No approved design yet")
RESULT S2: fail   (base; expected: risk holds comment text)
RESULT S3: fail   (base; expected: value still holds the comment)
RESULT S4: fail   (base; expected: comment dropped)

## Build notes
Least sure about:
- tools/wflib.py:55 set_field re-appends the old trailing comment via _strip_comment on the whole line; check a key with a quoted value containing " #".

## Verify 2026-12-04
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
GUARD: 0 fail, 0 warn
CHANGED: tools/wflib.py
RUN test: pass   (71 tests, no error lines)
RUN lint: pass   (ruff: All checks passed)
ACCEPTANCE features/test_T007_frontmatter_comments.py: 4 tests OK (outside the `test` verb's discover path, run directly)
SMOKE: not configured (exit 2), fine
CHECKS: sast/boundaries/dupes/mutate all empty in harness, skipped
SECURITY (risk: input): diff is a 2-line change in read()/set_field(); no shell, eval, path or regex-injection (key is re.escape'd, value goes in via lambda so backslashes are not interpreted). No findings.
NOTE: _strip_comment treats a lone apostrophe (`title: it's x  # c`) as an open quote, so that comment would be kept. Out of scope (A1 reuses the quote rule; no frontmatter uses quotes).
BREAK apostrophe in value: `a: it's # c` keeps the comment (lone ' opens a quote in _strip_comment); set_field then drops the comment on rewrite -> T008
BREAK unbalanced quote with list: `a: [don't]  # c` keeps the comment inside the list item (same cause) -> T009

## Review
- tools/wflib.py:55 - set_field splits value/comment via _strip_comment; quoted values containing ` #` untested (builder's least sure)
- tools/wflib.py:25 - read() now drives the design gate and LOCKED status checks (risk: input); a lone `'` keeps the comment -> T008, T009
- features/test_T007_frontmatter_comments.py - acceptance tests sit outside the `test` verb's discover path (tests/); verifier ran them directly
- tools/gate.py:65 - wf.RES without MULTILINE only sees a leading RESULT line; Verify lines reordered so the gate reads all four -> T010

---
id: T007
epic: E00
status: verifying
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

---
id: T008
epic: E00
status: done
depends_on: []
ui: false
risk: [input]     # frontmatter and verify-harness.yaml parsing decide gates and locked tests
---
## Goal
A trailing `# comment` is stripped even when the value holds an apostrophe or other mid-word quote:
`a: it's # c` reads as `it's`, `a: [don't] # c` reads as `["don't"]`, and `set_field` keeps the comment.
Absorbs T009 (same cause in `wflib._strip_comment`).

## Out of scope
- Full YAML quoting (escapes like `''` or `\"`, multi-line strings).
- Removing quotes from quoted values (`a: 'x'` keeps reading as `'x'` in frontmatter, as today).

## Assumptions
- [x] A1 A quote opens a quoted span only at the start of a token: position 0 or right after whitespace, `[`, `{` or `,`.
      Anywhere else (`it's`, `don't`, `5"`) it is a literal character. This matches YAML: a scalar is quoted only
      when it begins with the quote.
- [x] A2 A token-start quote that never closes on the line (`a: 'abc # c`) is treated as literal, so the comment
      is still stripped. Today the rest of the line is kept.
- [x] A3 The fix lives in `_strip_comment`, so `read()`, `set_field()` and `parse_yaml()` (verify-harness.yaml)
      all get it.
- [x] A4 Properly quoted values keep a `#` inside the quotes: `a: "x # y" # c` reads as `"x # y"`, as today.
- [x] A5 T009's backlog row becomes `dropped` (merged into T008).

## Edge cases
- apostrophe in a scalar -> S1
- apostrophe inside a list item -> S2
- set_field on a line with an apostrophe and a comment -> S3
- unterminated token-start quote -> S4
- `#` inside a properly quoted value -> S4 (regression assertion; passes on base alone)
- apostrophe in verify-harness.yaml (parse_yaml) -> S5
- quote after `:` with no space (`a:'x'`) -> out of scope: `read()` passes only the value, and YAML needs the space
- double quote mid-word (`5" # c`) -> same rule as apostrophe, covered by A1; not a separate scenario
- comment text containing an apostrophe (`a: x # it's`) -> already works (the `#` is reached first); covered by S3's comment

## Files
Expected to change. Edits elsewhere are reported by the verifier.
budget: 60
- tools/wflib.py
- docs/backlog.md

## Reuse
- tools/wflib.py:300 `_strip_comment()` -> change in place (only quote-opening rule)
- tools/wflib.py:25 `read()`, :52 `set_field()`, :313 `parse_yaml()` -> callers, no change expected
- features/test_T007_frontmatter_comments.py -> pattern for tmp ticket fixtures

## Dependencies
none

## Scenarios
Scenario: S1 Apostrophe in a scalar value
  Given a ticket with frontmatter `note: it's fine   # c`
  When wf.read() parses it
  Then note is `it's fine`
  Fails if: note still holds `# c`

Scenario: S2 Apostrophe inside a list item
  Given a ticket with frontmatter `tags: [don't, ok]   # c`
  When wf.read() parses it
  Then tags is ["don't", "ok"]
  Fails if: the last item holds the comment (e.g. `ok]   # c`) or the value is not a list

Scenario: S3 set_field keeps the comment on a line with an apostrophe
  Given a ticket line `note: it's draft   # it's a hint`
  When wf.set_field(path, "note", "done") runs
  Then the line reads `note: done   # it's a hint` and wf.read() returns note "done"
  Fails if: the comment is dropped or the value read back is not exactly "done"

Scenario: S4 Unterminated opening quote still strips the comment; real quotes still protect a hash
  Given a ticket with frontmatter `note: 'abc   # c` and `quoted: "x # y"   # c`
  When wf.read() parses it
  Then note is `'abc` and quoted is `"x # y"`
  Fails if: note still holds `# c`, or quoted is cut at the inner `#` or still holds `# c`

Scenario: S5 Apostrophe in verify-harness.yaml
  Given YAML text `verbs:\n  test: echo it's   # c`
  When wf.parse_yaml() parses it
  Then verbs.test is `echo it's`
  Fails if: verbs.test still holds `# c`

## Base validation
TEST SHA: 9b7b907
TESTS: features/test_T008_apostrophe_in_value.py
RESULT S1: fail   (base; expected: note still holds `# c`)
RESULT S2: fail   (base; expected: last item holds `ok]   # c`)
RESULT S3: fail   (base; expected: comment dropped by set_field)
RESULT S4: fail   (base; expected: note still holds `# c`; quoted assertion not reached, passes on base alone)
RESULT S5: fail   (base; expected: verbs.test still holds `# c`)

## Build notes
Least sure about:
- tools/wflib.py:300 `_strip_comment`: lookahead `ch in line[i+1:]` treats any later same-char as closing; `a: 'x' y' # c` edge unhandled (out of scope).

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
GUARD: 0 fail, 1 warn
WARN 110 changed lines in non-test files, budget 60
CHANGED: tools/wflib.py
RUN test: pass
RUN lint: pass
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
checks: none configured (sast/boundaries/dupes/mutate empty)
security (risk: input): wflib.py _strip_comment diff reviewed; no concrete issue (pure string scan, no new sinks).
NOTE: features/ acceptance tests are not in the `test` verb (unittest discover tests); ran `unittest discover features` separately: 40 pass.
BREAK unterminated quote whose comment has a same-type quote: `'abc # it's` keeps the comment -> T021

## Review
- tools/wflib.py:306 - quote opens only if the same char appears later on the line; that scan includes comment text (T021)
- tools/wflib.py:300 - shared by read(), set_field(), parse_yaml(): verify-harness.yaml parsing changes too (risk: input)
- guard WARN 110 vs budget 60 - counts features/test_T008 as code; real change is 3 lines (T020)

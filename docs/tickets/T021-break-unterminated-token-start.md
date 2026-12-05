---
id: T021
epic: -
status: done
depends_on: []
ui: false
risk: [input]
---
## Goal
An unterminated token-start quote whose trailing comment contains the same quote character inside a word
(`note: 'abc   # it's`) still has its comment stripped: wf.read(), wf.parse_yaml() and wf.set_field() see
`'abc`, not `'abc   # it's` (T008 A2; tools/wflib.py:353 `ch in line[i+1:]` scans the comment too).

## Out of scope
- A comment holding a quote that looks like a real closer (followed by a space or line end, e.g. `"abc   # say "hi"`): ambiguous for an unterminated value, which is invalid YAML anyway.
- YAML `''` escapes inside single-quoted values, multi-line strings.

## Assumptions
- [x] A1 A quote closes a span only when followed by end of line, whitespace, or one of `,]}:` (mirrors the token-start rule for openers); a token-start quote opens a span only if such a closer exists later on the line. Quotes inside a word (`it's`) never close.
- [x] A2 Inside an open span, a same-type quote followed by a word character does not close it, so `'it's ok'   # c` still reads `it's ok` (already the result on base; covered by the full suite, no new scenario).
- [x] A3 Fix stays in `_strip_comment`; its three callers (read, set_field, parse_yaml) get it for free.

## Edge cases
- the backlog case in frontmatter -> S1
- same case in verify-harness.yaml (parse_yaml) -> S2
- set_field on such a line must keep the comment -> S3
- double-quote variant with an in-word quote in the comment -> S4
- real quoted value protecting `#` (`"x # y"   # c`) -> regression, covered by T008 S4 test
- quoted list items (`['a b', c]   # it's`) -> closer followed by `,`/`]` (A1); passes on base, covered by T008 S2 test
- closer-looking quote in the comment -> out of scope (ambiguous)
- empty value / no comment -> unchanged path, existing tests

## Files
budget: 40
- tools/wflib.py

## Reuse
- tools/wflib.py:348 `_strip_comment()` -> fix in place (callers: wflib.py:34 read, :91 set_field, :364 parse_yaml)
- features/test_T008_apostrophe_in_value.py -> pattern for the new acceptance test (temp ticket file + wf.read)

## Dependencies
none

## Scenarios
Scenario: S1 Unterminated single quote, apostrophe in the comment (frontmatter)
  Given a ticket with frontmatter `note: 'abc   # it's`
  When wf.read() parses it
  Then note is `'abc`
  Fails if: note still holds `# it's` (e.g. `'abc   # it's`)

Scenario: S2 Same case in verify-harness.yaml
  Given YAML text `verbs:\n  test: echo 'abc   # it's`
  When wf.parse_yaml() parses it
  Then verbs.test is `echo 'abc`
  Fails if: verbs.test still holds `# it's`

Scenario: S3 set_field keeps the comment
  Given a ticket line `note: 'abc   # it's a hint`
  When wf.set_field(path, "note", "done") runs
  Then the line reads `note: done   # it's a hint` and wf.read() returns note "done"
  Fails if: the comment is dropped (line reads `note: done`) or the value read back is not exactly "done"

Scenario: S4 Unterminated double quote, in-word double quote in the comment
  Given a ticket with frontmatter `note: "abc   # 5"x`
  When wf.read() parses it
  Then note is `"abc`
  Fails if: note still holds `# 5"x`

## Base validation
TEST SHA: 65eb8e1
TESTS: features/test_T021_unterminated_quote_comment.py
RESULT S1: fail   (base; expected: note still holds `# it's`)
RESULT S2: fail   (base; expected: verbs.test still holds `# it's`)
RESULT S3: fail   (base; expected: comment dropped, line reads `note: done`)
RESULT S4: fail   (base; expected: note still holds `# 5"x`)

## Build notes
Least sure about:
- tools/wflib.py:348 `_closes`/`_strip_comment`: closer rule now also applies inside an open span (`'a'b'` style edge cases).

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
GUARD: 0 fail, 1 warn
WARN .claude/github-project.json: not in ## Files
RUN test: pass
RUN lint: pass
(features: python3 -m unittest discover -s features -p "test_*.py": 106 tests OK)
SMOKE: not configured (exit 2 acceptable)
Checks: none configured (sast/boundaries/dupes/mutate empty)
Security (risk: input): tools/wflib.py:348-362 diff is pure string scanning, no eval/shell/path/regex backtracking; no issues.
BREAKER: HELD 14 probes, no BREAK

## Review
- tools/wflib.py:357 `_strip_comment` - in-span closer now also needs `_closes`; a quoted value like `'a'b'` keeps the span open past `a'b` (builder's least-sure spot; breaker probed in-word quotes, held)
- tools/wflib.py:359 opener scan `any(... range(i + 1, len(line)))` - O(n) per token-start quote; a 100k-char line ran fine in breaker probes
- .claude/github-project.json:217 - off-plan WARN: T051 board mapping written by render_status.py, bookkeeping only

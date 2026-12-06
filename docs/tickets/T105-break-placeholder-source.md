---
id: T105
epic: E00
status: done
depends_on: [T104]
ui: false
risk: [input]
---
## Goal
`tools/backlog.py add` refuses a `BREAK` whose `via <category>` source is a placeholder (`-`, `->`, `?`, `|`, `...`)
instead of a concrete caller/command/file (0006 D2, T104 D1). A source counts only when its first token has a letter
or digit. Breaker finding from T104.

## Out of scope
- Quoted example lines inside a finding (the STATUS note's second T104 break): a quoted `via <category> <name>` still
  names a concrete source; judging intent is not a tool check.
- T106 (`via` in the expected/actual half): accepted by design per T104 A2.
- REASON wording, breaker.md, build skill: unchanged (T104 S2-S4 stay the regression check).

## Design input
DESIGN INPUT: D1 asked
- D1 What must the source's first token contain to count as a concrete caller/command/file?: at least one letter or digit; `tools/ship.py`, `/ship`, `` `x.py` ``, `T104` pass; `-`, `->`, `?`, `|`, `...` are refused. The `via <category> <source>` form stays (a `|` separator was considered and dropped: backlog cells escape `|`, and it would not fix the placeholder) (user 2026-12-06)

## Assumptions
- [x] A1 The source's first token is the run of non-whitespace characters right after `via <category>` + whitespace. It is accepted when that token contains at least one Unicode letter or digit (`[^\W_]`); a `:` inside or after it is fine (`tools/ship.py:12:`). `_` alone does not count.
- [x] A2 Only the first token is judged: `via builder -> y` is refused even though `y` follows (the row's own example); the source must come first.
- [x] A3 Refusal is the existing T104 path: the same one `REASON` line (VIA_REASON unchanged), exit 1, docs/backlog.md byte-identical.
- [x] A4 As in T104 A2, any qualifying `via` occurrence in the line accepts it; a line with one placeholder `via` and one concrete `via` is accepted (no real input produces that; not tested).
- [x] A5 The `backlog.py` module docstring line about the BREAK gate says the source must contain a letter or digit; no other docs change.

## Edge cases
- placeholder sources `-`, `->`, `?`, `|`, `...` -> S1
- placeholder glued to the colon (`-:`) -> S1
- placeholder followed by a real word (`-> y`) -> S1 (A2)
- concrete sources starting with a symbol (`/ship`, backtick path, `./tools/x.py`) -> S1
- source with `:line` suffix -> S1
- `_`-only token -> covered by A1 rule, not tested separately (no real breaker output)
- non-BREAK text, `--source` rows, bare/unknown category -> out of scope: unchanged, T104 tests and tests/test_backlog.py
- unicode letters in source -> accepted by A1; trusted input per 0006 D1, not hardened

## Files
budget: 60
- tools/backlog.py

## Reuse
- tools/backlog.py:31 `VIA` regex + :153 refusal path -> tighten the regex's source part, keep the path
- none found for another source-name validator (searched: VIA, via, BREAK, source in tools/)

## Dependencies
none

## Scenarios
Scenario: S1 BREAK with a placeholder source is refused, a concrete source still accepted
  Given a repo with a backlog table and a ticket T009
  When `backlog.py add <ticket> "<line>"` runs with each of: `BREAK x via builder -> y: a -> b vs c`, `BREAK x via real caller - : a -> b vs c`, `BREAK x via user command ? : a -> b vs c`, `BREAK x via GitHub edit | body: a -> b vs c`, `BREAK x via builder ...: a -> b vs c`, `BREAK x via real caller -: a -> b vs c`
  Then each prints one `REASON` line mentioning `via`, exits 1, and docs/backlog.md is byte-identical
  And `backlog.py add` with each of: `BREAK c1 via user command /ship: a -> b vs c`, `` BREAK c2 via builder `features/test_x.py`: a -> b vs c ``, `BREAK c3 via builder ./tools/x.py: a -> b vs c`, `BREAK c4 via real caller tools/ship.py:12: a -> b vs c`, `BREAK c5 via GitHub edit T104 body: a -> b vs c` prints `BACKLOG T<nnn>: <full line>`, exits 0, and adds one row whose goal holds the full line
  Fails if: any placeholder line adds a row, exits 0, or changes docs/backlog.md; or a concrete-source line is refused or its row loses the `via` text

## Base validation
TEST SHA: fef7e30d84e6869eb31d55a46e43e400e1a52e27
TESTS: features/test_T105_break_placeholder_source.py
RESULT S1: fail   (base; expected: any placeholder line adds a row, exits 0, or changes docs/backlog.md; 6 of 6 placeholder subtests fail with "0 != 1", the 5 concrete subtests pass)

## Build notes
Least sure about:
- tools/backlog.py:31 `\S*[^\W_]` also accepts a first token like `-x` or `->y` (has a letter); matches A1.

## Verify 2026-12-06
RESULT S1: pass
GUARD: 0 fail, 0 warn
CHANGED: tools/backlog.py
RUN test: pass (72 tests OK)
RUN lint: pass
typecheck, e2e: no verb configured
SMOKE: not configured (exit 2 acceptable)
checks.sast/boundaries/dupes/mutate: all empty, skipped
Security (risk: input): VIA regex `\S*[^\W_]` at tools/backlog.py:31 is token-bounded (no whitespace crossing), worst-case backtracking quadratic on a single long symbol token; trusted input per 0006 D1. NOTE only, no issue.
BREAK literal template placeholder as source via builder agents/breaker.md:14 (`<source>`, `<src>`, `[source]`, `N/A`, `none`, `TBD` accepted under the D1 letter-or-digit rule) -> T107

## Review
- tools/backlog.py:31 - VIA source part now `\S*[^\W_]`: first token needs a letter/digit; `-x`, `->y`, `<source>` still pass (D1 rule; T107 tracks placeholder words)
- tools/backlog.py:153 - refusal path unchanged; T104 S2 and tests/test_backlog.py stay green as regression
- tools/backlog.py:8 - docstring states the letter-or-digit rule; no other docs changed (A5)

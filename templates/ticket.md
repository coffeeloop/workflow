---
id: T000
epic: E00
status: draft
depends_on: []
ui: false         # true when a scenario changes what the user sees: name its SC<n> screens (docs/design.md) in Goal; /build shows you a screenshot before merge
risk: []          # any of: auth, input, io, serialization, crypto, migration. Non-empty -> security checklist in /build
---
## Goal
1-3 lines: the outcome, from the user's or caller's side.

## Out of scope
- 

## Design input
<!-- The user's answers, never self-resolved. First line: `DESIGN INPUT: D1, D2 asked` or `DESIGN INPUT: none (<reason>)`.
     Then one item per answer: `- D1 <question>: <answer> (user YYYY-MM-DD)`. `ready` is refused (harness `design_input: required`) without a valid section. -->
DESIGN INPUT: none (<reason>)

## Assumptions
Every gap you filled. Tick each box yourself once resolved; `ready` is refused while any `- [ ]` remains.
- [ ] A1 

## Edge cases
Each one becomes a scenario or is ruled out with a reason.
- empty input -> S3
- concurrent edit -> out of scope: single-user app

## Files
Expected to change. Edits elsewhere are reported by the verifier.
budget: 400
- src/...

## Reuse
Existing code checked before writing new code (from the explore agent). /build uses it or says why not.
- src/util/dates.py:12 `parse_iso()` -> use
- none found (searched: <terms>)

## Dependencies
none
<!-- or: - <pkg>: <why existing deps don't cover it>. The install hook refuses packages not listed here. -->

## Scenarios
Scenario: S1 <title>
  Given ...
  When ...
  Then ...      (observable behavior, never implementation)
  Fails if: <the exact wrong behavior the test must catch>

<!-- Appended by later phases; do not write these in /ticket:
  Base validation : TEST SHA, TESTS, RESULT lines        (base-validator)
  Build notes     : least sure about, off-plan edits     (builder agent)
  Verify <date>   : RESULT lines, guard, checks, security, BREAK -> T<nnn> (verifier + breaker agents)
  Review          : risk-ranked file:line list, PR body  (/build, on pass)
  Blocked         : fingerprint lines + summary          (loop-detect hook)
-->

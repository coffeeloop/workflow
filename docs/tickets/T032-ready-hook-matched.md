---
id: T032
epic: -
status: done
depends_on: []
ui: false
risk: [input]
---
## Goal
The ready check in `hooks/post_tool.py` `track_ticket` (and the shared parsers in `tools/wflib.py`) reads tickets the way authors write them: only a line-start `- [ ]` is an unticked assumption, a `Scenario Outline:` line is not a scenario, a bulleted `- RESULT S1: fail` counts, and only an exact `pass`/`fail`/`not run` value counts as that value. Absorbs T034-T036.

## Out of scope
- Supporting Gherkin outlines as scenarios (examples tables, ids on outlines).
- Changing the ticket template or how base-validator writes RESULT lines.
- Checkbox syntax other than `- [ ]` / `* [ ]` (e.g. numbered lists).

## Assumptions
- [x] A1 An unticked assumption is a line whose first non-space characters are `- [ ]` or `* [ ]`; indented sub-bullets count. A `- [ ]` anywhere else on a line (quoted in backticks, mid-sentence) does not.
- [x] A2 `Scenario Outline: ...` (any case of "Outline") is ignored entirely by `SC`, so it affects both `base_not_failing` and `parse()`; the workflow never writes outlines, so nothing loses an id.
- [x] A3 A RESULT line may start with a `- ` or `* ` bullet (after optional indentation); this applies to `base_not_failing` and `parse()` since both use `RES`.
- [x] A4 "Exact value" means the value is a whole word/phrase: `fail`, `pass` or `not run` followed by end of line, whitespace, or punctuation other than a word character or `-` (so `fail   (base; ...)`, ``fail` ``, `fail.` count; `failed to run`, `fail-ish`, `passing`, `not running` do not). Case-insensitive, as today.
- [x] A5 A RESULT line whose value is not exact is treated as having no RESULT for that scenario (a mismatch -> reset), matching how a missing RESULT is handled now.
- [x] A6 The reset message wording is unchanged; tests assert status and the named scenario ids, not prose.

## Edge cases
- ticked assumption quoting literal `` `- [ ]` `` -> S1
- indented unticked `  - [ ]` sub-bullet -> S1 (still resets)
- `Scenario Outline:` line among real scenarios -> S2
- bulleted `- RESULT` line -> S3
- `failed to run` / prefix match -> S4
- trailing annotation `fail   (base; ...)` or backtick after value -> S4 (still a fail)
- empty ## Assumptions -> out of scope: already no problem today, unchanged
- `- [ ]` inside a fenced code block in ## Assumptions -> out of scope: no ticket does this; line-start rule would still flag it, which is the safe side
- concurrent edits -> out of scope: hook runs per tool call on one file

## Files
budget: 60
- tools/wflib.py
- hooks/post_tool.py

## Reuse
- tools/wflib.py:16 `SC`, tools/wflib.py:17 `RES` -> tighten in place; every caller (`base_not_failing`, `parse`) benefits
- tools/wflib.py:68 `sections()` -> use for ## Assumptions text
- tools/wflib.py:86 `base_not_failing()` -> use unchanged once regexes are fixed
- hooks/post_tool.py:109 substring check -> replace with a line-start regex (`re.search(r"^\s*[-*] \[ \]", ..., re.M)`)

## Dependencies
none

## Scenarios
Scenario: S1 Ready check only flags line-start unticked assumptions
  Given a ticket set to `status: ready` with valid base validation (TEST SHA, TESTS, every scenario `RESULT S<n>: fail`) whose ## Assumptions has only ticked items, one of which reads "- [x] A1 the literal `- [ ]` is quoted here"
  When the post-tool hook runs on an edit of that ticket
  Then the ticket stays `status: ready` and the hook does not block
  And the same ticket with an extra indented line "  - [ ] A2 open" is reset to draft with "unticked" in the message
  Fails if: the quoted `- [ ]` resets the ticket to draft

Scenario: S2 Scenario Outline lines are not scenarios
  Given a ready ticket whose ## Scenarios has `Scenario: S1 real` and `Scenario Outline: foo`, and base validation has `RESULT S1: fail`
  When the post-tool hook runs on it, and `wflib.parse()` reads it
  Then the ticket stays ready and parse() lists only S1 (no "Outline" id)
  Fails if: "Outline" is reported as a scenario not failing on base, or appears in parse()'s scenarios

Scenario: S3 Bulleted RESULT lines count
  Given a ready ticket whose base validation reads `- RESULT S1: fail`
  When the post-tool hook runs on it, and `wflib.parse()` reads it
  Then the ticket stays ready and parse() reports S1 as `fail`
  Fails if: S1 is reported as having no failing RESULT (ticket reset) or parse() reports S1 as `not run`

Scenario: S4 Only an exact RESULT value counts
  Given a ready ticket with scenarios S1 and S2 whose base validation reads `RESULT S1: fail   (base; expected X)` and `RESULT S2: failed to run`
  When the post-tool hook runs on it
  Then the ticket is reset to draft and the message names S2 but not S1
  And `wflib.base_not_failing()` on the same body returns exactly ["S2"]
  Fails if: S2 counts as `fail` (ticket stays ready), or S1's annotated fail stops counting

## Base validation
TEST SHA: 01a96b1
TESTS: features/test_T032_ready_hook_matched.py
RESULT S1: fail   (base; quoted `- [ ]` resets the ticket to draft)
RESULT S2: fail   (base; "Outline" reported as scenario not failing and listed by parse())
RESULT S3: fail   (base; bulleted RESULT ignored: ticket reset, parse() reports not run)
RESULT S4: fail   (base; "failed to run" counts as fail, ticket stays ready)

## Build notes
Least sure about:
- tools/wflib.py:16 negative lookahead `(?!(?i:outline)\b)` would also skip a scenario with id "Outline"; acceptable.
- tools/wflib.py:17 RES `(?![\w-])` suffix rule per A4.

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
GUARD: 0 fail, 0 warn
CHANGED: hooks/post_tool.py tools/wflib.py
RUN test: pass
RUN lint: pass
(features/ acceptance: python3 -m unittest discover -s features -p "test_*.py": Ran 142 tests, OK)
RUN typecheck/e2e: no verb configured
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
Checks (sast/boundaries/dupes/mutate): all empty in harness, skipped
Security (risk: input): regex-only change, no checklist item hit

## Review
- tools/wflib.py:17 - `RES` is shared by `parse()` and `base_not_failing()`; the `(?![\w-])` suffix now rejects any RESULT value with a word/dash suffix (e.g. `failed`), which also changes board counts for old tickets written that way.
- tools/wflib.py:16 - `SC` lookahead drops any scenario whose id is literally `Outline` (breaker: OUT, no real ids look like this).
- hooks/post_tool.py:109 - `-  [ ]` (extra spaces), tab, or `+ [ ]` checkboxes are not flagged (unchanged from before; out of scope per A1).

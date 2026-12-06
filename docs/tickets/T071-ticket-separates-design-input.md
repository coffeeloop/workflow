---
id: T071
epic: -
status: draft
depends_on: []
ui: false
risk: [input]
---
## Goal
/ticket separates design input from assumptions. Design input is anything the goal names but doesn't define, or any choice between valid behaviours the repo doesn't settle. It goes to the user one question at a time and is recorded in a new `## Design input` section, each answer marked `(user <date>)`. Assumptions stay self-ticked (T030). The ready hook refuses `status: ready` without a valid `## Design input` when the harness sets `design_input: required`. Cause: T066's P0-P3 rubric was self-resolved as an assumption (user feedback 2026-12-05).

## Out of scope
- /roadmap or /design interviews (only /ticket's step 1).
- Back-filling `## Design input` into the 39 done tickets; they get it only when revised and set ready again.
- Checking that a recorded answer is sensible, or that a date is a real calendar date.
- The done gate (only the move to `ready` is checked).

## Design input
DESIGN INPUT: D1, D2, D3 asked
- D1 What counts as a valid section: content-checked. A `DESIGN INPUT: none (<reason>)` line, or one or more items each marked `(user YYYY-MM-DD)`; an empty heading does not pass. (user 2026-12-05)
- D2 Old tickets revised and set ready again: required like any other ticket, no grandfathering by date. (user 2026-12-05)
- D3 When the hook enforces it: harness opt-in `design_input: required` in verify-harness.yaml, on in the plugin template and in this repo; repos and fixtures without the key behave as today (keeps locked T032/T052 tests green). (user 2026-12-05)

## Assumptions
- [x] A1 Section format: one line `DESIGN INPUT: <items asked>` or `DESIGN INPUT: none (<reason>)`, then items as `- D<n> <question>: <answer> (user YYYY-MM-DD)`. An item is any line starting `- ` or `* ` in the section, outside fences and HTML comments (same masking `wf.sections` already uses for headings).
- [x] A2 Valid when the harness requires it: the section exists and either (a) it has a `DESIGN INPUT: none (<non-blank reason>)` line and no items, or (b) it has at least one item and every item contains `(user \d{4}-\d\d-\d\d)`. Anything else (missing, empty, `none` with empty or no reason, `none` plus items, an item without the marker) is a problem.
- [x] A3 Enforced only when `wf.harness(root).get("design_input") == "required"` (merged with .local.yaml like every other key). Any other value or no key: no check.
- [x] A4 A design-input problem is reported in the existing reset message as `## Design input ...` and its tail says to ask the user (one question at a time). Assumption-only problems keep today's "fix these yourself" tail (T030 S1 holds). With both kinds, the ask-the-user tail wins.
- [x] A5 The template puts `## Design input` before `## Assumptions`, with the format line and a comment saying it holds the user's answers, never self-resolved.
- [x] A6 Skill step 1 ends with the `DESIGN INPUT:` line, names the categories (rubric, thresholds, priority/severity rules, policy, user-facing wording, automatic vs asks, any choice between valid behaviours the repo doesn't settle) and the rule of thumb (two reasonable people could choose differently and the repo can't break the tie). Assumptions stay "resolve each yourself"; headless turns each design-input question into `[CLARIFICATION NEEDED]`, never self-resolved.
- [x] A7 Decision 0005 records the split and amends 0003's scope; README's ticket-section list and its statuses mention `## Design input`.
- [x] A8 `## Design input` is a heading the `sections()` parser already handles (name lowercased, trailing date stripped), so `## Design input 2026-12-05` also counts.

## Edge cases
- section missing (harness requires) -> S1
- heading present but empty -> S2
- `DESIGN INPUT: none ()` / `none` with no reason -> S2
- an item without `(user YYYY-MM-DD)` (e.g. an open `[CLARIFICATION NEEDED]` item) -> S2
- `none` line plus items -> S2
- valid none-with-reason, or all items marked -> S3
- no harness key / harness absent -> S4 (stays as today)
- marker inside an HTML comment or fence only -> S2 (masked, does not count)
- malformed date like `(user 2026-12)` -> S2; calendar validity -> out of scope
- concurrent edits -> out of scope: hook runs per edit on one file

## Files
budget: 350
hooks/post_tool.py
tools/wflib.py
templates/ticket.md
templates/.claude/verify-harness.yaml
.claude/verify-harness.yaml
skills/ticket/SKILL.md
docs/decisions/0005-design-input.md
README.md

## Reuse
- tools/wflib.py:68 `sections()` -> read the section by name
- tools/wflib.py:45 `heading_mask()` / :50 `fence_scan()` -> mask fences/comments when picking item lines
- tools/wflib.py:410 `harness()` -> read `design_input`
- hooks/post_tool.py:105-129 ready gate `problems` list + `set_field(..., "draft")` + `block()` -> append design-input problems there
- features/test_T030_auto_approve.py / test_T032 fixture pattern (temp git repo, run hook with Edit input) -> same for the tests

## Dependencies
none

## Scenarios
Scenario: S1 missing section is refused when the harness requires it
  Given a repo whose .claude/verify-harness.yaml has `design_input: required`
  And a ticket set to `status: ready` with ticked assumptions, TEST SHA/TESTS and every RESULT fail, but no `## Design input`
  When the post-tool hook runs on the edit
  Then the ticket is reset to `status: draft` and the hook blocks with a reason naming `## Design input` and telling Claude to ask the user
  Fails if: the ticket stays ready, or the reason doesn't mention Design input or asking the user

Scenario: S2 invalid section content is refused
  Given the same required harness
  When a ready ticket's `## Design input` is: empty; `DESIGN INPUT: none ()`; `DESIGN INPUT: none` with no reason; an item without `(user YYYY-MM-DD)`; `none (r)` plus an item; an item marked `(user 2026-12)`; or a marker only inside an HTML comment
  Then each is reset to draft with a block naming `## Design input`
  Fails if: any of these variants stays ready

Scenario: S3 valid section passes
  Given the same required harness
  When a ready ticket's `## Design input` is `DESIGN INPUT: none (no undefined terms)`, or `DESIGN INPUT: D1, D2 asked` with two items each marked `(user 2026-12-05)`, or the heading carries a date (`## Design input 2026-12-05`)
  Then the hook does not block and the ticket stays ready
  Fails if: a valid section is reset to draft

Scenario: S4 no opt-in, no check
  Given a repo with no harness file, and another whose harness has `design_input: optional`
  When a ready ticket without `## Design input` (otherwise valid) is edited
  Then the hook does not block and the ticket stays ready
  Fails if: the ticket is reset because of Design input

Scenario: S5 assumption-only problems still don't ask the user
  Given the required harness and a ticket with a valid `## Design input` but an unticked `- [ ]` assumption
  When the hook runs
  Then it resets to draft with a reason that says to tick the assumption and does not say "ask the user"
  Fails if: the reason asks the user, or mentions Design input

Scenario: S6 templates and this repo opt in
  Given the plugin templates and this repo
  Then templates/ticket.md has a `## Design input` heading before `## Assumptions` with a `DESIGN INPUT:` line, and both templates/.claude/verify-harness.yaml and .claude/verify-harness.yaml parse (via wflib.harness) to `design_input: required`
  Fails if: the heading is missing or after Assumptions, or either harness doesn't require it

Scenario: S7 /ticket skill asks design input, self-ticks assumptions
  Given skills/ticket/SKILL.md
  Then step 1 says it ends with `DESIGN INPUT: <items asked>` or `DESIGN INPUT: none (<reason>)`, names rubric, thresholds, policy, user-facing wording and automatic vs asks as design input, gives the "two reasonable people" rule, says to ask one question at a time and record each answer `(user <date>)` in `## Design input`; assumptions are still resolved and ticked by Claude; the Headless paragraph says design input becomes `[CLARIFICATION NEEDED]` and is never self-resolved
  Fails if: any of these statements is absent, or the skill says to put assumptions to the user

## Base validation
TEST SHA: e548b2e
TESTS: features/test_T071_design_input.py
RESULT S1: fail   (base; expected: ticket stays ready, reason lacks Design input / ask the user)
RESULT S2: fail   (base; expected: invalid variants stay ready)
RESULT S3: pass   (base; guard scenario: valid sections already pass, regression guard only)
RESULT S4: pass   (base; guard scenario: no opt-in already means no check)
RESULT S5: pass   (base; guard scenario: assumption-only reset already omits ask-the-user)
RESULT S6: fail   (base; expected: heading missing, harness lacks design_input: required)
RESULT S7: fail   (base; expected: skill lacks the design-input statements)

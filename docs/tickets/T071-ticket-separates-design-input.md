---
id: T071
epic: -
status: done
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
- valid none-with-reason, or all items marked -> S2
- no harness key / harness absent -> S1 (stays as today)
- marker inside an HTML comment or fence only -> S2 (masked, does not count)
- malformed date like `(user 2026-12)` -> S2; calendar validity -> out of scope
- design-input and assumption problems together -> S3 (ask-the-user tail wins)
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
Scenario: S1 missing section is refused only when the harness opts in
  Given a repo whose .claude/verify-harness.yaml has `design_input: required`
  And a ticket set to `status: ready` with ticked assumptions, TEST SHA/TESTS and every RESULT fail, but no `## Design input`
  When the post-tool hook runs on the edit
  Then the ticket is reset to `status: draft` and the hook blocks with a reason naming `## Design input` and telling Claude to ask the user
  And the same ticket in a repo with no harness, or with `design_input: optional`, stays ready
  Fails if: the ticket stays ready under `required`, the reason doesn't mention Design input or asking the user, or a repo without the opt-in resets it

Scenario: S2 section content is checked
  Given the same required harness
  When a ready ticket's `## Design input` is: empty; `DESIGN INPUT: none ()`; `DESIGN INPUT: none` with no reason; an item without `(user YYYY-MM-DD)`; `none (r)` plus an item; an item marked `(user 2026-12)`; or a marker only inside an HTML comment or a fence
  Then each is reset to draft with a block naming `## Design input`
  And `DESIGN INPUT: none (no undefined terms)`, two items each marked `(user 2026-12-05)`, and a dated heading `## Design input 2026-12-05` all stay ready
  Fails if: any invalid variant stays ready, or a valid one is reset

Scenario: S3 who fixes it: the user for design input, Claude for assumptions
  Given the required harness
  When a ready ticket has no `## Design input` and an unticked `- [ ]` assumption
  Then the reason names `## Design input` and says to ask the user
  And when the section is valid and only an assumption is unticked, the reason says to tick it, and doesn't say "ask the user" or mention Design input
  Fails if: a design-input problem doesn't ask the user, or an assumption-only problem does

Scenario: S4 templates and this repo opt in
  Given the plugin templates and this repo
  Then templates/ticket.md has a `## Design input` heading before `## Assumptions` with a `DESIGN INPUT:` line, and both templates/.claude/verify-harness.yaml and .claude/verify-harness.yaml parse (via wflib.harness) to `design_input: required`
  Fails if: the heading is missing or after Assumptions, or either harness doesn't require it

Scenario: S5 /ticket skill asks design input, self-ticks assumptions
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
Re-validated after review: the three guard scenarios that passed on base (old S3-S5) were folded into scenarios that fail on base, renumbered S1-S5.
TEST SHA: 9c2f85f
TESTS: features/test_T071_design_input.py
RESULT S1: fail   (base; missing section under required stays ready; no-opt-in checks pass)
RESULT S2: fail   (base; all 8 invalid variants stay ready; valid variants pass)
RESULT S3: fail   (base; design-input + assumption problem: reason lacks ## Design input / ask the user)
RESULT S4: fail   (base; template heading missing, harnesses lack design_input: required)
RESULT S5: fail   (base; skill lacks DESIGN INPUT line, two reasonable people, headless design input)

## Build notes
Least sure about:
- tools/wflib.py design_input_problem: comment/fence masking and the `none (reason)` regex.
- hooks/post_tool.py ready gate: tail precedence (design input over base mismatch).
Off-plan edits: none

## Verify 2026-12-05
GUARD: 0 fail, 0 warn
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RUN test: pass (tests/, 72 tests; log .claude/workflow-state/logs/T071-test.log)
RUN lint: pass (log .claude/workflow-state/logs/T071-lint.log)
features: python3 -m unittest discover -s features: 222 tests OK
ruff (features/ tools/ hooks/): All checks passed!
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
checks.*: all empty, none run
SECURITY (risk: input): no concrete issue in hooks/post_tool.py or tools/wflib.py; regexes linear, input is local ticket text.
BREAK fenced none line: only DESIGN INPUT: none (reason) inside a fence is accepted (none regex not fence-masked) -> T072
BREAK none word boundary: DESIGN INPUT: none-ish (x) accepted (none\b) -> T073

## Review
- tools/wflib.py:97 - none regex runs on the comment-stripped section, not fence-masked; `none\b` also accepts `none-ish` (BREAK -> T072, T073)
- tools/wflib.py:87 - hand-rolled fence loop next to the existing fence_scan(); a fence-parsing fix must touch both
- hooks/post_tool.py:132 - design-input tail now wins over the base-mismatch tail; that order is untested when both happen
- hooks/post_tool.py:112 - enforcement is opt-in per harness: repos without `design_input: required` (existing installs) get no check until they add the key
- .claude/verify-harness.yaml - turns the check on here: any done ticket revised and set ready must add ## Design input (D2)

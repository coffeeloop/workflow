# 0002 Single verify gate, no reviewer fan-out
Date: 2026-12-04. Status: accepted (user). Supersedes 0001 D1. Input to /roadmap.

## Why
T003 (D1 "review converges") stalled after 2 fix rounds and 3 review rounds: every breaker round found a new
non-regression edge case in the code written to make review converge. The reviewer fan-out (breaker +
quality-reviewer + finding-validator, merged by a reply-line protocol of ~10 line types) is the complexity that
keeps growing. User's assessment: the workflow worked before the fan-out was added.

## Flow
```mermaid
flowchart LR
    design("/design") --> roadmap("/roadmap · opus") --> ticket("/ticket · opus") --> build("/build · sonnet")
    build --> verify("/verify · sonnet") --> ship("/ship · sonnet")
    verify -->|fail x3| build
```
- /ticket: understand the plan's goals (interview if unclear); explore for reuse (haiku); establish the current
  baseline; write scope boundaries; write tests (fail on base).
- /verify: ticket tests, lint, breaker tests, regression tests, security review, token/usage summary.
- /ship: PR, handle GitHub errors / GitHub steps, append to a changelog.

## Decisions
- V1 One verify stage, one verdict. /verify fails only on hard checks:
  ticket tests fail; lint fails; the existing test suite fails (regression = the repo's own tests, not probes run on
  main); the security review finds an issue on a `risk:` ticket.
- V2 Breaker is advisory. Its findings never fail /verify; a tool writes them as backlog rows `(from T<id>)` and/or
  PR notes. No validation step, no merge of reviewer replies.
- V3 Remove the quality-reviewer and finding-validator agents and the review fan-out plumbing (`reviews.py select`/
  merge protocol). Rules that matter become lint/tool checks (0001: enforce, don't instruct).
- V4 Fail loop is capped at 3 rounds, then stop for the user. Unclear ticket -> `[CLARIFICATION NEEDED]` back to
  /ticket (unchanged).
- V5 /ship appends a changelog entry. /wrap still writes the resume note.

## Consequences
- T003 (branch `feat/T003-review-converges`) is not shipped: its main-worktree probe re-run, REGRESSION/UNREPRODUCED/
  rerun lines and reviewer merge are unnecessary under V1-V2. Worth keeping: the finding-validator removal and a
  findings -> backlog-row writer. /roadmap decides whether to salvage from that branch or rewrite.
- 0001 D2 (post-hoc test lock, remove the Bash parser -> T004), D4, D5 stand.

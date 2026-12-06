# 0005 Design input is separate from assumptions
status: accepted (user, 2026-12-05)

## Context
0003 let Claude tick its own assumptions. T066's P0-P3 rubric was self-resolved that way, but it was a design choice the user should make.

## Decision
/ticket splits gaps in two. Assumptions (gaps the repo can settle) stay self-ticked. Design input (anything the goal names but doesn't define, or a choice between valid behaviours the repo doesn't settle) goes to the user one question at a time and is recorded in `## Design input`, each answer marked `(user <date>)`, or `DESIGN INPUT: none (<reason>)`. When the harness sets `design_input: required`, the ready hook refuses a missing or invalid section. Headless runs turn each question into `[CLARIFICATION NEEDED]`.

## Consequences
Amends 0003: self-approval covers assumptions only, not design input. Done tickets are not back-filled; revised ones need the section when set ready again.

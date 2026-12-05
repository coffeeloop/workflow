---
id: T030
epic: E00
status: done
depends_on: []
ui: false
risk: []
---
## Goal
/ticket no longer asks the user to approve assumptions or tests. Claude ticks its own assumptions; once base validation
shows every scenario failing on base, the ticket goes `ready` and /build starts with no question. Only
[CLARIFICATION NEEDED], [BLOCKED] or a base-validation mismatch stop for the user, and the ready hook enforces the
mismatch stop.

## Out of scope
- Removing `## Assumptions` or its checkboxes: they stay as Claude's own checklist and the hook still refuses `- [ ]`.
- Checking that a RESULT's reason text matches its `Fails if:` (prose match; the base-validator and /ticket review own it).
- The user's private ~/.claude/CLAUDE.md (outside the repo; the user syncs it).
- Updating the workflow-map artifact (done after ship, per memory).

## Assumptions
- [x] A1 The unticked-box ready check stays; only its message changes: it tells Claude to resolve and tick each assumption itself, never to ask the user.
- [x] A2 "Base validation shows every test failing" is enforced by the ready hook: every scenario id in `## Scenarios` needs a `RESULT S<n>: fail` line in `## Base validation`; the last RESULT line per id wins (revisions append new pairs).
- [x] A3 A scenario whose last base RESULT is `pass` or `not run`, or that has no RESULT line, is a mismatch: the hook resets to draft and its message says to stop and ask the user. This is the one hook-detected stop.
- [x] A4 `NOT RUN (dry run)` tickets skip the RESULT check, as they already skip TEST SHA/TESTS.
- [x] A5 With `auto_ship`, running `/ticket` is the approval to merge (replaces "approving a ticket"); README, CLAUDE.md, ticket/build/ship skills and templates/ticket.md say so.
- [x] A6 Decision record `docs/decisions/0003-auto-approve-assumptions.md` (status accepted, user 2026-12-05) explains why; no scenario tests it.

## Edge cases
- unticked assumption -> S1
- base RESULT `pass` (test passed on base) -> S2
- revision: older pair `fail`, newer pair `pass` -> S2 (last RESULT wins)
- scenario with no RESULT line, or `not run` -> S3
- dry run (`NOT RUN`) -> out of acceptance tests: passes on base by construction; builder adds a unit test in tests/test_hooks.py
- ticket with zero scenarios -> out of scope: nothing to check; other ready checks still apply
- happy path (all ticked, all `fail`) stays ready -> covered by tests/test_hooks.py `test_ready_ok_and_session_mapped`, whose fixture the builder extends with `RESULT S1: fail`
- prose still asking for approval -> S4

## Files
budget: 150
- hooks/post_tool.py (track_ticket: RESULT check, messages)
- tools/wflib.py (helper: last base RESULT per scenario, if needed)
- tests/test_hooks.py (fixture RESULT line, dry-run test)
- skills/ticket/SKILL.md, skills/build/SKILL.md, skills/ship/SKILL.md
- templates/ticket.md, README.md, CLAUDE.md
- docs/decisions/0003-auto-approve-assumptions.md

## Reuse
- tools/wflib.py:17 `RES` regex (RESULT lines) and :62 `sections()` -> use for the Base validation section
- tools/wflib.py:16 `SC` regex -> scenario ids
- tools/wflib.py:141 `parse()` keeps the last RESULT per id across the whole body -> pattern to copy, scoped to `## Base validation`
- hooks/post_tool.py:102 `problems` list + reset/block -> extend, don't add a second path

## Dependencies
none

## Scenarios
Scenario: S1 Unticked assumption resets without asking the user
  Given a ticket set to `status: ready` with `- [ ] A1 ...` in `## Assumptions`, a TEST SHA, TESTS and `RESULT S1: fail`
  When the post_tool hook runs on its edit
  Then the ticket is back to `status: draft`, the hook blocks, and its message tells Claude to tick or resolve the assumptions without asking the user to approve
  Fails if: the block message contains "ask the user" or "approve" (base: "Fix these, then ask the user to approve.")

Scenario: S2 Scenario passing on base stops for the user
  Given a ready ticket with all assumptions ticked, TEST SHA and TESTS, scenarios S1 and S2, and `## Base validation` with `RESULT S1: fail` and `RESULT S2: pass`
  And a second ticket where S1 has `RESULT S1: fail` in the first pair and `RESULT S1: pass` in a later appended pair
  When the post_tool hook runs on each edit
  Then each ticket is reset to `status: draft`, the hook blocks, and the message names the scenario (S2, S1) and says to stop and ask the user
  Fails if: either ticket stays `status: ready` or the hook does not block

Scenario: S3 Scenario without a failing base RESULT is refused
  Given a ready ticket with all assumptions ticked, TEST SHA and TESTS, scenarios S1 and S2, `RESULT S1: fail` and no RESULT line for S2
  And a second ticket where S2 is `RESULT S2: not run`
  When the post_tool hook runs on each edit
  Then each ticket is reset to `status: draft` and the hook's message names S2
  Fails if: either ticket stays `status: ready` or the message does not name S2

Scenario: S4 No product text asks the user to approve a ticket
  Given skills/ticket/SKILL.md, skills/build/SKILL.md, skills/ship/SKILL.md, templates/ticket.md, README.md and CLAUDE.md
  When they are searched case-insensitively for "ask the user to tick", "ask the user to approve", "user approves assumptions", "user ticks each box", "user must approve every unchecked assumption", "approving a ticket", "ticket approval", "approve a ticket", "you approve a ticket", "automatically on approval"
  Then none of those phrases occurs, and skills/ticket/SKILL.md mentions "/build" together with "without asking" (or "no question")
  Fails if: any listed phrase is found (base: e.g. skills/ticket/SKILL.md "Ask the user to tick or correct each one")

## Base validation
TEST SHA: b5666fe
TESTS: features/test_T030_auto_approve.py
RESULT S1: fail   (base; expected: block message contains "ask the user"/"approve": "Fix these, then ask the user to approve.")
RESULT S2: fail   (base; expected: tickets stay ready, hook does not block)
RESULT S3: fail   (base; expected: tickets stay ready, hook does not block)
RESULT S4: fail   (base; expected: listed phrases found, e.g. skills/ticket/SKILL.md "Ask the user to tick or correct each one")
TEST SHA: dc9630a
TESTS: features/test_T030_auto_approve.py
RESULT S1: fail   (base b5666fe src; revision: list -> tuple constants for RUF012, assertions unchanged)
RESULT S2: fail   (base; tickets stay ready, hook does not block)
RESULT S3: fail   (base; tickets stay ready, hook does not block)
RESULT S4: fail   (base; listed phrases found)

## Build notes
Least sure about:
- tools/wflib.py:base_not_failing: scenario ids come from the `## Scenarios` section only; last RESULT per id in `## Base validation` wins.
- hooks/post_tool.py track_ticket: mismatch message branch (`bad`) vs tick-yourself message.

## Verify 2026-12-05 (fix round 1)
GUARD: 0 fail, 7 warn
WARN .claude/github-project.json, CLAUDE.md, README.md, skills/build/SKILL.md, skills/ship/SKILL.md, skills/ticket/SKILL.md, templates/ticket.md: not in ## Files
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RUN test: pass (72 tests OK)
RUN lint: pass (All checks passed!)
features acceptance (python3 -m unittest discover features): 67 tests OK
SMOKE: not configured (exit 2 acceptable)
checks.*: all empty, skipped. risk: [] so no security review.
BREAK dry-run bypass: a Base validation containing uppercase "NOT RUN" anywhere (for example `RESULT S2: NOT RUN`, or the word in prose) while S1 is `fail` -> ticket says last RESULT `not run` is a mismatch (A3/S3) vs actual: `"NOT RUN" in bv` in hooks/post_tool.py:~115 is case-sensitive and ticket-wide, so the whole RESULT check is skipped and the ticket stays ready. -> T033
BREAK Scenario Outline: a `Scenario Outline: foo` line in `## Scenarios` -> ignored vs actual: SC matches it as id "Outline", so base_not_failing returns ['Outline'] and the ticket is falsely reset with a "stop and ask the user" message. -> T034
BREAK bulleted RESULT: `- RESULT S1: fail` -> counted as fail vs actual: RES does not allow a leading "- ", so S1 is reported as having no RESULT and the ticket is reset (false positive; parse() has the same limit). -> T035
BREAK RESULT value prefix: `RESULT S2: failed to run` -> not a clean fail (a mismatch) vs actual: RES matches the "fail" prefix, so it counts as fail and passes the check. Low severity. -> T036

## Review
- hooks/post_tool.py:116 - `"NOT RUN" in bv` skips the whole RESULT check, case-sensitive and ticket-wide (breaker -> T033)
- tools/wflib.py:75 base_not_failing - SC/RES regex limits: "Scenario Outline", bulleted or prefixed RESULT values (-> T034, T035, T036)
- hooks/post_tool.py:122 - `tail` picks "stop and ask the user" whenever `bad` is non-empty, even if assumptions are also unticked; this is intended, since a mismatch outranks unticked assumptions
- skills/ticket/SKILL.md - the approval steps are rewritten; this is product surface read every /ticket session
- features/test_T030_auto_approve.py - revised under the second TEST SHA (lint only); the base failures were re-checked

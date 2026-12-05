# 0003 Auto-approve assumptions
status: accepted (user, 2026-12-05)

## Context
/ticket asked the user to tick each assumption and approve the tests before /build. That was a question on every ticket with little signal; the real safety net is base validation.

## Decision
Claude ticks its own assumptions. A ticket goes `ready` once every scenario shows `RESULT S<n>: fail` on base; /build then starts with no question. The ready hook enforces it: a scenario whose last base RESULT is not `fail` resets the ticket to draft and Claude stops and asks the user. [CLARIFICATION NEEDED] and [BLOCKED] still stop. Running /ticket is the approval to merge under `auto_ship`.

## Consequences
Fewer interruptions. `## Assumptions` stays as Claude's checklist; `- [ ]` is still refused.

---
status: approved  # draft | approved. /roadmap sets approved only after the user approves; a hook refuses a new backlog or epic until then
mockup: none      # plugin, no UI
---
# Design
Written by /roadmap from the architecture session of 2026-12-03. Full reasoning: `docs/decisions/0001-convergent-review-and-growth-caps.md`.

## Users and needs
- Solo developer (the author): a ticket that passes its scenarios ships, without open-ended fix rounds; watches the board, doesn't babysit.
- Claude (builder, verifier, reviewers): a clear stop rule for review, and a ticket file short enough to re-read every round.

## Screens
None. No UI; nothing for `ui: true` tickets to match.

## Flows
- Review: verifier pass -> reviewers in parallel -> fail only on failing scenario or regression vs main (D1) -> other findings become backlog rows -> ship.
- Test lock: any tool call -> hook compares locked tests with their baseline -> restore + report on change (D2). guard_diff stays the guarantee at verify.
- Ticket file: holds only the latest `## Verify`; older rounds go to a per-ticket log (D5).
- Retro: controls that never fired across N tickets are flagged as removal candidates; the user decides (D4).

## Decisions
- D1 Review blocks on scenario failure or regression vs main only, decided by a tool from breaker evidence; beat "every BREAK blocks" (never converges on parser tickets) and "validate every BREAK" (fewer false alarms, still unbounded).
- D2 Post-hoc test lock (hash/compare + restore); beat predicting writes from Bash text (unbounded bypasses). The Bash parser in hooks/pre_tool.py is removed.
- D5 Ticket is the handoff, not the log; budget excludes docs/ churn.
- D4 Retro flags never-fired controls; flag only.
- Threat model: a sloppy builder, not a malicious one.

## Out of scope
- D3 limits on accumulation (number of hooks, checks, agents, skills): deferred by the user, solved later.
- Size caps per file or area: dropped.
- Sandboxing against a deliberately adversarial builder.

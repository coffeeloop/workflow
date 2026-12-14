---
status: approved
mockup: none
---
# Design
Written by /roadmap from the architecture session of 2026-12-03. Revised 2026-12-04 for decision 0002. Full reasoning: `docs/decisions/0001-convergent-review-and-growth-caps.md`, `docs/decisions/0002-single-verify-gate.md`.

## Users and needs
- Solo developer (the author): a ticket that passes its scenarios ships, without open-ended fix rounds; watches the board, doesn't babysit.
- Claude (builder, verifier, breaker): one verdict with a clear stop rule, and a ticket file short enough to re-read every round.

## Screens
None. No UI; nothing for `ui: true` tickets to match.

## Flows
- Verify: one verifier verdict on hard checks only (V1) -> fail loops to build, max 3 rounds, then stop for the user (V4) -> breaker findings become backlog rows, never block (V2) -> ship appends a changelog entry (V5).
- Test lock: any tool call -> hook compares locked tests with their baseline -> restore + report on change (D2). guard_diff stays the guarantee at verify.
- Ticket file: holds only the latest `## Verify`; older rounds go to a per-ticket log (D5).
- Retro: controls that never fired across N tickets are flagged as removal candidates; the user decides (D4).
- Hosts (0008): any host's work -> pre-push hook (test lock, gate) -> PR -> `ci` (same checks) -> branch protection -> merge. Host hooks are a fast path only.
- Pipeline (0008): `wf run T<nnn> --host <h>` -> build, verify, break as separate headless processes -> one verdict.

## Decisions
- V1-V5 (0002, supersedes D1): single verify gate failing only on ticket tests, lint, the repo's own suite, or a security issue on a `risk:` ticket; breaker advisory; reviewer fan-out removed; fail loop capped at 3. Shipped in 0.10.1.
- D2 Post-hoc test lock (hash/compare + restore); beat predicting writes from Bash text (unbounded bypasses). The Bash parser was already removed in 0.10.1.
- D5 Ticket is the handoff, not the log; budget excludes docs/ churn.
- D4 Retro flags never-fired controls; flag only.
- Threat model: a sloppy builder, not a malicious one.
- 0008 D1-D5 (2026-12-13): host-agnostic, Codex first; enforcement in git/CI; one `wf` entry point; host-neutral orchestrator (Claude /build included); prompts written once with generated adapters; Phase B (ledger per host, Cursor, Gemini) later.

## Out of scope
- D3 limits on accumulation (number of hooks, checks, agents, skills): deferred by the user, solved later.
- Size caps per file or area: dropped.
- Sandboxing against a deliberately adversarial builder.

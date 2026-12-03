# Status
## Resume note
- Active: T001 code-quality reviewer + review fan-out, `status: building`, branch `feat/T001-code-quality-reviewer`. [CLARIFICATION NEEDED] on the ticket.
- Done: tools/reviews.py, gate review requirement, ledger step, quality-reviewer + finding-validator agents, /build fan-out, v0.10.0. 86 tests + ruff green; 3 fix rounds so far.
- Blocker: A2 ("unrecognized lines ignored") lets every new FINDING/BREAK spelling pass silently; each breaker round finds another variant. Proposed: any line naming finding/break that doesn't parse -> MALFORMED; gate matches the ticket's own id; unreadable reply -> MALFORMED.
- Next: `/ticket T001` to settle A2, then `/build T001`.
- Gotchas: installed plugin 0.6.1 < repo; /build ran the 0.6.1 flow. Repo CLAUDE.md = global ~/.claude/CLAUDE.md (symlink). After ship: update the workflow-map artifact.

<!-- BOARD:START -->
Board: 0/1 tickets done, 7/7 scenarios passing.

- **building**: T001 ⚠
<!-- BOARD:END -->

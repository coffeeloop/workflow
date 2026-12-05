# Status
## Resume note
- Direction change (user, 2026-12-04): `docs/decisions/0002-single-verify-gate.md` supersedes 0001 D1. Flow: design -> roadmap -> ticket -> build -> verify (fail x3 -> build) -> ship. One /verify verdict on hard checks only; breaker advisory (findings -> backlog rows); quality-reviewer, finding-validator and review fan-out removed; /ship appends a changelog.
- T003 not shipped: branch `feat/T003-review-converges` (status building, max fix rounds hit) kept for salvage (validator removal, backlog-row writer). /roadmap closes or replaces it.
- On local `main`: unpushed docs commits ride along in the next ticket's PR.
- Next: `/clear`, then `/workflow:roadmap` to re-plan the backlog from decision 0002 (T003 drop/replace; T004 post-hoc lock still stands; then narrow T002).
- Gotchas: review/verify run on the installed plugin, so a flow change can't apply to itself until shipped. Bash test-lock hook blocks commands that merely name a locked test path (T004). `wflib.read()` keeps inline `# comments` in frontmatter (T007). /roadmap and /ticket are user-typed only. Update the workflow-map artifact when the new flow ships.

<!-- BOARD:START -->
Board: 1/1 tickets done, 8/8 scenarios passing.

- **done**: T001
<!-- BOARD:END -->

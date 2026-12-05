# Status
## Resume note
- Shipped 0.10.1 (PR #20): decision 0002 reset. Single verify gate (hard checks only, max 3 fix rounds); breaker advisory (BREAK -> backlog row via tools/backlog.py); quality-reviewer, finding-validator, reviews.py removed; test lock no longer parses Bash; verifier does security review on risk: tickets; /ship appends CHANGELOG.md. Workflow-map artifact updated.
- T003 dropped (branch deleted). T005 no longer depends on it. T004 still planned (post-hoc restore of locked tests; Bash parsing already gone).
- Next: restart Claude Code (plugin 0.10.1), `/clear`, then `/workflow:roadmap` to re-plan the backlog against decision 0002 (docs/design.md still says D1), then `/ticket`.
- Gotchas: no recorded "user accepts finding" override the gate reads (consider a ticket). `wflib.read()` keeps inline `# comments` in frontmatter (T007). /roadmap and /ticket are user-typed only.

<!-- BOARD:START -->
Board: 1/2 tickets done, 8/12 scenarios passing.

- **ready**: T007
- **done**: T001
<!-- BOARD:END -->

# Status
## Resume note
- Active: T003 review-converges, `planned` (no ticket file yet). On local `main`, 3 unpushed docs commits ride along in T003's PR.
- Done this session: architecture review -> `docs/decisions/0001-convergent-review-and-growth-caps.md`; `docs/design.md` approved (mockup: none); `docs/backlog.md` written. Order: T003 -> T002 (narrowed) -> T004 -> T005 -> T006 -> T007.
- Root cause of rework: review has no stop rule (every BREAK blocks, unvalidated, not compared with main) + parser tickets with unbounded edge surface.
- T002 (`building`, branch `feat/T002-test-lock-precision`, unmerged): to be narrowed via `/ticket T002` to the guard_diff per-SHA half (S1-S3); its Bash-parser half and S4-S8 move to T004 (post-hoc lock). Do this after T003.
- D3 (limit on number of hooks/checks/agents/skills) deferred by user; per-file size caps dropped.
- Next: `/clear`, then `/workflow:ticket T003`.
- Gotchas: `wflib.read()` keeps inline `# comments` in frontmatter values (T007); design.md comments removed as workaround. /roadmap and /ticket can't be model-invoked; the user types them. Update the workflow-map artifact when T003 changes the review flow.

<!-- BOARD:START -->
Board: 1/1 tickets done, 8/8 scenarios passing.

- **done**: T001
<!-- BOARD:END -->

# Status
## Resume note
- T007 done (frontmatter `# comments` ignored by wf.read(); set_field keeps them); shipping via PR on feat/T007-frontmatter-comments.
- Roadmap re-planned for decision 0002; docs/design.md approved (V1-V5 replace D1). Order: T002 (narrowed: per-test TEST SHA only; its branch feat/T002-test-lock-precision is status building, drop A5-A7 on /ticket revision) -> T004 -> T005 -> T006.
- New rows from T007: T008/T009 (lone apostrophe in a frontmatter value keeps the comment), T010 (wf.RES lacks re.MULTILINE: gate only sees a RESULT line at the start of ## Verify; T007's lines were reordered to pass).
- Next: `/clear`, then `/ticket` (consider T010 early: it weakens the done gate).
- Gotchas: acceptance tests in features/ sit outside the `test` verb (`discover tests`); verifier runs them directly. /roadmap and /ticket are user-typed only.

<!-- BOARD:START -->
Board: 3/3 tickets done, 14/14 scenarios passing.

- **done**: T001, T007, T010
<!-- BOARD:END -->

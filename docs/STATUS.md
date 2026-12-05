# Status
## Resume note
- T010 done (wf.RES now re.MULTILINE: gate.py sees every line-start RESULT in the latest ## Verify); shipping via PR on feat/T010-wf-res-multiline.
- Roadmap order (decision 0002, docs/design.md approved): T002 (narrowed: per-test TEST SHA only; its branch feat/T002-test-lock-precision is status building, drop A5-A7 on /ticket revision) -> T004 -> T005 -> T006. T008/T009 (apostrophe in frontmatter value) still planned.
- Next: `/clear`, then `/ticket T002` (plain `/ticket` would pick T005; T002 blocks T004).
- Gotchas: guard_diff's budget counts docs/ churn (T010 warned 81 vs 30 for a 1-line fix; T005 fixes). Bullet-prefixed `- RESULT` lines are not matched by RES (breaker OUT, predates T010). Acceptance tests in features/ sit outside the `test` verb; verifier runs them directly. /roadmap and /ticket are user-typed only.

<!-- BOARD:START -->
Board: 4/4 tickets done, 17/17 scenarios passing.

- **done**: T001, T002, T007, T010
<!-- BOARD:END -->

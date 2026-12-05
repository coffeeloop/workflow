# Status
## Resume note
- T002 done (guard_diff checks each acceptance test against its own TEST SHA; multi-pair ## Base validation); shipping via PR on feat/T002-test-lock-precision.
- Old T002 hook/Bash-parser work kept locally as branch archive/T002-test-lock-precision-v1 (not pushed); delete once T004 ships.
- Roadmap order (decision 0002): T004 (post-hoc test lock, now unblocked) -> T005 -> T006. T008/T009 still planned.
- Next: `/clear`, then `/ticket T004`.
- Gotchas: guard_diff's budget counts docs/ churn (T005 fixes). Bullet-prefixed `- RESULT` lines are not matched by RES. Acceptance tests in features/ sit outside the `test` verb; verifier runs them directly. base-validator once returned an empty report: check its commit and RESULT lines yourself. /roadmap and /ticket are user-typed only.

<!-- BOARD:START -->
Board: 5/5 tickets done, 24/24 scenarios passing.

- **done**: T001, T002, T004 ⚠, T007, T010
<!-- BOARD:END -->

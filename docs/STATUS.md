# Status
## Resume note
- T004 done: after every Bash call hooks/post_tool.py restores changed/deleted locked acceptance tests from their own TEST SHA and blocks (decision 0001 D2). Shipping via PR on feat/T004-post-hoc-test-lock.
- Branch archive/T002-test-lock-precision-v1 (local only) can be deleted now that T004 shipped: ask the user first.
- Breaker findings -> T011 (restore follows a symlinked test out of the repo; risk: io, do soon) and T012 (TESTS paths with spaces never locked).
- Roadmap order (decision 0002): T005 -> T006. T008, T009, T011, T012 planned.
- Next: `/clear`, then `/ticket`.
- Gotchas: guard_diff's budget counts docs/ churn (T005 fixes). Acceptance tests in features/ sit outside the harness `test` verb; verifier runs them directly. Test fixtures with a locked ticket now need a real, resolvable TEST SHA (the post-hoc lock blocks on an unknown one). ruff only via `uvx ruff`. /roadmap and /ticket are user-typed only.

<!-- BOARD:START -->
Board: 6/6 tickets done, 31/31 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T007, T010
<!-- BOARD:END -->

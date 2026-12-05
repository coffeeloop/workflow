# Status
## Resume note
- T008 done (absorbs T009, now dropped): wflib._strip_comment opens a quote only at a token start (pos 0 / after space, tab, `[`, `{`, `,`) and only if it closes later on the line. `it's # c`, `[don't] # c` strip the comment. Shipping via PR on feat/T008-apostrophe-in-value.
- Breaker -> T021 (unterminated quote + same quote inside the comment keeps the comment).
- Guard budget WARN 110 vs 60 was T020 (features/ tests counted); real diff 3 lines.
- Installed plugin cache is 0.10.3, so T005's Verify rotation isn't active in sessions yet. Check the version after ship.
- Branch archive/T002-test-lock-precision-v1 (local only) can be deleted: ask the user first.
- Planned: T011 (risk: io, do soon), T012, T013, T014-T021.
- Next: `/clear`, then `/ticket`.
- Gotchas: acceptance tests in features/ sit outside the harness `test` verb; verifier runs them directly. Test fixtures with a locked ticket need a real, resolvable TEST SHA. ruff only via `uvx ruff`. /roadmap and /ticket are user-typed only.

<!-- BOARD:START -->
Board: 9/9 tickets done, 47/47 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011
<!-- BOARD:END -->

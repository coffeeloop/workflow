# Status
## Resume note
- T005 done: hooks/post_tool.py moves all but the latest `## Verify` of an edited ticket to docs/logs/<id>.md (wflib.rotate_verify); guard_diff budget ignores docs/ (decision 0001 D5). Shipping via PR on feat/T005-ticket-log-split.
- Older tickets (T001: 6 Verify rounds) rotate on their next Edit/Write; Bash writes to tickets don't rotate.
- Breaker finding -> T013 (fenced `## Verify` line splits a code fence). Verifier note: log path from frontmatter `id` is unconfined (trusted author).
- Branch archive/T002-test-lock-precision-v1 (local only) can be deleted: ask the user first.
- Roadmap order (decision 0002): T006 next. T008, T009, T011 (risk: io, do soon), T012, T013 planned.
- Next: `/clear`, then `/ticket`.
- Gotchas: acceptance tests in features/ sit outside the harness `test` verb; verifier runs them directly. Test fixtures with a locked ticket need a real, resolvable TEST SHA. ruff only via `uvx ruff`. /roadmap and /ticket are user-typed only.

<!-- BOARD:START -->
Board: 7/7 tickets done, 38/38 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T010
<!-- BOARD:END -->

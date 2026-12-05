# Status
## Resume note
- T006 done: tools/ledger.py RETRO.md "Problems controlled" gains a `Last N tickets` column; new `## Removal candidates` lists zero-fire controls (flag only, D4). `--window N` (default 5). agents/retro.md relays them. Shipping via PR on feat/T006-retro-prune-flag.
- Breaker -> T014-T018 (`--window` 0/negative/non-int/missing/`=` form unvalidated). Review -> T019 (malformed event ts crashes report), T020 (guard_diff counts features/ tests toward budget: 209 vs 65 real lines).
- Installed plugin cache is 0.10.3, so T005's Verify rotation isn't active in sessions yet (T006 kept 2 Verify rounds). /ship's plugin update should fix it; check the version after ship.
- Branch archive/T002-test-lock-precision-v1 (local only) can be deleted: ask the user first.
- Planned: T008, T009, T011 (risk: io, do soon), T012, T013, T014-T020.
- Next: `/clear`, then `/ticket`.
- Gotchas: acceptance tests in features/ sit outside the harness `test` verb; verifier runs them directly. Test fixtures with a locked ticket need a real, resolvable TEST SHA. ruff only via `uvx ruff`. /roadmap and /ticket are user-typed only.

<!-- BOARD:START -->
Board: 7/8 tickets done, 38/43 scenarios passing.

- **ready**: T008
- **done**: T001, T002, T004 ⚠, T005, T006, T007, T010
<!-- BOARD:END -->

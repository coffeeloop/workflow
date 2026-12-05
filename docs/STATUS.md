# Status
## Resume note
- T011 done: lock_restore unlinks a symlink at a locked test path before writing the baseline, and refuses + reports when the test's parent dir resolves outside the repo. Shipping via PR on feat/T011-symlink-escape.
- Verify round 1 failed on lint only: unused `# noqa: E402` in the locked test (E402 not enabled). User approved dropping it; TEST SHA 9c6f092 -> 46727d9.
- Breaker -> T022 (hardlink at test path writes through the shared inode; risk: io, do soon), T023 (in-repo symlinked parent, e.g. features/ -> src/, overwrites src files).
- Installed plugin cache is 0.10.3; check the version after ship.
- Branch archive/T002-test-lock-precision-v1 (local only) can be deleted: ask the user first.
- Planned: T022 (do soon), T012, T013, T014-T021, T023.
- Next: `/clear`, then `/ticket`.
- Gotchas: acceptance tests in features/ sit outside the harness `test` verb; verifier runs them directly. Locked tests: don't add `# noqa` for rules not enabled (RUF100). ruff only via `uvx ruff`. /roadmap and /ticket are user-typed only.

<!-- BOARD:START -->
Board: 9/9 tickets done, 47/47 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011
<!-- BOARD:END -->

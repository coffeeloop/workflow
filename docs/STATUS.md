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
Board: 10/10 tickets done, 49/49 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T022
<!-- BOARD:END -->

<!-- auto-backstop 2026-12-05 07:56 -->
T011 is merged and the resume note is current. Nothing else is pending from me.

Next steps, in order:
- **You:** run `/clear`, then `/ticket` to start the next backlog row. I won't start it myself, since `/ticket` is user-typed.
- **Your call:** the local branch `archive/T002-test-lock-precision-v1` can be deleted. Say the word and I'll remove it.
- **Check after restarting Claude Code:** the resume note still says the installed plugin is 0.10.3, but the ship bumped it to 0.10.9. Confirm the installed version matches before relying on the new hook behavior.

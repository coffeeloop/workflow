# Status
## Resume note
- T012 done: a backtick-quoted span on a `TESTS:` line is one path (spaces kept); the ready gate resets to draft when any TESTS path is missing at its own TEST SHA (`wf.missing_at_sha`). base-validator told to backtick spaced paths. Shipping via PR on feat/T012-path-with-spaces.
- Verify passed first round; breaker held 5 probes. Review's loose `NOT RUN` match became T024.
- Off-plan: tests/test_hooks.py ready test now commits a real file + SHA (fake SHAs fail the new gate).
- Branch archive/T002-test-lock-precision-v1 (local only) can be deleted: ask the user first.
- Planned: T013, T014-T021, T023, T024.
- Next: `/clear`, then `/ticket`.
- Gotchas: acceptance tests in features/ sit outside the harness `test` verb; verifier runs them directly. Locked tests: don't add `# noqa` for rules not enabled (RUF100). ruff only via `uvx ruff`. /roadmap and /ticket are user-typed only. Hardlink tests need the outside dir on the repo's filesystem (mkdtemp(dir=root.parent)). gate.py flags Review lines that read as unchecked; file a backlog row rather than rewording.

<!-- BOARD:START -->
Board: 12/12 tickets done, 58/58 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T022
<!-- BOARD:END -->

<!-- auto-backstop 2026-12-05 07:56 -->
T011 is merged and the resume note is current. Nothing else is pending from me.

Next steps, in order:
- **You:** run `/clear`, then `/ticket` to start the next backlog row. I won't start it myself, since `/ticket` is user-typed.
- **Your call:** the local branch `archive/T002-test-lock-precision-v1` can be deleted. Say the word and I'll remove it.
- **Check after restarting Claude Code:** the resume note still says the installed plugin is 0.10.3, but the ship bumped it to 0.10.9. Confirm the installed version matches before relying on the new hook behavior.

<!-- auto-backstop 2026-12-05 09:21 -->
T012 is merged (PR #47) and the repo is clean on `main`. There's nothing for me to do until you start the next ticket.

Next: `/clear`, then `/ticket`.

Two things to check:
- **Cost figure:** the $1.87 I reported came from a step where I was still working out which `docs/RETRO.md` column is the API-equivalent one. I didn't confirm it, so treat it as unverified.
- **Stale notes:** `docs/STATUS.md` gives conflicting plugin versions (0.10.3, 0.10.9, and 0.10.11 from the ship). I can correct the resume note when you next run `/wrap`.

Also, `archive/T002-test-lock-precision-v1` is still a local branch. I'll delete it only if you say so.

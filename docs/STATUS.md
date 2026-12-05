# Status
## Resume note
- T041 done on feat/T041-no-final-newline, shipping via PR: `merge_ticket` join (tools/ghproject.py:239) inserts the unit's own line ending (`\r\n` if it has CRLF, else `\n`) after a non-last unit lacking a final newline; last unit untouched. Verify pass round 1.
- Breaker: 1 hole -> T046 (bare trailing `\r` in a CRLF unit becomes `\r\r\n`).
- Next by backlog: T042 (protected-part bypasses, absorbs T043-T045), then T039 (depends on T041, T042), T040, T046.
- Still open: update ~/.claude/CLAUDE.md (says ticket approval = merge approval) and the workflow-map artifact; local branch archive/T002-test-lock-precision-v1 can be deleted (ask the user).
- Next: `/clear`, then `/ticket`.
- Gotchas: list `## Files` one path per line. Acceptance tests in features/ are linted by ruff; harness `test` verb only discovers tests/, so run features/ tests directly. /roadmap and /ticket are user-typed only. Builder's shell may lack ruff; verifier catches lint.

<!-- BOARD:START -->
Board: 17/18 tickets done, 82/89 scenarios passing.

- **verifying**: T042
- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T022, T030 ⚠, T037, T038, T041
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

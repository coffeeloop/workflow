# Status
## Resume note
- T030 done, shipping via PR on feat/T030-auto-approve-assumptions. /ticket no longer asks for approval: Claude ticks its own assumptions; the ready hook (hooks/post_tool.py track_ticket, wflib.base_not_failing) resets to draft unless every scenario's last base RESULT is `fail`, and only that mismatch says "stop and ask the user". Decision 0003.
- Fix round 1: lint RUF012 in the locked T030 test; revised under a 2nd TEST SHA (tuples), re-checked failing on base.
- Breaker -> T033 (case-sensitive ticket-wide "NOT RUN" skips RESULT check), T034 (`Scenario Outline` parsed as id), T035 (bulleted RESULT), T036 (`failed...` counts as fail). T032: "- [ ]" matched anywhere in ## Assumptions, even inside backticks.
- After install: update the user's ~/.claude/CLAUDE.md (still says ticket approval = merge approval) and the workflow-map artifact (memory).
- Branch archive/T002-test-lock-precision-v1 (local only) can be deleted: ask the user first.
- Next: `/clear`, then `/ticket`.
- Gotchas: list `## Files` one path per line (guard warns on comma lists). Acceptance tests in features/ are linted by ruff (via `uvx ruff`); use tuples/ClassVar for class constants. /roadmap and /ticket are user-typed only.

<!-- BOARD:START -->
Board: 15/15 tickets done, 71/71 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T022, T030 ⚠, T037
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

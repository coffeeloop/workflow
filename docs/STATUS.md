# Status
## Resume note
- Phase 1 (decision 0007, CI as merge gate): T108 done on feat/T108-ci-gen-repo, shipping via PR. `tools/ci_gen.py` renders `.github/workflows/ci.yml` from committed harness verbs (`--check` = drift); `features` verb added.
- Next: `/clear`, then `/ticket` (T109 ship-waits-ci; then T110 init-project-ci, T111 main-protection, user approved 2026-12-12).
- Open: breaker finding on env-prefixed commands (`CI=1 npm test` misses setup-node) was refused by backlog.py (`via harness edit` not a category); fold into T110, which owns setup detection.
- Parked: branch `wip/security-baseline` (unreviewed security pass, edits a locked test + STATUS by hand); Phase 2 input, must go through /ticket.
- Gotchas: ruff via `uvx ruff check .`. Feature suite is now `run_verb features`. Regenerate ci.yml with `python3 tools/ci_gen.py` after changing harness verbs. backlog.py has no status command: sed.

<!-- BOARD:START -->
Board: 49/49 tickets done, 224/224 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T029, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T051, T052, T054 ⚠, T055, T057, T059, T060, T061, T065, T066, T071 ⚠, T085, T086, T087, T088, T104, T105, T108, T109
<!-- BOARD:END -->

<!-- auto-backstop 2026-12-06 05:59 -->
Nothing is pending. T086 is merged (PR #144) and the working tree is clean.

Next step: run `/clear`, then `/ticket` to pick the next backlog row (T061 is first in the queue).

Two items from the resume note need attention:
- **Headless sign-in expires 2026-12-09 to 12.** Renew it with `claude auth login` or `claude setup-token` before the next unattended run.
- **Global CLAUDE.md wording.** The "ticket approval = merge" line in `~/.claude/CLAUDE.md` is still open. I can draft the change if you want it.

<!-- auto-backstop 2026-12-06 07:50 -->
Decision 0006 is committed on local main as `64fde0d`. The backlog has three planned rows, with T104 first:

1. **T104** trust-boundary-breaker-gate (D1 and D2)
2. **T062** replay.py misreads real `unittest -v` output
3. **T078** shared wfcore helpers (absorbs T079, T081, T083)

Next step: `/ticket` to start T104. The design questions are answered in 0006, so the interview should be short. I haven't started it because `/ticket` is a session you run with me.

Two things to watch:
- **Headless sign-in expires 2026-12-09 to 12.** That's three days from now. Renew it with `claude auth login` or `claude setup-token` before any unattended run.
- **`docs/STATUS.md` is stale.** Its resume note still shows the old planned order and says the next step is T061/T062. `/wrap` should update it, not a hand edit.

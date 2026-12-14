# Status
## Resume note
- Phase 1 (decision 0007, CI as merge gate): T109 done, shipping via PR #158. `tools/ci_wait.py <pr> --sha <HEAD>` waits until the PR head is that commit, then polls checks (timeout 600s, no-checks grace 60s, cancel=fail, skip neutral). /ship step 7 merges only on exit 0.
- Next: `/clear`, then `/ticket` (T110 init-project-ci, then T111 main-protection, user approved 2026-12-12; T112-T114 before T111 is wise).
- Open: T110 should fold in the env-prefixed command finding (`CI=1 npm test` misses setup-node). T109 breaker found 3 edge cases (null link prints `None`, --timeout < --grace reports timeout, unknown bucket next to a pass ignored). backlog.py refused them: no `via` path. They are recorded in the ticket's Verify section.
- Live runs on PR #158 found two gh quirks, both fixed in T109: zero checks comes back as exit 1 + `no checks reported`, and right after a push gh shows the previous commit's run (hence `--sha`). Breaker findings on `--sha` hardening are T112-T114 (empty head/sha, short sha).
- Parked: branch `wip/security-baseline` (unreviewed security pass, edits a locked test + STATUS by hand); Phase 2 input, must go through /ticket.
- Gotchas: ruff via `uvx ruff check .`. Feature suite is `run_verb features`. Regenerate ci.yml with `python3 tools/ci_gen.py` after changing harness verbs. backlog.py has no status command: sed. New tools/*.py need the exec bit (ruff EXE001).

<!-- BOARD:START -->
Board: 50/50 tickets done, 228/228 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T029, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T051, T052, T054 ⚠, T055, T057, T059, T060, T061, T065, T066, T071 ⚠, T085, T086, T087, T088, T104, T105, T108, T109, T118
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

<!-- auto-backstop 2026-12-13 16:33 -->
Theme is now `dark-daltonized`, the colorblind-friendly dark palette. It's a built-in setting, so it's separate from the mods.

For the mod work, the CRT-style starter from earlier is the next step if you want it. Separately, the repo's status notes say the next workflow step is `/ticket` for T110 (init-project-ci). I haven't started that. Which do you want first?

<!-- auto-backstop 2026-12-13 18:23 -->
The audit is committed as `2d363bc` on `main`. Next step: `/clear`, then `/ticket`. T118 (P0, `tools/gate.py:50`, `fresh()` ignores untracked files) goes first, ahead of T110.

Two things in `docs/STATUS.md` are stale:
- The resume note still says next is T110. It should say T118 first, then T110.
- The auto-backstop entries at the bottom mention a theme change and "mod work" (CRT starter). Nothing in this repo matches that, so it looks like it came from another project's notes. I haven't edited it, since STATUS is owned by `/wrap`. Check it before the next `/wrap`.

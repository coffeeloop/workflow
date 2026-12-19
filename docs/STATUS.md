# Status
## Resume note
- T126 done (feat/T126-autorun-on-wf-run, ships via PR): `/autorun` ships queued tickets with `wf run` then `wf ship`; `/ticket --queue` stops at `ready` and `wf enqueue` sets the row `ticketed` on local main. Queued tickets live only on their `feat/` branch.
- User decisions (2026-12-16): queue by flag, plain /ticket unchanged; a passed ticket that needs the user (`auto_ship: false`, ui look) is parked as `PASSED` and the run goes on; a failure stops it.
- guard_diff now ignores paths that equal main's version (never the ticket's own TESTS). `--max-budget-usd` and `--permission-mode` are gone: autorun has no cost cap.
- 1 fix round (enqueue took unready tickets, crash in a linked worktree, ignored failed branch switch). Breaker rows: T152 (CRLF backlog), T153 (unpushed main commit adding a features/ test fails the guard).
- Before long unattended runs: T149 (merge misreported), T151 (no timeouts in ship). Autorun has only run against stubs so far, never live.
- Next: `/clear`, then `/ticket` (T127 codex-runner).
- Still open: T145, T146 (next id scans goal text: gave T1001 twice today, renumbered by hand to T152, T153); tools/run.py ensure_branch ignores a failed `git switch -c`; non-numeric max_fix_rounds tracebacks.
- Gotchas: guard_ledger (hooks/pre_tool.py) fires on any Bash command that merely mentions a push. Lint with `uvx ruff check .`; new tools need mode 0755.
- Open: T139, T140/T141, T142/T143; T111 D1 (make repo public, `ci_protect.py --apply`). No pre-push hook installed here yet. Headless sign-in may have expired (notes said 2026-12-09 to 12).
- Parked: branch `wip/security-baseline`.

<!-- BOARD:START -->
Board: 64/64 tickets done, 319/319 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T029, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T051, T052, T054 ⚠, T055, T057, T059, T060, T061, T065, T066, T071 ⚠, T085, T086, T087, T088, T104, T105, T108, T109, T110, T111, T112, T118, T119, T120, T121, T122, T123, T124 ⚠, T125, T126, T127, T144, T147
- E01: 6/6 tickets, 43/43 scenarios
- E02: 2/2 tickets, 11/11 scenarios
- E03: 6/6 tickets, 37/37 scenarios
- E04: 0/0 tickets, 0/0 scenarios
- E05: 0/0 tickets, 0/0 scenarios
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

<!-- auto-backstop 2026-12-13 19:04 -->
Nothing is in flight. You haven't sent a new request since the Factory decision, so I haven't changed anything.

- **Shipped:** T118 (PR #166) is merged.
- **Next, in order:**
  1. `/clear`, then start an Opus session and run `/roadmap` with the brief I gave above. It adds the Codex-first Phase A items and decision 0008.
  2. `/clear`, then `/ticket`. T110 goes first, then T111.
- **Stale notes:** `docs/STATUS.md` still says T110 is next, and its auto-backstop entries mention a theme change and CRT mod work that don't belong to this repo. `/wrap` should fix both. I haven't edited it.
- **Deadline:** headless sign-in expires 2026-12-09 to 12. Renew it with `claude auth login` or `claude setup-token` before any unattended run.

<!-- auto-backstop 2026-12-15 20:54 -->
T125 (`wf run`) is merged as PR #204, according to the notes. I haven't re-checked git or the board from here.

Three things need attention before the next run:

- **Headless sign-in has expired.** The notes gave a deadline of 2026-12-09, and today is 2026-12-15. Renew it with `claude auth login` or `claude setup-token` before any unattended run.
- **`docs/STATUS.md` has stale lines.** The auto-backstop entries at the bottom mention a theme change and CRT mod work that don't belong to this repo. `/wrap` owns that file, so I haven't edited it.
- **T145 was renumbered by hand.** The backlog tool picked the wrong id (T1000) because it scans goal text, which is the T146 bug. Check that T145 appears correctly in `docs/backlog.md`.

My recommendation is to fix T144 before T126. T144 lets a run report `pass` after an agent crashes, and T126 would start autorun on top of `wf run`. Should T144 go first?

Next step is `/clear`, then `/ticket`.

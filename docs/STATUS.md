# Status
## Resume note
- T121 done (feat/T121-pre-push-hook, ships via PR): `tools/prepush.py` is a git pre-push hook running `guard_diff.py --base <remote>/main` and `gate.py --base <remote>/main --local` (D1: local `T<nnn>-<verb>.json` records + smoke); prints `PREPUSH: pass|fail`, exit 1 refuses the push.
- SKIP (push allowed): no `<remote>/main` (D3), delete push, pushed ref not HEAD. `prepush.py --install` writes `.git/hooks/pre-push` (`installed|current|kept`, foreign hook untouched, D2); /init-project step 6 runs it; prepush.py is in the vendor set.
- Breaker follow-ups: T140 (re-install leaves a 0644 hook non-executable), T141 (dangling pre-push symlink crashes install).
- This repo has no pre-push hook installed yet: `python3 tools/prepush.py --install` to dogfood it.
- Gate gotcha: installed plugin's gate (0.10.51) reports ci.yml drift until the plugin updates after ship; `python3 tools/gate.py` passes.
- T139 (two tickets in one PR false-fail the test lock) should land before multi-ticket PRs/pushes.
- Still pending from T111 (D1): user makes coffeeloop/workflow public, then `python3 tools/ci_protect.py --apply` and record 0007 E2/E3 live proof.
- Next: `/clear`, then `/ticket` (T122 wf-cli per backlog order).
- Gotchas: review base-validator tests with `uvx ruff check .` before `ready`; new tools need mode 0755 (ruff EXE001). docs/ledger.jsonl/RETRO.md uncommitted: /ship commits them.
- Parked: branch `wip/security-baseline` (unreviewed), Phase 2 input via /ticket.

<!-- BOARD:START -->
Board: 57/57 tickets done, 277/277 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T029, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T051, T052, T054 ⚠, T055, T057, T059, T060, T061, T065, T066, T071 ⚠, T085, T086, T087, T088, T104, T105, T108, T109, T110, T111, T112, T118, T119, T120, T121, T122
- E01: 6/6 tickets, 43/43 scenarios
- E02: 1/1 tickets, 6/6 scenarios
- E03: 0/0 tickets, 0/0 scenarios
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

# Status
## Resume note
- T049 done on feat/T049-break-gate-id-not, shipping via PR: `ghproject.py --pull <id>` takes the token after `--pull` as the id (T001a no longer pulls every ticket); fallback issue body no longer says "overwritten" (absorbed T050).
- Tests: features/test_T049_pull_by_id.py, TEST SHA 8f19ca7, S1-S5 fail on base, pass after build; full features suite 152 OK; ruff clean.
- Breaker: T057 (`--pull <root>` with no id misparses root as id), T058 (`--pull --active <id>` drops the id). Both affect manual CLI only; gate/skills call `root --pull id`.
- Next by backlog: T052, T029, T051, T055, T056, T057, T058.
- Still open: "ticket approval = merge" wording in ~/.claude/CLAUDE.md, workflow-map artifact (add /autorun), local branch archive/T002-test-lock-precision-v1 (ask before deleting).
- Sign-in for headless runs expires 2026-12-09..12: `claude auth login` or `claude setup-token`.
- Next: `/clear`, then `/ticket`.
- Gotchas: ruff not on PATH, use `uvx ruff check features/`; base-validator tests must pass it. run_verb `test` runs tests/ only (72); run features via `python3 -m unittest discover -s features -p "test_*.py"`. Builder may claim a status commit it didn't make; check `status:` before setting done. zsh: quote `"$SHA:path"`. `## Files` one path per line.

<!-- BOARD:START -->
Board: 31/31 tickets done, 145/145 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T052, T054 ⚠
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

<!-- auto-backstop 2026-12-05 11:24 -->
Nothing is pending from you. T042 is merged (PR #78), and the repo is on `main` and clean.

Next: `/clear`, then `/ticket` (T039 is next by the backlog).

Two things to know before you start:
- `docs/STATUS.md` has conflicting notes. The resume note says T042 is done, but two `auto-backstop` lines below it describe T011 and T012 as the latest work and give different plugin versions. I haven't edited it, since `/wrap` and `render_status.py` own that file. Running `/wrap` should replace the stale notes.
- The $2.50 T042 cost is from the "Workflow" column of `docs/RETRO.md`. I haven't confirmed that's the API-equivalent column, so treat the figure as unverified.

# Status
## Resume note
- T046 (lone-CR join + lift frontmatter moved under a heading; absorbs T048) on feat/T046-break-lone-cr-line, status verifying, stopped with [CLARIFICATION NEEDED].
- Built: tools/ghproject.py `lift_frontmatter()` + bare-`\r` join case. S1-S5 pass; features 147 OK, tests 72 OK; ruff tools/ clean.
- Blocker: lint fails only in the locked test features/test_T046_lone_cr_and_moved_frontmatter.py (FURB167 `re.M` x4, RUF059 unused `old` x2). Test-lock hook reverts edits.
- Next: `/ticket T046` -> approve `re.M`->`re.MULTILINE`, `p, old`->`p, _old`, commit as a new TEST SHA/TESTS pair, then `/build T046` (re-verify).
- Breaker not run yet (runs after verify passes). Builder unsure: lift_frontmatter's closing `---` scan is not fence-aware.
- S2 was revised during /ticket: a kept local unit ending in bare `\r` can only meet a remote unit when the local side edited it (a single text can't hold `x\r## H` as a heading).
- Still open: "ticket approval = merge" wording in ~/.claude/CLAUDE.md, workflow-map artifact (add /autorun), local branch archive/T002-test-lock-precision-v1 (ask before deleting), first headless /autorun with `--max 1`.
- Gotchas: base-validator tests must pass `uvx ruff check features/` (it didn't lint). `## Files` one path per line. harness `test` only discovers tests/; run `python3 -m unittest discover -s features -p "test_*.py"`. New tools/*.py need chmod +x.

<!-- BOARD:START -->
Board: 28/29 tickets done, 136/136 scenarios passing.

- **verifying**: T046 ⚠
- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T054 ⚠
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

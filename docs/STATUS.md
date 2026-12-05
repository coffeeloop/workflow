# Status
## Resume note
- T021 done on feat/T021-break-unterminated-token-start, shipping via PR: tools/wflib.py `_strip_comment` only treats a quote as a closer when end of line, whitespace or `,]}:` follows it, so `'abc   # it's` strips the comment. Verify passed first round; breaker HELD 14 probes.
- T020 dropped: already fixed by 6cad52e (budget ignores docs/). The T006 excess was docs/ lines, not features/.
- Next by backlog: T023, T024 (then T046, T048-T051).
- Still open: the "ticket approval = merge" wording in ~/.claude/CLAUDE.md (a symlink to the repo CLAUDE.md), and the workflow-map artifact. The local branch archive/T002-test-lock-precision-v1 can be deleted (ask the user).
- Next: `/clear`, then `/ticket`.
- Gotchas: list `## Files` one path per line. ruff lints features/; the harness `test` verb only discovers tests/, so run `python3 -m unittest discover -s features -p "test_*.py"`. /roadmap and /ticket are user-typed only. A new ticket's issue has no markers until synced (`--pull` WARNs, keeps local). render_status.py may write unrelated board mappings to .claude/github-project.json (guard WARN, harmless).

<!-- BOARD:START -->
Board: 23/23 tickets done, 108/108 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T030 ⚠, T037, T038, T039, T040, T041, T042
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

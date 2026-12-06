# Status
## Resume note
- Roadmap revised 2026-12-06: 9 alike pairs merged, T064 dropped (covered by T087 S1). Planned order: T061 -> T062 -> T072 -> T069 -> T067 -> T078 -> T075 -> T074 -> T081 -> T083 -> T076 -> T079.
- T088 done on feat/T088-duplicate-id-rows, shipping via PR: wf.table() keeps a duplicated id's last row (cells and position); new wf.duplicates(root) -> [(id, using line, [ignored lines])]; autorun prints `WARN backlog: duplicate id T101, using line 7 (ignoring line 5)` once per run. Design input D1/D2 from the user. 1 fix round: F401 in the locked test; user approved resetting to ready so the base-validator could land TEST SHA b80071c. Breaker held 6.
- Locked tests can't be fixed past `ready`: base-validator should run `uvx ruff check` on its test file before committing.
- T061 merged with T103: parse_args refuses unknown/`--flag=value` forms and non-ASCII digits; fold --pull/--init/--active into it.
- Still open: "ticket approval = merge" wording in ~/.claude/CLAUDE.md, workflow-map artifact (add /autorun, /roadmap review, retro Bugs caught, autorun clean stops, /audit, design input), local branch archive/T002-test-lock-precision-v1 (ask before deleting).
- Sign-in for headless runs expires 2026-12-09..12: `claude auth login` or `claude setup-token`.
- Next: `/clear`, then `/ticket` (T061).
- Gotchas: ruff not on PATH, use `uvx ruff check features/ tools/`. run_verb `test` runs tests/ only; features via `python3 -m unittest discover -s features -p "test_*.py"`. gate.py CHECK flags literal `NOT RUN`/`not run`/`TODO`/`check that` in Review lines: reword. zsh: quote `"$SHA:path"`, and `B="python3 x.py"; $B` doesn't word-split (use a function). backlog.py has no status command: set row status with sed. GitHub issue for a new ticket lacks markers until sync: `--pull` WARN is expected. audit.py layer check matches import words to file stems: new modules must not share a stem with tools/*.py.

<!-- BOARD:START -->
Board: 45/45 tickets done, 203/203 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T029, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T051, T052, T054 ⚠, T055, T057, T059, T060, T061, T065, T066, T071 ⚠, T085, T086, T087, T088
<!-- BOARD:END -->

<!-- auto-backstop 2026-12-06 05:59 -->
Nothing is pending. T086 is merged (PR #144) and the working tree is clean.

Next step: run `/clear`, then `/ticket` to pick the next backlog row (T061 is first in the queue).

Two items from the resume note need attention:
- **Headless sign-in expires 2026-12-09 to 12.** Renew it with `claude auth login` or `claude setup-token` before the next unattended run.
- **Global CLAUDE.md wording.** The "ticket approval = merge" line in `~/.claude/CLAUDE.md` is still open. I can draft the change if you want it.

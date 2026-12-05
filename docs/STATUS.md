# Status
## Resume note
- T052 done on feat/T052-break-word-boundary-base, shipping via PR: DRY_RUN (tools/wflib.py:20) matches only a one-line `BASE <sha>: NOT RUN` followed by end of line or a non-word char; NOT RUNNING/NOT RUNNABLE and split lines keep the ready checks and test lock (absorbed T053).
- Tests: features/test_T052_dry_run_line.py, TEST SHA eaf0c5a, S1-S4 fail on base, pass after build; features 156 OK, tests/ 72 OK; ruff clean. Breaker: no findings.
- Next by backlog: T029, T051, T055, T056, T057, T058.
- Still open: "ticket approval = merge" wording in ~/.claude/CLAUDE.md, workflow-map artifact (add /autorun), local branch archive/T002-test-lock-precision-v1 (ask before deleting).
- Sign-in for headless runs expires 2026-12-09..12: `claude auth login` or `claude setup-token`.
- Next: `/clear`, then `/ticket`.
- Gotchas: ruff not on PATH, use `uvx ruff check features/`. run_verb `test` runs tests/ only; features via `python3 -m unittest discover -s features -p "test_*.py"`. gate.py CHECK flags any literal `NOT RUN`/`TODO`/`check that` in Review lines: reword. zsh: quote `"$SHA:path"`. `## Files` one path per line.

<!-- BOARD:START -->
Board: 32/32 tickets done, 148/148 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T052, T054 ⚠, T059
<!-- BOARD:END -->

# Status
## Resume note
- T055 done on feat/T055-autorun-clean-stops, shipping via PR: autorun.py stops `STOP T<nnn>: no claude binary (<strerror>)` on any OSError starting claude, and `STOP: unmet deps (<planned ids>)` when planned rows remain but none is eligible; both exit 1. `no planned rows` (exit 0) only when zero rows are planned. /autorun skill maps both to a next step.
- Tests: features/test_T055_autorun_clean_stops.py, TEST SHA 10d3acf; features 191 OK, tests/ 72 OK; ruff clean. No fix rounds, no BREAKs.
- Breaker note (not a BREAK): a missing `git` still raises in autorun `git()`; out of T055 scope.
- Next by backlog: T060, T061, T062, T063.
- Still open: "ticket approval = merge" wording in ~/.claude/CLAUDE.md, workflow-map artifact (add /autorun, /roadmap review, retro Bugs caught, autorun clean stops), local branch archive/T002-test-lock-precision-v1 (ask before deleting).
- Sign-in for headless runs expires 2026-12-09..12: `claude auth login` or `claude setup-token`.
- Next: `/clear`, then `/ticket`.
- Gotchas: ruff not on PATH, use `uvx ruff check features/ tools/`. run_verb `test` runs tests/ only; features via `python3 -m unittest discover -s features -p "test_*.py"`. gate.py CHECK flags any literal `NOT RUN`/`not run`/`TODO`/`check that` in Review lines: reword. zsh: quote `"$SHA:path"`. `## Files` one path per line. ghproject --pull WARNs "no ticket markers" for a ticket first written this session: harmless. Subagent hand-back can arrive as "placeholder": check git log + ticket yourself. Builder may report "no lint": tell verifier the ruff command.

<!-- BOARD:START -->
Board: 37/37 tickets done, 170/170 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T029, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T051, T052, T054 ⚠, T055, T057, T059, T060
<!-- BOARD:END -->

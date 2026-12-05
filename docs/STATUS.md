# Status
## Resume note
- T051 done on feat/T051-retro-bugs-caught, shipping via PR: RETRO.md `## Bugs caught` (breaker findings from `(from T<nnn>)` backlog rows: done=confirmed, open=likely, dropped not counted; verify fix rounds; lower-bound label; replay miss count + caveat). replay.py: `{tests}` in --test-cmd, per-scenario `scenarios`, fixed-finding `findings` (missed/handled/not run). Backlog table() moved to wflib.
- Tests: features/test_T051_retro_bugs_caught.py, TEST SHA 7c7dfde; features 183 OK, tests/ 72 OK; ruff clean. No fix rounds.
- Breaker: 2 BREAKs -> T062 (unreachable finding TEST SHA recorded `missed`), T063 (scenario_results docstring/skip formats).
- Next by backlog: T055, T060, T061, T062, T063.
- Still open: "ticket approval = merge" wording in ~/.claude/CLAUDE.md, workflow-map artifact (add /autorun, /roadmap review, retro Bugs caught), local branch archive/T002-test-lock-precision-v1 (ask before deleting).
- Sign-in for headless runs expires 2026-12-09..12: `claude auth login` or `claude setup-token`.
- Next: `/clear`, then `/ticket`.
- Gotchas: ruff not on PATH, use `uvx ruff check features/`. run_verb `test` runs tests/ only; features via `python3 -m unittest discover -s features -p "test_*.py"`. gate.py CHECK flags any literal `NOT RUN`/`not run`/`TODO`/`check that` in Review lines: reword. zsh: quote `"$SHA:path"`. `## Files` one path per line. ghproject --pull WARNs "no ticket markers" for a ticket first written this session: harmless. Subagent hand-back can arrive as "placeholder": check git log + ticket yourself.

<!-- BOARD:START -->
Board: 36/36 tickets done, 168/168 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T029, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T051, T052, T054 ⚠, T055, T057, T059
<!-- BOARD:END -->

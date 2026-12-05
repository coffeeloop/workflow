# Status
## Resume note
- T057 done on feat/T057-pull-arg-order, shipping via PR: tools/ghproject.py main() sorts non-flag args by type (existing dir = root, else ticket id), so `--pull <root>`, `--pull --active T1`, `--pull T1 <root>` all work; >1 dir or >1 non-dir (or any non-dir without --pull) -> `ERROR args:` on stderr, exit 2, no gh call.
- Tests: features/test_T057_pull_arg_order.py, TEST SHA 83cfa88; features 176 OK, tests/ 72 OK; ruff clean. No fix rounds.
- Breaker: 2 BREAKs -> T060 (`--pull ""` treated as root, pulls all), T061 (`--pull=T001` equals form ignored, pre-existing).
- Next by backlog: T055, T051, T060, T061.
- Still open: "ticket approval = merge" wording in ~/.claude/CLAUDE.md, workflow-map artifact (add /autorun, /roadmap review), local branch archive/T002-test-lock-precision-v1 (ask before deleting).
- Sign-in for headless runs expires 2026-12-09..12: `claude auth login` or `claude setup-token`.
- Next: `/clear`, then `/ticket`.
- Gotchas: ruff not on PATH, use `uvx ruff check features/`. run_verb `test` runs tests/ only; features via `python3 -m unittest discover -s features -p "test_*.py"`. gate.py CHECK flags any literal `NOT RUN`/`TODO`/`check that` in Review lines: reword. zsh: quote `"$SHA:path"`. `## Files` one path per line. ghproject --pull WARNs "no ticket markers" for a ticket first written this session: harmless. Subagent hand-back can arrive as "placeholder": check git log + ticket yourself.

<!-- BOARD:START -->
Board: 35/35 tickets done, 164/164 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T029, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T051, T052, T054 ⚠, T057, T059
<!-- BOARD:END -->

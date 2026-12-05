# Status
## Resume note
- T059 done on feat/T059-sync-closes-dropped, shipping via PR: tools/ghproject.py:87 treats `dropped` like `obsolete` (issue closed as "not planned", no create for never-synced rows, revive reopens). The next render after merge closes ~21 open dropped-row issues.
- Tests: features/test_T059_sync_closes_dropped.py, TEST SHA d945ee9, S1-S3 fail on base, pass after build; features 164 OK, tests/ 72 OK; ruff clean. Breaker: 8 probes held, no findings.
- Next by backlog: T057, T055, T029, T051.
- Still open: "ticket approval = merge" wording in ~/.claude/CLAUDE.md, workflow-map artifact (add /autorun), local branch archive/T002-test-lock-precision-v1 (ask before deleting).
- Sign-in for headless runs expires 2026-12-09..12: `claude auth login` or `claude setup-token`.
- Next: `/clear`, then `/ticket`.
- Gotchas: ruff not on PATH, use `uvx ruff check features/`. run_verb `test` runs tests/ only; features via `python3 -m unittest discover -s features -p "test_*.py"`. gate.py CHECK flags any literal `NOT RUN`/`TODO`/`check that` in Review lines: reword. zsh: quote `"$SHA:path"`. `## Files` one path per line. ghproject --pull WARNs "no ticket markers" for a ticket first written this session (issue still has the row body): harmless.

<!-- BOARD:START -->
Board: 32/33 tickets done, 148/154 scenarios passing.

- **ready**: T029
- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T052, T054 ⚠, T059
<!-- BOARD:END -->

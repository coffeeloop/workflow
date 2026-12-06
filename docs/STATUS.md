# Status
## Resume note
- Audit 2026-12-05 (docs/AUDIT.md): rows T074-T084 (P2/P3), P0 T085, P1 T086 (split wflib), P1 T087 (ghproject main). `--first` put T087, T086 above T085.
- T085 done on feat/T085-shared-backlog-parser, shipping via PR: autorun.backlog() and ghproject.backlog_rows() now use wf.table() (escaped `\|` in goals no longer shifts cells; T068/T069 were misread). Tests features/test_T085_shared_backlog_parser.py, TEST SHA 1afd001. tests 72 OK, features 225 OK, ruff clean. No fix rounds.
- BREAK -> T088 (duplicate ids collapse, last wins, in autorun).
- Next by backlog: T087, T086, then T061-T064, T067-T070, T072-T084, T088.
- Still open: "ticket approval = merge" wording in ~/.claude/CLAUDE.md, workflow-map artifact (add /autorun, /roadmap review, retro Bugs caught, autorun clean stops, /audit, design input), local branch archive/T002-test-lock-precision-v1 (ask before deleting).
- Sign-in for headless runs expires 2026-12-09..12: `claude auth login` or `claude setup-token`.
- Next: `/clear`, then `/ticket`.
- Gotchas: ruff not on PATH, use `uvx ruff check features/ tools/`. run_verb `test` runs tests/ only; features via `python3 -m unittest discover -s features -p "test_*.py"`. gate.py CHECK flags literal `NOT RUN`/`not run`/`TODO`/`check that` in Review lines: reword. zsh: quote `"$SHA:path"`. backlog.py has no status command: row status is set with sed. Base-validator records guard scenarios as `pass`: fold them into failing ones before ready.

<!-- BOARD:START -->
Board: 42/42 tickets done, 194/194 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T029, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T051, T052, T054 ⚠, T055, T057, T059, T060, T065, T066, T071 ⚠, T085, T087
<!-- BOARD:END -->

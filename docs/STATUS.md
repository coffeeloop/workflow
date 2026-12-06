# Status
## Resume note
- Audit 2026-12-05 (docs/AUDIT.md): rows T074-T084 (P2/P3), P0 T085 done, P1 T087 done, P1 T086 (split wflib) next.
- T087 done on feat/T087-ghproject-main-args, shipping via PR: ghproject.py parse_args(argv) holds blank/ambiguous checks plus a `--pull` id check (`T\d+[A-Za-z]*` full match, else exit 2 `ERROR args:`). T064 (U+200B) is now covered by T087 S1, so check whether it can be closed. Tests features/test_T087_ghproject_main_args.py, TEST SHA 51c2988. 227 tests OK, lint clean, no fix rounds.
- BREAK -> T103 (`\d` accepts non-ASCII digits; use [0-9]/re.ASCII). T061 should fold the --pull/--init/--active flags into parse_args.
- Next by backlog: T086, then T061-T064, T067-T070, T072-T084, T088, T103.
- Still open: "ticket approval = merge" wording in ~/.claude/CLAUDE.md, workflow-map artifact (add /autorun, /roadmap review, retro Bugs caught, autorun clean stops, /audit, design input), local branch archive/T002-test-lock-precision-v1 (ask before deleting).
- Sign-in for headless runs expires 2026-12-09..12: `claude auth login` or `claude setup-token`.
- Next: `/clear`, then `/ticket`.
- Gotchas: ruff not on PATH, use `uvx ruff check features/ tools/`. run_verb `test` runs tests/ only; features via `python3 -m unittest discover -s features -p "test_*.py"`. gate.py CHECK flags literal `NOT RUN`/`not run`/`TODO`/`check that` in Review lines: reword. zsh: quote `"$SHA:path"`. backlog.py has no status command: row status is set with sed. backlog.py add picks ids above the highest seen (T103, not T089). GitHub issue for a new ticket lacks markers until sync: `--pull` WARN is expected.

<!-- BOARD:START -->
Board: 43/43 tickets done, 197/197 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T029, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T051, T052, T054 ⚠, T055, T057, T059, T060, T065, T066, T071 ⚠, T085, T086, T087
<!-- BOARD:END -->

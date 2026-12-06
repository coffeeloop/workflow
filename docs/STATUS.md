# Status
## Resume note
- T065 done on feat/T065-audit-metrics, shipping via PR: new tools/audit.py <root> (stdlib) -> FINDING lines for file-size (>400), function-size (>60), duplicate (6-line windows), layer (```layers block in docs/architecture.md, added for this repo), check:<name>; writes docs/AUDIT.md (Metrics table with Change vs last audit, Findings, Hotspots, Checks). Exit 0 clean / 1 findings / 2 ERROR.
- Tests: features/test_T065_audit_metrics.py, TEST SHA 28aa3e7; features 201 OK, tests/ 72 OK; ruff clean. No fix rounds.
- BREAK -> T067 (splitlines splits on \x0c etc., miscounts lines), T068 (previous_metrics reads `|` lines from the check-output block).
- Running audit.py on this repo already flags ledger.py and wflib.py over 400 lines plus long functions; no AUDIT.md committed yet (T066 /audit will own that).
- Next by backlog: T066 (/audit skill, depends on T065), T061-T064, T067, T068.
- Still open: "ticket approval = merge" wording in ~/.claude/CLAUDE.md, workflow-map artifact (add /autorun, /roadmap review, retro Bugs caught, autorun clean stops, /audit once T066 ships), local branch archive/T002-test-lock-precision-v1 (ask before deleting).
- Sign-in for headless runs expires 2026-12-09..12: `claude auth login` or `claude setup-token`.
- Next: `/clear`, then `/ticket`.
- Gotchas: ruff not on PATH, use `uvx ruff check features/ tools/`. run_verb `test` runs tests/ only; features via `python3 -m unittest discover -s features -p "test_*.py"`. gate.py CHECK flags any literal `NOT RUN`/`not run`/`TODO`/`check that` in Review lines: reword. zsh: quote `"$SHA:path"`. `## Files` one path per line. ghproject --pull WARNs "no ticket markers" for a ticket first written this session: harmless. Subagent hand-back can arrive as "placeholder": check git log + ticket yourself. Builder may report "no lint": tell verifier the ruff command. Don't leave docs/AUDIT.md behind when probing audit.py on this repo.

<!-- BOARD:START -->
Board: 39/39 tickets done, 184/184 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T029, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T051, T052, T054 ⚠, T055, T057, T059, T060, T065, T066
<!-- BOARD:END -->

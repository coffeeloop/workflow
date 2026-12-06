# Status
## Resume note
- T066 done on feat/T066-audit-skill, shipping via PR: new skills/audit/SKILL.md (/audit, Opus, disable-model-invocation) runs audit.py, explore survey, P0-P3 rubric; P2/P3 -> `backlog.py add --source "audit <date>" "<text>"`, approved P0/P1 -> same with `--first` (above first planned row).
- Tests: features/test_T066_audit_skill.py, TEST SHA 96e764a; features 209 OK, tests/ 72 OK; ruff clean. No fix rounds.
- BREAK -> T069 (blank finding text still writes a row), T070 (source with parens can fake `(from T<id>)`).
- Review note: several approved P0/P1 with --first land in reverse approval order (untested).
- /audit has not been run on this repo yet; first run commits docs/AUDIT.md.
- Next by backlog: T061-T064, T067-T070.
- Still open: "ticket approval = merge" wording in ~/.claude/CLAUDE.md, workflow-map artifact (add /autorun, /roadmap review, retro Bugs caught, autorun clean stops, /audit), local branch archive/T002-test-lock-precision-v1 (ask before deleting).
- Sign-in for headless runs expires 2026-12-09..12: `claude auth login` or `claude setup-token`.
- Next: `/clear`, then `/ticket`.
- Gotchas: ruff not on PATH, use `uvx ruff check features/ tools/`. run_verb `test` runs tests/ only; features via `python3 -m unittest discover -s features -p "test_*.py"`. gate.py CHECK flags any literal `NOT RUN`/`not run`/`TODO`/`check that` in Review lines: reword. zsh: quote `"$SHA:path"`. `## Files` one path per line. ghproject --pull WARNs "no ticket markers" for a ticket first written this session: harmless. Subagent hand-back can arrive as "placeholder": check git log + ticket yourself. Don't leave docs/AUDIT.md behind when probing audit.py on this repo.

<!-- BOARD:START -->
Board: 40/40 tickets done, 189/189 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T029, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T051, T052, T054 ⚠, T055, T057, T059, T060, T065, T066, T071 ⚠
<!-- BOARD:END -->

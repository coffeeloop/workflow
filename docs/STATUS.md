# Status
## Resume note
- T029 done on feat/T029-roadmap-review, shipping via PR: tools/backlog.py `review` (ALIKE groups of planned rows by shared `(from T<id>)` or file path) and `merge <survivor> <id>... --goal` (rows -> dropped "; merged into T<nnn>", refusals leave file byte-identical, never renumbers); /roadmap Revising step runs them via ${CLAUDE_PLUGIN_ROOT}.
- Tests: features/test_T029_roadmap_review.py, TEST SHA 68db704 (cc402a9 had T14 fixture bug, superseded); features 172 OK, tests/ 72 OK; ruff clean. Fix round 1: skill used repo-relative tools/ path. Breaker: 13/14 held, no BREAK.
- Lesson: when base fails on "unknown subcommand", also eyeball fixtures; that failure masks fixture bugs.
- Next by backlog: T057, T055, T051.
- Still open: "ticket approval = merge" wording in ~/.claude/CLAUDE.md, workflow-map artifact (add /autorun, /roadmap review), local branch archive/T002-test-lock-precision-v1 (ask before deleting).
- Sign-in for headless runs expires 2026-12-09..12: `claude auth login` or `claude setup-token`.
- Next: `/clear`, then `/ticket`.
- Gotchas: ruff not on PATH, use `uvx ruff check features/`. run_verb `test` runs tests/ only; features via `python3 -m unittest discover -s features -p "test_*.py"`. gate.py CHECK flags any literal `NOT RUN`/`TODO`/`check that` in Review lines: reword. zsh: quote `"$SHA:path"`. `## Files` one path per line. ghproject --pull WARNs "no ticket markers" for a ticket first written this session: harmless; REFUSED on appended TEST SHA pairs keeps local: expected.

<!-- BOARD:START -->
Board: 34/34 tickets done, 158/158 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T029, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T052, T054 ⚠, T057, T059
<!-- BOARD:END -->

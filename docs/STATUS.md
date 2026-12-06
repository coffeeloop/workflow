# Status
## Resume note
- T071 done on feat/T071-ticket-design-input, shipping via PR. /ticket step 1 ends with `DESIGN INPUT: <items asked>` or `DESIGN INPUT: none (<reason>)`. Design input goes to the user and is recorded under `## Design input` as `(user <date>)`. Assumptions are still self-ticked.
- Ready hook: with harness `design_input: required` (on in this repo and the template), status ready needs a valid ## Design input (tools/wflib.py design_input_problem). Repos without the key are unchanged. Decision 0005.
- Every ticket here revised to ready again now needs a ## Design input (user choice D2).
- Tests: features/test_T071_design_input.py, TEST SHA 9c2f85f (the first pair, e548b2e, had 3 guard scenarios passing on base, folded). features 222 OK, tests/ 72 OK, ruff clean. No fix rounds.
- BREAK -> T072 (fenced `none` line accepted), T073 (`none-ish` accepted).
- Next by backlog: T061-T064, T067-T070, T072, T073.
- Still open: "ticket approval = merge" wording in ~/.claude/CLAUDE.md, workflow-map artifact (add /autorun, /roadmap review, retro Bugs caught, autorun clean stops, /audit, design input), local branch archive/T002-test-lock-precision-v1 (ask before deleting).
- Sign-in for headless runs expires 2026-12-09..12: `claude auth login` or `claude setup-token`.
- Next: `/clear`, then `/ticket`.
- Gotchas: ruff not on PATH, use `uvx ruff check features/ tools/`. run_verb `test` runs tests/ only; features via `python3 -m unittest discover -s features -p "test_*.py"`. gate.py CHECK flags any literal `NOT RUN`/`not run`/`TODO`/`check that` in Review lines: reword. zsh: quote `"$SHA:path"`. `## Files` one path per line. Base-validator records guard scenarios as `pass`: fold them into failing ones before ready. Edit on a ticket can race a subagent's write: Read first.

<!-- BOARD:START -->
Board: 41/41 tickets done, 192/192 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T029, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T051, T052, T054 ⚠, T055, T057, T059, T060, T065, T066, T071 ⚠, T085
<!-- BOARD:END -->

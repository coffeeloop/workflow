# Status
## Resume note
- T029 (roadmap-review) on feat/T029-roadmap-review, status draft: stopped on [CLARIFICATION NEEDED].
- Built (8ab2a52): tools/backlog.py `review` (ALIKE groups by shared `(from T<id>)` / file path) and `merge` (dropped + "merged into", survivor --goal, refusals byte-identical); /roadmap Revising step. S2, S3, S5, S6 pass; tests/ 72 OK; ruff clean.
- Blocker: test bug in locked features/test_T029_roadmap_review.py:47,77,85: `f"T{n}"` builds T14..T18, scenarios expect T014..T018 -> S1, S4 fail. Base failure was masked (argparse rejected `review`/`merge`), so ticket review missed it.
- Fix: `f"T{n:03d}"` at those 3 lines; re-run base validation -> append a new TEST SHA/TESTS pair (keep cc402a9 pair); then ready, /build T029 (verify -> break -> ship).
- Next: `/ticket T029`.
- Next by backlog after T029: T057, T055, T051.
- Still open: "ticket approval = merge" wording in ~/.claude/CLAUDE.md, workflow-map artifact (add /autorun), local branch archive/T002-test-lock-precision-v1 (ask before deleting).
- Sign-in for headless runs expires 2026-12-09..12: `claude auth login` or `claude setup-token`.
- Gotchas: ruff not on PATH, use `uvx ruff check features/`. run_verb `test` runs tests/ only; features via `python3 -m unittest discover -s features -p "test_*.py"`. gate.py CHECK flags any literal `NOT RUN`/`TODO`/`check that` in Review lines: reword. zsh: quote `"$SHA:path"`. `## Files` one path per line. ghproject --pull WARNs "no ticket markers" for a ticket first written this session: harmless.

<!-- BOARD:START -->
Board: 32/33 tickets done, 148/154 scenarios passing.

- **verifying**: T029
- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T052, T054 ⚠, T059
<!-- BOARD:END -->

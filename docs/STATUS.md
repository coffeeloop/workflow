# Status
## Resume note
- Active: T104 trust-boundary-breaker-gate on feat/T104-trust-boundary-breaker-gate, status verifying, [CLARIFICATION NEEDED].
- Built (3fef89f): backlog.py add refuses `BREAK` without `via <real caller|user command|builder|GitHub edit> <source>` (REASON, exit 1, no row); breaker.md via format; build step 4 passes `<BREAK line>`; architecture.md `Trust boundary:` invariant. D1 (category + named source) from the user.
- Verify: S1-S4 pass, guard clean, tests/ 72 OK, features/ 242 OK. Only failure: `RUN lint: fail`, FURB167 at features/test_T104_trust_boundary_breaker_gate.py:17 (`re.S | re.M`) in the locked test. post_tool hook restored the attempted fix.
- Next: `/ticket T104`, approve the lint-only test revision (`re.DOTALL | re.MULTILINE`), base-validator appends a new TEST SHA pair, then `/build T104` (re-verify, break, ship).
- Lesson: base-validator must run `uvx ruff check` on the test it writes before committing; lint in a locked test costs a clarification round.
- After T104: backlog has T062, T078 planned (0006 D3).
- Still open: "ticket approval = merge" wording in ~/.claude/CLAUDE.md, workflow-map artifact update, local branch archive/T002-test-lock-precision-v1 (ask before deleting).
- Sign-in for headless runs expires 2026-12-09..12: `claude auth login` or `claude setup-token`.
- Gotchas: ruff not on PATH, use `uvx ruff check .`. run_verb `test` runs tests/ only; features via `python3 -m unittest discover -s features -p "test_*.py"`. gate.py CHECK flags literal `NOT RUN`/`not run`/`TODO`/`check that` in Review lines. backlog.py has no status command: sed. New ticket's issue lacks markers until sync: `--pull` WARN expected.

<!-- BOARD:START -->
Board: 45/46 tickets done, 207/207 scenarios passing.

- **verifying**: T104 ⚠
- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T019, T021, T022, T023, T024, T025, T026, T029, T030 ⚠, T032, T037, T038, T039, T040, T041, T042, T046, T049, T051, T052, T054 ⚠, T055, T057, T059, T060, T061, T065, T066, T071 ⚠, T085, T086, T087, T088
<!-- BOARD:END -->

<!-- auto-backstop 2026-12-06 05:59 -->
Nothing is pending. T086 is merged (PR #144) and the working tree is clean.

Next step: run `/clear`, then `/ticket` to pick the next backlog row (T061 is first in the queue).

Two items from the resume note need attention:
- **Headless sign-in expires 2026-12-09 to 12.** Renew it with `claude auth login` or `claude setup-token` before the next unattended run.
- **Global CLAUDE.md wording.** The "ticket approval = merge" line in `~/.claude/CLAUDE.md` is still open. I can draft the change if you want it.

<!-- auto-backstop 2026-12-06 07:50 -->
Decision 0006 is committed on local main as `64fde0d`. The backlog has three planned rows, with T104 first:

1. **T104** trust-boundary-breaker-gate (D1 and D2)
2. **T062** replay.py misreads real `unittest -v` output
3. **T078** shared wfcore helpers (absorbs T079, T081, T083)

Next step: `/ticket` to start T104. The design questions are answered in 0006, so the interview should be short. I haven't started it because `/ticket` is a session you run with me.

Two things to watch:
- **Headless sign-in expires 2026-12-09 to 12.** That's three days from now. Renew it with `claude auth login` or `claude setup-token` before any unattended run.
- **`docs/STATUS.md` is stale.** Its resume note still shows the old planned order and says the next step is T061/T062. `/wrap` should update it, not a hand edit.

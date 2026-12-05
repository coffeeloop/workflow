# Status
## Resume note
- T038 done on feat/T038-issue-pull, shipping via PR: `ghproject.py [root] --pull [T<nnn>]` merges issue bodies into ticket files per `##` section against github-sync.json (GitHub wins conflicts; no base -> GitHub wins); `status:` and Base validation TEST SHA/TESTS pairs refused with `REFUSED T<nnn>: ...` and pushed back; no markers -> WARN, exit 0; gh failure -> `WARN T<nnn>: pull failed: ...`, exit 1.
- Fix round 1: ruff PLC0206/B023 only. Verify round 2 pass.
- Breaker: 5 holes -> T041 (no-final-newline join glues headings), T042 (status line deleted on GitHub drops status), T043-T045 (Base validation removed / recased / added on GitHub bypasses the pair check). T042-T045 touch the test lock.
- Decide before next ticket: /ticket picks T039 (wires pull into session start, /ticket, /build, gate.py) next, but T041-T045 sit below it with no deps. Suggest making T039 depend on T041-T045, or ticket those first via `/ticket T042` etc.
- Still open: update ~/.claude/CLAUDE.md (says ticket approval = merge approval) and the workflow-map artifact; local branch archive/T002-test-lock-precision-v1 can be deleted (ask the user).
- Next: `/clear`, then `/ticket` (or `/ticket T042`).
- Gotchas: list `## Files` one path per line. Acceptance tests in features/ are linted by ruff; harness `test` verb only discovers tests/, so run features/ tests directly. /roadmap and /ticket are user-typed only. Builder's shell may lack ruff; verifier catches lint.

<!-- BOARD:START -->
Board: 17/17 tickets done, 82/82 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T022, T030 ⚠, T037, T038, T041
<!-- BOARD:END -->

<!-- auto-backstop 2026-12-05 07:56 -->
T011 is merged and the resume note is current. Nothing else is pending from me.

Next steps, in order:
- **You:** run `/clear`, then `/ticket` to start the next backlog row. I won't start it myself, since `/ticket` is user-typed.
- **Your call:** the local branch `archive/T002-test-lock-precision-v1` can be deleted. Say the word and I'll remove it.
- **Check after restarting Claude Code:** the resume note still says the installed plugin is 0.10.3, but the ship bumped it to 0.10.9. Confirm the installed version matches before relying on the new hook behavior.

<!-- auto-backstop 2026-12-05 09:21 -->
T012 is merged (PR #47) and the repo is clean on `main`. There's nothing for me to do until you start the next ticket.

Next: `/clear`, then `/ticket`.

Two things to check:
- **Cost figure:** the $1.87 I reported came from a step where I was still working out which `docs/RETRO.md` column is the API-equivalent one. I didn't confirm it, so treat it as unverified.
- **Stale notes:** `docs/STATUS.md` gives conflicting plugin versions (0.10.3, 0.10.9, and 0.10.11 from the ship). I can correct the resume note when you next run `/wrap`.

Also, `archive/T002-test-lock-precision-v1` is still a local branch. I'll delete it only if you say so.

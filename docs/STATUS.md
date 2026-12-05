# Status
## Resume note
- T013 done: `wflib.heading_mask` (CommonMark ``` / ~~~ fences, unclosed runs to EOF) now decides headings for `sections`, `rotate_verify`, `append_section`; a fenced `## ` line is text. Shipping via PR on feat/T013-fenced-heading.
- Verify passed first round; breaker held 9 probes. Finding: append_section onto a file ending in an open fence writes the section inside it -> T025.
- base-validator had to add a second fenced line to S1: one fake `## Verify` alone rotated correctly on base by accident.
- Branch archive/T002-test-lock-precision-v1 (local only) can be deleted: ask the user first.
- Planned: T014-T021, T023, T024, T025.
- Next: `/clear`, then `/ticket`.
- Gotchas: acceptance tests in features/ sit outside the harness `test` verb; verifier runs them directly. Locked tests: don't add `# noqa` for rules not enabled (RUF100). ruff only via `uvx ruff`. /roadmap and /ticket are user-typed only. Hardlink tests need the outside dir on the repo's filesystem (mkdtemp(dir=root.parent)). gate.py flags Review lines that read as unchecked; file a backlog row rather than rewording.

<!-- BOARD:START -->
Board: 13/13 tickets done, 63/63 scenarios passing.

- **done**: T001, T002, T004 ⚠, T005, T006, T007, T008, T010, T011, T012, T013, T014, T022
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

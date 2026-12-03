# Status
## Resume note
- Active: T001 code-quality reviewer + review fan-out, `status: building`, branch `feat/T001-code-quality-reviewer`.
- Done: tools/reviews.py (select/merge/validate), gate requires `REVIEW <id>: pass`, ledger step `review`, agents quality-reviewer + finding-validator, /build step 4 fan-out, v0.10.0. 86 tests + ruff green.
- Stopped: max_fix_rounds (2) hit. Round 2 breaker BREAKs (tools/reviews.py key handling), see ticket's last ## Verify:
  - line numbers not int-normalized (`a.py:010` vs `a.py:10`)
  - path named `break` collides with the BREAK pseudo-key
  - validations last-wins: CONFIRMED then REJECTED drops a P1 (should fail-safe: confirmed wins)
- Next: `/build T001` to retry with those lines (user's call).
- Gotchas: installed plugin is 0.6.1 but repo is 0.9.0+, so /build ran the 0.6.1 flow (no gate/smoke). Update the install after ship.
  Repo CLAUDE.md is symlinked as ~/.claude/CLAUDE.md (global) - don't put repo stack notes there.
  After ship: update the workflow-map artifact (flow changed: review fan-out).

<!-- BOARD:START -->
Board: 0/1 tickets done, 7/7 scenarios passing.

- **building**: T001
<!-- BOARD:END -->

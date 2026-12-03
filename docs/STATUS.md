# Status
## Resume note
- T001 code-quality reviewer + review fan-out: `done`, shipping via PR from `feat/T001-code-quality-reviewer` (v0.10.0).
- Next: `/clear`, then `/ticket` (no backlog yet: next is a one-off or `/roadmap` for the remaining 9 reviewers).
- Follow-ups worth ticketing:
  - guard_diff reads one TEST SHA; tests added in a ticket revision can't get their own base (T001 had to re-baseline).
  - test-lock hook blocks Read/Bash that merely mention a locked test path; should block writes only.
  - Remaining reviewers: UI design, UX, security, a11y, performance, data/migrations, API contract, test quality (registry `when` globs ready).
- Gotchas: installed plugin was 0.6.1; T001 ran the old pipeline, so its own ticket has no `REVIEW T001: pass` line (new gate would refuse it if re-run). Update the install after ship.
  Repo CLAUDE.md = global ~/.claude/CLAUDE.md (symlink). Update the workflow-map artifact for the review fan-out.

<!-- BOARD:START -->
Board: 1/1 tickets done, 8/8 scenarios passing.

- **done**: T001
<!-- BOARD:END -->

# Global working agreement
# Re-sent on every request. Keep short. Procedures live in skills; stack details in each repo's CLAUDE.md.

## Project memory
- Start every session from `docs/STATUS.md`. Don't re-explore the repo to rebuild context.
- Source of truth: `docs/backlog.md`, `docs/epics/*.md`.
  Tickets: the record is the ticket's GitHub issue; `docs/tickets/*.md` is the local copy.
  Planner context: `docs/product.md`, `docs/design.md` and `docs/decisions/`.
- Never edit STATUS.md or `docs/site/` by hand; /wrap and render_status.py own them (and the repo's GitHub Project board).
- New repo without `docs/`? Suggest /init-project.

## Phases (one session per ticket; the ticket is the only handoff)
- Think the idea through in /design as a front-end mockup, then /roadmap (Opus): mockup -> `docs/design.md` (approved) -> `docs/backlog.md` (+ epics if large). A hook refuses a backlog or epic before the design is approved.
- /ticket (Opus, with the user): next backlog row -> ticket with approved assumptions; base-validator commits failing tests.
- Approval starts /build in the same session: builder -> verifier -> breaker agents (Sonnet, fresh context each), then /ship.
  Running /ticket is the approval to merge (`auto_ship`). Builder reuses before writing new code; acceptance tests are hook-locked.
- Ambiguous or conflicting scenario: stop and add [CLARIFICATION NEEDED] to the ticket. Never force a pass.
- Hook says [BLOCKED]: stop, summarize, go to /ticket. `status: stuck`: only the user clears it.
- After a ticket ships: /clear, then /ticket. Before a manual /clear or /compact: run /wrap.

## Context discipline
- Grep/Glob before Read; read with offset/limit. Skip lockfiles, generated code, build output.
- Pipe noisy output (`| tail -50`, quiet flags). Run the narrowest test target first.
- Use Explore for broad searches. No subagents for work doable inline in a few steps.
- Don't switch models mid-session; start a new session instead.

## Quality bar
- Done = ticket scenarios pass + existing tests pass + lint/typecheck clean + no error lines in test or built-site logs, with evidence shown.
- An error line is a failure until proven otherwise. Never call one "the known issue" without matching its exact text to a recorded line.
- Small diffs; match existing patterns. Never claim something works without running it.
- Ask before force-pushes, `reset --hard`, deleting branches or files you didn't create, pushing to main, or anything that publishes outside the repo. Routine local, reversible work needs no confirmation.

## Style and git
- Terse. No preamble or recap. Diffs and file:line, not whole files. One question at a time.
- Commit at each green checkpoint (conventional commits). Never force-push or touch main without asking; /ship (or an approved ticket with `auto_ship`) is the ask.
- New work starts on a `feat/` branch. Commits on local main (status notes, roadmap) ride along in the next ticket's PR; never ask the user to push main.

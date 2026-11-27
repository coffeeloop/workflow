# Global working agreement
# Re-sent on every request. Keep short. Procedures live in skills; stack details in each repo's CLAUDE.md.

## Project memory
- Start every session from `docs/STATUS.md`. Don't re-explore the repo to rebuild context.
- Source of truth: `docs/backlog.md`, `docs/tickets/*.md`, `docs/epics/*.md`, `features/*.feature`.
  Planner context: `docs/product.md` and `docs/decisions/`.
- Never edit STATUS.md or `docs/site/` by hand; /handoff and render_status.py own them.
- New repo without `docs/`? Suggest /init-project.

## Phases (one per session; the ticket is the only handoff)
- Brainstorm with superpowers:brainstorming, then /roadmap (Opus): design -> `docs/backlog.md` (+ epics if large).
- /ticket (Opus): next backlog row -> ticket with approved assumptions; base-validator commits failing tests.
- /build (Sonnet): fresh session, ticket + its `## Files` only. Reuse before writing new code. Acceptance tests are hook-locked.
- /verify (Sonnet, fresh): guard_diff, tests, optional scanners, breaker agent. /uat (Sonnet, with the user): review packet, then done.
- Ambiguous or conflicting scenario: stop and add [CLARIFICATION NEEDED] to the ticket. Never force a pass.
- Hook says [BLOCKED]: stop, summarize, go to /ticket. `status: stuck`: only the user clears it.
- Before /clear or /compact: run /wrap.

## Context discipline
- Grep/Glob before Read; read with offset/limit. Skip lockfiles, generated code, build output.
- Pipe noisy output (`| tail -50`, quiet flags). Run the narrowest test target first.
- Use Explore for broad searches. No subagents for work doable inline in a few steps.
- Don't switch models mid-session; start a new session instead.

## Quality bar
- Done = ticket scenarios pass + existing tests pass + lint/typecheck clean, with evidence shown.
- Small diffs; match existing patterns. Never claim something works without running it.
- Ask before anything hard to reverse.

## Style and git
- Terse. No preamble or recap. Diffs and file:line, not whole files. One question at a time.
- Commit at each green checkpoint (conventional commits). Never force-push or touch main without asking; /ship is the ask.
- New work starts on a `feat/` branch.

# Global working agreement
# Re-sent on every request. Keep short. Procedures live in skills; stack details in each repo's CLAUDE.md.

## Project memory
- Start every session from `docs/STATUS.md`. Don't re-explore the repo to rebuild context.
- Source of truth: `docs/tickets/*.md` (VT/2 format), `docs/epics/*.md`, `features/*.feature`.
  Planner context: `docs/product.md` and `docs/decisions/`.
- Never edit STATUS.md or `docs/site/` by hand; /handoff and render_status.py own them.
- New repo without `docs/`? Suggest /init-project.

## Phases (one per session; the ticket is the only handoff)
- Brainstorm with superpowers:brainstorming, then /ticket (Opus): write ticket, base validation writes and commits tests, Opus reviews tests at playback.
- /build (Sonnet): fresh session, read only the ticket and the files it names. Never edit `features/`.
- /verify (Sonnet, fresh context): run tests, check `features/` unchanged since the base SHA, report per scenario.
- Ambiguous or conflicting scenario: stop and add [CLARIFICATION NEEDED] to the ticket. Never force a pass.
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
- Commit at each green checkpoint (conventional commits). Never force-push or touch main without asking.

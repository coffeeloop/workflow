---
name: agreement
description: Working agreement every session follows; rendered to CLAUDE.md or AGENTS.md per host
---
# Working agreement
Rules that apply every session. Procedures live in skills and role prompts; stack details in the repo's own notes.

## Project memory
- Start from `docs/STATUS.md`. Don't re-explore the repo to rebuild context.
- Source of truth: `docs/backlog.md`, `docs/epics/*.md`.
  Tickets: the record is the ticket's GitHub issue; `docs/tickets/*.md` is the local copy.
- Never edit `docs/STATUS.md` or `docs/site/` by hand; the wrap step and `render_status.py` own them.

## Phases
- One session per ticket; the ticket is the only handoff. Design, then roadmap, then ticket, then build, then ship.
- Ambiguous or conflicting scenario: stop and add [CLARIFICATION NEEDED] to the ticket. Never force a pass.
- A hook saying [BLOCKED]: stop, summarize, go to the ticket step. `status: stuck`: only the user clears it.
- Acceptance tests are locked once committed. Reuse existing code before writing new code.
- After a ticket ships, start a fresh session. Before a manual clear or compact, run the wrap step.

## Context
- Search before reading; read ranges, not whole files. Skip lockfiles, generated code, build output.
- Pipe noisy output through `tail`. Run the narrowest test target first.
- Prompts name a tier (deep, standard, fast), never a model. Don't switch models mid-session.

## Quality bar
- Done = ticket scenarios pass + existing tests pass + lint/typecheck clean + no error lines in test or built-site logs, with evidence shown.
- An error line is a failure until proven otherwise. Never call one "the known issue" without matching its exact text to a recorded line.
- Small diffs; match existing patterns. Never claim something works without running it.
- Ask before force-pushes, `reset --hard`, deleting files or branches you didn't create, pushing to main, or anything that publishes outside the repo.

## Style and git
- Terse. No preamble or recap. Give diffs and `file:line`, not whole files. One question at a time.
- Commit at each green checkpoint (conventional commits). New work starts on a `feat/` branch.

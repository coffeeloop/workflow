# Product
## Vision
A Claude Code plugin that runs software work as a controlled factory: design -> roadmap -> ticket -> build -> verify -> ship,
with the ticket as the only handoff, acceptance tests locked by hooks, and rules enforced by code rather than instructions.

## Users
- Solo developer (the author) driving Claude Code on personal projects (e.g. santa-tracker), plugin installed from the
  coffeeloop marketplace.
- Claude itself: skills, agents and hooks are read by the model every session, so their text is product surface.

## Constraints
- Claude Code plugin format: `.claude-plugin/`, `skills/`, `agents/`, `hooks/`; installed copy lives in the plugin cache.
- Python 3 standard library only for tools and hooks (no third-party deps); tests run with `python3 -m unittest`.
- Context cost matters: everything loaded per session (CLAUDE.md, skill bodies, agent prompts) stays short.
- Enforce, don't instruct: prefer a hook or tool check over another line of prompt text.

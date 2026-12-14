# Product
## Vision
A host-agnostic workflow that runs software work as a controlled factory: design -> roadmap -> ticket -> build -> verify -> ship,
with the ticket as the only handoff, acceptance tests locked, and rules enforced by code rather than instructions.
Enforcement lives in git and CI, so it holds whichever agent host wrote the code. Claude Code (plugin) and Codex
(AGENTS.md) are adapters generated from one prompt source. Cursor and Gemini come later (decision 0008).

## Users
- Solo developer (the author) driving an agent host (Claude Code today, Codex next) on personal projects (e.g. santa-tracker).
- The agent itself: generated skills, agents and AGENTS.md are read by the model every session, so their text is product surface.

## Constraints
- Host-neutral core: tools run as `wf <verb>` from a standalone install; per-host adapters (Claude plugin format
  `.claude-plugin/`, `skills/`, `agents/`, `hooks/`; Codex AGENTS.md) are generated, not hand-written.
- Host hooks are a fast path only; the guarantee is CI plus the git pre-push hook, and branch protection on main.
- Python 3 standard library only for tools and hooks (no third-party deps); tests run with `python3 -m unittest`.
- Context cost matters: everything loaded per session (CLAUDE.md/AGENTS.md, skill bodies, agent prompts) stays short.
- Enforce, don't instruct: prefer a git/CI check (or a hook as fast path) over another line of prompt text.

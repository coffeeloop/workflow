# 0008 Host-agnostic Workflow, Codex first
status: accepted (user, 2026-12-13)

## Context
Workflow is a Claude Code plugin. The tools/*.py layer is already portable (stdlib Python, result lines, exit codes).
The parts that only work with Claude are: hooks (test lock, done gate), subagent orchestration in /build, `${CLAUDE_PLUGIN_ROOT}` paths in
skills and agents, ledger.py (reads Claude session files) and autorun.py (spawns `claude -p`). The separate
"Factory" effort is abandoned and its lessons fold into Workflow. The user wants Workflow to run on other agent
hosts, with Codex first.

## Decision
D1 Enforcement lives in git and CI, not in a host. The test lock, gate.py and guard_diff run in CI and in a git
pre-push hook. Claude hooks stay as a fast path that catches problems earlier, but they are no longer the guarantee.
Builds on 0007 (CI as merge gate).
D2 One entry point: `wf <verb>` runs every tool from a standalone install. It replaces `${CLAUDE_PLUGIN_ROOT}/tools`
paths, and the architecture.md invariant on plugin paths changes with it (T123).
D3 Host-neutral orchestrator: `wf run` runs each pipeline step (build, verify, break) as its own headless agent process,
so every step starts with a fresh context in a new process instead of a subagent. autorun.py is the seed. Claude's /build
also calls `wf run` and loses its subagent orchestration, so all hosts share one pipeline (user, 2026-12-13).
D4 Prompts are written once. Per-host adapters are generated and checked for drift. The first adapters are the
Claude plugin (agents, skills) and an AGENTS.md for Codex.
D5 Order. Phase A (Codex-critical path) is E01 enforcement -> E02 `wf` -> E03 orchestrator -> E04 adapters,
with T110 and T111 first. Phase B (E05) adds a ledger adapter per host, then Cursor and Gemini. It is broken down later.

## Tickets
See `docs/backlog.md`, epics E01-E05 (T110, T112, T111, T119-T132).

## Exit criteria (Phase A is done when every line holds, with the evidence linked here)
E1 Every Phase A row is `done` according to the gate, and 0007's exit criteria hold.
E2 A PR that edits a locked test, or claims done without a passing gate, fails `ci` and is refused by branch
protection. A push of the same change is refused by pre-push.
E3 `grep -r 'CLAUDE_PLUGIN_ROOT}/tools'` over skills/, agents/ and hooks/ finds nothing. `wf` runs on a machine without Claude Code.
E4 In a scratch repo, Codex takes a ready ticket to merged through `wf run --host codex` (T131 evidence).

## Consequences
- docs/product.md's vision changes: Workflow is a host-agnostic workflow, and the Claude Code plugin is one adapter.
- The guarantee moves from the session to the server. A run without the Claude hooks is still gated at push and at merge.
- Generated skill and agent files can't be hand-edited once E04 lands. Edits go to the prompt source.
- Ledger and /retro stay Claude-only until E05.

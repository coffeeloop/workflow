---
name: retro
description: Project retro from the token ledger - where tokens went, what the workflow caught, and what plain Claude would likely have cost. `/retro [question]` answers from docs/RETRO.md; `/retro replay [ticket]` re-runs one shipped ticket with plain Claude to measure the difference. Use for /retro.
disable-model-invocation: true
argument-hint: "[question] | replay [ticket id]"
---
# /retro $ARGUMENTS

Numbers come from scripts; the model only interprets. Don't read transcripts or the ledger yourself.

1. Refresh: `python3 ${CLAUDE_PLUGIN_ROOT}/tools/ledger.py`. It reads Claude Code's session files and rewrites `docs/ledger.jsonl` and `docs/RETRO.md`.
2. **`replay`** (only when `$ARGUMENTS` starts with it):
   - Pick the ticket: the one given, else the `done` ticket whose workflow cost (RETRO.md, Per ticket) is the median. Skip tickets that already have a `replay` line unless the user named one.
   - Find the test command from the repo's `CLAUDE.md` or harness `verbs` (the narrowest one that runs the ticket's `TESTS:` files). Make it verbose and put `{tests}` where the test paths go, e.g. `python3 -m unittest -v {tests}`: replay.py fills in the ticket's tests, then each fixed breaker finding's tests, and records per-scenario and per-finding results.
   - Ask once, with numbers: "This re-runs <ticket> with plain Claude (workflow plugin off) on Opus in a throwaway copy of the repo, capped at $<budget> (default 5; about 2x the ticket's workflow cost). It edits files there without asking. OK?" Stop on no.
   - Run `python3 ${CLAUDE_PLUGIN_ROOT}/tools/replay.py . <ticket> --test-cmd "<cmd>" --budget <n>`, then step 1 again.
3. Spawn `retro` with the repo root and the questions: `$ARGUMENTS` if it's a question; for a bare `/retro` or after a replay, these three: what would plain Claude likely have cost; what problems did the workflow control; what did the workflow catch that plain Claude would likely have missed; where did the tokens go and what would cut them.
4. Relay its answer. Commit `docs/ledger.jsonl docs/RETRO.md` (`docs: retro`). On `main`, commit locally only; it ships with the next ticket's PR. Never ask the user to push main.

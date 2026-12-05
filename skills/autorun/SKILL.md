---
name: autorun
description: Ship the backlog unattended, one fresh headless session per planned row, stopping at the first row that does not ship. Use for /autorun only.
argument-hint: "[--max N] [--permission-mode <mode>] [--max-budget-usd <n>]"
disable-model-invocation: true
---
# /autorun $ARGUMENTS

Runs `/ticket` headless for each eligible `planned` backlog row, in order. Each session sets `WF_AUTORUN=1` (no one to ask). It stops at the first row that doesn't ship.

1. Run in the background: `python3 ${CLAUDE_PLUGIN_ROOT}/tools/autorun.py . $ARGUMENTS`
2. When it ends, relay its `STOP` and `SUMMARY` lines in plain words, plus the one next step: `blocked`/`clarification`/`stuck` -> `/ticket <id>`; `ship failed` -> `/build <id>`; `dirty tree` -> commit or stash first; `no claude binary` -> install Claude Code or put `claude` on PATH; `unmet deps` -> fix those rows' `Depends on` in docs/backlog.md.

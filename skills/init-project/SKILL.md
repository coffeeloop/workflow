---
name: init-project
description: Scaffold the docs/features/harness layout in a repo (product.md, STATUS.md, epics, tickets, decisions, verify-harness). Use for /init-project.
disable-model-invocation: true
---
# /init-project
1. Refuse to overwrite: skip any file that exists, list what was skipped.
2. Copy `${CLAUDE_PLUGIN_ROOT}/templates/` into the repo: `docs/{product.md,STATUS.md}`, `docs/{epics,tickets,decisions,site}/.gitkeep`, `features/.gitkeep`, `.claude/verify-harness.yaml`, `.claude/verify-harness.local.yaml`, and `CLAUDE.md` (only if absent).
3. Append `.claude/verify-harness.local.yaml` to `.gitignore`.
4. Ask (one at a time) for: product vision/users/constraints -> fill `docs/product.md`; stack run/test/lint commands -> fill `CLAUDE.md` and the harness `verbs`.
5. Commit: `chore: init workflow scaffolding`. Next: superpowers:brainstorming, then `/ticket` (Opus session).

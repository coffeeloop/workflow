---
name: init-project
description: Scaffold the docs/features/harness layout in a repo (product.md, architecture.md, STATUS.md, epics, tickets, decisions, verify-harness). Use for /init-project.
disable-model-invocation: true
---
# /init-project
1. Refuse to overwrite: skip any file that exists, list what was skipped.
2. Copy `${CLAUDE_PLUGIN_ROOT}/templates/` into the repo: `docs/{product.md,architecture.md,STATUS.md}`, `docs/{epics,tickets,decisions,site}/.gitkeep`, `features/.gitkeep`, `.claude/verify-harness.yaml`, `.claude/verify-harness.local.yaml`, and `CLAUDE.md` (only if absent). Not `templates/{ticket,backlog,epic}.md`; /ticket and /roadmap read those from the plugin.
3. Append `.claude/verify-harness.local.yaml` and `.claude/workflow-state/` to `.gitignore`.
4. Ask (one at a time) for: product vision/users/constraints -> `docs/product.md`; layers, invariants, past "don't"s -> `docs/architecture.md` (existing repo: draft it from a quick `explore` pass, then confirm); stack run/test/lint commands -> `CLAUDE.md` and harness `verbs`; available scanners (semgrep, import linter, jscpd) -> harness `checks`.
5. Commit: `chore: init workflow scaffolding`. Next: superpowers:brainstorming, then `/roadmap`, then `/ticket` (Opus sessions).

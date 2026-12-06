---
name: audit
description: On-demand structural audit. Runs tools/audit.py, has the explore agent survey hotspots and layer breaches, ranks findings P0-P3, files P2/P3 into the backlog and proposes P0/P1 one at a time. Never automatic. Use for /audit.
model: opus
disable-model-invocation: true
---
# /audit

User-invoked only. Never run from a hook, pipeline step, /wrap or /autorun. Findings become backlog rows for /ticket; this skill fixes nothing.

1. **Measure.** Run `python3 ${CLAUDE_PLUGIN_ROOT}/tools/audit.py .`. Exit 2: show the `ERROR` line and stop. Exit 0 or 1: continue with `docs/AUDIT.md`.
2. **Survey.** Spawn the `explore` agent with paths only: `docs/AUDIT.md`, the Hotspots files, the files named in `layer`, `duplicate` and `function-size` FINDING lines, and `docs/architecture.md`. Ask for problems the script can't see (mixed responsibilities, near-duplicate logic, wrong abstractions), each as `file:line` + one line.
3. **Rank** every finding (script and agent) by this rubric. A finding without a `file:line` is dropped.
   - **P0**: causes wrong behaviour or unsafe state now (a layer breach in a safety path, copies that have already diverged).
   - **P1**: blocks or slows planned work (a hotspot or oversize file that planned backlog rows touch).
   - **P2**: debt with a concrete, local fix (oversize function, duplicate not yet diverged, layer breach outside safety paths).
   - **P3**: cosmetic or speculative.
   Skip a finding whose `file:line` already appears in a planned `(audit` row of `docs/backlog.md`.
4. **File P2/P3.** For each: `python3 ${CLAUDE_PLUGIN_ROOT}/tools/backlog.py add --source "audit <YYYY-MM-DD>" "<P<n> file:line text>"`. Never edit the backlog by hand.
5. **Propose P0/P1**, one question at a time in chat, with the finding and its `file:line`. Approved: `python3 ${CLAUDE_PLUGIN_ROOT}/tools/backlog.py add --source "audit <YYYY-MM-DD>" --first "<P<n> file:line text>"`. Declined: write nothing.
6. **Finish.** Commit `docs/AUDIT.md` and `docs/backlog.md` as `docs: audit <date>` on the current branch. Print the new row ids per priority.

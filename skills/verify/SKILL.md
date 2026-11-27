---
name: verify
description: Verify phase (Sonnet, fresh context). Runs the ticket's tests, guards against test theater and scope creep, runs optional scanners, and sends a breaker agent at the change. Reports per scenario. Use for /verify <ticket>.
model: sonnet
disable-model-invocation: true
argument-hint: <ticket id>
---
# /verify $ARGUMENTS

You did not build this. Don't read the build session's reasoning; trust only the ticket, tests, and src. Pipe every command through `tail`.

1. **Guard**: `python3 ${CLAUDE_PLUGIN_ROOT}/tools/guard_diff.py docs/tickets/$ARGUMENTS*.md`. Any `FAIL` line (acceptance tests changed, assertions removed, skips added, tests deleted, code under test mocked) = verify fails; report it and stop. Keep the `WARN` lines and the `CHANGED:` list.
2. **Tests**: run the ticket's scenarios via `.claude/verify-harness.yaml` (plus `.local.yaml`), then the full suite + lint + typecheck. Show the evidence lines.
3. **Checks**: for each non-empty `checks.*` in the harness (sast, boundaries, dupes, mutate), run it with `{files}` = the `CHANGED:` list. A sast hit on a changed line, a boundary violation, or a new duplicate block fails verify. Mutation score is reported, not gated.
4. **Break it**: spawn `breaker` with the ticket path and the `CHANGED:` list. Each `BREAK` line fails verify unless the ticket rules it out; `OUT` lines go in the report only.
5. Append `## Verify <date>` to the ticket: one `RESULT <ID>: pass|fail|not run` per scenario (reason on fail), then the guard WARNs, check results, and breaker lines.
6. Verdict:
   - Everything passes: `status: uat`. Next: fresh session, `/uat $ARGUMENTS`.
   - Code is wrong (test fail, guard FAIL, check fail, BREAK): `status: building`; send the user to `/build $ARGUMENTS`.
   - A scenario itself looks wrong, or a BREAK reveals a missing requirement: `[CLARIFICATION NEEDED]` -> `/ticket $ARGUMENTS`.
7. Run `python3 ${CLAUDE_PLUGIN_ROOT}/tools/render_status.py`.

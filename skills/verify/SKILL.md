---
name: verify
description: Verify phase (Sonnet, fresh context). Runs the ticket's tests, checks features/ is unchanged since the test SHA, reports per scenario. Use for /verify <ticket>.
model: sonnet
disable-model-invocation: true
argument-hint: <ticket id>
---
# /verify $ARGUMENTS

You did not build this. Don't read the build session's reasoning; trust only the ticket, tests, and src.

1. `git diff <test SHA>..HEAD -- features/` must be empty (SHA from the ticket's `## Base validation`). If not: FAIL, report the diff stat, stop.
2. Run the ticket's scenarios via the harness (`.claude/verify-harness.yaml`, plus `.local.yaml` if present). Pipe output through `tail`.
3. Run the full existing suite + lint + typecheck. Show the evidence lines.
4. Append `## Verify <date>` to the ticket with one line per scenario: `RESULT <ID>: pass|fail|not run` + a one-line reason on fail.
5. All pass and checks clean: `status: uat`. Any fail: `status: building`; tell the user to go back to /build. If a scenario itself looks wrong: `[CLARIFICATION NEEDED]` -> /ticket.
6. After the UAT verdict is `done`: rerun the regression suite before setting `status: done`.
7. Run `python3 ${CLAUDE_PLUGIN_ROOT}/tools/render_status.py`.

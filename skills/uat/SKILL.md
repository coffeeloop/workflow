---
name: uat
description: Acceptance review with the user (Sonnet, fresh session). Builds a risk-ranked review packet, has the user explain the change, then approves to done or sends it back. Use for /uat <ticket>.
model: sonnet
disable-model-invocation: true
argument-hint: <ticket id>
---
# /uat $ARGUMENTS

Goal: spend the user's attention only where it matters, and make sure they understand what they're approving.

1. Refuse unless `status: uat`. Read the ticket (Goal, Assumptions, Build notes, latest Verify) and `git diff <TEST SHA> --stat`.
2. **Review packet**, highest risk first, max ~6 items, each `file:line` + one line on why to look:
   - lines in `risk:` areas (auth, input, I/O, serialization, crypto, migrations)
   - imports that cross `docs/architecture.md` layers; anything touching an invariant
   - `Least sure about` items from Build notes
   - files flagged `not in ## Files`, budget overruns, new dependencies
   - changed logic with no test reaching it (use the harness `coverage` verb if present, otherwise judge from the tests)
   Show only those hunks (`git diff <TEST SHA> -- <file>` sliced to the lines). Don't dump the whole diff.
3. **Explain gate** (skip if harness `explain_gate: false`): ask the user to say in 2 lines what the change does and why. Compare against the diff. If they missed or misread something material, point to the exact lines and ask again. Don't approve on a wrong explanation.
4. **Verdict** from the user:
   - Approve: rerun the full regression suite + lint/typecheck, show evidence, append `## UAT <date>: approved`, set `status: done`.
   - Reject: append `## UAT <date>: rejected` with the user's reasons as concrete fixes, set `status: building`, next `/build $ARGUMENTS`. Wrong requirement instead: `[CLARIFICATION NEEDED]` -> `/ticket $ARGUMENTS`.
5. Run `python3 ${CLAUDE_PLUGIN_ROOT}/tools/render_status.py`, then /wrap.

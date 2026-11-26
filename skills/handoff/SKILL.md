---
name: handoff
description: Write the resume note into docs/STATUS.md and regenerate the status board and site. Use for /handoff (normally via /wrap).
disable-model-invocation: true
---
# /handoff
1. Write the handoff note (max ~15 lines) into `docs/STATUS.md` ABOVE the `<!-- BOARD:START -->` marker, replacing the previous note: active ticket + status, what's done, next exact step + which command/model, open questions/blockers, gotchas. No history.
2. Run `python3 ${CLAUDE_PLUGIN_ROOT}/tools/render_status.py` (regenerates the board region and `docs/site/`). Never hand-edit those.
3. Reply with the next command to run, one line.

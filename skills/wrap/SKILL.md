---
name: wrap
description: Save the session's state: commit, sync the ticket, write the resume note into docs/STATUS.md, and regenerate the status board and site. Runs at the end of every /build pipeline; run it yourself before a manual /clear or /compact. Use for /wrap.
---
# /wrap
Do in order, tersely:
1. Uncommitted work? Commit at a green point or note why not.
2. Ensure the active ticket's `status:` and any `[CLARIFICATION NEEDED]` are current.
3. Write the resume note (max ~15 lines) into `docs/STATUS.md` ABOVE the `<!-- BOARD:START -->` marker, replacing the previous note: active ticket + status, what's done, the next exact command, open questions/blockers, gotchas. No history.
4. Run `python3 ${CLAUDE_PLUGIN_ROOT}/tools/render_status.py` (regenerates the board region and `docs/site/`). Never hand-edit those. It also moves the cards on the repo's GitHub Project, if one is set up. Commit `docs/` and `.claude/github-project.json` (`docs: status`) if they changed.
5. Reply with the next command to run, one line.

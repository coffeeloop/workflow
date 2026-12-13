---
name: ship
description: Save a good stopping point to GitHub. Runs checks, commits, merges the work into main through a pull request, and pulls main back down. Updates the installed plugin when the repo is a plugin marketplace. Use for /ship, or when the /build pipeline ships a verified ticket.
argument-hint: "[short description of the change]"
---
# /ship $ARGUMENTS

The user is a solo developer and new to git. Running /ship is their approval to merge into main. So is running /ticket when the harness has `auto_ship: true`: the /build pipeline then calls /ship after verify passes. Explain results in plain words, not git jargon. At any error you don't fully understand (merge conflict, rejected push, failing check): stop, say what happened in one or two sentences, and suggest the fix. Never force-push, never `reset --hard`, never skip checks.

1. **Where are we**: `git status -sb`, `git remote -v`, `gh auth status`.
   - No `origin`: ask once whether to create a private GitHub repo (`gh repo create <dir name> --private --source . --push`), then run `python3 ${CLAUDE_PLUGIN_ROOT}/tools/ghproject.py --init` if `docs/tickets/` exists (sets up the GitHub Project board), then continue.
   - On `main` with nothing uncommitted and nothing unpushed: say "nothing new to ship" and stop.
   - On `main` with changes: `git switch -c feat/<slug from $ARGUMENTS or the changes>` (the changes come along).
2. **Checks**: run the repo's test and lint commands (from its CLAUDE.md, or the obvious ones for the stack). Failure: stop and show the failing lines. No tests at all: say so, then continue.
3. **Ledger** (repo has `docs/tickets/`): `python3 ${CLAUDE_PLUGIN_ROOT}/tools/ledger.py --ship`. A script, no model: it reads Claude Code's session files and updates `docs/ledger.jsonl` and `docs/RETRO.md`. A hook refuses the push on a ticket branch until those are committed.
4. **Changelog** (ticket branch): add one line at the top of the list in `CHANGELOG.md` (create it with a `# Changelog` heading if missing): `- <date> <id>: <ticket Goal, first sentence>`.
5. **Commit** anything uncommitted: review `git status --short` first. Don't commit secrets (`.env*`, keys, tokens) or build output; if one shows up untracked, ask whether to add it to `.gitignore`. Conventional-commit message.
6. **Plugin repo** (`.claude-plugin/plugin.json` exists) and plugin files changed since `origin/main`: bump the patch version in `plugin.json` (0.2.0 -> 0.2.1) unless it was already bumped, and commit it. Plugin updates only notice a new version number.
7. **Merge**:
   ```
   git push -u origin HEAD
   gh pr create --base main --fill      # reuse the open PR for this branch if one exists
                                        # ticket branch: --title "<id>: <goal>" and a --body of the ticket's
                                        # Goal, its ## Review lines, the latest RESULT lines, and
                                        # `Closes #<issue>` from .claude/github-project.json items[<id>]
   python3 ${CLAUDE_PLUGIN_ROOT}/tools/ci_wait.py <pr> --sha $(git rev-parse HEAD)   # waits for checks; exit 0 = pass (or no CI)
   gh pr merge --merge --delete-branch                   # only when ci_wait exited 0
   git switch main && git pull --ff-only
   ```
   Merge only when `ci_wait.py` exits 0. On any other exit (1 fail, 2 error, 3 timeout) stop without merging: show its `FAIL`/`PENDING`/`REASON` lines in plain words and let the user decide. This applies to every /ship run.
8. **Plugin repo only**: read the marketplace name from `.claude-plugin/marketplace.json`, then `claude plugin marketplace update <marketplace>` and `claude plugin update <plugin>@<marketplace>`. Tell the user to restart Claude Code to use it.
9. **Report** in 3-4 lines: PR link, this ticket's API-equivalent cost from `docs/RETRO.md`, what got merged (one line per commit), that this computer and GitHub now match, and that the next piece of work will start on a new branch.

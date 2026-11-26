#!/usr/bin/env bash
# One-time setup: symlink CLAUDE.md, merge env/effort into ~/.claude/settings.json.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
c=~/.claude/CLAUDE.md
if [ -e "$c" ] && [ ! -L "$c" ]; then mv "$c" "$c.bak.$(date +%s)"; fi
ln -sfn "$here/CLAUDE.md" "$c"
s=~/.claude/settings.json
cp "$s" "$s.bak.$(date +%s)"
jq '.env.CLAUDE_CODE_SUBAGENT_MODEL="sonnet" | .effortLevel="medium"' "$s" > "$s.tmp" && mv "$s.tmp" "$s"
echo "linked $c -> $here/CLAUDE.md; settings merged (backups kept)"

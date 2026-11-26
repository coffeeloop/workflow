#!/usr/bin/env bash
# PreCompact: block a MANUAL compact if STATUS.md is stale (>15 min). Auto-compact is never blocked
# (blocking it at the context limit would stall the session).
in=$(cat)
[ "$(jq -r '.trigger // "manual"' <<<"$in")" = "manual" ] || exit 0
f="${CLAUDE_PROJECT_DIR:-$PWD}/docs/STATUS.md"
[ -f "$f" ] || exit 0
age=$(( $(date +%s) - $(stat -f %m "$f" 2>/dev/null || stat -c %Y "$f") ))
if [ "$age" -gt 900 ]; then
  jq -n '{decision:"block",reason:"STATUS.md is older than 15 min. Run /wrap first, then compact."}'
fi

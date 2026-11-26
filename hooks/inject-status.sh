#!/usr/bin/env bash
# SessionStart: inject docs/STATUS.md as context so the session resumes without re-exploring.
f="${CLAUDE_PROJECT_DIR:-$PWD}/docs/STATUS.md"
[ -f "$f" ] || exit 0
head -c 8000 "$f" | jq -Rs '{hookSpecificOutput:{hookEventName:"SessionStart",additionalContext:("Resume point (docs/STATUS.md):\n"+.)}}'

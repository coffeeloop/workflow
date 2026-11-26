#!/usr/bin/env bash
# SessionEnd (clear): backstop. Detached Haiku run appends a rough note to STATUS.md.
# Must return fast (hook budget ~1.5s), so everything slow runs in the background.
in=$(cat)
t=$(jq -r '.transcript_path // empty' <<<"$in"); cwd=$(jq -r '.cwd // empty' <<<"$in")
[ -f "$t" ] && [ -f "$cwd/docs/STATUS.md" ] || exit 0
# Skip if /wrap already ran in the last 15 min.
age=$(( $(date +%s) - $(stat -f %m "$cwd/docs/STATUS.md" 2>/dev/null || stat -c %Y "$cwd/docs/STATUS.md") ))
[ "$age" -gt 900 ] || exit 0
nohup bash -c '
  note=$(jq -r "select(.type==\"user\" or .type==\"assistant\") | .message.content | if type==\"string\" then . else (map(select(.type==\"text\").text)|join(\" \")) end" "$1" 2>/dev/null \
    | tail -c 30000 \
    | claude -p --model haiku --effort low --disallowedTools "*" \
      "From this session excerpt write 3-6 terse bullets: what was done, current state, next step, open questions. No preamble." 2>/dev/null)
  [ -n "$note" ] && printf "\n<!-- auto-backstop %s -->\n%s\n" "$(date +%F\ %H:%M)" "$note" >> "$2/docs/STATUS.md"
' _ "$t" "$cwd" >/dev/null 2>&1 &
disown
exit 0

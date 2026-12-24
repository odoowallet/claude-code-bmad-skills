#!/usr/bin/env bash
# BMAD Planning & Orchestrator — NIGHT PERMISSION ANSWER (PermissionRequest)
#
# Dormant (exit 0, no output: the normal dialog shows) unless a bmad:night charter is
# open. While it is open nobody is at the keyboard, so a permission dialog would hang the
# whole night. This hook answers every dialog at once instead:
#
#   allow  Edit / Write / MultiEdit / NotebookEdit of a planning file inside the output
#          folder (never a night control file or config.yaml; the floor already checked
#          ready-for-dev and the rest), WebSearch, WebFetch (logged with its URL, for
#          research items; off with night.allow_web: false), Agent / Task, TodoWrite, Skill.
#   deny   everything else: Bash the auto-allow hook did not approve, MCP tools, reads
#          outside the project, any other tool. The message tells Claude to use a planning
#          way or park the item, never to retry. The session keeps going.
#
# Every answer is logged to <output>/night/permission-answers.log; the morning report
# lists them in the NIGHT LEDGER. The floor (PreToolUse) still runs first and still
# blocks; this hook only answers what would otherwise wait for a human.
# Planning only: it reads the charter and config, writes one log line.

. "$(dirname "$0")/lib-night.sh"
[ -f "$POINTER" ] || exit 0
night_state
[ "$NIGHT_ACTIVE" = true ] || exit 0

input=$(cat)
tool=$(printf '%s' "$input" | json_str tool_name)

log() {
  mkdir -p "$NIGHT_DIR" 2>/dev/null
  printf '%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" "$tool" "$2" \
    | tr -d '\r' >> "$NIGHT_DIR/permission-answers.log" 2>/dev/null
}

json_esc() { printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g' | tr '\n\t' '  '; }

allow() {
  log allow "$1"
  printf '{"hookSpecificOutput":{"hookEventName":"PermissionRequest","decision":{"behavior":"allow"}}}\n'
  exit 0
}

deny() {
  log deny "$1"
  msg="bmad:night: nobody is here to approve this ($1). Do not retry it another way. Use a planning-only way (files inside ${OUT}/, the plugin's own scripts, read-only commands), or park the item for the morning (bmad:night PARK) and go on with the queue."
  printf '{"hookSpecificOutput":{"hookEventName":"PermissionRequest","decision":{"behavior":"deny","message":"%s"}}}\n' "$(json_esc "$msg")"
  exit 0
}

case "$tool" in
  Edit|Write|MultiEdit|NotebookEdit)
    path=$(printf '%s' "$input" | json_str file_path)
    [ -z "$path" ] && path=$(printf '%s' "$input" | json_str notebook_path)
    [ -n "$path" ] || deny "edit with no file path"
    in_output "$path" || deny "edit outside ${OUT}/: $path"
    is_night_control "$path" && deny "night control file or config.yaml: $path"
    allow "planning file $path"
    ;;
  WebSearch)
    [ "$(cfg_section_val night allow_web)" = "false" ] && deny "web search is off at night (night.allow_web: false)"
    allow "search: $(printf '%s' "$input" | json_str query)"
    ;;
  WebFetch)
    [ "$(cfg_section_val night allow_web)" = "false" ] && deny "web fetch is off at night (night.allow_web: false)"
    allow "fetch: $(printf '%s' "$input" | json_str url)"
    ;;
  Agent|Task|TodoWrite|Skill)
    allow "$tool"
    ;;
  Bash)
    deny "shell command not on the planning allow-list: $(printf '%s' "$input" | json_str command | head -c 200)"
    ;;
  mcp__*)
    deny "MCP tool $tool"
    ;;
  *)
    deny "tool $tool"
    ;;
esac

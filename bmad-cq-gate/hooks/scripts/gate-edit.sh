#!/usr/bin/env bash
# bmad-cq-gate — PreToolUse on Edit|Write|MultiEdit|NotebookEdit
# Blocks code edits while Open CQs block the active story. Planning files
# (output folder, docs/, .claude/, *.md) and files outside the project stay
# editable so the CQ can be decided and recorded.
# Disable per project: .claude/cq-gate.off  (or env CQ_GATE=off)

. "$(dirname "$0")/lib.sh"
[ "${CQ_GATE:-on}" = "off" ] && exit 0
[ -f "$ROOT/.claude/cq-gate.off" ] && exit 0

input=$(cat)
path=$(printf '%s' "$input" | json_str file_path)
[ -z "$path" ] && path=$(printf '%s' "$input" | json_str notebook_path)
[ -z "$path" ] && exit 0

in_project "$path" || exit 0
is_planning "$path" && exit 0

cqs=$(blocking_cqs)
[ -z "$cqs" ] && exit 0

# publish.mention_bmad: false (or brownfield.publish: export): code carries no planning ids
sect() { [ -n "$CFG" ] && awk -v s="$1" -v k="$2" '/^[^ \t#]/{inside=($0 ~ "^" s ":")} inside && $0 ~ "^[ \t]+" k ":" {v=$0; sub(/^[^:]*:[ \t]*/,"",v); sub(/[ \t]+#.*$/,"",v); gsub(/["\047]/,"",v); print v; exit}' "$CFG"; }
mark="\`CQ-NNN provisional\`"
if [ "$(sect publish mention_bmad)" = "false" ] || [ "$(sect brownfield publish)" = "export" ]; then
  mark="a plain comment \`provisional: <the question in a few words>\` (no CQ id, no BMAD)"
fi

{
  echo "bmad-cq-gate: code edit blocked — Open CQs must be decided before coding:"
  printf '%s\n' "$cqs" | awk -F'|' '{ printf "  - %s: %s (stories: %s)\n", $1, $2, $3 }'
  echo "Do this now: for each CQ, show its decision card (options + the AI's recommended best option"
  echo "and why) and ASK the user to pick (AskUserQuestion if available, recommended first). Record"
  echo "it as Provisional (final, never re-confirmed); write the assumption and review trigger yourself."
  echo "Ask about all of them at once. Never decide for the user, unless they already said to take the"
  echo "recommendations (\"chốt hết\", \"you decide\", cq.preflight: all): then do that now. Record it with the bmad:cq workflow (status, decision-log, story"
  echo "citations), then retry this edit. Mark code that depends on a Provisional CQ with ${mark}."
} >&2
exit 2

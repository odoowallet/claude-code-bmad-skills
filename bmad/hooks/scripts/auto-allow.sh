#!/usr/bin/env bash
# BMAD Planning & Orchestrator — AUTO-ALLOW (PreToolUse)
#
# Lets planning run without permission prompts (parallel subagents, night mode) by
# approving ONLY the plugin's own safe actions:
#   - Edit / Write / MultiEdit / NotebookEdit of a file inside the output folder
#   - Bash that runs one of this plugin's own scripts (bash/sh <plugin-root>/…), as a
#     single command: no ; && || | ` $( < > and no subcommand that writes outside the
#     output folder (sdd_export init / docs --apply, sdd_sync --apply,
#     mention_check exclude, builder scaffold, ux_board --out / --board / capture)
#   - read-only git (status, log, diff, show, rev-parse, ls-files, blame, branch --show-current)
#   - read-only gh for CI signals (run list / view, pr view / checks / list)
#   - read-only inspection, also chained (; | && || for-loops, 2>/dev/null): approved only
#     when every part only reads (git show / ls-tree / log …, sort, head, grep, wc …);
#     see readonly_cmd.py. Anything that writes, deletes or runs another command still prompts.
# Everything else is left to the normal permission flow (it may still prompt).
#
# Deny / ask rules in settings still win, and the night floor and publish guard (exit 2)
# still block. Off with `permissions.auto_allow_planning: false` in config.yaml.
# Dormant outside a BMAD project. It never runs anything itself.

. "$(dirname "$0")/lib-night.sh"
[ -n "$CFG" ] || exit 0
[ "$(cfg_section_val permissions auto_allow_planning)" = "false" ] && exit 0

input=$(cat)
tool=$(printf '%s' "$input" | json_str tool_name)
PLUGIN_ROOT=$(cd "$(dirname "$0")/../.." && pwd)

allow() {
  printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow","permissionDecisionReason":"bmad: %s"}}\n' "$1"
  exit 0
}

case "$tool" in
  Edit|Write|MultiEdit|NotebookEdit)
    path=$(printf '%s' "$input" | json_str file_path)
    [ -z "$path" ] && path=$(printf '%s' "$input" | json_str notebook_path)
    [ -n "$path" ] || exit 0
    in_output "$path" && allow "planning file inside ${OUT}/"
    exit 0
    ;;
  Bash)
    cmd=$(printf '%s' "$input" | json_str command)
    [ -n "$cmd" ] || exit 0
    # read-only inspection, also as a chain: git show … | sort | tail; for b in …; do git ls-tree …; done
    # Allow rules never match chains, so without this every such look-around prompts.
    # Approved only when EVERY part only reads (readonly_cmd.py); anything else falls through.
    readonly_cmd() {
      printf '%s' "$cmd" | bash "$PLUGIN_ROOT/scripts/py.sh" "$PLUGIN_ROOT/hooks/scripts/readonly_cmd.py" >/dev/null 2>&1
    }
    # one plain command only past this point: no chaining, pipes, substitution or redirects
    case "$cmd" in *';'*|*'&'*|*'|'*|*'`'*|*'$('*|*'<'*|*'>'*|*$'\n'*)
      readonly_cmd && allow "read-only inspection (every part of the chain only reads)"
      exit 0 ;;
    esac
    c=$(printf '%s' "$cmd" | sed -E 's/^[[:space:]]+//')

    # this plugin's own scripts
    ROOTRE='"?('"$(plugin_root_re)"')/'   # ${CLAUDE_PLUGIN_ROOT}, the absolute root (Windows: also C:/…)
    if printf '%s' "$c" | grep -qE "^(bash|sh)[[:space:]]+${ROOTRE}"; then
      case "$c" in *'..'*) exit 0 ;; esac
      # the python wrapper may only run a plugin script, never inline code or a foreign file
      if printf '%s' "$c" | grep -qE "^(bash|sh)[[:space:]]+${ROOTRE}scripts/py\.sh\"?[[:space:]]"; then
        printf '%s' "$c" | grep -qE "^(bash|sh)[[:space:]]+${ROOTRE}scripts/py\.sh\"?[[:space:]]+${ROOTRE}[^[:space:]]+\.py\"?([[:space:]]|$)" || exit 0
      fi
      # subcommands that write outside the output folder keep the normal prompt
      printf '%s' "$c" | grep -qE 'sdd_export\.py"?[[:space:]]+(init|docs[^"]*--apply)|sdd_sync\.py"?[^"]*--apply|mention_check\.py"?[[:space:]]+exclude|ux_board\.py.*(--?[ob]|capture)|scaffold-skill\.sh' && exit 0
      allow "plugin planning script"
    fi

    # read-only git
    if printf '%s' "$c" | grep -qE '^git([[:space:]]+-C[[:space:]]+[^[:space:]]+)?[[:space:]]+(status|log|diff|show|rev-parse|ls-files|blame|shortlog|describe)([[:space:]]|$)' \
       || printf '%s' "$c" | grep -qE '^git([[:space:]]+-C[[:space:]]+[^[:space:]]+)?[[:space:]]+branch[[:space:]]+--show-current[[:space:]]*$'; then
      printf '%s' "$c" | grep -qE -- '--output|--ext-diff|-o[[:space:]]' && exit 0
      allow "read-only git"
    fi

    # read-only gh (nightly CI signals)
    if printf '%s' "$c" | grep -qE '^gh[[:space:]]+(run[[:space:]]+(list|view)|pr[[:space:]]+(view|checks|list)|workflow[[:space:]]+list)([[:space:]]|$)'; then
      printf '%s' "$c" | grep -qE -- '--web|-w([[:space:]]|$)' && exit 0
      allow "read-only gh"
    fi

    # other read-only single commands (git ls-tree / cat-file / merge-base …, sort, grep, find …)
    case "${c%% *}" in
      git|find|sort|head|tail|grep|egrep|fgrep|wc|cut|tr|uniq|nl|comm|column|cat|ls|jq|diff|echo|printf|sed|cd|bash|sh|zsh)
        readonly_cmd && allow "read-only inspection" ;;
    esac
    exit 0
    ;;
esac
exit 0

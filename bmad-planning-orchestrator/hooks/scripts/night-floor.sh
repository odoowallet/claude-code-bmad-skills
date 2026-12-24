#!/usr/bin/env bash
# BMAD Planning & Orchestrator — NIGHT FLOOR (PreToolUse)
#
# Dormant (exit 0 immediately) unless a bmad:night charter is open. While it is open,
# the unattended session may only PLAN:
#   - Edit / Write / MultiEdit / NotebookEdit: only files inside the output folder,
#     never the night control files or config.yaml, and never a change that moves a
#     story to ready-for-dev (that is the morning's human gate).
#   - Bash: no git writes, no deletes, no installs, no builds / tests / deploys, no
#     arbitrary interpreters, no redirects or file moves outside the output folder.
#     Plugin scripts under the plugin root may run (they only write planning files).
#   - Agent / Task: no isolation (worktree / remote = git writes), no dev-runner agents.
#   - AskUserQuestion: denied (nobody is there to answer; the Night Ladder decides or parks).
# A blocked call exits 2 with the reason (Claude sees it) and is logged to
# <output>/night/floor-denials.log for the morning report.
#
# HONEST LABEL: a fail-closed guardrail against direct escapes, not a sandbox.
# The human's prompt (UserPromptSubmit → night-wake.sh) lifts it.

. "$(dirname "$0")/lib-night.sh"
[ -f "$POINTER" ] || exit 0
night_state
[ "$NIGHT_ACTIVE" = true ] || exit 0

input=$(cat)
tool=$(printf '%s' "$input" | json_str tool_name)

deny() {
  mkdir -p "$NIGHT_DIR" 2>/dev/null
  printf '%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$tool" "$1" >> "$NIGHT_DIR/floor-denials.log" 2>/dev/null
  {
    echo "bmad:night floor: blocked — $1"
    echo "A night charter is open: plan only, inside ${OUT}/. Do not retry this another way."
    echo "If the work truly needs it, park it as a morning item (bmad:night: PARK) and move on."
  } >&2
  exit 2
}

PLUGIN_ROOT=$(cd "$(dirname "$0")/../.." && pwd)
PREAPPROVE=""; [ -f "$CHARTER" ] && PREAPPROVE=$(fm_val "$CHARTER" preapprove)

# under <output>/audit/ ? (audit reports: at night only the readiness-auditor subagent writes them)
in_audit() {
  local p r o
  p=$(norm_path "$1"); r=$(norm_path "$ROOT"); o=$(norm_path "$OUT")
  is_abs "$p" || p="$r/$p"
  case "$p" in "$r/$o/audit/"*) return 0 ;; esac
  return 1
}
AGENT=$(printf '%s' "$input" | json_str agent_type)   # set only inside a subagent
is_auditor() { case "$AGENT" in readiness-auditor|*:readiness-auditor) return 0 ;; esac; return 1; }
# Antigravity / Copilot do not tell a hook which subagent acts, so "only the auditor writes
# audit/" cannot hold there: the pre-approval gate stays shut on those hosts.
NONCLAUDE=""; case "${BMAD_HOST:-}" in antigravity|copilot) NONCLAUDE="$BMAD_HOST" ;; esac
# shell writes at night never target stories, sprint-status, handoff, audit/ or a glob
shell_target_bad() {  # $1 = a write target (quotes already removed) → prints the reason
  case "$1" in *[\*\?\[]*) echo "a glob as a write target"; return 0 ;; esac
  case "$(norm_path "$1")" in *.story.md|*sprint-status.yaml|*handoff-manifest.json) echo "story / sprint-status / handoff files change only through Edit / Write or night_ready.py"; return 0 ;; esac
  in_audit "$1" && { echo "audit reports are written only by the readiness-auditor subagent"; return 0; }
  return 1
}


case "$tool" in
  Edit|Write|MultiEdit|NotebookEdit)
    path=$(printf '%s' "$input" | json_str file_path)
    [ -z "$path" ] && path=$(printf '%s' "$input" | json_str notebook_path)
    [ -z "$path" ] && deny "no file path in the edit"
    in_output "$path" || deny "writes outside ${OUT}/ are off-limits at night ($path)"
    is_night_control "$path" && deny "night control files and config.yaml are write-protected while the charter is open ($path)"
    in_audit "$path" && [ -z "$NONCLAUDE" ] && ! is_auditor && deny "at night only the readiness-auditor subagent (opus) writes under ${OUT}/audit/: spawn it to audit, do not write the report yourself ($path)"
    case "$(norm_path "$path")" in *handoff-manifest.json)
      [ "$PREAPPROVE" = "ready-for-dev+handoff" ] || deny "handoff manifests are emitted in the morning, not at night (the charter does not pre-approve handoff)"
      [ "$tool" = "Write" ] || deny "at night write handoff-manifest.json whole (Write), so its story list can be checked"
      bad=$(printf '%s' "$input" | bash "$PLUGIN_ROOT/scripts/py.sh" "$PLUGIN_ROOT/skills/night/scripts/ready_check.py" manifest "$ROOT/$OUT" "$CHARTER" 2>/dev/null)
      case $? in
        0) ;;
        1) deny "the manifest lists stories that were not ready at Sleep and did not pass night_ready.py: $(printf '%s' "$bad" | tr '\n' ' ')" ;;
        *) deny "could not read the manifest's story list (ready_check.py)" ;;
      esac ;;
    esac
    if [ "$tool" != "NotebookEdit" ]; then
      # apply the edit to the whole file and count ready-for-dev status lines before / after
      printf '%s' "$input" | bash "$PLUGIN_ROOT/scripts/py.sh" "$PLUGIN_ROOT/hooks/scripts/ready_delta.py" "$ROOT" >/dev/null 2>&1
      case $? in
        0) ;;
        1) deny "moving a story to ready-for-dev is a morning (human) gate; with a pre-approval in the charter, only night_ready.py may do it" ;;
        3) deny "this story is ready-for-dev: it is locked at night, so dev gets it as it was audited; park the change for the morning" ;;
        *) deny "could not check whether this edit sets ready-for-dev (ready_delta.py); edit the file in a simpler way" ;;
      esac
    fi
    exit 0
    ;;
  Bash)
    cmd=$(printf '%s' "$input" | json_str command)
    [ -z "$cmd" ] && exit 0
    S='(^|[;&|({`]|\$\()[[:space:]]*'   # start of a command segment
    chk() { printf '%s' "$cmd" | grep -qE "$1"; }

    chk 'night/(\.active|\.human-wake|\.stop-state|charter-)' && deny "night control files are off-limits"
    # the pre-approval gate, exactly: bash <root>/scripts/py.sh <root>/skills/night/scripts/night_ready.py <args>
    # one line, no shell operators, no substitutions — anything else that names it is denied
    R="\"?($(plugin_root_re))[/\\\\]"
    GATE_RE="^[[:space:]]*(bash|sh)[[:space:]]+${R}scripts[/\\\\]py\\.sh\"?[[:space:]]+${R}skills[/\\\\]night[/\\\\]scripts[/\\\\]night_ready\\.py\"?([[:space:]]+[^;&|\`<>\$(){}]*)?$"
    is_gate() {
      case "$cmd" in *"
"*|*"$(printf '\r')"*) return 1 ;; esac
      printf '%s' "$cmd" | grep -qE "$GATE_RE"
    }
    is_readonly() { printf '%s' "$cmd" | bash "$PLUGIN_ROOT/scripts/py.sh" "$PLUGIN_ROOT/hooks/scripts/readonly_cmd.py" >/dev/null 2>&1; }
    if is_gate; then
      [ -n "$NONCLAUDE" ] && deny "pre-approval needs Claude Code (on $NONCLAUDE a hook cannot tell the auditor from the session); leave the story backlog for the morning"
    elif chk 'night_ready\.py'; then
      deny "run night_ready.py exactly as bmad:night gives it, as a single command"
    else
      # ready-for-dev from the shell (update-status.sh, sed -i, redirects …): only the gate;
      # read-only looks (grep ready-for-dev …) pass
      dq=$(printf '%s' "$cmd" | tr -d "\"'\\\\")   # 'ready-for-d''ev' and ready\-for-dev count too
      { chk 'ready-for-dev' || printf '%s' "$dq" | grep -q 'ready-for-dev'; } && ! is_readonly \
        && deny "moving a story to ready-for-dev is a morning (human) gate; with a pre-approval in the charter, only night_ready.py may do it"
      # a status value built by expansion (ready-for-${X:-dev}, $'\x64') is never a plain word
      printf '%s' "$dq" | grep -qE -- '--status[=[:space:]]+[^[:space:]]*[$`]' \
        && deny "update-status.sh takes a literal --status value at night"
      # audit reports come from the readiness-auditor subagent only (Write tool), never the shell
      { chk '(^|[^[:alnum:]_.-])audit[/\\]' || printf '%s' "$dq" | grep -qE '(^|[^[:alnum:]_.-])audit[/\\]'; } && ! is_readonly \
        && deny "at night audit reports under ${OUT}/audit/ are written only by the readiness-auditor subagent"
    fi
    chk "${S}(sudo|su|doas)[[:space:]]" && deny "privilege escalation"
    chk "${S}git([[:space:]]+-[cC][[:space:]]+[^[:space:]]+)*[[:space:]]+(push|pull|merge|rebase|reset|commit|tag|cherry-pick|revert|am|apply|checkout|switch|restore|clean|stash|rm|mv|worktree|branch[[:space:]]+-[dDmM]|filter-branch|gc|prune|update-ref|config)" \
      && deny "git write operations wait for the morning (read-only git is fine)"
    chk "${S}(rm|rmdir|shred|truncate|dd|mkfs)[[:space:]]" && deny "deleting files is not allowed at night"
    chk "${S}ln[[:space:]]" && deny "links are not made at night (a link can point a protected folder somewhere else)"
    chk "(curl|wget)[^|]*\|[[:space:]]*(ba|z|da)?sh" && deny "piping downloads into a shell"
    chk "${S}(npm|pnpm|yarn|bun|pip[0-9]*|pipx|uv|poetry|gem|cargo|go|brew|apt|apt-get|yum|dnf|apk|pixi|composer|dotnet|mvn|gradle|make|cmake|bazel|docker|podman|kubectl|helm|terraform|tofu|pulumi|ansible|ansible-playbook|vagrant|serverless|sls|firebase|vercel|netlify|fly|heroku|aws|gcloud|az)([[:space:]]|$)" \
      && deny "installs, builds, tests, deploys and cloud/GitHub calls are out of scope for planning — and never at night"
    # GitHub CLI: read-only CI results only (nightly test signals); everything else is denied
    if chk "${S}gh([[:space:]]|$)"; then
      chk "${S}gh[[:space:]]+(run[[:space:]]+(list|view)|pr[[:space:]]+(view|checks|list)|workflow[[:space:]]+list)([[:space:]]|$)" \
        || deny "only read-only gh (run list/view, pr view/checks/list, workflow list) is allowed at night"
      chk "${S}gh[[:space:]]+run[[:space:]]+(rerun|cancel|delete|download)" && deny "gh run writes are not allowed at night"
    fi
    chk "${S}(pytest|jest|vitest|mocha|tox|nox|phpunit|rspec|ctest)([[:space:]]|$)" && deny "running tests is out of scope for planning"
    chk "${S}(eval|exec|source|\.)[[:space:]]" && deny "eval / exec / source of arbitrary code"
    chk "${S}(bash|sh|zsh|dash|ksh)[[:space:]]+-c" && deny "inline shell (-c)"
    chk "${S}(python[0-9.]*|node|deno|ruby|perl|php|osascript|lua|Rscript)[[:space:]]+-[ceE]" && deny "inline interpreter code"
    # interpreters / shells may only run this plugin's own scripts
    if chk "${S}(bash|sh|zsh|python[0-9.]*|node|ruby|perl)[[:space:]]+[^-]"; then
      chk "($(plugin_root_re)|bmad-planning-orchestrator)[/\\\\](scripts|skills|hooks)[/\\\\]" \
        || deny "only the plugin's own planning scripts may run at night"
    fi
    # redirects and in-place edits must stay inside the output folder (no glob expansion here)
    set -f
    for tgt in $(printf '%s' "$cmd" | grep -oE '>>?\|?[[:space:]]*[^[:space:];&|<>]+' | sed -E 's/^>>?\|?[[:space:]]*//') \
               $(printf '%s' "$cmd" | grep -oE '(^|[|;&(])[[:space:]]*tee([[:space:]]+[^;&|<>)]+)+' | sed -E 's/^[|;&(]?[[:space:]]*tee//' | tr ' ' '\n' | grep -v '^-' | grep .); do
      case "$tgt" in /dev/null|/dev/stderr|/dev/stdout|'&1'|'&2') continue ;; esac
      tgt=$(printf '%s' "$tgt" | tr -d "\"'")
      in_output "$tgt" || deny "redirect writes outside ${OUT}/ ($tgt)"
      is_night_control "$tgt" && deny "night control files are off-limits"
      why=$(shell_target_bad "$tgt") && deny "$why ($tgt)"
    done
    if chk "${S}(sed|perl)[[:space:]]+(-[a-zA-Z]+[[:space:]]+)*-[a-zA-Z]*i" || chk "${S}(mv|cp|ln|touch|mkdir|chmod|chown|install|rsync)[[:space:]]"; then
      for tok in $cmd; do
        case "$tok" in -*|'&&'|'||'|';'|'|'|[\"\']s/*|s/*|y/*) continue ;; esac
        case "$tok" in */*|*.md|*.yaml|*.yml|*.json|*[\*\?\[]*)
          t=$(printf '%s' "$tok" | tr -d "\"'")
          case "$t" in *CLAUDE_PLUGIN_ROOT*|*bmad-planning-orchestrator/*) continue ;; esac
          in_output "$t" || deny "file changes outside ${OUT}/ ($t)"
          is_night_control "$t" && deny "night control files, ledgers and config.yaml are write-protected while the charter is open ($t)"
          why=$(shell_target_bad "$t") && deny "$why ($t)" ;;
        esac
      done
    fi
    exit 0
    ;;
  Agent|Task)
    # subagents may plan; a worktree / remote agent makes git writes the Bash rules never see,
    # and dev-runner agents implement: neither runs at night
    iso=$(printf '%s' "$input" | json_str isolation)
    [ -n "$iso" ] && deny "subagents with isolation '$iso' create git worktrees / remote runs; at night spawn planning agents without isolation"
    case "$(printf '%s' "$input" | json_str subagent_type)" in
      dev-runner:*|developer|fixer|resolver|evidence) deny "implementation agents (dev-runner) never run at night: the dev run starts in the morning" ;;
    esac
    exit 0
    ;;
  AskUserQuestion)
    # nobody is at the keyboard: a question dialog would wait until morning
    deny "nobody is here to answer a question at night; apply the Night Ladder (decide via bmad:cq Auto-decide, fork, propose, or park the item) and go on"
    ;;
  PowerShell)
    # Windows: the rules above read bash syntax, so PowerShell is not checked; fail closed.
    deny "PowerShell is not allowed while a night charter is open; run planning scripts with the Bash tool (Git Bash)"
    ;;
esac
exit 0

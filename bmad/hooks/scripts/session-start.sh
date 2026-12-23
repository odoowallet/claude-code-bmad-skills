#!/bin/bash
# BMAD Planning & Orchestrator — Session Start Hook
# Detects if cwd is a BMAD project and prints a one-line context summary.
# Exits silently (code 0) when not a BMAD project — no noise, no token cost.

# Locate the output folder: honour config if present, default to bmad-output/
CONFIG_FILE="bmad-output/project-context.md"
OUTPUT_FOLDER="bmad-output"

# Quick config probe: bmad:init writes <output>/config.yaml (paths.output_folder);
# the legacy project-config.yaml is still honoured.
for cfg in "bmad-output/config.yaml" "bmad-output/project-config.yaml"; do
  if [ -f "$cfg" ]; then
    OF=$(grep -m1 -E "^[[:space:]]*output_folder:" "$cfg" 2>/dev/null | sed -E "s/^[^:]*:[[:space:]]*//; s/[[:space:]]+#.*$//; s/[\"'[:space:]]//g" | tr -d "\r")
    case "$OF" in ""|*"{{"*) ;; *) OUTPUT_FOLDER="$OF" ;; esac
    CONFIG_FILE="${OUTPUT_FOLDER}/project-context.md"
    break
  fi
done

# Opened in a subfolder, or in a linked git worktree whose copy has no (uncommitted) output
# folder: use the project's config from the parent folder / main checkout (read-only context).
LOCATED_VIA=""
if [ ! -d "$OUTPUT_FOLDER" ]; then
  . "$(dirname "$0")/../../scripts/lib-locate.sh"
  if bmad_locate "${CLAUDE_PROJECT_DIR:-.}" && [ "$BMAD_VIA" != here ]; then
    OUTPUT_FOLDER=$(dirname "$BMAD_CFG")
    CONFIG_FILE="${OUTPUT_FOLDER}/project-context.md"
    LOCATED_VIA="$BMAD_VIA"
  fi
fi

# pixi project (whether or not BMAD is initialised): anything to install is a `pixi add`
# in the project, never a separate install
if [ -f pixi.toml ] || { [ -f pyproject.toml ] && grep -q '^\[tool\.pixi' pyproject.toml 2>/dev/null; }; then
  echo "BMAD pixi: this project uses pixi. Whenever something must be installed (runtime, package, CLI), say and plan it as \`pixi add <pkg>\` in the project (\`--pypi\` only if not on conda-forge), and run commands as \`pixi run …\`. Never suggest pip/uv/npm -g/brew/apt or a separate install. BMAD helper scripts run via \"\${CLAUDE_PLUGIN_ROOT}/scripts/py.sh\" and need nothing extra."
fi

# Must have both an output folder AND project-context.md to be a BMAD project
if [ ! -d "$OUTPUT_FOLDER" ] || [ ! -f "$CONFIG_FILE" ]; then
  exit 0
fi

# Extract track and phase from project-context.md (first matching line each)
TRACK=$(grep -m1 "^track:" "$CONFIG_FILE" 2>/dev/null | cut -d: -f2 | tr -d ' "' | tr '[:upper:]' '[:lower:]')
PHASE=$(grep -m1 "^current_phase:" "$CONFIG_FILE" 2>/dev/null | cut -d: -f2 | tr -d ' "')

TRACK=${TRACK:-unknown}
PHASE=${PHASE:-unknown}

echo "BMAD context: track=${TRACK}, phase=${PHASE} — artifacts in ${OUTPUT_FOLDER}/"
case "$LOCATED_VIA" in
  parent) echo "BMAD location: this session was opened in a subfolder; the planning workspace is ${OUTPUT_FOLDER}/ (pass that path to the plugin's scripts)." ;;
  main-worktree) echo "BMAD location: this is a linked git worktree without its own planning workspace; the project's is ${OUTPUT_FOLDER}/ in the main checkout. Read it from there; editing it from here may ask for permission (it is outside this folder)." ;;
esac
echo "BMAD orchestration: you (this tab) are the orchestrator, and the user cannot see your subagents well (in VS Code a background agent is almost invisible). Before you spawn subagents, say ONE line: how many, what each does, and whether they run in the background (then: 'I will report back here; /bmad:status shows them from any tab'). After each one finishes, say one line (done / what it produced / what is next). Never end a turn silently while background agents still run."

# Surface: the VS Code extension takes no CLI flags and ignores the project's defaultMode.
# Tell Claude to word every "how to start / switch / open" instruction for that surface.
if [ "${CLAUDE_CODE_ENTRYPOINT:-}" = "claude-vscode" ]; then
  echo "BMAD surface: VS Code extension. When telling the user how to do something, use the extension's UI, not CLI flags: permission mode = the mode indicator under the prompt box (Manual / Edit automatically / Plan / Auto; the project defaultMode is ignored, claudeCode.initialPermissionMode sets the default); a new session = Command Palette › Open in New Tab; plugins = /plugins; permissions = / menu › Customize › Permissions; a long or night run = keep the VS Code window and that Claude tab open. Never tell them to run \`claude --…\` unless they use a terminal."
fi

# Windows (hooks run in Git Bash there): the scripts are bash and the guards read bash syntax
case "$(uname -s 2>/dev/null)" in MINGW*|MSYS*|CYGWIN*)
  echo "BMAD Windows: run the plugin's scripts and git with the Bash tool (Git Bash), not PowerShell — they are bash scripts and the plugin's guards only read bash syntax (PowerShell is blocked while a night charter is open). Paths may be written C:/… with forward slashes." ;;
esac

# publish.mention_bmad: false (or brownfield.publish: export): nothing that leaves the machine names BMAD
CFG_YAML="${OUTPUT_FOLDER}/config.yaml"
if [ -f "$CFG_YAML" ]; then
  sect() { awk -v s="$1" -v k="$2" '/^[^ \t#]/{inside=($0 ~ "^" s ":")} inside && $0 ~ "^[ \t]+" k ":" {v=$0; sub(/^[^:]*:[ \t]*/,"",v); sub(/[ \t]+#.*$/,"",v); gsub(/["\047]/,"",v); print v; exit}' "$CFG_YAML"; }
  LANG_TALK=$(sect languages communication); LANG_DOC=$(sect languages document_output)
  if [ -n "$LANG_TALK" ] && [ "$(printf '%s' "$LANG_TALK" | tr '[:upper:]' '[:lower:]')" != "english" ]; then
    echo "BMAD language: talk to the user in ${LANG_TALK} (languages.communication), in every reply, summary and question, including dev runs and agent reports you relay; write planning documents in ${LANG_DOC:-$LANG_TALK}. Keep commands, file names, code, branch names and commit messages as they are. Script and hook output is English: translate it when you relay it."
  fi
  if [ "$(sect publish mention_bmad)" = "false" ] || [ "$(sect brownfield publish)" = "export" ]; then
    echo "BMAD publish: do not mention BMAD in anything that leaves this machine — code, comments, test and migration names, commit messages, branch names, PR / issue titles and bodies, exported docs. No 'BMAD', no skill names (bmad:…), no ${OUTPUT_FOLDER}/ paths, no planning ids; use plain, readable titles. ${OUTPUT_FOLDER}/ stays local. The publish guard blocks commits, branches and PRs that break this."
  fi
fi


# Permissions: create / complete .claude/settings.local.json so planning runs do not stall
# on prompts (silent when nothing changes; off with permissions.auto_setup: false).
# Not on non-Claude hosts (BMAD_HOST=antigravity or copilot): no .claude/ files there.
PR_ROOT="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "$0")/../.." && pwd)}"
# Not from a subfolder or a worktree either: the settings belong to the project root.
case "${BMAD_HOST:-}${LOCATED_VIA:+:located}" in
  antigravity*|copilot*|*:located) ;;
  *) bash "$PR_ROOT/scripts/py.sh" "$PR_ROOT/skills/preflight/scripts/preflight.py" --auto 2>/dev/null ;;
esac

# One-line CQ summary (silent when there are no Open / Provisional CQs)
CQ_LOG="${OUTPUT_FOLDER}/cq-log.md"
if [ -f "$CQ_LOG" ]; then
  sh "${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "$0")/../.." && pwd)}/skills/cq/scripts/cq-count.sh" "$CQ_LOG" --line 2>/dev/null
fi

# Project brain: comprehension before action (silent when the file is absent)
if [ -f "${OUTPUT_FOLDER}/project-brain.md" ]; then
  AWAIT=$(grep -oE '[a-z-]+: *\{status: *awaiting-user' "${OUTPUT_FOLDER}/project-brain.md" 2>/dev/null | cut -d: -f1 | tr '\n' ' ')
  echo "BMAD brain: read ${OUTPUT_FOLDER}/project-brain.md first, then say back in ≤6 lines (identity · top thread + next action · gates awaiting the user${AWAIT:+: ${AWAIT% }} · anything stale) and ask the user to correct you or say go."
fi

# Night mode: a charter left open or a morning report waiting
if [ -f "${OUTPUT_FOLDER}/night/.active" ]; then
  echo "BMAD night: a night charter is open (${OUTPUT_FOLDER}/night/$(head -1 "${OUTPUT_FOLDER}/night/.active")). Plan only inside ${OUTPUT_FOLDER}/ — see bmad:night."
fi

exit 0

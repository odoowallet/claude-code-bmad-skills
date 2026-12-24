#!/usr/bin/env bash
# BMAD Planning & Orchestrator — shared helpers for night mode + project brain (sourced).
#
# ROOT, OUT          project root and output folder (relative to ROOT)
# json_str KEY       value of the first JSON string field KEY on stdin (escapes decoded)
# night_state        sets NIGHT_ACTIVE (true|false), CHARTER (path), ENDS_EPOCH, NONCE
#                    Active = a charter pointer exists AND no human-wake marker carrying
#                    the charter's nonce AND now < ends + grace. A pointer to a missing or
#                    unparseable charter FAILS CLOSED (active).
#
# Planning only: reads planning files; the hooks that source this never run code.

ROOT="${CLAUDE_PROJECT_DIR:-$PWD}"
ROOT="${ROOT%/}"

CFG=""
if [ -f "$ROOT/bmad-output/config.yaml" ]; then
  CFG="$ROOT/bmad-output/config.yaml"
else
  for c in "$ROOT"/*/config.yaml; do
    [ -f "$c" ] && grep -q '^bmad_version:' "$c" 2>/dev/null && { CFG="$c"; break; }
  done
fi

# HOME_ROOT: the folder that holds the output folder. Same as ROOT, except for a hook that sets
# BMAD_LOCATE=1 before sourcing this file and runs in a subfolder or a linked git worktree
# without its own config: then the config comes from the parent folder / main checkout
# (lib-locate.sh) and BMAD_CONFIG is exported for the Python helpers. ROOT stays the session
# folder, so git still reads the worktree's own index. The floor and auto-allow hooks never
# set it: they never approve or police files outside the folder Claude was opened in.
HOME_ROOT="$ROOT"
if [ -z "$CFG" ] && [ "${BMAD_LOCATE:-0}" = 1 ]; then
  . "$(dirname "${BASH_SOURCE[0]:-$0}")/../../scripts/lib-locate.sh"
  if bmad_locate "$ROOT"; then
    CFG="$BMAD_CFG"; HOME_ROOT="$BMAD_ROOT"
    export BMAD_CONFIG="$CFG"
  fi
fi

OUT="bmad-output"
if [ -n "$CFG" ]; then
  v=$(grep -m1 -E '^[[:space:]]*output_folder:' "$CFG" | sed -E "s/^[^:]*:[[:space:]]*//; s/[[:space:]]+#.*$//; s/[\"'[:space:]]//g")
  case "$v" in ""|*"{{"*) OUT=$(basename "$(dirname "$CFG")") ;; *) OUT="$v" ;; esac
fi
OUT="${OUT%/}"
NIGHT_DIR="$HOME_ROOT/$OUT/night"
POINTER="$NIGHT_DIR/.active"
WAKE_MARKER="$NIGHT_DIR/.human-wake"

json_str() {
  awk -v k="\"$1\"" 'BEGIN { RS = "\001" }
  {
    t = $0; found = 0
    while ((i = index(t, k)) > 0) {
      t = substr(t, i + length(k))
      if (match(t, /^[ \t\r\n]*:[ \t\r\n]*"/)) { t = substr(t, RLENGTH + 1); found = 1; break }
    }
    if (!found) exit
    out = ""; n = length(t)
    for (j = 1; j <= n; j++) {
      c = substr(t, j, 1)
      if (c == "\\") {
        j++; e = substr(t, j, 1)
        if (e == "n") out = out "\n"; else if (e == "t") out = out "\t"
        else if (e == "r") { } else if (e == "u") { out = out "?"; j += 4 }
        else out = out e
        continue
      }
      if (c == "\"") break
      out = out c
    }
    printf "%s", out
    exit
  }'
}

# frontmatter value of KEY in FILE ("  key: value" under night_charter:)
fm_val() {
  awk -v k="$2" '
    /^---[[:space:]]*$/ { n++; if (n == 2) exit; next }
    n == 1 {
      line = $0; sub(/^[[:space:]]+/, "", line)
      if (index(line, k ":") == 1) {
        v = substr(line, length(k) + 2); sub(/^[[:space:]]+/, "", v); sub(/[[:space:]]+#.*$/, "", v)
        gsub(/^["\x27]|["\x27]$/, "", v); print v; exit
      }
    }' "$1"
}

night_state() {
  NIGHT_ACTIVE=false; CHARTER=""; ENDS_EPOCH=""; NONCE=""
  [ -f "$POINTER" ] || return 0
  CHARTER="$NIGHT_DIR/$(head -1 "$POINTER" | tr -d '\r\n')"
  if [ ! -f "$CHARTER" ]; then NIGHT_ACTIVE=true; return 0; fi        # fail closed
  ENDS_EPOCH=$(fm_val "$CHARTER" ends_epoch)
  NONCE=$(fm_val "$CHARTER" wake_nonce)
  local grace; grace=$(fm_val "$CHARTER" grace_seconds); grace=${grace:-7200}
  case "$ENDS_EPOCH" in ''|*[!0-9]*) NIGHT_ACTIVE=true; return 0 ;; esac   # fail closed
  if [ -n "$NONCE" ] && [ -f "$WAKE_MARKER" ] && grep -q "$NONCE" "$WAKE_MARKER" 2>/dev/null; then
    return 0                                                          # human woke up
  fi
  local now; now=$(date +%s)
  [ "$now" -lt $((ENDS_EPOCH + grace)) ] && NIGHT_ACTIVE=true
  return 0
}

# Windows (Git Bash / MSYS / Cygwin): paths arrive as C:\x\y, C:/x/y or /c/x/y and the file
# system is case-insensitive. norm_path makes them comparable there. Everywhere it folds
# "//" and "/./" (and a leading "./"), so "out/./audit/x" cannot slip past a prefix check.
case "$(uname -s 2>/dev/null)" in MINGW*|MSYS*|CYGWIN*) IS_WIN=1 ;; *) IS_WIN=0 ;; esac
# macOS (APFS default) is case-insensitive too: Audit/ and audit/ are the same folder there
case "$(uname -s 2>/dev/null)" in Darwin) IS_CI=1 ;; *) IS_CI=$IS_WIN ;; esac
norm_path() {
  if [ "$IS_WIN" = 1 ]; then
    printf '%s' "$1" | sed -E 's#\\#/#g; s#^/cygdrive/([A-Za-z])/#\1:/#; s#^/([A-Za-z])/#\1:/#; s#/+#/#g; s#(.)/$#\1#' \
      | tr '[:upper:]' '[:lower:]' | sed -E -e ':a' -e 's#/\./#/#' -e 'ta' -e 's#^\./##' -e 's#(.)/\.$#\1#'
  else
    printf '%s' "$1" | sed -E -e 's#/+#/#g' -e ':a' -e 's#/\./#/#' -e 'ta' -e 's#^\./##' -e 's#(.)/\.$#\1#' \
      | { if [ "$IS_CI" = 1 ]; then tr '[:upper:]' '[:lower:]'; else cat; fi; }
  fi
}

# true when PATH (absolute or relative to ROOT) is absolute
is_abs() {
  case "$1" in /*) return 0 ;; esac
  [ "$IS_WIN" = 1 ] && case "$1" in [A-Za-z]:[\\/]*|\\\\*) return 0 ;; esac
  return 1
}

# true when PATH (absolute or relative to ROOT) is inside ROOT/OUT
in_output() {
  local p r o
  p=$(norm_path "$1"); r=$(norm_path "$ROOT"); o=$(norm_path "$OUT")
  is_abs "$p" || p="$r/$p"
  case "$p" in *"/../"*|*"/.."|"..") return 1 ;; esac
  case "$p" in "$r/$o"/*) return 0 ;; esac
  return 1
}

# ERE matching this plugin's root as a command may write it: ${CLAUDE_PLUGIN_ROOT},
# $CLAUDE_PLUGIN_ROOT, or the absolute path (on Windows also as C:/… and C:\…)
plugin_root_re() {
  local d forms f re
  d=$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/../.." && pwd)
  forms="$d"
  if [ "$IS_WIN" = 1 ]; then
    f=$(cd "$d" && pwd -W 2>/dev/null)
    [ -n "$f" ] && forms="$forms
$f
$(printf '%s' "$f" | sed 's#/#\\#g')"
  fi
  re='\$\{CLAUDE_PLUGIN_ROOT\}|\$CLAUDE_PLUGIN_ROOT'
  while IFS= read -r f; do
    [ -n "$f" ] && re="$re|$(printf '%s' "$f" | sed 's/[][\.*^$/()+?{}|]/\\&/g')"
  done <<EOF
$forms
EOF
  printf '%s' "$re"
}

# true for night-mode control files the agent must not touch while the floor is armed
is_night_control() {
  local p; p=$(norm_path "$1")
  case "$p" in
    *"/night/.active"|*"/night/.human-wake"|*"/night/.stop-state"|*"/night/charter-"*|*"/config.yaml") return 0 ;;
    # the night's ledgers: hooks and night_ready.py append to them, the session may not
    *"/night/ready-log.md"|*"/night/permission-answers.log"|*"/night/floor-denials.log"|*"/night/ready-at-sleep.txt") return 0 ;;
  esac
  return 1
}

# cfg_section_val SECTION KEY → value of "KEY:" inside the top-level "SECTION:" block of config.yaml
cfg_section_val() {
  [ -n "$CFG" ] || return 0
  awk -v s="$1" -v k="$2" '/^[^ \t#]/{inside=($0 ~ "^" s ":")} inside && $0 ~ "^[ \t]+" k ":" {v=$0; sub(/^[^:]*:[ \t]*/,"",v); sub(/[ \t]+#.*$/,"",v); gsub(/["\047]/,"",v); print v; exit}' "$CFG"
}

# no_mention → success when nothing that leaves the machine may mention BMAD:
#   publish.mention_bmad: false, or brownfield.publish: export (which implies it).
no_mention() {
  [ -n "$CFG" ] || return 1
  [ "$(cfg_section_val publish mention_bmad)" = "false" ] && return 0
  [ "$(cfg_section_val brownfield publish)" = "export" ] && return 0
  return 1
}

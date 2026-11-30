#!/usr/bin/env bash
# BMAD Planning & Orchestrator — PUBLISH GUARD (PreToolUse on Bash)
#
# Active only when config.yaml has brownfield.publish: export (the planning workspace
# stays on this machine; the team gets exports in the project's own formats).
#   - `git add` that names the output folder or CLAUDE.local.md (incl. -f/--force) → blocked
#   - `git commit` → runs sdd_export.py leak-check (staged; all tracked changes with -a):
#     blocked when planning-workspace files are staged or BMAD ids (CQ-/D-/R-/L-NNN)
#     appear in added lines.
# Silent and instant otherwise. It only blocks; it never runs git writes itself.

. "$(dirname "$0")/lib-night.sh"
[ -n "$CFG" ] || exit 0
input=$(cat)
cmd=$(printf '%s' "$input" | json_str command)
case "$cmd" in *git*) ;; *) exit 0 ;; esac

publish=$(awk '/^[^ \t#]/{inside=($0 ~ /^brownfield:/)} inside && /^[ \t]+publish:/{v=$0; sub(/^[^:]*:[ \t]*/,"",v); sub(/[ \t]+#.*$/,"",v); gsub(/["\x27]/,"",v); print v; exit}' "$CFG")
[ "$publish" = "export" ] || exit 0

S='(^|[;&|(]|\$\()[[:space:]]*'
if printf '%s' "$cmd" | grep -qE "${S}git([[:space:]]+-[cC][[:space:]]+[^[:space:]]+)*[[:space:]]+add[[:space:]]"; then
  if printf '%s' "$cmd" | grep -qE "(^|[[:space:]/\"'])(${OUT}(/|[[:space:]\"']|$)|CLAUDE\.local\.md)"; then
    echo "bmad publish guard: ${OUT}/ and CLAUDE.local.md stay local (brownfield.publish: export). Export what the team needs with bmad:adopt-sdd Export instead." >&2
    exit 2
  fi
fi
if printf '%s' "$cmd" | grep -qE "${S}git([[:space:]]+-[cC][[:space:]]+[^[:space:]]+)*[[:space:]]+commit([[:space:]]|$)"; then
  P=$(cd "$(dirname "$0")/../.." && pwd)
  all=""; printf '%s' "$cmd" | grep -qE "commit[^;&|]*[[:space:]]-[a-zA-Z]*a" && all="--all"
  report=$(CLAUDE_PROJECT_DIR="$ROOT" bash "$P/scripts/py.sh" "$P/skills/adopt-sdd/scripts/sdd_export.py" leak-check $all 2>&1)
  if [ $? -ne 0 ]; then
    { echo "bmad publish guard: commit blocked (brownfield.publish: export)."; printf '%s\n' "$report"
      echo "Unstage planning-workspace files; replace BMAD ids with the SDD id (e.g. T021) or readable text."; } >&2
    exit 2
  fi
fi
exit 0

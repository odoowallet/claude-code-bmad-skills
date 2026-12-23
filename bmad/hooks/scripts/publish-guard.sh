#!/usr/bin/env bash
# BMAD Planning & Orchestrator — PUBLISH GUARD (PreToolUse on Bash)
#
# Active when config.yaml has publish.mention_bmad: false, or brownfield.publish: export
# (which implies it). Nothing that leaves the machine may reveal that BMAD was used:
#   - `git add` that names the output folder or CLAUDE.local.md (incl. -f/--force) → blocked
#   - `git commit` → mention_check.py commit: staged planning files, added lines, file paths
#     or the commit message that mention BMAD / the output folder → blocked.
#     Export mode also runs sdd_export.py leak-check (BMAD ids CQ-/D-/R-/L-NNN).
#   - new branch names (checkout -b, switch -c, branch, worktree add -b) and `git push`
#     refspecs that contain "bmad" → blocked
#   - `gh pr|issue|release create|edit|comment` whose title / body mentions BMAD → blocked
# Silent and instant otherwise. It only blocks; it never runs git writes itself.

BMAD_LOCATE=1 . "$(dirname "$0")/lib-night.sh"
[ -n "$CFG" ] || exit 0
input=$(cat)
cmd=$(printf '%s' "$input" | json_str command)
case "$cmd" in *git*|*gh*) ;; *) exit 0 ;; esac
# temporary ticket keys never reach main (PR into main/master, or no --base = default branch)
if printf '%s' "$cmd" | grep -qE '(^|[;&|(]|\$\()[[:space:]]*gh[[:space:]]+pr[[:space:]]+(create|edit)([[:space:]]|$)' \
   && ! printf '%s' "$cmd" | grep -qE -- '(--base|-B)[[:space:]=]+[^[:space:]]' \
   || printf '%s' "$cmd" | grep -qE -- '(--base|-B)[[:space:]=]+"?(main|master)"?([[:space:]]|$)'; then
  if printf '%s' "$cmd" | grep -qE '(^|[;&|(]|\$\()[[:space:]]*gh[[:space:]]+pr[[:space:]]+(create|edit)([[:space:]]|$)'; then
    P0=$(cd "$(dirname "$0")/../.." && pwd)
    report=$(CLAUDE_PROJECT_DIR="$ROOT" bash "$P0/scripts/py.sh" "$P0/skills/report/scripts/tickets.py" scan --text "$cmd" 2>&1) || {
      { echo "bmad publish guard: PR into main still holds temporary ticket keys."; printf '%s\n' "$report"
        echo "Put the real keys in jira-map.md (tickets.py resolve) or use plain words."; } >&2; exit 2; }
  fi
fi

no_mention || exit 0
publish=$(cfg_section_val brownfield publish)

P=$(cd "$(dirname "$0")/../.." && pwd)
S='(^|[;&|(]|\$\()[[:space:]]*'
G="${S}git([[:space:]]+-[cC][[:space:]]+[^[:space:]]+)*[[:space:]]+"
block() { { echo "bmad publish guard: $1"; [ -n "${2:-}" ] && printf '%s\n' "$2"; } >&2; exit 2; }

if printf '%s' "$cmd" | grep -qE "${G}add[[:space:]]"; then
  if printf '%s' "$cmd" | grep -qE "(^|[[:space:]/\"'])(${OUT}(/|[[:space:]\"']|$)|CLAUDE\.local\.md)"; then
    block "${OUT}/ and CLAUDE.local.md stay local (nothing that leaves this machine may mention BMAD). Export what the team needs with bmad:adopt-sdd Export instead."
  fi
fi

deleting=0   # removing an old bmad-named branch is always fine
printf '%s' "$cmd" | grep -qE "${G}(branch[[:space:]]+(-[a-zA-Z]*[dD][a-zA-Z]*|--delete)|push[^;&|]*(--delete|[[:space:]]:[^[:space:]]))" && deleting=1
if [ "$deleting" = 0 ] && { printf '%s' "$cmd" | grep -qiE "${G}(checkout[[:space:]]+-[bB]|switch[[:space:]]+-[cC]|branch([[:space:]]+-[a-zA-Z]+)*|worktree[[:space:]]+add[^;&|]*-[bB])[[:space:]]+[^[:space:];&|]*bmad" \
   || printf '%s' "$cmd" | grep -qiE "${G}push[^;&|]*[[:space:]:][^[:space:];&|]*bmad[^[:space:];&|]*"; }; then
  block "branch names must not mention BMAD — use a plain name (e.g. integration/next, feat/<slug>)."
fi

if printf '%s' "$cmd" | grep -qE "${G}commit([[:space:]]|$)"; then
  all=""; printf '%s' "$cmd" | grep -qE "commit[^;&|]*[[:space:]]-[a-zA-Z]*a" && all="--all"
  report=$(CLAUDE_PROJECT_DIR="$ROOT" bash "$P/scripts/py.sh" "$P/scripts/mention_check.py" commit $all --cmd "$cmd" 2>&1) \
    || block "commit blocked." "$report"
  if [ "$publish" = "export" ]; then
    report=$(CLAUDE_PROJECT_DIR="$ROOT" bash "$P/scripts/py.sh" "$P/skills/adopt-sdd/scripts/sdd_export.py" leak-check $all 2>&1) \
      || block "commit blocked (brownfield.publish: export)." "$report
Unstage planning-workspace files; replace BMAD ids with the SDD id (e.g. T021) or readable text."
  fi
fi

if printf '%s' "$cmd" | grep -qE "${S}gh[[:space:]]+(pr|issue|release)[[:space:]]+(create|edit|comment|review)([[:space:]]|$)"; then
  report=$(CLAUDE_PROJECT_DIR="$ROOT" bash "$P/scripts/py.sh" "$P/scripts/mention_check.py" text --cmd "$cmd" 2>&1) \
    || block "PR / issue text blocked." "$report"
fi
exit 0

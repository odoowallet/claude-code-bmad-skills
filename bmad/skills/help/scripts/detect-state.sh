#!/bin/bash
# BMAD Planning State Detector
# Scans the output folder for planning artifacts, lists which exist, and prints the
# inferred phase + track. ROUTER ONLY — produces no planning documents.
#
# Usage: detect-state.sh [output-folder]   (default: bmad-output)

set -u

OUT="${1:-bmad-output}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# the project root (or no argument with another folder name) is accepted too
. "$SCRIPT_DIR/../../../scripts/lib-locate.sh"
OUT="$(bmad_out_folder "$OUT")"

# Colors (degrade gracefully if not a TTY)
if [ -t 1 ]; then
  RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
  BLUE='\033[0;34m'; GRAY='\033[0;37m'; NC='\033[0m'
else
  RED=''; GREEN=''; YELLOW=''; BLUE=''; GRAY=''; NC=''
fi

mark() { # $1 = path-or-glob, $2 = label
  local found=""
  for f in $1; do
    if [ -e "$f" ]; then found="$f"; break; fi
  done
  if [ -n "$found" ]; then
    printf "  ${GREEN}[x]${NC} %-22s ${GRAY}%s${NC}\n" "$2" "$found"
    return 0
  else
    printf "  ${GRAY}[ ]${NC} %-22s ${GRAY}(missing)${NC}\n" "$2"
    return 1
  fi
}

exists_any() { # returns 0 if any glob matches
  for f in $1; do [ -e "$f" ] && return 0; done
  return 1
}

echo ""
echo -e "${BLUE}== BMAD Planning State ==${NC}"
echo -e "${BLUE}Output folder:${NC} ${OUT}"
echo ""

if [ ! -d "$OUT" ]; then
  echo -e "${YELLOW}Output folder '${OUT}' does not exist — project not initialized.${NC}"
  echo -e "Inferred phase: ${YELLOW}uninitialized${NC}"
  echo -e "Track: ${GRAY}unknown${NC}"
  echo ""
  echo "OUT=${OUT}"
  echo "PHASE=uninitialized"
  echo "TRACK=unknown"
  exit 0
fi

# --- Threaded artifacts ---
echo -e "${BLUE}Threaded:${NC}"
mark "$OUT/project-context.md"            "project-context"; HAS_CTX=$?
mark "$OUT/decision-log.md"               "decision-log";    HAS_LOG=$?
echo ""

# --- Phase artifacts ---
echo -e "${BLUE}Analysis (optional):${NC}"
mark "$OUT/product-brief*.md $OUT/analysis/product-brief*.md" "product-brief"; HAS_BRIEF=$?
echo ""

echo -e "${BLUE}Planning:${NC}"
mark "$OUT/prd*.md $OUT/planning/prd*.md"             "prd";        HAS_PRD=$?
mark "$OUT/tech-spec*.md $OUT/planning/tech-spec*.md" "tech-spec";  HAS_SPEC=$?
mark "$OUT/epics*.md $OUT/planning/epics*.md"         "epics";      HAS_EPICS=$?
mark "$OUT/journeys*.md $OUT/planning/journeys*.md" "journeys"; HAS_JOURNEYS=$?
mark "$OUT/ux-design*.md $OUT/ux/ux-design*.md $OUT/DESIGN.md $OUT/EXPERIENCE.md $OUT/ux/DESIGN.md $OUT/ux/EXPERIENCE.md $OUT/ux/board.json" "ux (DESIGN / EXPERIENCE / board)";  HAS_UX=$?
echo ""

echo -e "${BLUE}Solutioning:${NC}"
mark "$OUT/architecture*.md $OUT/solutioning/architecture*.md" "architecture"; HAS_ARCH=$?
mark "$OUT/devops-plan*.md $OUT/solutioning/devops-plan*.md" "devops-plan"; HAS_DEVOPS=$?
mark "$OUT/threat-model*.md $OUT/solutioning/threat-model*.md" "threat-model"; HAS_THREAT=$?
mark "$OUT/security/security-review*.md $OUT/security/abuse-cases*.md" "security (cybersec)"; HAS_CYBERSEC=$?
echo ""

echo -e "${BLUE}Implementation-handoff:${NC}"
STORY_DIR=""
for d in "$OUT/stories" "$OUT/implementation/stories" "$OUT"; do
  if exists_any "$d/*.story.md"; then STORY_DIR="$d"; break; fi
done
STORY_COUNT=0
READY_COUNT=0
BEYOND_COUNT=0
CQ_BLOCKED_COUNT=0
CQ_BLOCKED_IDS=""
if [ -n "$STORY_DIR" ]; then
  for sf in "$STORY_DIR"/*.story.md; do
    [ -e "$sf" ] || continue
    STORY_COUNT=$((STORY_COUNT+1))
    # Read the VALUE of the status field: "**Status:** x", "status: x" or "## Status" + next line.
    # (Only the first word after the label — the template's lifecycle comment must not count.)
    st=$(awk '
      { sub(/\r$/, "") }
      want && NF { print; exit }
      tolower($0) ~ /^\*\*status:\*\*/ { sub(/^\*\*[Ss]tatus:\*\*[ \t]*/, ""); print; exit }
      tolower($0) ~ /^status:/            { sub(/^[Ss]tatus:[ \t]*/, ""); print; exit }
      tolower($0) ~ /^## *status/         { want = 1 }
    ' "$sf" 2>/dev/null | awk '{ print tolower($1) }' | tr -d '"`*')
    # a split parent (its children carry the work) or a dropped story is not a story to plan
    case "$st" in split|cancelled|canceled|dropped|superseded) STORY_COUNT=$((STORY_COUNT-1)); continue ;; esac
    # Open CQs listed in the story's "## Clarifications (CQ)" section block ready-for-dev
    if grep -qE '^[[:space:]]*- \[ \] *CQ-[0-9]+' "$sf" 2>/dev/null; then
      CQ_BLOCKED_COUNT=$((CQ_BLOCKED_COUNT+1))
      CQ_BLOCKED_IDS="${CQ_BLOCKED_IDS}${CQ_BLOCKED_IDS:+,}$(basename "$sf" | grep -oE '^[0-9]+\.[0-9]+')"
    fi
    case "$st" in
      *in-progress*|*review*|*done*) BEYOND_COUNT=$((BEYOND_COUNT+1)); READY_COUNT=$((READY_COUNT+1)) ;;
      *ready-for-dev*)               READY_COUNT=$((READY_COUNT+1)) ;;
    esac
  done
  printf "  ${GREEN}[x]${NC} %-22s ${GRAY}%s (%d stories, %d ready-for-dev)${NC}\n" \
    "stories" "$STORY_DIR" "$STORY_COUNT" "$READY_COUNT"
  HAS_STORIES=0
else
  printf "  ${GRAY}[ ]${NC} %-22s ${GRAY}(no *.story.md found)${NC}\n" "stories"
  HAS_STORIES=1
fi
echo ""

# --- Clarification questions (bmad:cq) ---
CQ_OPEN=0; CQ_PROV=0
CQ_LOG="$OUT/cq-log.md"
# cq-log.md decides, not the boxes in the stories: a box left unticked after the decision (or a
# parked CQ) must not send the user back to bmad:cq. Without Python the box count above stands.
CQ_PARKED=0; CQ_PARKED_STORIES=0; CQ_STALE=0
CQ_KEYS="$(bash "$SCRIPT_DIR/../../../scripts/py.sh" "$SCRIPT_DIR/../../cq/scripts/cq_sync.py" "$OUT" --keys 2>/dev/null | grep -E '^CQ_[A-Z_]+=[0-9A-Za-z.,_-]*$')"
[ -n "$CQ_KEYS" ] && eval "$CQ_KEYS"
if [ -f "$CQ_LOG" ]; then
  eval "$(sh "$SCRIPT_DIR/../../cq/scripts/cq-count.sh" "$CQ_LOG" 2>/dev/null | grep -E '^(OPEN|PROVISIONAL)=[0-9]+$')"
  CQ_OPEN=${OPEN:-0}; CQ_PROV=${PROVISIONAL:-0}
  printf "  ${GREEN}[x]${NC} %-22s ${GRAY}%s (%d Open, %d Provisional; %d stories blocked)${NC}
"     "cq-log" "$CQ_LOG" "$CQ_OPEN" "$CQ_PROV" "$CQ_BLOCKED_COUNT"
  echo ""
fi

# --- Track detection (from decision-log) ---
TRACK="unknown"
if [ "$HAS_LOG" -eq 0 ]; then
  raw=$(grep -iE 'track[:= ].*(quick[- ]?flow|bmad[- ]?method|enterprise)' "$OUT/decision-log.md" 2>/dev/null | tail -1)
  case "$(echo "$raw" | tr '[:upper:]' '[:lower:]')" in
    *enterprise*)            TRACK="enterprise" ;;
    *bmad?method*|*bmad-method*|*bmad_method*) TRACK="bmad-method" ;;
    *quick*)                 TRACK="quick-flow" ;;
  esac
fi

# --- Phase inference ---
PHASE="planning"
if [ "$HAS_CTX" -ne 0 ]; then
  PHASE="uninitialized"
elif [ "$HAS_STORIES" -eq 0 ] && [ "$STORY_COUNT" -gt 0 ] && [ "$READY_COUNT" -eq "$STORY_COUNT" ]; then
  if [ "$BEYOND_COUNT" -gt 0 ]; then
    PHASE="implementation-external"   # dev tool has taken over
  else
    PHASE="handoff-complete"
  fi
elif [ "$HAS_STORIES" -eq 0 ]; then
  PHASE="implementation-handoff"
elif [ "$HAS_ARCH" -eq 0 ] || [ "$HAS_EPICS" -eq 0 ]; then
  PHASE="solutioning"
elif [ "$HAS_PRD" -eq 0 ] || [ "$HAS_SPEC" -eq 0 ]; then
  PHASE="planning"
else
  PHASE="planning"
fi

echo -e "${BLUE}Inferred phase:${NC} ${YELLOW}${PHASE}${NC}"
echo -e "${BLUE}Track:${NC} ${YELLOW}${TRACK}${NC}"
echo ""

# --- Cross-phase signals: night mode, advisories, epics waiting for a retrospective ---
NIGHT_OPEN=0; [ -f "$OUT/night/.active" ] && NIGHT_OPEN=1
MORNING_PENDING=0
latest_report=$(ls -1t "$OUT"/night/morning-report-*.md 2>/dev/null | head -1)
if [ -n "$latest_report" ] && [ ! -f "$OUT/night/.reviewed-$(basename "$latest_report")" ]; then MORNING_PENDING=1; fi
ADVISORY_PAUSE=0
if [ -f "$OUT/advisory-log.md" ]; then
  ADVISORY_PAUSE=$(awk '/<!--/{c=1} /-->/{c=0;next} !c && /^\|[[:space:]]*R-[0-9]+/ && /\|[[:space:]]*pause[[:space:]]*\|/ && /\|[[:space:]]*(open|reopened)[[:space:]]*\|/ {n++} END{print n+0}' "$OUT/advisory-log.md")
fi
RETRO_DUE=""
if [ -n "$STORY_DIR" ]; then
  for ep in $(ls "$STORY_DIR"/*.story.md 2>/dev/null | sed -E 's#.*/([^./]+)\.[^.]+\..*#\1#' | sort -u); do
    total=0; done_n=0
    for sf in "$STORY_DIR/$ep".*.story.md; do
      [ -f "$sf" ] || continue
      total=$((total+1))
      # done, or a split parent / dropped story (its work lives elsewhere) counts as finished
      grep -qiE '^\*\*Status:\*\*[[:space:]]*(done|split|cancelled|canceled|dropped|superseded)' "$sf" && done_n=$((done_n+1))
    done
    if [ "$total" -gt 0 ] && [ "$done_n" -eq "$total" ] && [ ! -f "$OUT/retrospectives/epic-${ep}-retro.md" ]; then
      RETRO_DUE="${RETRO_DUE:+$RETRO_DUE,}${ep}"
    fi
    [ "$total" -gt 0 ] && [ "$done_n" -eq "$total" ] && DONE_EPICS="${DONE_EPICS:+$DONE_EPICS }${ep}"
  done
fi

# Consolidation due: done epics not yet covered by consolidation/consolidation-plan.md
# ("**Epics covered:** 1, 2") reach consolidate.every_epics (default 1; 0 = off)
CONSOLIDATE_DUE=""
CONS_EVERY=$(awk '/^consolidate:/{c=1;next} c&&/^[^[:space:]#]/{c=0} c&&/^[[:space:]]+every_epics:/{gsub(/[^0-9]/,"",$2);print $2;exit}' "$OUT/config.yaml" 2>/dev/null)
case "$CONS_EVERY" in ''|*[!0-9]*) CONS_EVERY=1 ;; esac
if [ "$CONS_EVERY" -gt 0 ] && [ -n "${DONE_EPICS:-}" ]; then
  COVERED=$(grep -m1 -iE '^\*\*Epics covered:\*\*' "$OUT/consolidation/consolidation-plan.md" 2>/dev/null | sed -E 's/^[^:]*:\*\*//' | tr -c '0-9\n' ' ')
  n_new=0; list=""
  for ep in $DONE_EPICS; do
    case " $COVERED " in *" $ep "*) ;; *) n_new=$((n_new+1)); list="${list:+$list,}${ep}" ;; esac
  done
  [ "$n_new" -ge "$CONS_EVERY" ] && CONSOLIDATE_DUE="$list"
fi

# SDD adoption: map present + status markers that drifted from story status
SDD_ADOPTED=0; SDD_DRIFT=0
if [ -f "$OUT/sdd-map.md" ]; then
  SDD_ADOPTED=1
  P=$(cd "$(dirname "$0")/../../.." && pwd)
  SDD_DRIFT=$(CLAUDE_PROJECT_DIR="${CLAUDE_PROJECT_DIR:-$PWD}" bash "$P/scripts/py.sh" "$P/skills/adopt-sdd/scripts/sdd_sync.py" sync --count 2>/dev/null | tail -1)
  case "$SDD_DRIFT" in ''|*[!0-9]*) SDD_DRIFT=0 ;; esac
fi

# Machine-readable tail (consumed by recommend-next.sh)
echo "PHASE=${PHASE}"
echo "TRACK=${TRACK}"
echo "HAS_CTX=$([ $HAS_CTX -eq 0 ] && echo 1 || echo 0)"
echo "HAS_LOG=$([ $HAS_LOG -eq 0 ] && echo 1 || echo 0)"
echo "HAS_BRIEF=$([ $HAS_BRIEF -eq 0 ] && echo 1 || echo 0)"
echo "HAS_PRD=$([ $HAS_PRD -eq 0 ] && echo 1 || echo 0)"
echo "HAS_SPEC=$([ $HAS_SPEC -eq 0 ] && echo 1 || echo 0)"
echo "HAS_EPICS=$([ $HAS_EPICS -eq 0 ] && echo 1 || echo 0)"
echo "HAS_UX=$([ $HAS_UX -eq 0 ] && echo 1 || echo 0)"
echo "HAS_JOURNEYS=$([ $HAS_JOURNEYS -eq 0 ] && echo 1 || echo 0)"
HAS_UI_CODE=0
for pj in "${CLAUDE_PROJECT_DIR:-$PWD}"/package.json "${CLAUDE_PROJECT_DIR:-$PWD}"/*/package.json "${CLAUDE_PROJECT_DIR:-$PWD}"/*/*/package.json; do
  [ -f "$pj" ] && grep -qE '"(react|next|vue|nuxt|svelte|@sveltejs/kit|@angular/core|astro|solid-js)"[[:space:]]*:' "$pj" 2>/dev/null && { HAS_UI_CODE=1; break; }
done
echo "HAS_UI_CODE=${HAS_UI_CODE}"
echo "HAS_CURRENT_UI=$([ -f "$OUT/current-ui.md" ] && echo 1 || echo 0)"
echo "HAS_ARCH=$([ $HAS_ARCH -eq 0 ] && echo 1 || echo 0)"
echo "HAS_DEVOPS=$([ $HAS_DEVOPS -eq 0 ] && echo 1 || echo 0)"
echo "HAS_THREAT=$([ $HAS_THREAT -eq 0 ] && echo 1 || echo 0)"
echo "HAS_CYBERSEC=$([ $HAS_CYBERSEC -eq 0 ] && echo 1 || echo 0)"
echo "NIGHT_OPEN=${NIGHT_OPEN}"
echo "MORNING_PENDING=${MORNING_PENDING}"
echo "ADVISORY_PAUSE=${ADVISORY_PAUSE}"
echo "RETRO_DUE=${RETRO_DUE}"
echo "CONSOLIDATE_DUE=${CONSOLIDATE_DUE}"
REPORT_DUE=$(CLAUDE_PROJECT_DIR="${CLAUDE_PROJECT_DIR:-$PWD}" bash "$(cd "$(dirname "$0")/../../.." && pwd)/scripts/py.sh" "$(cd "$(dirname "$0")/../.." && pwd)/report/scripts/report_facts.py" due 2>/dev/null | tail -1)
case "$REPORT_DUE" in *[!0-9.,a-z]*) REPORT_DUE="" ;; esac
echo "REPORT_DUE=${REPORT_DUE}"
# either file is enough (ls fails when ANY listed path is missing, so test the output instead)
echo "HAS_PARALLEL_PLAN=$(ls "$OUT"/parallelization-plan*.md "$OUT"/waves.json 2>/dev/null | grep -q . && echo 1 || echo 0)"
echo "HAS_RUN_PROMPT=$([ -f "$OUT/dev-run-prompt.md" ] && [ -f "$OUT/handoff-manifest.json" ] && echo 1 || echo 0)"
# stories that wait on external items (sprint-status `waiting_for: [...]`, non-empty)
# (only stories whose story file is not finished — sprint-status may lag behind the dev tool)
WAITING_COUNT=0
for wid in $(awk '/^[[:space:]]*-[[:space:]]*id:/{v=$0; sub(/.*id:[[:space:]]*/,"",v); gsub(/["\047 ]/,"",v); id=v}
                  /^[[:space:]]*waiting_for:[[:space:]]*\[[[:space:]]*[^][:space:]]/{print id}' "$OUT/sprint-status.yaml" 2>/dev/null); do
  sid=$(printf '%s' "$wid" | grep -oE '^[0-9]+\.[0-9]+[a-z]?')
  [ -n "$sid" ] && [ -n "$STORY_DIR" ] || continue
  sfile=$(ls "$STORY_DIR/$sid".*.story.md 2>/dev/null | head -1)
  [ -n "$sfile" ] && grep -qiE '^\*\*Status:\*\*[[:space:]]*(done|split|cancelled|canceled|dropped|review|in-progress)' "$sfile" && continue
  WAITING_COUNT=$((WAITING_COUNT+1))
done
echo "WAITING_COUNT=${WAITING_COUNT}"
HOT=""
[ -n "$STORY_DIR" ] && [ "${STORY_COUNT:-0}" -ge 3 ] && HOT=$(CLAUDE_PROJECT_DIR="${CLAUDE_PROJECT_DIR:-$PWD}" bash "$(cd "$(dirname "$0")/../../.." && pwd)/scripts/py.sh" "$(cd "$(dirname "$0")/../.." && pwd)/parallel-plan/scripts/hotspot-check.py" "$STORY_DIR" --summary 2>/dev/null | tail -1)
echo "HOTSPOTS=$(printf '%s' "$HOT" | sed -n 's/.*HOTSPOTS=\([0-9]*\).*/\1/p')"
echo "HOTSPOT_SAVES=$(printf '%s' "$HOT" | sed -n 's/.*SAVES=\([0-9]*\).*/\1/p')"
echo "SDD_ADOPTED=${SDD_ADOPTED}"
echo "SDD_DRIFT=${SDD_DRIFT}"
echo "HAS_STORIES=$([ $HAS_STORIES -eq 0 ] && echo 1 || echo 0)"
echo "STORY_COUNT=${STORY_COUNT}"
echo "READY_COUNT=${READY_COUNT}"
echo "BEYOND_COUNT=${BEYOND_COUNT}"
RN=""
[ "${READY_COUNT}" -gt 0 ] && RN=$(bash "$(cd "$(dirname "$0")/../../.." && pwd)/scripts/py.sh" "$(cd "$(dirname "$0")" && pwd)/ready_now.py" "$OUT" 2>/dev/null)
case "$RN" in *READY_NEW=*DEV_OPEN=*) printf '%s\n' "$RN" ;; *) printf 'READY_NEW=0\nREADY_HELD=0\nREADY_WORKED=0\nDEV_OPEN=0\n' ;; esac
echo "CQ_OPEN=${CQ_OPEN}"
echo "CQ_PROVISIONAL=${CQ_PROV}"
echo "CQ_BLOCKED_COUNT=${CQ_BLOCKED_COUNT}"
echo "CQ_BLOCKED_IDS=${CQ_BLOCKED_IDS}"
echo "CQ_PARKED=${CQ_PARKED}"
echo "CQ_PARKED_STORIES=${CQ_PARKED_STORIES}"
echo "CQ_STALE=${CQ_STALE}"
echo "OUT=${OUT}"

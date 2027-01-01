#!/bin/bash
# BMAD Next-Step Recommender
# Calls detect-state.sh, maps the detected state -> the single next skill to run.
# ROUTER ONLY — produces no planning documents, runs no tests/builds/lints.
#
# Usage: recommend-next.sh [output-folder]   (default: bmad-output)

set -u

OUT="${1:-bmad-output}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$SCRIPT_DIR/../../../scripts/lib-locate.sh"
OUT="$(bmad_out_folder "$OUT")"

if [ -t 1 ]; then
  GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; GRAY='\033[0;37m'; NC='\033[0m'
else
  GREEN=''; YELLOW=''; BLUE=''; GRAY=''; NC=''
fi

# Pull the machine-readable tail from the detector
STATE="$(bash "$SCRIPT_DIR/detect-state.sh" "$OUT" 2>/dev/null | grep -E '^[A-Z_]+=' )"
get() { echo "$STATE" | grep -E "^$1=" | head -1 | cut -d= -f2-; }

PHASE="$(get PHASE)"
TRACK="$(get TRACK)"
HAS_CTX="$(get HAS_CTX)"
HAS_PRD="$(get HAS_PRD)"
HAS_SPEC="$(get HAS_SPEC)"
HAS_EPICS="$(get HAS_EPICS)"
HAS_UX="$(get HAS_UX)"
HAS_JOURNEYS="$(get HAS_JOURNEYS)"
HAS_UI_CODE="$(get HAS_UI_CODE)"
HAS_CURRENT_UI="$(get HAS_CURRENT_UI)"
HAS_ARCH="$(get HAS_ARCH)"
HAS_DEVOPS="$(get HAS_DEVOPS)"
HAS_STORIES="$(get HAS_STORIES)"
STORY_COUNT="$(get STORY_COUNT)"
READY_COUNT="$(get READY_COUNT)"
BEYOND_COUNT="$(get BEYOND_COUNT)"
CQ_OPEN="$(get CQ_OPEN)"
CQ_PROVISIONAL="$(get CQ_PROVISIONAL)"
CQ_BLOCKED_COUNT="$(get CQ_BLOCKED_COUNT)"
CQ_BLOCKED_IDS="$(get CQ_BLOCKED_IDS)"
CQ_PARKED="$(get CQ_PARKED)"
CQ_PARKED_STORIES="$(get CQ_PARKED_STORIES)"
CQ_STALE="$(get CQ_STALE)"
HAS_THREAT="$(get HAS_THREAT)"
HAS_CYBERSEC="$(get HAS_CYBERSEC)"
NIGHT_OPEN="$(get NIGHT_OPEN)"
MORNING_PENDING="$(get MORNING_PENDING)"
ADVISORY_PAUSE="$(get ADVISORY_PAUSE)"
RETRO_DUE="$(get RETRO_DUE)"
CONSOLIDATE_DUE="$(get CONSOLIDATE_DUE)"
REPORT_DUE="$(get REPORT_DUE)"
HAS_PARALLEL_PLAN="$(get HAS_PARALLEL_PLAN)"
HAS_RUN_PROMPT="$(get HAS_RUN_PROMPT)"
TODO_COUNT=$(( ${READY_COUNT:-0} - ${BEYOND_COUNT:-0} ))
WAITING_COUNT="$(get WAITING_COUNT)"
HOTSPOTS="$(get HOTSPOTS)"
HOTSPOT_SAVES="$(get HOTSPOT_SAVES)"
SDD_DRIFT="$(get SDD_DRIFT)"
READY_NEW="$(get READY_NEW)"
READY_NEW_IDS="$(get READY_NEW_IDS)"
READY_HELD="$(get READY_HELD)"
READY_HELD_IDS="$(get READY_HELD_IDS)"
DEV_OPEN="$(get DEV_OPEN)"
READY_WORKED="$(get READY_WORKED)"
# stories somebody still has to plan (open CQ or unfinished); parked ones wait on purpose
LEFT=$(( ${STORY_COUNT:-0} - ${READY_COUNT:-0} - ${CQ_PARKED_STORIES:-0} ))
# Complete stories go to the dev tool now instead of waiting for the last one: at the first handoff,
# when the dev side has run dry, or when nothing is left to plan.
SHIP=0
if [ "${READY_NEW:-0}" -gt 0 ] && { [ "${HAS_RUN_PROMPT:-0}" != "1" ] || [ "${DEV_OPEN:-0}" = "0" ] || [ "$LEFT" -le 0 ]; }; then SHIP=1; fi

# Track flags
needs_arch=0; needs_epics=0; needs_prd=0
case "$TRACK" in
  quick-flow)  needs_prd=0; needs_arch=0; needs_epics=0 ;;
  bmad-method) needs_prd=1; needs_arch=1; needs_epics=1 ;;
  enterprise)  needs_prd=1; needs_arch=1; needs_epics=1 ;;
  *)           needs_prd=1; needs_arch=1; needs_epics=1 ;;  # unknown: assume full
esac

SKILL=""; WHY=""; NOTE=""

if [ "${NIGHT_OPEN:-0}" = "1" ]; then
  SKILL="bmad:night"
  WHY="A night charter is open. If the user is back, run Wake (close the charter, generate the morning report) before anything else."
  NOTE="While the charter is open the night floor allows planning edits inside the output folder only."
elif [ "${MORNING_PENDING:-0}" = "1" ]; then
  SKILL="bmad:night"
  WHY="A morning report is waiting. Walk the user through ANSWER THESE and PICK ONE before new planning."
  NOTE="When done, the skill marks it reviewed (night/.reviewed-<report-name>)."
elif [ "${SDD_DRIFT:-0}" -gt 0 ]; then
  SKILL="bmad:adopt-sdd"
  WHY="${SDD_DRIFT} SDD task marker(s) no longer match their BMAD story status. Run Sync (dry run first) so people reading the SDD see the current status."
  NOTE="Write-back needs brownfield.legacy_docs_mode: adopt and sdd_writeback: true."
elif [ "${ADVISORY_PAUSE:-0}" -gt 0 ]; then
  SKILL="bmad:advisory"
  WHY="${ADVISORY_PAUSE} pause-tier recommendation(s) are open in advisory-log.md. Get the user's accept/reject before building further on the affected artifacts."
elif [ "${HAS_CTX:-0}" != "1" ]; then
  SKILL="bmad:init"
  WHY="No project-context.md — the project is not initialized. Establish project context and CONFIRM the track."
  NOTE="Analysis (bmad:product-brief / bmad:planning-research / bmad:brainstorm) is optional; offer it but do not require it."
elif [ "$TRACK" = "unknown" ]; then
  SKILL="(confirm track with the user)"
  WHY="project-context.md exists but no track is recorded in decision-log.md. Confirm Quick Flow / BMad Method / Enterprise before routing track-specific steps."
elif [ "${HAS_PRD:-0}" != "1" ] && [ "${HAS_SPEC:-0}" != "1" ]; then
  if [ "$TRACK" = "quick-flow" ]; then
    SKILL="bmad:tech-spec"
    WHY="No tech-spec yet. Quick Flow needs a tech-spec (no PRD)."
    if [ -f "$OUT/project-documentation.md" ] && [ ! -f "$OUT/system-setup.md" ]; then
      NOTE="Existing code: bmad:setup-map first (optional) lists what must be set up before the app is usable and names the business flows; then bmad:journeys From code and /dev-runner:tour show the main flows step by step on video."
    fi
  else
    SKILL="bmad:prd"
    WHY="No PRD yet. This track requires a PRD before solutioning."
    if [ -f "$OUT/project-documentation.md" ] && [ ! -f "$OUT/system-setup.md" ]; then
      NOTE="Existing code: run bmad:setup-map first (optional) — what must be set up before the app is usable (start, first admin, organization, roles, users, settings, master data) and the business flows named in the users' words. Then bmad:bpm, bmad:journeys From code, and /dev-runner:tour --guide to watch the main flows run step by step on video."
    elif [ -f "$OUT/project-documentation.md" ] && [ ! -d "$OUT/business-processes" ]; then
      NOTE="Existing code: run bmad:bpm first (optional) to map the business processes as built — the PRD then starts from real rules, states, and integrations. To see the main flow run end to end: bmad:journeys From code, then /dev-runner:tour --guide (step-by-step video guide)."
    elif [ -f "$OUT/project-documentation.md" ] && [ "${HAS_JOURNEYS:-0}" != "1" ]; then
      NOTE="Existing code: setup map and process maps exist. To watch the main flows run step by step on video: run bmad:journeys From code, then /dev-runner:tour --guide (and /dev-runner:tour triage if any step gets stuck)."
    elif [ -f "$OUT/project-documentation.md" ] && [ "${HAS_JOURNEYS:-0}" = "1" ] && [ ! -f "$OUT/evidence/tours/guide.html" ]; then
      NOTE="Existing code: journeys.md is ready. In the dev tab, run /dev-runner:tour --guide to film the step-by-step video guide and build guide.html + map.html."
    fi
  fi
elif [ "${HAS_JOURNEYS:-0}" != "1" ] && [ "${HAS_STORIES:-0}" != "1" ] && [ "${HAS_ARCH:-0}" != "1" ] \
     && ! grep -qE '^[[:space:]]+skip_journeys:[[:space:]]*true' "$OUT/config.yaml" 2>/dev/null; then
  SKILL="bmad:journeys"
  WHY="No journeys.md. Write the 3–7 user journeys (people, concrete data, steps) now: they become the acceptance script, the E2E tests and the tour you walk through at the end of each epic."
  NOTE="No user-facing flow at all (a library, a batch job)? Set help.skip_journeys: true in config.yaml."
elif [ "$needs_arch" = "1" ] && [ "${HAS_UX:-0}" != "1" ] && [ "${HAS_ARCH:-0}" != "1" ] && [ "${HAS_STORIES:-0}" != "1" ] \
     && ! grep -qE '^[[:space:]]+skip_ux:[[:space:]]*true' "$OUT/config.yaml" 2>/dev/null; then
  # UX is optional: suggested only before architecture; once architecture or stories exist
  # (or config has `skip_ux: true`) the project has moved past it
  SKILL="bmad:ux"
  WHY="No ux-design.md. UX is recommended when the project has a UI."
  NOTE="If the project has NO user interface, skip UX and proceed to architecture."
  if [ "${HAS_UI_CODE:-0}" = "1" ] && [ "${HAS_CURRENT_UI:-0}" != "1" ]; then
    WHY="The project already has a frontend but no current-ui.md. Run bmad:ux Adopt first: inventory the UI as built (tokens, components, screens) so new UX inherits it instead of inventing a new look."
    NOTE="Adopt is read-only: ui_inventory.py reads the code and screenshots; nothing in the app changes."
  fi
elif [ "$needs_arch" = "1" ] && [ "${HAS_ARCH:-0}" != "1" ]; then
  SKILL="bmad:architecture"
  WHY="No architecture.md. This track requires solutioning before stories."
  if [ "$TRACK" = "enterprise" ]; then
    NOTE="Enterprise: bmad:devops (deployment plan) and bmad:threat-model (security) follow."
  fi
# once a story is ready-for-dev the plan has moved past these two: they become a note (below), so
# the router does not name the same skipped step forever; readiness-check still judges them
elif [ "$TRACK" = "enterprise" ] && [ "${HAS_DEVOPS:-0}" != "1" ] && [ "${READY_COUNT:-0}" = "0" ]; then
  SKILL="bmad:devops"
  WHY="No devops-plan.md. Enterprise requires environment and deployment planning before epics and stories."
elif [ "$TRACK" = "enterprise" ] && [ "${HAS_THREAT:-0}" != "1" ] && [ "${READY_COUNT:-0}" = "0" ]; then
  SKILL="bmad:threat-model"
  WHY="No threat-model.md. Enterprise requires a STRIDE/DREAD threat model before epics and stories, so security work items become stories."
elif [ "$needs_epics" = "1" ] && [ "${HAS_EPICS:-0}" != "1" ]; then
  SKILL="bmad:epics-and-stories"
  WHY="No epics.md. Break the PRD into epics before story compilation."
  [ "$TRACK" = "enterprise" ] && [ "${HAS_CYBERSEC:-0}" != "1" ] && NOTE="Enterprise: consider bmad:cybersec first (security review, compliance matrix, abuse cases) so its controls and abuse cases land in the stories."
  [ "$TRACK" = "bmad-method" ] && [ "${HAS_THREAT:-0}" != "1" ] && NOTE="If the PRD handles auth, personal data, or payments, run bmad:threat-model first (optional on this track)."
elif [ "${HAS_STORIES:-0}" != "1" ]; then
  SKILL="bmad:epics-and-stories"
  WHY="No story files yet. Compile ready-for-dev story context objects."
  NOTE="Story files: {epic}.{story}.{slug}.story.md. Size each 'small enough for one agent session' (~2-8h); split if larger."
elif [ "$SHIP" = "1" ] && [ "${READY_NEW:-0}" -ge 3 ] && [ "${HAS_PARALLEL_PLAN:-0}" != "1" ]; then
  SKILL="bmad:parallel-plan"
  WHY="${READY_NEW} stories are ready-for-dev but there is no parallelization-plan.md. Plan conflict-free waves for them so dev agents run in parallel instead of one by one."
elif [ "$SHIP" = "1" ]; then
  SKILL="bmad:dev-handoff"
  WHY="${READY_NEW} stor(ies) are complete and not handed off yet. Handoff writes handoff-manifest.json and dev-run-prompt.md, and coding can start."
  NOTE="With the dev-runner plugin, open a new session and type /dev-runner:run (or /dev-runner:continue when a run exists); otherwise paste ${OUT}/dev-run-prompt.md into a new dev session."
elif [ "${CQ_BLOCKED_COUNT:-0}" -gt 0 ]; then
  SKILL="bmad:cq"
  WHY="${CQ_BLOCKED_COUNT} story(ies) (${CQ_BLOCKED_IDS}) list Open CQs and cannot become ready-for-dev. Decide them in one go (bmad:cq Decide all: one table, the AI recommendation for each, one answer)."
  NOTE="With cq.preflight: auto (default) the AI decides them Provisionally on the best option (asks only on a floor hit; with all it decides those too, recorded and audited); with ask, the user decides each. Provisional unblocks the story."
elif [ "${STORY_COUNT:-0}" -gt 0 ] && [ $(( ${READY_COUNT:-0} + ${CQ_PARKED_STORIES:-0} )) -lt "${STORY_COUNT:-0}" ]; then
  remaining=$(( ${STORY_COUNT:-0} - ${READY_COUNT:-0} - ${CQ_PARKED_STORIES:-0} ))
  SKILL="bmad:epics-and-stories"
  WHY="${remaining} of ${STORY_COUNT} stories are not yet ready-for-dev. Finish compiling their context objects."
  NOTE="Delivery is count-based: ${READY_COUNT}/${STORY_COUNT} ready. No velocity/points/burndown."
elif [ -n "${RETRO_DUE:-}" ]; then
  SKILL="bmad:retrospective"
  WHY="Every story of epic(s) ${RETRO_DUE} is done and no retrospective exists yet. Capture lessons (L-IDs) and feed them into the next epic's stories."
  [ -n "${CONSOLIDATE_DUE:-}" ] && NOTE="Then bmad:consolidate (Scan): epic(s) ${CONSOLIDATE_DUE} done since the last consolidation plan — plan the cleanup of redundant migrations and tests with a before/after check."
elif [ -n "${CONSOLIDATE_DUE:-}" ]; then
  SKILL="bmad:consolidate"
  WHY="Epic(s) ${CONSOLIDATE_DUE} are done and not covered by a consolidation plan. Scan (read-only) for migrations and tests that piled up, and plan their cleanup as a separate batch with a before/after verification contract."
  NOTE="Run it when no feature wave is in flight. Set consolidate.every_epics: 0 in config.yaml to stop this suggestion."
elif [ -n "${REPORT_DUE:-}" ]; then
  SKILL="bmad:report"
  WHY="Story(ies) ${REPORT_DUE} are done but have no report yet. Write the evidence-based task comment (and the PR description when the batch is complete) so the team has exact detail even without a Jira key."
  NOTE="Reports are saved under reports/ for you to paste; nothing is posted automatically."
elif [ "${BEYOND_COUNT:-0}" -gt 0 ] && [ "$TODO_COUNT" -gt 0 ] && [ "${HAS_RUN_PROMPT:-0}" = "1" ]; then
  SKILL="(none — dev run in progress)"
  WHY="${BEYOND_COUNT} stor(ies) started or done, ${TODO_COUNT} still ready-for-dev. To run the rest: with dev-runner, type /dev-runner:continue in a new session; otherwise say \"continue the run\" in the dev session, or paste ${OUT}/dev-run-prompt.md into a new one — stories already merged into the integration branch are skipped."
elif [ "${BEYOND_COUNT:-0}" -gt 0 ]; then
  SKILL="(none — implementation underway externally)"
  WHY="Stories have advanced past ready-for-dev (in-progress/review/done). Implementation is running in an external dev tool — outside this plugin's scope."
else
  SKILL="(none — handoff complete)"
  WHY="All required planning artifacts exist and every story is ready-for-dev. Open a new dev session in Auto mode (terminal: claude --permission-mode auto; VS Code: pick Auto under the prompt box) and type /dev-runner:run (dev-runner plugin), or paste ${OUT}/dev-run-prompt.md: either runs every wave back to back."
fi

if [ "${HOTSPOT_SAVES:-0}" -gt 0 ] 2>/dev/null && { [ "$SKILL" = "bmad:epics-and-stories" ] || [ "$SKILL" = "bmad:parallel-plan" ] || [ "$SKILL" = "bmad:sprint-planning" ]; }; then
  NOTE="${NOTE:+$NOTE }${HOTSPOTS} shared file(s) serialise stories; one decoupling foundation story would save ${HOTSPOT_SAVES} wave(s) — see hotspot-check in bmad:parallel-plan."
fi
if [ "${WAITING_COUNT:-0}" -gt 0 ] 2>/dev/null && [ "$SKILL" = "bmad:epics-and-stories" ]; then
  NOTE="${NOTE:+$NOTE }${WAITING_COUNT} stor(ies) wait on outside items (sprint-status waiting_for) — decide them Provisionally with bmad:cq, or use a temporary ticket key, so they can become ready-for-dev."
fi
if [ "${HAS_UI_CODE:-0}" = "1" ] && [ "${HAS_CURRENT_UI:-0}" != "1" ] \
   && { [ "$SKILL" = "bmad:epics-and-stories" ] || [ "$SKILL" = "bmad:architecture" ]; }; then
  UIN="This project has a frontend but no current-ui.md: run bmad:ux Adopt so UI stories reuse the existing tokens, components and screens."
  NOTE="${NOTE:+$NOTE }${UIN}"
fi

if [ "$TRACK" = "enterprise" ] && [ "${READY_COUNT:-0}" -gt 0 ]; then
  MISS=""
  [ "${HAS_DEVOPS:-0}" != "1" ] && MISS="bmad:devops"
  [ "${HAS_THREAT:-0}" != "1" ] && MISS="${MISS:+$MISS and }bmad:threat-model"
  [ -n "$MISS" ] && NOTE="${NOTE:+$NOTE }Enterprise still needs ${MISS} before release (stories went ahead without)."
fi
if [ "$SHIP" = "1" ] && [ "$LEFT" -gt 0 ]; then
  NOTE="${NOTE:+$NOTE }The other ${LEFT} stor(ies)${CQ_BLOCKED_IDS:+ (open CQ: ${CQ_BLOCKED_IDS})} can be planned while these are coded."
elif [ "$SHIP" != "1" ] && [ "${DEV_OPEN:-0}" -gt 0 ] && [ "$LEFT" -gt 0 ]; then
  NOTE="${NOTE:+$NOTE }${DEV_OPEN} handed-off stor(ies) do not wait for this: code them now in a dev session (/dev-runner:run or /dev-runner:continue)."
  [ "${READY_NEW:-0}" -gt 0 ] && NOTE="${NOTE} ${READY_NEW} more are marked ready-for-dev; bmad:dev-handoff checks which are not built yet and adds those."
fi
if [ "${READY_HELD:-0}" -gt 0 ] 2>/dev/null; then
  NOTE="${NOTE:+$NOTE }Ready but waiting for a story still being planned or an open CQ: ${READY_HELD_IDS}."
fi
if [ "${READY_WORKED:-0}" -gt 0 ] 2>/dev/null; then
  NOTE="${NOTE:+$NOTE }${READY_WORKED} stor(ies) say ready-for-dev but have ticked tasks: probably built already; set them to done (bmad:sprint-planning Update). They are not handed off again."
fi
if [ "${CQ_PARKED_STORIES:-0}" -gt 0 ] 2>/dev/null; then
  NOTE="${NOTE:+$NOTE }${CQ_PARKED_STORIES} stor(ies) wait on a parked CQ; the rest goes on without them."
fi
if [ "${CQ_STALE:-0}" -gt 0 ] 2>/dev/null; then
  NOTE="${NOTE:+$NOTE }${CQ_STALE} CQ mark(s) are outdated (already decided in cq-log.md): bmad:cq Sync ticks them, nothing to ask."
fi

echo ""
echo -e "${BLUE}== Next Step ==${NC}"
echo -e "${BLUE}Phase:${NC} ${PHASE}    ${BLUE}Track:${NC} ${TRACK}"
echo ""
echo -e "${YELLOW}Run:${NC}  ${GREEN}${SKILL}${NC}"
echo -e "${YELLOW}Why:${NC}  ${WHY}"
[ -n "$NOTE" ] && echo -e "${GRAY}Note: ${NOTE}${NC}"
echo ""

# Skipped optional phases (informational)
echo -e "${GRAY}Skipped/optional: Analysis is always optional."
if [ "$TRACK" = "quick-flow" ]; then
  echo -e "Quick Flow skips Architecture and Epics; UX only if there is a UI.${NC}"
else
  echo -e "UX applies only when the project has a UI.${NC}"
fi
echo ""

if [ "${CQ_OPEN:-0}" -gt 0 ] || [ "${CQ_PROVISIONAL:-0}" -gt 0 ]; then
  echo -e "${GRAY}CQs: ${CQ_OPEN:-0} Open (${CQ_PARKED:-0} parked), ${CQ_PROVISIONAL:-0} Provisional — Provisional decisions stand; bmad:cq Status lists them.${NC}"
  echo ""
fi

echo "NEXT_SKILL=${SKILL}"

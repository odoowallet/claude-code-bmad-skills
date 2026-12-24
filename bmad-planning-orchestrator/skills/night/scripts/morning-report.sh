#!/usr/bin/env bash
# BMAD Planning & Orchestrator — Morning Report (deterministic part)
#
#   morning-report.sh [charter-file]
#
# Builds <output>/night/morning-report-<date>.md ONLY from durable files, so the
# same queue comes out even if the session that ran the night died:
#   0 TEST SIGNALS   nightly-CI failures mapped to waves / stories (night/test-signals.md), if any
#   1 ANSWER THESE   Open CQs + parked briefs (night/parked/*.md)
#   2 PICK ONE       forks (night/forks/<slug>/)
#   3 APPROVE THESE  proposed D-IDs, stories drafted
#   3b DECIDED BY AI OVERNIGHT  CQs auto-decided Provisionally (a record; nothing to confirm),
#                    + the decision report (reports/decisions-<date>.md), facts to check, audits not passed
#   3c READY-FOR-DEV UNDER YOUR PRE-APPROVAL  night/ready-log.md (only with a charter preapprove)
#   4 PROPOSALS      open R-records (advisory-log.md)
#   5 PARKED / TRIPWIRED   charter queue items not done
#   6 NIGHT LEDGER   files changed overnight + floor denials + permission dialogs answered
# bmad:night adds a short dawn narrative on top. Never decides anything.
#
# PLANNING ONLY. Reads planning files; writes one report file.

set -u
PLUGIN_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
. "$PLUGIN_ROOT/hooks/scripts/lib-night.sh"

CH="${1:-}"
if [ -z "$CH" ]; then
  CH=$(ls -1t "$NIGHT_DIR"/charter-*.md 2>/dev/null | head -1)
fi
[ -n "$CH" ] && [ -f "$CH" ] || { echo "No night charter found under ${OUT}/night/." >&2; exit 1; }

DATE=$(fm_val "$CH" date)
REPORT="$NIGHT_DIR/morning-report-${DATE}.md"
O="$ROOT/$OUT"
CQLOG=$(cfg_section_val paths cq_log); case "$CQLOG" in ""|*"{{"*) CQLOG="$O/cq-log.md" ;; /*) ;; *) CQLOG="$ROOT/$CQLOG" ;; esac
[ -f "$CQLOG" ] || CQLOG="$O/cq-log.md"

changed_files() {  # planning files modified after the charter was written
  find "$O" -type f -newer "$CH" ! -path "*/night/*" 2>/dev/null | sed "s#^$ROOT/##" | sort
}

{
  echo "# Morning report — night of ${DATE}"
  echo ""
  echo "Charter: \`${CH#$ROOT/}\` · wake set for $(fm_val "$CH" ends) · initiative $(fm_val "$CH" initiative)"
  echo ""
  PRE=$(fm_val "$CH" preapprove); PRE=${PRE:-none}
  if [ "$PRE" = none ]; then
    echo "Work top-down: stopping after section 1 still captures most of the value. Nothing below was"
    echo "made ready-for-dev or handed off — each item needs your call."
  else
    echo "Work top-down: stopping after section 1 still captures most of the value. Stories became"
    echo "ready-for-dev only under the pre-approval you set at Sleep (section 3c); everything else needs your call."
  fi
  echo ""
  echo "<!-- DAWN NARRATIVE: bmad:night writes ≤5 sentences here + the one item it most believes in. -->"
  echo ""

  if [ -s "$NIGHT_DIR/test-signals.md" ] && [ "$NIGHT_DIR/test-signals.md" -nt "$CH" ]; then
    echo "## 0. TEST SIGNALS (nightly CI on the integration branch)"
    echo ""
    sed -n '1,60p' "$NIGHT_DIR/test-signals.md" | grep -v '^# '
    echo ""
  fi

  echo "## 1. ANSWER THESE (parked decisions)"
  echo ""
  n=0
  if [ -f "$CQLOG" ]; then
    while IFS= read -r l; do echo "- $l"; n=$((n+1)); done < <(awk '
      /<!--/ { c=1 } /-->/ { c=0; next }
      !c && /^## CQ-[0-9]+/ { id=$0; sub(/^## /, "", id) }
      !c && /^- \*\*Status:\*\*[ \t]*Open/ && id != "" { print id " — cq-log.md"; id="" }' "$CQLOG")
  fi
  for f in "$NIGHT_DIR"/parked/*.md; do
    [ -f "$f" ] || continue
    echo "- $(head -1 "$f" | sed 's/^#* *//') — ${f#$ROOT/}"; n=$((n+1))
  done
  [ "$n" -eq 0 ] && echo "_(none)_"
  echo ""

  echo "## 2. PICK ONE (forked alternatives)"
  echo ""
  n=0
  for d in "$NIGHT_DIR"/forks/*/; do
    [ -d "$d" ] || continue
    echo "- **$(basename "$d")**: $(ls -1 "$d" | tr '\n' ' ')— ${d#$ROOT/}"; n=$((n+1))
  done
  [ "$n" -eq 0 ] && echo "_(none)_"
  echo ""

  echo "## 3. APPROVE THESE (drafted overnight, waiting for you)"
  echo ""
  n=0
  if [ -f "$O/decision-log.md" ]; then
    while IFS= read -r l; do echo "- proposed decision $l"; n=$((n+1)); done < <(awk '
      /^### D-[0-9]+/ { h=$0; sub(/^### /, "", h) }
      /\*\*Status:\*\*[ \t]*proposed/ && h != "" { print h; h="" }' "$O/decision-log.md")
  fi
  while IFS= read -r f; do
    case "$f" in *.story.md) echo "- story drafted/updated: \`$f\` ($(grep -m1 -oE '\*\*Status:\*\*[[:space:]]*[a-z-]+' "$ROOT/$f" | sed 's/\*\*Status:\*\*[[:space:]]*//'))"; n=$((n+1)) ;; esac
  done < <(changed_files)
  [ "$n" -eq 0 ] && echo "_(none)_"
  echo ""

  echo "## 3b. DECIDED BY AI OVERNIGHT (recorded, nothing to confirm; reverse only if you disagree)"
  echo ""
  m=0
  if [ -f "$CQLOG" ]; then
    while IFS= read -r l; do echo "- $l"; m=$((m+1)); done < <(awk -v since="$DATE" '
      /<!--/ { c=1 } /-->/ { c=0; next }
      !c && /^## CQ-[0-9]+/ { id=$0; sub(/^## /, "", id) }
      !c && /^- [0-9]{4}-[0-9]{2}-[0-9]{2} — auto-decided/ && id != "" {
        d = substr($0, 3, 10); if (d >= since) { why=$0; sub(/^.*\(AI\)[ —-]*/, "", why); print id " — " why; id="" }
      }' "$CQLOG")
  fi
  [ "$m" -eq 0 ] && echo "_(none)_"
  if [ "$m" -gt 0 ]; then
    bash "$PLUGIN_ROOT/scripts/py.sh" "$PLUGIN_ROOT/skills/cq/scripts/decision-report.py" \
      --output "$O" --since "$DATE" --brief 2>/dev/null
  fi
  echo ""

  # backstop: whatever the floor missed, a story that became ready-for-dev tonight without the
  # gate shows here (snapshot at Sleep + READY lines vs now)
  bad=$(bash "$PLUGIN_ROOT/scripts/py.sh" "$PLUGIN_ROOT/skills/night/scripts/ready_check.py" verify "$O" "$CH" 2>/dev/null | grep -E '^[0-9]+\.[0-9]+ — ')
  if [ -n "$bad" ]; then
    echo "## ⚠ READY-FOR-DEV WITHOUT THE GATE — set these back to backlog before any dev run"
    echo ""
    echo "Each became (or stayed) ready-for-dev tonight in a way the gate did not check:"
    printf '%s\n' "$bad" | sed 's/^/- story /'
    echo ""
  fi

  if [ "$PRE" != none ]; then
    echo "## 3c. READY-FOR-DEV UNDER YOUR PRE-APPROVAL (${PRE}, epics $(fm_val "$CH" preapprove_epics), AI-decided CQs: $(fm_val "$CH" preapprove_ai_cqs))"
    echo ""
    if [ -s "$NIGHT_DIR/ready-log.md" ]; then
      awk -v since="$(fm_val "$CH" opened_at)" '/^- [0-9]{4}-/ { t = substr($0, 3, 20); if (t >= since) print }' "$NIGHT_DIR/ready-log.md"
    else
      echo "_(none: no story passed every check)_"
    fi
    echo ""
    echo "Reverse one with \`bmad:epics-and-stories\` Update (status back to backlog) before the dev run picks it up."
    echo ""
  fi

  echo "## 4. PROPOSALS (open recommendations)"
  echo ""
  n=0
  if [ -f "$O/advisory-log.md" ]; then
    while IFS= read -r l; do echo "- $l — advisory-log.md"; n=$((n+1)); done < <(awk '
      /<!--/ { c=1 } /-->/ { c=0; next }
      !c && /^## R-[0-9]+/ { id=$0; sub(/^## /, "", id) }
      !c && /^- \*\*Status:\*\*[ \t]*(open|reopened)/ && id != "" { print id; id="" }' "$O/advisory-log.md")
  fi
  [ "$n" -eq 0 ] && echo "_(none)_"
  echo ""

  echo "## 5. PARKED / TRIPWIRED (queue items not finished)"
  echo ""
  if grep -qE '^[0-9]+\. \[ \]' "$CH"; then grep -E '^[0-9]+\. \[ \]' "$CH" | sed 's/^/- /'
  else echo "_(none — queue finished or empty)_"; fi
  echo ""

  echo "## 6. NIGHT LEDGER"
  echo ""
  echo "**Planning files changed overnight:**"
  echo ""
  files=$(changed_files)
  if [ -n "$files" ]; then printf '%s\n' "$files" | sed 's/^/- `/; s/$/`/'; else echo "_(none)_"; fi
  echo ""
  echo "**Floor denials** (attempts the night floor blocked):"
  echo ""
  if [ -s "$NIGHT_DIR/floor-denials.log" ]; then
    awk -F'\t' -v since="$(fm_val "$CH" opened_at)" '$1 >= since { printf "- %s · %s · %s\n", $1, $2, $3 }' "$NIGHT_DIR/floor-denials.log"
  else
    echo "_(none)_"
  fi
  echo ""
  echo "**Permission dialogs answered for you** (night-permission.sh; a denied one may need you):"
  echo ""
  if [ -s "$NIGHT_DIR/permission-answers.log" ]; then
    awk -F'\t' -v since="$(fm_val "$CH" opened_at)" '$1 >= since { printf "- %s · %s · %s · %s\n", $1, $2, $3, $4 }' "$NIGHT_DIR/permission-answers.log"
  else
    echo "_(none)_"
  fi
} > "$REPORT"

echo "Morning report → ${REPORT#$ROOT/}"

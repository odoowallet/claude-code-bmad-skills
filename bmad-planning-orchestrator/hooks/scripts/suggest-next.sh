#!/usr/bin/env bash
# BMAD Planning & Orchestrator — next-step nudge
#
#   suggest-next.sh            Stop hook: shows the user ONE line "BMAD next: <skill> — <why>"
#                              (JSON systemMessage, so it is visible in the terminal and IDE)
#   suggest-next.sh --context  UserPromptSubmit hook: gives Claude the same line as context,
#                              so a reply that finishes a planning step ends with the next step
#
# The recommendation comes from bmad:help's router (skills/help/scripts/recommend-next.sh),
# the single source of truth. help.nudge in config.yaml: always (default) | on-change | off.
# Silent outside a BMAD project and while a night charter is open (night-continue handles it).

BMAD_LOCATE=1 . "$(dirname "$0")/lib-night.sh"
[ -d "$HOME_ROOT/$OUT" ] || exit 0
MODE="$1"

nudge=$(cfg_section_val help nudge); nudge="${nudge:-always}"
[ "$nudge" = "off" ] && exit 0

if [ -f "$POINTER" ]; then
  night_state
  [ "$NIGHT_ACTIVE" = true ] && exit 0
fi

# A parallel-plan One go is open (touched today): plan_go.py names the next step, not this router.
GO="$HOME_ROOT/$OUT/.local/plan-go.json"
if [ -n "$(find "$GO" -mmin -1440 2>/dev/null)" ] && ! grep -q '"finished"' "$GO"; then exit 0; fi

P=$(cd "$(dirname "$0")/../.." && pwd)
SKILL=""; WHY=""; NOTE=""
# three states: notes only (no config, no context) · half set up (config, no context) · set up
STATE=ready
if [ ! -f "$HOME_ROOT/$OUT/project-context.md" ]; then
  if [ -z "$CFG" ]; then STATE=notes; else STATE=half; fi
fi
if [ "$STATE" != ready ]; then
  SKILL="bmad:init"
  if [ "$STATE" = half ]; then WHY="config.yaml exists but project-context.md does not: /bmad:init stopped before the end."
  else WHY="this project has no BMAD setup yet (no project-context.md)."; fi
else
  R=$(cd "$HOME_ROOT" && bash "$P/skills/help/scripts/recommend-next.sh" "$OUT" 2>/dev/null)
  SKILL=$(printf '%s\n' "$R" | sed -n 's/^NEXT_SKILL=//p' | head -1)
  WHY=$(printf '%s\n' "$R" | sed -n 's/^Why:[[:space:]]*//p' | head -1)
  NOTE=$(printf '%s\n' "$R" | sed -n 's/^Note:[[:space:]]*//p' | head -1)
fi
[ -n "$SKILL" ] || exit 0

# What the step does and what it produces, in plain words (skills/help/next-steps.tsv, en + vi),
# so the line says what to do, what comes out of it, and what to type.
desc() {  # desc <skill> <column 2=en 3=vi>
  awk -F'\t' -v k="$1" -v c="$2" '$1 == k { print $c; exit }' "$P/skills/help/next-steps.tsv" 2>/dev/null
}
D_EN=$(desc "$SKILL" 2); D_VI=$(desc "$SKILL" 3)
LANG_TALK=$(cfg_section_val languages communication | tr '[:upper:]' '[:lower:]')
case "$LANG_TALK" in vietnamese|"tiếng việt"|"tieng viet"|vi|vi-vn) VI=1 ;; *) VI=0 ;; esac

# A folder with only notes (brainstorm, research, audits) and no config: BMAD is not set up here.
# Say once that /bmad:init is optional, then stay quiet until the project is initialized.
NOTES_ONLY=0
[ "$STATE" = notes ] && NOTES_ONLY=1

if [ "$NOTES_ONLY" = 1 ]; then
  LINE="BMAD: ${OUT}/ holds notes only (brainstorm, research…), no BMAD project yet. Optional: /bmad:init — ${D_EN}. Not planning this project? Ignore this; it is shown once. | Tiếng Việt: ${OUT}/ mới chỉ có ghi chú, chưa khởi tạo BMAD. Tuỳ chọn: /bmad:init — ${D_VI}. Không cần thì bỏ qua; thông báo này chỉ hiện một lần."
elif [ "$STATE" = half ]; then
  LINE="BMAD next: finish setting up BMAD here (config.yaml exists, project-context.md is missing). Type /bmad:init to finish it — ${D_EN}."
  [ "$VI" = 1 ] && LINE="BMAD — bước tiếp theo: khởi tạo BMAD chưa xong (đã có config.yaml, thiếu project-context.md). Gõ /bmad:init để làm nốt — ${D_VI}."
else
  case "$SKILL" in "(none"*) LINE="BMAD: ${SKILL#(}"; LINE="${LINE%)}"
    # when a run prompt exists, the useful part is the "what to do" in Why: show it
    case "$WHY" in *dev-run-prompt.md*) LINE="${LINE} — ${WHY#*. }" ;; esac ;;
    "(confirm"*) LINE="BMAD next: ${D_EN}. Why now: ${WHY} Tell Claude the size, or type /bmad:init to pick it (or /bmad:next)." ;;
    *) if [ -n "$D_EN" ]; then
         LINE="BMAD next: ${D_EN}. Why now: ${WHY} Type /${SKILL} (or /bmad:next to see the reason and run it)."
       else
         LINE="BMAD next: /${SKILL} — ${WHY}"
       fi ;;
  esac
  # The Stop line goes straight to the user, so it follows languages.communication.
  if [ "$VI" = 1 ]; then
    case "$SKILL" in
      *"dev run in progress"*) LINE="BMAD: đang chạy dev — chạy tiếp bằng /dev-runner:continue (hoặc dán lại ${OUT}/dev-run-prompt.md); story đã merge sẽ được bỏ qua." ;;
      *"handoff complete"*) LINE="BMAD: đã bàn giao xong — mở tab mới, chọn Auto, gõ /dev-runner:run (hoặc dán ${OUT}/dev-run-prompt.md)." ;;
      *"underway externally"*) LINE="BMAD: đang triển khai ở công cụ dev — không còn bước lập kế hoạch nào." ;;
      "(none"*) LINE="BMAD: không có bước lập kế hoạch nào cần làm lúc này." ;;
      "(confirm"*) LINE="BMAD — bước tiếp theo: ${D_VI}. Nói cho Claude quy mô, hoặc gõ /bmad:init để chọn (hoặc /bmad:next)." ;;
      *) if [ -n "$D_VI" ]; then
           LINE="BMAD — bước tiếp theo: ${D_VI}. Gõ /${SKILL} (hoặc /bmad:next để xem lý do và chạy)."
         else
           LINE="BMAD — bước tiếp theo: /${SKILL}. Gõ /bmad:next để xem lý do và chạy."
         fi ;;
    esac
  elif [ -n "$LANG_TALK" ] && [ "$LANG_TALK" != english ] && [ "$LANG_TALK" != en ]; then
    case "$SKILL" in "(none"*|"(confirm"*) ;; *) LINE="BMAD next: /${SKILL} — ${D_EN:-$WHY} (/bmad:next)" ;; esac
  fi
fi
# control characters (a tab or newline from a TSV or a Why) would break the JSON line
LINE=$(printf '%s' "$LINE" | tr -d '\000-\037')
NOTE=$(printf '%s' "$NOTE" | tr -d '\000-\037')

if [ "$MODE" = "--context" ]; then
  # notes-only folder: one short line on every prompt, not the whole hint
  if [ "$NOTES_ONLY" = 1 ]; then
    echo "(BMAD is not set up in this folder. Do not end replies with a next-step line; mention /bmad:init only if the user asks to plan this project.)"
    exit 0
  fi
  echo "${LINE}"
  [ -n "$NOTE" ] && echo "Notes: ${NOTE}"
  case "$SKILL" in "("*) CMD="/bmad:next" ;; *) CMD="/${SKILL}" ;; esac
  echo "(bmad:help router. When your reply finishes or changes a planning step, end it with one line in the user's language: the next step and why, e.g. \"Bước tiếp theo: ${CMD} — …\" (or type /bmad:next to run it). Skip it for unrelated questions. \"bmad <x>\" typed without a slash = that skill. \"chốt hết\" / \"duyệt hết\" / \"approve all\" / \"you decide\" = yes to every recommendation: decide and record now with bmad:cq Decide all, ask nothing again.)"
  exit 0
fi

# Stop, notes-only folder: shown once
if [ "$NOTES_ONLY" = 1 ]; then
  once="$HOME_ROOT/$OUT/.next-step-init"
  [ -f "$once" ] && exit 0
  : > "$once" 2>/dev/null
fi
# Stop: optionally only when the recommendation changed
if [ "$nudge" = "on-change" ]; then
  last="$HOME_ROOT/$OUT/.next-step"
  [ -f "$last" ] && [ "$(cat "$last" 2>/dev/null)" = "$LINE" ] && exit 0
  printf '%s' "$LINE" > "$last" 2>/dev/null
fi
esc=$(printf '%s' "$LINE" | sed 's/\\/\\\\/g; s/"/\\"/g')
printf '{"systemMessage":"%s"}\n' "$esc"
exit 0

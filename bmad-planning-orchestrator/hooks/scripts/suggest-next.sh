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

. "$(dirname "$0")/lib-night.sh"
[ -d "$ROOT/$OUT" ] || exit 0
MODE="$1"

nudge=$(cfg_section_val help nudge); nudge="${nudge:-always}"
[ "$nudge" = "off" ] && exit 0

if [ -f "$POINTER" ]; then
  night_state
  [ "$NIGHT_ACTIVE" = true ] && exit 0
fi

P=$(cd "$(dirname "$0")/../.." && pwd)
if [ ! -f "$ROOT/$OUT/project-context.md" ]; then
  SKILL="bmad:init"; WHY="no project-context.md yet — pick a track and scaffold the workspace"
else
  R=$(cd "$ROOT" && bash "$P/skills/help/scripts/recommend-next.sh" "$OUT" 2>/dev/null)
  SKILL=$(printf '%s\n' "$R" | sed -n 's/^NEXT_SKILL=//p' | head -1)
  WHY=$(printf '%s\n' "$R" | sed -n 's/^Why:[[:space:]]*//p' | head -1)
  NOTE=$(printf '%s\n' "$R" | sed -n 's/^Note:[[:space:]]*//p' | head -1 | cut -c1-700)
fi
[ -n "$SKILL" ] || exit 0
case "$SKILL" in "(none"*) LINE="BMAD: ${SKILL#(}"; LINE="${LINE%)}"
  # when a run prompt exists, the useful part is the "what to do" in Why: show it
  case "$WHY" in *dev-run-prompt.md*) LINE="${LINE} — ${WHY#*. }" ;; esac ;;
  *) LINE="BMAD next: /${SKILL} — ${WHY}" ;; esac
# The Stop line goes straight to the user, so it follows languages.communication.
LANG_TALK=$(cfg_section_val languages communication | tr '[:upper:]' '[:lower:]')
case "$LANG_TALK" in
  vietnamese|"tiếng việt"|"tieng viet"|vi|vi-vn)
    case "$SKILL" in
      *"dev run in progress"*) LINE="BMAD: đang chạy dev — chạy tiếp bằng /dev-runner:continue (hoặc dán lại ${OUT}/dev-run-prompt.md); story đã merge sẽ được bỏ qua." ;;
      *"handoff complete"*) LINE="BMAD: đã bàn giao xong — mở tab mới, chọn Auto, gõ /dev-runner:run (hoặc dán ${OUT}/dev-run-prompt.md)." ;;
      *"underway externally"*) LINE="BMAD: đang triển khai ở công cụ dev — không còn bước lập kế hoạch nào." ;;
      "(none"*) LINE="BMAD: không có bước lập kế hoạch nào cần làm lúc này." ;;
      *) LINE="BMAD — bước tiếp theo: /${SKILL}. Gõ /bmad:next để xem lý do và chạy." ;;
    esac ;;
  ""|english|en) ;;
  *) case "$SKILL" in "(none"*) ;; *) LINE="BMAD next: /${SKILL} (/bmad:next)" ;; esac ;;
esac
LINE=$(printf '%s' "$LINE" | cut -c1-300)

if [ "$MODE" = "--context" ]; then
  echo "${LINE}"
  [ -n "$NOTE" ] && echo "Notes: ${NOTE}"
  echo "(bmad:help router. When your reply finishes or changes a planning step, end it with one line in the user's language: the next step and why, e.g. \"Bước tiếp theo: /${SKILL} — …\" (or type /bmad:next to run it). Skip it for unrelated questions.)"
  exit 0
fi

# Stop: optionally only when the recommendation changed
if [ "$nudge" = "on-change" ]; then
  last="$ROOT/$OUT/.next-step"
  [ -f "$last" ] && [ "$(cat "$last" 2>/dev/null)" = "$LINE" ] && exit 0
  printf '%s' "$LINE" > "$last" 2>/dev/null
fi
esc=$(printf '%s' "$LINE" | sed 's/\\/\\\\/g; s/"/\\"/g')
printf '{"systemMessage":"%s"}\n' "$esc"
exit 0

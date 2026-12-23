#!/usr/bin/env bash
# VS Code GitHub Copilot hook entry point (copied by copilot/build.py to
# <plugin>/hooks/copilot/run.sh).
#   bash ./hooks/copilot/run.sh <CopilotEvent> — JSON on stdin, JSON on stdout, always exit 0
# Finds a Python >= 3.8 ($BMAD_PYTHON, then python3, then python) and runs adapter.py.
# No Python: answer "no opinion" so Copilot carries on as if the hook were absent.
here="$(cd "$(dirname "$0")" && pwd)"
event="${1:-}"
ok() { "$1" -I -c 'import sys; sys.exit(sys.version_info < (3, 8))' >/dev/null 2>&1; }
for p in "${BMAD_PYTHON:-}" python3 python; do
  [ -n "$p" ] || continue
  command -v "$p" >/dev/null 2>&1 || [ -x "$p" ] || continue
  ok "$p" && exec "$p" -I "$here/adapter.py" "$event"
done
cat >/dev/null
case "$event" in
  PreToolUse|preToolUse) echo '{"continue":true}' ;;
  *) echo '{}' ;;
esac
exit 0

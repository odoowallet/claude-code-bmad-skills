#!/usr/bin/env bash
# Antigravity hook entry point (copied by antigravity/build.py to <plugin>/hooks/agy/run.sh).
#   bash ./hooks/agy/run.sh <AntigravityEvent>   — JSON on stdin, JSON on stdout, always exit 0
# Finds a Python >= 3.8 ($BMAD_PYTHON, then python3, then python) and runs adapter.py.
# No Python: answer "no opinion" so Antigravity carries on as if the hook were absent.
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
  PreToolUse) echo '{"decision":"allow"}' ;;
  Stop) echo '{"decision":"stop"}' ;;
  *) echo '{}' ;;
esac
exit 0

#!/usr/bin/env bash
# BMAD Planning & Orchestrator — run a bundled Python helper (stdlib only) with the
# interpreter the project already has. Nothing is ever installed into the project.
#
#   bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/<skill>/scripts/<x>.py" [args]
#   bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" -c '<code>' [args]
#
# Interpreter, first match wins (always run with -I, isolated mode):
#   1. $BMAD_PYTHON, when set
#   2. the project's pixi environment (pixi.toml, or pyproject.toml with [tool.pixi]):
#      the python already in .pixi/envs/<env>/ (env = $PIXI_ENVIRONMENT_NAME or default).
#      Used directly, so no `pixi install` / lock update is triggered.
#   3. python3 (or python) on PATH, version >= 3.8; on Windows also the `py -3` launcher
# Calling it through `bash` keeps it clear of the pixi-env guard (no bare `python3`).
# None found → exit 127 with the fix; in a pixi project the fix is always
# `pixi add python` in the project, never a separate install.

root="${CLAUDE_PROJECT_DIR:-$PWD}"

run() { exec "$@"; }
ok() { "$1" -I -c 'import sys; sys.exit(sys.version_info < (3, 8))' >/dev/null 2>&1; }

if [ -n "${BMAD_PYTHON:-}" ]; then
  run "$BMAD_PYTHON" -I "$@"
fi

manifest=""
[ -f "$root/pixi.toml" ] && manifest="$root/pixi.toml"
if [ -z "$manifest" ] && [ -f "$root/pyproject.toml" ] && grep -q '^\[tool\.pixi' "$root/pyproject.toml" 2>/dev/null; then
  manifest="$root/pyproject.toml"
fi

if [ -n "$manifest" ]; then
  env_dir="$root/.pixi/envs/${PIXI_ENVIRONMENT_NAME:-default}"
  for p in "$env_dir/bin/python3" "$env_dir/bin/python" "$env_dir/python.exe"; do
    [ -x "$p" ] && ok "$p" && run "$p" -I "$@"
  done
fi

for p in python3 python; do
  if command -v "$p" >/dev/null 2>&1 && ok "$p"; then
    run "$p" -I "$@"
  fi
done

# Windows: the Python launcher (python3 / python may be missing or the Microsoft Store stub)
if command -v py >/dev/null 2>&1 && py -3 -I -c 'import sys; sys.exit(sys.version_info < (3, 8))' >/dev/null 2>&1; then
  run py -3 -I "$@"
fi

if [ -n "$manifest" ]; then
  echo "bmad: no Python found. Install it with pixi in this project: \`pixi add python\` (then \`pixi install\`). Do not install Python separately." >&2
else
  echo "bmad: no Python found (>= 3.8 needed). Install python3, or set BMAD_PYTHON to an interpreter." >&2
fi
exit 127

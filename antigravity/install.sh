#!/usr/bin/env bash
# Install the Antigravity edition of the plugins on this branch.
#
#   ./install.sh                 all four: bmad, dev-runner, bmad-cq-gate, pixi-env
#   ./install.sh bmad dev-runner only the ones named
#
# Uses `agy plugin install <folder>` when the Antigravity CLI is on PATH. Without it, copies
# each plugin to ~/.gemini/config/plugins/<plugin>/ (the folder Antigravity reads), replacing
# an older copy. Restart Antigravity (or start a new conversation) afterwards.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
plugins=("$@")
[ ${#plugins[@]} -gt 0 ] || plugins=(bmad dev-runner bmad-cq-gate pixi-env)

for p in "${plugins[@]}"; do
  if [ ! -f "$here/$p/plugin.json" ]; then
    echo "no plugin '$p' here (have: bmad dev-runner bmad-cq-gate pixi-env)" >&2
    exit 1
  fi
done

for p in "${plugins[@]}"; do
  if command -v agy >/dev/null 2>&1; then
    echo "agy plugin install $here/$p"
    agy plugin install "$here/$p"
  else
    dest="$HOME/.gemini/config/plugins/$p"
    echo "copy $p -> $dest"
    rm -rf "$dest"
    mkdir -p "$(dirname "$dest")"
    cp -R "$here/$p" "$dest"
  fi
done
echo "Done. Restart Antigravity or open a new conversation, then type /bmad-help."

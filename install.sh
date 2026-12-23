#!/usr/bin/env bash
# Install the VS Code GitHub Copilot edition of the plugins on this branch.
#
#   ./install.sh                 all four: bmad, dev-runner, bmad-cq-gate, pixi-env
#   ./install.sh bmad dev-runner only the ones named
#
# Installs each plugin into ~/.copilot/plugins/<plugin>/ (replacing an older copy) and prints
# the VS Code settings snippet (`chat.plugins.enabled` + `chat.plugins.paths`). If the GitHub
# Copilot CLI (`copilot`) is on PATH, you can also install via `copilot plugin install`.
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

installed=()
for p in "${plugins[@]}"; do
  dest="$HOME/.copilot/plugins/$p"
  echo "install $p -> $dest"
  rm -rf "$dest"
  mkdir -p "$(dirname "$dest")"
  cp -R "$here/$p" "$dest"
  installed+=("$dest")
done

echo ""
echo "Done. Enable Agent Plugins in VS Code settings.json:"
echo '  "chat.plugins.enabled": true,'
echo '  "chat.plugins.paths": {'
for i in "${!installed[@]}"; do
  comma=","
  [ "$i" -eq $((${#installed[@]} - 1)) ] && comma=""
  echo "    \"${installed[$i]}\": true${comma}"
done
echo '  }'
echo ""
echo "Reload VS Code, open Copilot Chat in Agent mode, and type /bmad-help."

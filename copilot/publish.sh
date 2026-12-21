#!/usr/bin/env bash
# Build the VS Code GitHub Copilot edition and commit it to the LOCAL branch `copilot`
# (plugins at the branch root, .github/plugin/marketplace.json, install.sh and README.md).
# Never pushes.
#
#   bash copilot/publish.sh            build + commit (no commit when nothing changed)
#   git push origin copilot            then publish it, when you decide to
#
# The branch has its own history (orphan): each commit says which main commit it was built from.
set -euo pipefail
repo="$(git rev-parse --show-toplevel)"
cd "$repo"
branch=copilot
src="$(git rev-parse --short HEAD)"
dirty=""; git diff --quiet HEAD -- . ':!dist' 2>/dev/null || dirty=" (+ uncommitted changes)"

tmp="$(mktemp -d)"
trap 'git worktree remove --force "$tmp/wt" >/dev/null 2>&1 || true; rm -rf "$tmp"' EXIT

bash bmad-planning-orchestrator/scripts/py.sh copilot/build.py --out "$tmp/build"

if git show-ref --verify --quiet "refs/heads/$branch"; then
  git worktree add -q "$tmp/wt" "$branch"
elif git show-ref --verify --quiet "refs/remotes/origin/$branch"; then
  git worktree add -q -b "$branch" "$tmp/wt" "origin/$branch"
else
  git worktree add -q --detach "$tmp/wt"
  git -C "$tmp/wt" switch -q --orphan "$branch"
fi

# replace the whole tree with the fresh build
find "$tmp/wt" -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +
cp -R "$tmp/build/." "$tmp/wt/"
cp copilot/install.sh "$tmp/wt/install.sh"
cp copilot/BRANCH-README.md "$tmp/wt/README.md"
cp LICENSE "$tmp/wt/LICENSE"
chmod +x "$tmp/wt/install.sh"

git -C "$tmp/wt" add -A
if git -C "$tmp/wt" diff --cached --quiet; then
  echo "copilot: nothing changed since the last build"
  exit 0
fi
git -C "$tmp/wt" commit -q -m "VS Code Copilot build from ${src}${dirty}"
echo "copilot: committed $(git -C "$tmp/wt" rev-parse --short HEAD) on local branch '$branch' (built from ${src}${dirty})"
echo "Publish it with: git push origin $branch"

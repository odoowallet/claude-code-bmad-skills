#!/usr/bin/env bash
# Build the Antigravity edition and commit it to the LOCAL branch `antigravity`
# (plugins at the branch root, plus install.sh and README.md). Never pushes.
#
#   bash antigravity/publish.sh            build + commit (no commit when nothing changed)
#   git push origin antigravity            then publish it, when you decide to
#
# The branch has its own history (orphan): each commit says which main commit it was built from.
set -euo pipefail
repo="$(git rev-parse --show-toplevel)"
cd "$repo"
branch=antigravity
src="$(git rev-parse --short HEAD)"
dirty=""; git diff --quiet HEAD -- . ':!dist' 2>/dev/null || dirty=" (+ uncommitted changes)"

tmp="$(mktemp -d)"
trap 'git worktree remove --force "$tmp/wt" >/dev/null 2>&1 || true; rm -rf "$tmp"' EXIT

bash bmad-planning-orchestrator/scripts/py.sh antigravity/build.py --out "$tmp/build"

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
cp antigravity/install.sh "$tmp/wt/install.sh"
cp antigravity/BRANCH-README.md "$tmp/wt/README.md"
cp LICENSE "$tmp/wt/LICENSE"
chmod +x "$tmp/wt/install.sh"

git -C "$tmp/wt" add -A
if git -C "$tmp/wt" diff --cached --quiet; then
  echo "antigravity: nothing changed since the last build"
  exit 0
fi
git -C "$tmp/wt" commit -q -m "Antigravity build from ${src}${dirty}"
echo "antigravity: committed $(git -C "$tmp/wt" rev-parse --short HEAD) on local branch '$branch' (built from ${src}${dirty})"
echo "Publish it with: git push origin $branch"

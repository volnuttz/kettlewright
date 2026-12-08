#!/bin/bash
# Host PR screenshots without adding them to the PR's branch.
# Commits the images as a standalone tree (no parent) and pushes it to the fork as
# refs/heads/pr-assets/<name>, then prints the raw.githubusercontent.com base URL
# (pinned to the commit sha, so later pushes never change what the PR shows).
# Usage: pr_assets.sh <name> <image> [<image> ...]   (run inside the repo)
set -euo pipefail
NAME=$1; shift
[ $# -gt 0 ] || { echo "usage: $0 <name> <image>..." >&2; exit 2; }
REMOTE=${PR_ASSETS_REMOTE:-origin}
SLUG=$(git remote get-url "$REMOTE" | sed -E 's#(git@github.com:|https://github.com/)##; s#\.git$##')
TREE=$(for f in "$@"; do printf "100644 blob %s\t%s\n" "$(git hash-object -w "$f")" "$(basename "$f")"; done | git mktree)
C=$(git commit-tree "$TREE" -m "Screenshots for $NAME")
git push -q -f "$REMOTE" "$C:refs/heads/pr-assets/$NAME" 2>&1 | grep -v '^remote:' || true
BASE=https://raw.githubusercontent.com/$SLUG/$C
for f in "$@"; do
  code=$(curl -s -o /dev/null -w "%{http_code}" "$BASE/$(basename "$f")")
  echo "$code $BASE/$(basename "$f")"
done
echo "BASE=$BASE"

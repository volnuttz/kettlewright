#!/bin/bash
# SessionStart hook (.claude/settings.json), for every session: Codespace, local and Claude Code on the web.
# Cloud sessions start from a fresh clone each time, so this sets up what the fork's workflow needs:
#   - the upstream remote (yochaigal/kettlewright) and its main, which PR branches start from
#   - the git hooks from .claude/githooks/ (and .claude/ in .git/info/exclude on branches that don't track it):
#     post-checkout keeps .claude/ on PR branches (ignored), pre-push keeps it (and banned names) out of them
#   - in the cloud, the dev venv, built in the background (kettlewright-dev's venv.sh; log in ~/.cache)
# It prints a short status, which Claude sees at the start of the session. It never fails the session.
top=$(git rev-parse --show-toplevel 2>/dev/null) || exit 0
cd "$top" || exit 0
UPSTREAM=https://github.com/yochaigal/kettlewright.git
notes=()

git remote get-url upstream >/dev/null 2>&1 || git remote add upstream "$UPSTREAM"
if timeout 60 git fetch -q upstream main 2>/dev/null; then
  notes+=("upstream/main fetched ($(git rev-parse --short upstream/main))")
else
  notes+=("could not fetch upstream main (network?): PR branches need it")
fi

hooks=$(git rev-parse --git-path hooks)
mkdir -p "$hooks"
for hook in .claude/githooks/*; do
  [ -f "$hook" ] && install -m 755 "$hook" "$hooks/$(basename "$hook")"
done
"$hooks/post-checkout" 0 0 1     # the ignore rule for .claude/ as this branch needs it (only where it isn't tracked)
notes+=("git hooks installed: post-checkout (.claude/ on PR branches), pre-push (guard)")

branch=$(git branch --show-current)
behind=$(git rev-list --count "HEAD..upstream/main" 2>/dev/null || echo '?')
notes+=("on branch ${branch:-detached}; upstream/main has $behind commit(s) it lacks")

if [ "${CLAUDE_CODE_REMOTE:-}" = true ]; then
  mkdir -p "$HOME/.cache/kettlewright-dev"
  log=$HOME/.cache/kettlewright-dev/venv-build.log
  nohup .claude/skills/kettlewright-dev/scripts/venv.sh "$top" > "$log" 2>&1 &
  notes+=("cloud session: dev venv building in the background (log: $log); venv.sh waits for it")
fi

echo "Kettlewright fork setup:"
printf -- '- %s\n' "${notes[@]}"
exit 0

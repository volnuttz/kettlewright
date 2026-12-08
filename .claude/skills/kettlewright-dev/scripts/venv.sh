#!/bin/bash
# Ensure a persistent Kettlewright virtualenv and print its path.
# Rebuilds dependencies only when requirements.txt changes. Usage: venv.sh [repo]
set -euo pipefail
REPO=${1:-$(git rev-parse --show-toplevel)}
HOME_DIR=${KW_HOME:-$HOME/.cache/kettlewright-dev}
V=$HOME_DIR/venv
mkdir -p "$HOME_DIR"
[ -x "$V/bin/python" ] || python3 -m venv "$V" >&2
HASH=$(shasum "$REPO/requirements.txt" | cut -d' ' -f1)
if [ "$(cat "$V/.requirements-hash" 2>/dev/null)" != "$HASH" ]; then
  echo "Installing requirements into $V ..." >&2
  "$V/bin/pip" install -q --upgrade pip >&2
  "$V/bin/pip" install -q -r "$REPO/requirements.txt" pytest pytest-xdist playwright >&2
  # Browsers live in ~/Library/Caches/ms-playwright; a no-op when already there.
  "$V/bin/python" -m playwright install chromium >&2 || echo "playwright browser install failed (screenshots only)" >&2
  echo "$HASH" > "$V/.requirements-hash"
fi
echo "$V"

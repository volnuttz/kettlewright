#!/bin/bash
# Ensure a persistent Kettlewright virtualenv and print its path. Usage: venv.sh [repo]
#
# Branches with uv.lock (upstream since #624): `uv sync --frozen` into the shared venv, with the dev group
# (pytest, ruff, mypy...), on the Python in .python-version, as CI does. Older branches with only
# requirements.txt: pip, as before. Either way it reinstalls only when the lock or requirements change,
# and adds playwright (screenshots), which is not in the project's dependencies.
set -euo pipefail
REPO=${1:-$(git rev-parse --show-toplevel)}
HOME_DIR=${KW_HOME:-$HOME/.cache/kettlewright-dev}
V=$HOME_DIR/venv
mkdir -p "$HOME_DIR"
# One build at a time: the cloud SessionStart hook starts one in the background, and a skill may ask meanwhile.
exec 9>"$HOME_DIR/venv.lock"; flock 9

sha() { if command -v shasum >/dev/null; then shasum "$@"; else sha1sum "$@"; fi | cut -d' ' -f1; }

# uv itself: the one on PATH, else a private copy in $HOME_DIR/uv (installed once with pip).
uv_bin() {
  if command -v uv >/dev/null; then command -v uv; return; fi
  if [ ! -x "$HOME_DIR/uv/bin/uv" ]; then
    echo "Installing uv into $HOME_DIR/uv ..." >&2
    python3 -m venv "$HOME_DIR/uv" >&2
    "$HOME_DIR/uv/bin/pip" install -q --disable-pip-version-check uv >&2
  fi
  echo "$HOME_DIR/uv/bin/uv"
}

playwright() {
  "$@" playwright >&2
  # Claude Code on the web has Chrome (CHROME_PATH) and can't reach Playwright's browser downloads; shoot.py uses it.
  [ -n "${CHROME_PATH:-}" ] && return
  # Browsers live in the user's ms-playwright cache; a no-op when already there.
  "$V/bin/python" -m playwright install chromium >&2 || echo "playwright browser install failed (screenshots only)" >&2
}

if [ -f "$REPO/uv.lock" ]; then
  HASH=uv-$(cat "$REPO/uv.lock" "$REPO/pyproject.toml" "$REPO/.python-version" 2>/dev/null | sha)
  if [ "$(cat "$V/.requirements-hash" 2>/dev/null)" != "$HASH" ]; then
    echo "Syncing uv.lock into $V ..." >&2
    UV=$(uv_bin)
    # --inexact keeps playwright (not in the lock); uv replaces the venv if its Python is the wrong one.
    (cd "$REPO" && UV_PROJECT_ENVIRONMENT=$V "$UV" sync --frozen --inexact -q) >&2
    playwright "$UV" pip install -q --python "$V/bin/python"
    echo "$HASH" > "$V/.requirements-hash"
  fi
else
  [ -x "$V/bin/pip" ] || python3 -m venv --clear "$V" >&2
  HASH=$(sha "$REPO/requirements.txt")
  if [ "$(cat "$V/.requirements-hash" 2>/dev/null)" != "$HASH" ]; then
    echo "Installing requirements into $V ..." >&2
    "$V/bin/pip" install -q --upgrade pip >&2
    "$V/bin/pip" install -q -r "$REPO/requirements.txt" pytest pytest-xdist >&2
    playwright "$V/bin/pip" install -q
    echo "$HASH" > "$V/.requirements-hash"
  fi
fi
echo "$V"

#!/bin/bash
# Production-like timing and memory, for performance work (kettlewright-dev skill, "Performance").
# Runs gunicorn as entrypoint.sh does (gevent, WORKERS) on the seeded dev database, with
# wsgi_measure.py's counters, times the pages, then prints each gunicorn process's memory.
#   bench.sh [runs] [path...]     defaults: 20 runs of the pages below; PORT=8001, WORKERS=1
# GUNICORN_ARGS adds or overrides flags (e.g. GUNICORN_ARGS=--preload to compare); KW_VENV runs another venv
# (e.g. one on a newer Python, made with UV_PROJECT_ENVIRONMENT=... uv sync --frozen --python 3.13).
set -euo pipefail
SK=$(cd "$(dirname "$0")" && pwd); REPO=$(git rev-parse --show-toplevel)
V=${KW_VENV:-$("$SK/venv.sh" "$REPO")}; SITE=${KW_HOME:-$HOME/.cache/kettlewright-dev}/site
PORT=${PORT:-8001}; RUNS=${1:-20}; shift || true
PATHS=("$@"); [ ${#PATHS[@]} -gt 0 ] || PATHS=(/ /campaigns/ /campaigns/1/ /users/warden/parties/ /users/warden/parties/twin-lakes/
  /users/ann/characters/ada-vell/ /tools/ /guide/ /api/v1/monsters /api/v1/tables /api/v1/characters/random /static/dist/css/style.css)
[ -f "$SITE/dev.sqlite" ] || { echo "no dev database: run devsite.sh start first" >&2; exit 1; }
cd "$REPO"
unset FLASK_DEBUG FLASK_ENV  # the Codespace sets FLASK_DEBUG=1; production runs without it
export SECRET_KEY=dev-only-secret SQLALCHEMY_DATABASE_URI=sqlite:///$SITE/dev.sqlite BASE_URL=http://127.0.0.1:$PORT \
  LOCAL_FEATURE_ACCESS=1 USE_REDIS=False REQUIRE_SIGNUP_CODE=False USE_CAPTCHA=False MAIL_SERVER=localhost MAIL_PORT=25 MAIL_USE_TLS=0
PYTHONPATH=$SK:$REPO "$V/bin/gunicorn" -k gevent -w "${WORKERS:-1}" -b 127.0.0.1:$PORT --timeout 120 ${GUNICORN_ARGS:-} \
  wsgi_measure:application > "$SITE/bench.log" 2>&1 &
MASTER=$!
trap 'kill $MASTER 2>/dev/null; wait $MASTER 2>/dev/null || true' EXIT
for _ in $(seq 1 120); do curl -s -o /dev/null "http://127.0.0.1:$PORT/login" && break; sleep 0.5; done
python3 -I "$SK/bench.py" "http://127.0.0.1:$PORT" warden "$RUNS" "${PATHS[@]}"
echo; echo "memory after the run (PSS counts shared pages once):"
TOTAL=0
for p in $MASTER $(pgrep -P $MASTER); do
  read -r RSS PSS < <(awk '/^Rss:/{r=$2} /^Pss:/{p=$2} END{print r, p}' /proc/$p/smaps_rollup)
  printf "  %-7s pid %-7s RSS %6.1f MB  PSS %6.1f MB\n" "$([ $p = $MASTER ] && echo master || echo worker)" $p "$(awk "BEGIN{print $RSS/1024}")" "$(awk "BEGIN{print $PSS/1024}")"
  TOTAL=$((TOTAL + PSS))
done
printf "  total PSS %.1f MB\n" "$(awk "BEGIN{print $TOTAL/1024}")"

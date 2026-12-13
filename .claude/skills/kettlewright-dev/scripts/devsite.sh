#!/bin/bash
# A seeded local Kettlewright site on http://127.0.0.1:${KW_PORT:-8000}.
# Usage: devsite.sh start | stop | restart | reset | status | log
#   start   migrate, seed if empty, run flask --debug in the background (reloads on code changes)
#   reset   stop, delete the database, start again (fresh seed)
set -euo pipefail
SK=$(cd "$(dirname "$0")" && pwd)
REPO=$(git rev-parse --show-toplevel)
HOME_DIR=${KW_HOME:-$HOME/.cache/kettlewright-dev}
SITE=$HOME_DIR/site; mkdir -p "$SITE"
PORT=${KW_PORT:-8000}
V=$("$SK/venv.sh" "$REPO")
export FLASK_APP=app:application USE_FLASK=True SECRET_KEY=dev-only-secret \
  SQLALCHEMY_DATABASE_URI=sqlite:///$SITE/dev.sqlite BASE_URL=http://127.0.0.1:$PORT \
  LOCAL_FEATURE_ACCESS=1 USE_REDIS=False REQUIRE_SIGNUP_CODE=False USE_CAPTCHA=False \
  MAIL_SERVER=localhost MAIL_PORT=25 MAIL_USE_TLS=0
running() { [ -f "$SITE/pid" ] && kill -0 "$(cat "$SITE/pid")" 2>/dev/null; }
stop() { if running; then kill "$(cat "$SITE/pid")"; sleep 1; fi; rm -f "$SITE/pid"; { command -v lsof >/dev/null && lsof -ti tcp:$PORT -sTCP:LISTEN | xargs -r kill 2>/dev/null; } || fuser -k $PORT/tcp 2>/dev/null || true; }
start() {
  if running; then echo "already running: http://127.0.0.1:$PORT (pid $(cat "$SITE/pid"))"; return; fi
  cd "$REPO"
  "$V/bin/pybabel" compile -d app/translations 2>&1 | grep -i error || true
  "$V/bin/flask" db upgrade 2>&1 | grep -iE "error|Traceback" && exit 1 || true
  PYTHONPATH=$REPO "$V/bin/python" "$SK/seed.py"
  nohup "$V/bin/flask" run --port="$PORT" --debug > "$SITE/server.log" 2>&1 &
  echo $! > "$SITE/pid"
  for _ in $(seq 1 40); do curl -s -o /dev/null "http://127.0.0.1:$PORT/login" && break; perl -e 'select(undef,undef,undef,0.5)'; done
  curl -s -o /dev/null -w "up: http://127.0.0.1:$PORT (login %{http_code})\n" "http://127.0.0.1:$PORT/login" || { tail -20 "$SITE/server.log"; exit 1; }
  echo "db: $SITE/dev.sqlite  log: $SITE/server.log"
}
case "${1:-start}" in
  start) start ;;
  stop) stop; echo stopped ;;
  restart) stop; start ;;
  reset) stop; rm -f "$SITE/dev.sqlite"; start ;;
  status) running && echo "running pid $(cat "$SITE/pid") on $PORT" || echo "not running" ;;
  log) tail -50 "$SITE/server.log" ;;
  *) echo "usage: $0 start|stop|restart|reset|status|log"; exit 2 ;;
esac

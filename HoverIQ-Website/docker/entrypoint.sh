#!/bin/sh
# Container entrypoint. Usage: entrypoint.sh web | worker | migrate | scheduler | <any command>
set -e

wait_for_db() {
  if [ -n "$POSTGRES_HOST" ] || echo "${DATABASE_URL:-}" | grep -q postgres; then
    echo "Waiting for the database..."
    i=0
    until python - <<'PY'
import os, sys
from sqlalchemy import create_engine, text
from app.config import Config
try:
    create_engine(Config.DATABASE_URL).connect().execute(text("SELECT 1"))
except Exception as exc:
    print(exc); sys.exit(1)
PY
    do
      i=$((i+1)); [ "$i" -ge 60 ] && echo "Database not reachable" && exit 1
      sleep 2
    done
  fi
}

export FLASK_APP=wsgi
case "$1" in
  web)
    wait_for_db
    exec gunicorn wsgi:app --bind "0.0.0.0:${PORT:-8000}" --worker-class gthread \
      --workers "${WEB_CONCURRENCY:-3}" --threads "${WEB_THREADS:-8}" --timeout 120 \
      --access-logfile - --error-logfile - --forwarded-allow-ips="*"
    ;;
  worker)
    wait_for_db
    exec flask worker
    ;;
  migrate)
    wait_for_db
    AUTO_CREATE_TABLES=true AUTO_SEED=false flask init-db
    AUTO_CREATE_TABLES=false AUTO_SEED=false flask seed
    echo "Migration and seed complete."
    ;;
  scheduler)
    wait_for_db
    while true; do
      flask close-expired-jobs || true
      flask rescore || true
      flask retention || true
      sleep "${SCHEDULER_INTERVAL_SECONDS:-86400}"
    done
    ;;
  *)
    exec "$@"
    ;;
esac

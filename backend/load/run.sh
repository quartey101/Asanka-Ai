#!/bin/sh
set -eu
: "${DATABASE_URL:?use a dedicated local asanka_load_ database}"
case "$DATABASE_URL" in
  postgresql:///asanka_load_*|postgresql://localhost*/asanka_load_*) ;;
  *) echo "expected local asanka_load_ database"; exit 1;;
esac
export CLOVER_MODE=mock SPEECH_MODE=mock
mkdir -p reports
alembic upgrade head
python -m app.services.orders menu.example.json
uvicorn load.server:app --host 127.0.0.1 --port 18147 --no-access-log >reports/server.log 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
sleep 3
kill -0 "$server"
locust -f load/locustfile.py --headless -H http://127.0.0.1:18147 -u 110 -r 10 -t 60s --csv reports/calls --only-summary

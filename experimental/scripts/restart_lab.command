#!/bin/bash
# Free, local-only: stop any lab_server on :8091 and start a fresh one. No network calls, no paid services.
cd "$(dirname "$0")/../.." || exit 1
for pid in $(lsof -ti tcp:8091 2>/dev/null); do
  if ps -o command= -p "$pid" | grep -q lab_server; then kill "$pid"; fi
done
sleep 1
PY=.venv/bin/python; [ -x "$PY" ] || PY=python3
echo "Starting lab server with $PY at $(date)"
exec "$PY" experimental/lab_server.py

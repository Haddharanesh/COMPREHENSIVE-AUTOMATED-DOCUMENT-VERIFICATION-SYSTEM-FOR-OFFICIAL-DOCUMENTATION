#!/bin/bash
set -u

cd /app/backend
(
  while true; do
    uvicorn main:app --host 127.0.0.1 --port 8000
    echo "uvicorn exited; restarting in 2s"
    sleep 2
  done
) &
BACKEND_PID=$!

# Give API a moment to boot
sleep 2

cd /app/frontend
HOSTNAME=0.0.0.0 PORT=3000 node server.js &
FRONTEND_PID=$!

shutdown() {
  kill "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null || true
  wait "$BACKEND_PID" 2>/dev/null || true
  wait "$FRONTEND_PID" 2>/dev/null || true
}

trap shutdown SIGTERM SIGINT

while kill -0 "$FRONTEND_PID" 2>/dev/null; do
  sleep 3
done

shutdown
exit 1

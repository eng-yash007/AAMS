#!/bin/bash
set -e

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "Starting Mama Murliwala (Production Local Mode)..."
cd "$ROOT_DIR/backend"
"$ROOT_DIR/backend/.venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port 8000 &
BACKEND_PID=$!

cd "$ROOT_DIR/frontend"
if [ ! -d ".next" ]; then
  npm run build
fi
npm run start -- -H 127.0.0.1 -p 3000 &
FRONTEND_PID=$!

(sleep 2 && open "http://localhost:3000") &

echo "Mama Murliwala is running at http://localhost:3000 (100% Offline / Local)"
echo "Keep this window open while using the software. Press Ctrl+C to stop."

trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null" EXIT
wait

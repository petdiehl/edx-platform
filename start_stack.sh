#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON:-python3}"
API_DIR="$ROOT/services/core-api"
PORTAL_DIR="$ROOT/apps/edx-portal"

if ! "$PYTHON_BIN" -c "import fastapi, edx_core, openpyxl" >/dev/null 2>&1; then
  "$PYTHON_BIN" -m pip install -e "$ROOT/packages/edx-core" -e "$API_DIR"
fi

if [[ ! -x "$PORTAL_DIR/node_modules/.bin/vite" ]]; then
  (cd "$PORTAL_DIR" && npm install)
fi

(cd "$API_DIR" && "$PYTHON_BIN" -m uvicorn core_api.main:app --host 0.0.0.0 --port 8000) &
API_PID=$!
(cd "$PORTAL_DIR" && npm run dev -- --host 0.0.0.0) &
PORTAL_PID=$!

cleanup() {
  kill "$API_PID" "$PORTAL_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "EDX Core API: http://localhost:8000/docs"
echo "EDX Portal:   http://localhost:5173"
wait -n "$API_PID" "$PORTAL_PID"

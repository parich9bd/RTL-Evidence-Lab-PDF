#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON=${PYTHON:-.venv313/bin/python}
API_PORT=${API_PORT:-8000}
FRONTEND_PORT=${FRONTEND_PORT:-3000}
if [[ ! -x "$PYTHON" || ! -d frontend/node_modules ]]; then
  echo 'Install Python and frontend dependencies first; see README.md.' >&2; exit 1
fi
"$PYTHON" - "$API_PORT" "$FRONTEND_PORT" <<'PYCODE'
import socket, sys
for port in sys.argv[1:]:
    with socket.socket() as sock:
        try:
            sock.bind(('127.0.0.1', int(port)))
        except OSError as exc:
            sys.exit(f'Port {port} is unavailable: {exc}')
PYCODE
cleanup() { kill "${api_pid:-}" "${web_pid:-}" 2>/dev/null || true; wait 2>/dev/null || true; }
trap cleanup EXIT INT TERM
RTL_FRONTEND_PORT="$FRONTEND_PORT" "$PYTHON" -m uvicorn api.main:app --host 127.0.0.1 --port "$API_PORT" & api_pid=$!
for _ in {1..60}; do
  if curl -fsS "http://127.0.0.1:$API_PORT/api/health" >/dev/null 2>&1; then break; fi
  if ! kill -0 "$api_pid" 2>/dev/null; then echo 'API failed to start; check its output and port.' >&2; exit 1; fi
  sleep 1
done
curl -fsS "http://127.0.0.1:$API_PORT/api/health" >/dev/null || { echo 'API readiness timed out.' >&2; exit 1; }
(cd frontend && NEXT_PUBLIC_API_PORT="$API_PORT" npm run dev -- --hostname 127.0.0.1 --port "$FRONTEND_PORT") & web_pid=$!
for _ in {1..120}; do
  if curl -fsS "http://127.0.0.1:$FRONTEND_PORT" >/dev/null 2>&1; then break; fi
  if ! kill -0 "$web_pid" 2>/dev/null; then echo 'Frontend failed to start; check its output and port.' >&2; exit 1; fi
  sleep 1
done
curl -fsS "http://127.0.0.1:$FRONTEND_PORT" >/dev/null || { echo 'Frontend readiness timed out.' >&2; exit 1; }
echo "Ready: http://127.0.0.1:$FRONTEND_PORT (API :$API_PORT)"
while kill -0 "$api_pid" 2>/dev/null && kill -0 "$web_pid" 2>/dev/null; do sleep 2; done
echo 'A service stopped; shutting down.' >&2; exit 1

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${HUB_PORT:-3090}"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Fehler: Python 3.9+ wird benoetigt (z. B. sudo apt install python3)."
  exit 1
fi

python3 -c 'import sys; assert sys.version_info >= (3, 9)' || {
  echo "Fehler: Python 3.9 oder neuer wird benoetigt."
  exit 1
}

echo "Starte Kallubi AI Hub v1.1.0 auf http://127.0.0.1:${PORT} ..."
(sleep 1.2 && command -v xdg-open >/dev/null 2>&1 && xdg-open "http://127.0.0.1:${PORT}" >/dev/null 2>&1 || true) &
exec python3 hub_server.py

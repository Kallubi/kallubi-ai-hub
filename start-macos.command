#!/usr/bin/env bash
set -uo pipefail
cd "$(dirname "$0")" || exit 1
PORT="${HUB_PORT:-3090}"

PY=""
for cand in /opt/homebrew/bin/python3 /usr/local/bin/python3 python3; do
  if command -v "$cand" >/dev/null 2>&1 && "$cand" -c 'import sys; assert sys.version_info >= (3, 9)' >/dev/null 2>&1; then
    PY="$cand"
    break
  fi
done

if [ -z "$PY" ]; then
  echo ""
  echo "[Kallubi AI Hub] Python 3.9+ wurde nicht gefunden."
  echo "[Kallubi AI Hub] Python 3.9+ was not found."
  echo ""
  echo "DE: Bitte Python installieren: https://www.python.org/downloads/macos/ oder im Terminal: brew install python"
  echo "EN: Please install Python: https://www.python.org/downloads/macos/ or in Terminal: brew install python"
  echo ""
  read -r -p "Enter druecken zum Beenden... / Press Enter to close..."
  exit 1
fi

echo "Starte Kallubi AI Hub v1.0.0 auf http://127.0.0.1:${PORT} ..."
echo "Starting Kallubi AI Hub v1.0.0 on http://127.0.0.1:${PORT} ..."
(sleep 2 && open "http://127.0.0.1:${PORT}" >/dev/null 2>&1 || true) &
"$PY" hub_server.py
RC=$?
if [ "$RC" -ne 0 ]; then
  echo ""
  echo "[Kallubi AI Hub] Server mit Fehler beendet (Code $RC). Siehe Meldung oben, z.B. Port ${PORT} belegt?"
  echo "[Kallubi AI Hub] Server exited with error (code $RC). See message above, e.g. port ${PORT} in use?"
  read -r -p "Enter druecken zum Beenden... / Press Enter to close..."
fi
exit "$RC"

#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
#  start.sh — quick local start without Docker (Linux / macOS)
#
#  Requirements:
#    • Python 3.9+  (pip install -r requirements.txt)
#    • tor          (apt install tor  OR  brew install tor)
# ─────────────────────────────────────────────────────────────────────────────
set -e

ROOT="$(cd "$(dirname "$0")" && pwd)"

# ── Python deps ───────────────────────────────────────────────────────────────
echo "[*] Installing Python dependencies..."
pip install -q -r "$ROOT/requirements.txt"

# ── Secret key ────────────────────────────────────────────────────────────────
if [ -z "$SECRET_KEY" ]; then
  export SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
  echo "[!] No SECRET_KEY set — using a random one (set it in .env for persistence)"
fi

# ── Data directory ────────────────────────────────────────────────────────────
mkdir -p "$ROOT/data"

# ── Start Flask app in background ─────────────────────────────────────────────
echo "[*] Starting Flask app on 127.0.0.1:5000..."
python3 "$ROOT/app.py" &
APP_PID=$!

# ── Generate Tor config with absolute paths ───────────────────────────────────
TOR_DATA="$ROOT/tor_data"
mkdir -p "$TOR_DATA/hidden_service"
chmod 700 "$TOR_DATA" "$TOR_DATA/hidden_service"

TORRC="$TOR_DATA/torrc"
cat > "$TORRC" <<EOF
SocksPort 0
Log notice stdout
DataDirectory $TOR_DATA
HiddenServiceDir $TOR_DATA/hidden_service
HiddenServicePort 80 127.0.0.1:5000
HiddenServiceVersion 3
EOF

# ── Start Tor ──────────────────────────────────────────────────────────────────
echo "[*] Starting Tor hidden service..."
echo "[*] Waiting for .onion address..."
tor -f "$TORRC" &
TOR_PID=$!

# Wait for hostname file to appear
for i in $(seq 1 30); do
  if [ -f "$TOR_DATA/hidden_service/hostname" ]; then
    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "  Your .onion address:"
    echo "  http://$(cat "$TOR_DATA/hidden_service/hostname")"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    break
  fi
  sleep 2
done

# Keep running until Ctrl+C
trap "kill $APP_PID $TOR_PID 2>/dev/null; echo 'Stopped.'" INT TERM
wait $TOR_PID

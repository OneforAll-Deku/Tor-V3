#!/bin/sh
set -e

# Fix permissions on the hidden service directory after volume mount
mkdir -p /var/lib/tor/hidden_service
chown -R tor:tor /var/lib/tor
chmod 700 /var/lib/tor/hidden_service

echo "[tor] Starting Tor hidden service..."
exec su-exec tor tor -f /etc/tor/torrc

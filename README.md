# TorV3 — Anonymous File Sharing over Tor

Anonymous file sharing hosted as a Tor v3 hidden service. No accounts, no
IP logs, no tracking. Files auto-expire. Optional password protection and
burn-after-read.

![TorV3 Screenshot](public/screenshot.png)

---

## Features

- Anonymous uploads — no account, no email, no IP logging
- Generates a short `.onion` URL per file
- **Password protection** — optional per-file password
- **Burn after read** — file deleted after the first download
- **Auto-expiry** — 1 hour / 24 hours / 7 days / 30 days
- Upload progress bar (degrades gracefully without JS)
- Dark UI optimised for Tor Browser
- Tor v3 hidden service (56-character `.onion` address)
- Runs entirely inside Docker — no clearnet exposure

---

## Quick Start (Docker — recommended)

### Prerequisites
- [Docker](https://docs.docker.com/get-docker/) + Docker Compose

### Steps

```bash
# 1. Clone the repo
git clone <your-repo-url>
cd onion-drop

# 2. Set your config
cp .env.example .env
nano .env          # set SECRET_KEY to a long random string!

# 3. Build and start
docker compose up -d

# 4. Get your .onion address (wait ~30s for Tor to bootstrap)
docker compose logs tor
# Look for a line like:
#   [notice] Bootstrapped 100% (done): Done
# Then:
docker compose exec tor cat /var/lib/tor/hidden_service/hostname
```

Open the `.onion` address in **Tor Browser** — done!

---

## Manual Start (Linux / macOS — no Docker)

### Prerequisites
- Python 3.9+
- `tor` (`apt install tor` or `brew install tor`)

```bash
chmod +x start.sh
./start.sh
```

Your `.onion` address will print automatically once Tor bootstraps.

---

## Manual Start (Windows — no Docker)

### Prerequisites
1. [Python 3.9+](https://python.org/downloads)
2. [Tor Expert Bundle](https://www.torproject.org/download/tor/) — extract
   and add `tor.exe` to `PATH`

```bat
start.bat
```

Two windows open: one for the app, one for Tor. Once Tor shows
`Bootstrapped 100%`, read your address from:
```
tor_data\hidden_service\hostname
```

---

## Configuration (`.env`)

| Variable        | Default      | Description                          |
|-----------------|--------------|--------------------------------------|
| `SECRET_KEY`    | *(required)* | Random string, keeps sessions secure |
| `MAX_FILE_MB`   | `100`        | Maximum upload size in MB            |
| `EXPIRY_HOURS`  | `168`        | Default expiry (7 days)              |
| `SITE_NAME`     | `TorV3`  | Name shown in the browser            |
| `ONION_ADDRESS` | *(optional)* | Your `.onion` URL (shown on success) |

Generate a secret key:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

---

## Architecture

```
┌──────────────┐        ┌─────────────────────────────┐
│  Tor Network │◄──────►│  Tor Container (tor daemon) │
└──────────────┘        │  172.20.0.3                 │
                        │  HiddenServicePort 80        │
                        └──────────────┬──────────────┘
                                       │ forwards to
                        ┌──────────────▼──────────────┐
                        │  App Container (Flask/gunicorn)│
                        │  172.20.0.2:5000            │
                        │  /app/data  (volume)        │
                        └─────────────────────────────┘
```

- The app container is **never exposed to the host network** — only the Tor
  container can reach it.
- Files are stored in a Docker volume (`app_data`).
- The Tor private key lives in `tor_data` — **back this up** if you want to
  keep your `.onion` address.

---

## Keeping your `.onion` address

The private key is stored in the `tor_data` Docker volume. Back it up:

```bash
# Backup
docker run --rm -v onion-ahre_tor_data:/data -v $(pwd):/out alpine \
  tar czf /out/tor_backup.tar.gz -C /data .

# Restore
docker run --rm -v onion-ahre_tor_data:/data -v $(pwd):/out alpine \
  tar xzf /out/tor_backup.tar.gz -C /data
```

---

## Updating

```bash
git pull
docker compose build
docker compose up -d
```

---

## Security Notes

- Always set a strong `SECRET_KEY` — never leave the default.
- The `.onion` private key (`hs_ed25519_secret_key`) is as sensitive as a
  password — protect it and the `tor_data` volume.
- For a public deployment, consider setting `MAX_FILE_MB` and disk quotas.
- The app disables Werkzeug access logs so no URLs or request paths are
  printed (no file IDs leak into logs).
- All files are served over HTTPS automatically via Tor's end-to-end
  encryption — no TLS certificate needed.

---

## License

MIT

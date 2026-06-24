# TorV3 — Developer Guide

Complete setup, architecture, and contribution reference for developers.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Architecture](#2-architecture)
3. [Prerequisites](#3-prerequisites)
4. [Quick Start (Docker)](#4-quick-start-docker)
5. [Local Development (No Docker)](#5-local-development-no-docker)
6. [Project Structure](#6-project-structure)
7. [Configuration Reference](#7-configuration-reference)
8. [Routes & API](#8-routes--api)
9. [File Storage Format](#9-file-storage-format)
10. [Tor Hidden Service Setup](#10-tor-hidden-service-setup)
11. [Deployment (Production VPS)](#11-deployment-production-vps)
12. [Common Tasks](#12-common-tasks)
13. [Troubleshooting](#13-troubleshooting)

---

## 1. Project Overview

TorV3 is a self-hosted anonymous file sharing service that runs exclusively as a
Tor v3 hidden service (`.onion`). Files are shared via unique short URLs. No
accounts, no IP logging, no clearnet exposure.

**Tech stack:**
- **Backend** — Python 3.11 + Flask + Gunicorn
- **Password hashing** — bcrypt
- **Frontend** — Vanilla HTML/CSS/JS (no frameworks, works without JS)
- **Anonymity** — Tor v3 hidden service via `tor` daemon
- **Deployment** — Docker Compose (two containers: `app` + `tor`)

---

## 2. Architecture

```
  Internet (Tor Network)
         │
         ▼
┌─────────────────────┐        Docker bridge: onion_net (172.20.0.0/24)
│   Tor Container     │  ──────────────────────────────────────────────
│   172.20.0.3        │                                                 │
│   tor daemon        │──► HiddenServicePort 80 ──► 172.20.0.2:5000   │
│   (Alpine Linux)    │                                                 │
└─────────────────────┘        ┌─────────────────────────────────────┐ │
                               │   App Container  172.20.0.2         │ │
                               │   Gunicorn 0.0.0.0:5000             │ │
                               │   Flask app (app.py)                │ │
                               │   /app/data  ◄── Docker volume      │ │
                               └─────────────────────────────────────┘ │
                                                                        │
  ─────────────────────────────────────────────────────────────────────
  Host machine (your PC / VPS)
  Port 5000 exposed to localhost only (for local testing)
```

**Key design decisions:**
- The app container is NOT reachable from the internet — only through Tor.
- Fixed IPs on the Docker bridge (`172.20.0.2` app, `172.20.0.3` tor) so
  `HiddenServicePort` can use a static IP (Tor doesn't resolve hostnames there).
- The Tor private key lives in a named Docker volume (`tor_data`) so your
  `.onion` address survives container restarts and rebuilds.

---

## 3. Prerequisites

### For Docker deployment (recommended)

| Tool | Min version | Install |
|---|---|---|
| Docker | 20+ | https://docs.docker.com/get-docker/ |
| Docker Compose | v2 | bundled with Docker Desktop |

### For local development (no Docker)

| Tool | Min version | Install |
|---|---|---|
| Python | 3.9+ | https://python.org/downloads |
| pip | any | bundled with Python |
| tor | 0.4.x+ | `apt install tor` / `brew install tor` / Tor Expert Bundle on Windows |

---

## 4. Quick Start (Docker)

```bash
# 1. Clone
git clone https://github.com/yourname/torv3
cd torv3

# 2. Configure
cp .env.example .env
# Open .env and set SECRET_KEY — generate one with:
python3 -c "import secrets; print(secrets.token_hex(32))"

# 3. Build & start
docker compose up -d

# 4. Wait ~30s for Tor to bootstrap, then get your .onion address
docker compose exec tor cat /var/lib/tor/hidden_service/hostname

# 5. Add it to .env as ONION_ADDRESS=<the address>
#    Then restart the app so share links use the onion URL:
docker compose restart app
```

Open the `.onion` address in **Tor Browser**. Done.

---

## 5. Local Development (No Docker)

### Windows

```bat
REM Install dependencies
pip install -r requirements.txt

REM Set env vars
set SECRET_KEY=dev_only_not_for_production
set DATA_DIR=data
set SITE_NAME=TorV3

REM Start Flask
python app.py
REM → http://127.0.0.1:5000
```

To also run Tor locally, use `start.bat` which auto-generates the torrc and
opens two console windows (one for Flask, one for Tor).

### Linux / macOS

```bash
pip install -r requirements.txt
export SECRET_KEY=dev_only
export DATA_DIR=data
python3 app.py
```

Or run the full stack (Flask + Tor) with one command:

```bash
chmod +x start.sh
./start.sh
```

### Hot-reload during development

Flask's built-in reloader only activates when `debug=True`. Change the last
line of `app.py` temporarily:

```python
# app.py — bottom
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)  # dev only
```

**Never run debug=True in production.**

---

## 6. Project Structure

```
torv3/
│
├── app.py                  # Flask application (all server logic)
├── requirements.txt        # Python dependencies
│
├── templates/
│   ├── base.html           # Shared layout (header, footer, flash messages)
│   ├── landing.html        # Landing page (/, hero + features + how-to)
│   ├── index.html          # Upload form (/upload GET)
│   ├── uploaded.html       # Post-upload success + share link
│   ├── download.html       # File info + download button (/<fid> GET)
│   └── error.html          # 404 / 413 / 500 error page
│
├── static/
│   └── style.css           # All CSS (dark theme + landing animations)
│
├── tor/
│   ├── Dockerfile          # Alpine + tor + su-exec
│   ├── torrc               # Tor config (Docker IPs, HiddenServicePort)
│   └── entrypoint.sh       # Fixes volume permissions, drops to tor user
│
├── Dockerfile              # App image (python:3.11-slim + gunicorn)
├── docker-compose.yml      # Two services: app + tor, fixed Docker subnet
├── .env.example            # Config template (copy to .env)
├── .env                    # Your actual config — never commit this
├── .gitignore
├── .dockerignore
│
├── start.sh                # One-shot start script (Linux/macOS, no Docker)
├── start.bat               # One-shot start script (Windows, no Docker)
│
├── data/                   # Runtime: uploaded files + metadata JSON
│                           # (created automatically, gitignored)
└── tor_data/               # Runtime: Tor keys + hidden_service/hostname
                            # (local-only, gitignored; Docker uses a volume)
```

---

## 7. Configuration Reference

All config is via environment variables. In Docker, set them in `.env`.

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | **(required)** | Flask session key. Use `secrets.token_hex(32)`. |
| `MAX_FILE_MB` | `100` | Upload size limit in megabytes. |
| `EXPIRY_HOURS` | `168` | Maximum expiry users can choose (7 days). |
| `SITE_NAME` | `TorV3` | Name shown in the browser tab and header. |
| `ONION_ADDRESS` | *(empty)* | Your `.onion` hostname. Set this after first run so share links use it. |
| `DATA_DIR` | `data` | Path where uploaded files and metadata are stored. |

**Generate SECRET_KEY:**
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

---

## 8. Routes & API

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Landing page |
| `GET` | `/upload` | Upload form |
| `POST` | `/upload` | Process file upload |
| `GET` | `/<fid>` | File info + download button (or password form) |
| `POST` | `/<fid>` | Validate password (if set) and serve file |

### POST /upload

**Content-Type:** `multipart/form-data`

| Field | Type | Required | Description |
|---|---|---|---|
| `file` | file | yes | The file to upload |
| `expiry` | string | no | One of `"1"`, `"24"`, `"168"`, `"720"` (hours) |
| `password` | string | no | Password to protect the file |
| `burn` | string | no | Set to `"1"` to enable burn-after-read |

**Response:** HTML page (`uploaded.html`) with the share URL.

### POST /<fid>

**Content-Type:** `application/x-www-form-urlencoded`

| Field | Type | Required |
|---|---|---|
| `password` | string | Only if the file is password-protected |

**Response:**
- `200` + file as attachment (download starts)
- `200` + HTML error page if password is wrong
- `404` + HTML if file not found or expired

---

## 9. File Storage Format

Each upload creates two files in `DATA_DIR`:

```
data/
  <fid>           ← raw file bytes (no extension, random name)
  <fid>.json      ← metadata
```

**Metadata JSON schema:**

```json
{
  "name":         "original_filename.pdf",
  "size":         1048576,
  "uploaded_at":  1719000000.0,
  "expires_at":   1719604800.0,
  "expiry_label": "7 days",
  "pw_hash":      "$2b$12$...",
  "burn":         false
}
```

| Field | Type | Notes |
|---|---|---|
| `name` | string | `secure_filename()`-sanitised original name |
| `size` | int | bytes |
| `uploaded_at` | float | Unix timestamp |
| `expires_at` | float | Unix timestamp — cleanup thread deletes after this |
| `expiry_label` | string | Human-readable label shown on download page |
| `pw_hash` | string\|null | bcrypt hash, or `null` if no password set |
| `burn` | bool | If `true`, file and metadata are deleted after first download |

**File ID format:** `secrets.token_urlsafe(8)` — 8-byte URL-safe base64,
e.g. `F0YX6uwou7g`. Characters: `[A-Za-z0-9_-]`.

**Cleanup:** A daemon thread (`_cleanup_loop`) runs every hour and deletes
files whose `expires_at` has passed.

---

## 10. Tor Hidden Service Setup

### How it works

The `tor` container runs the `tor` daemon with this config (`tor/torrc`):

```
SocksPort 0
Log notice stdout
DataDirectory /var/lib/tor

HiddenServiceDir /var/lib/tor/hidden_service
HiddenServicePort 80 172.20.0.2:5000
HiddenServiceVersion 3
```

`HiddenServicePort 80 172.20.0.2:5000` means: incoming Tor traffic on port
80 of your `.onion` address is forwarded to the Flask app at `172.20.0.2:5000`
on the Docker bridge.

### Getting your .onion address

After first start, Tor generates a keypair and writes the address to:
```
/var/lib/tor/hidden_service/hostname   (inside the container)
```

Read it:
```bash
docker compose exec tor cat /var/lib/tor/hidden_service/hostname
```

### Backing up your .onion private key

Your `.onion` address is derived from the private key in:
```
/var/lib/tor/hidden_service/hs_ed25519_secret_key
```

**If you lose this file, you lose your .onion address permanently.**

Backup:
```bash
docker run --rm \
  -v torv3_tor_data:/data \
  -v $(pwd):/out \
  alpine tar czf /out/tor_key_backup.tar.gz -C /data hidden_service

# Keep tor_key_backup.tar.gz somewhere safe (encrypted storage recommended)
```

Restore:
```bash
docker run --rm \
  -v torv3_tor_data:/data \
  -v $(pwd):/out \
  alpine tar xzf /out/tor_key_backup.tar.gz -C /data
docker compose restart tor
```

### Using a custom .onion address (Vanity)

Generate a vanity address offline with
[mkp224o](https://github.com/cathugger/mkp224o), then place the generated
`hs_ed25519_secret_key`, `hs_ed25519_public_key`, and `hostname` files into
the `tor_data` volume before first start.

---

## 11. Deployment (Production VPS)

### Recommended specs

- Any Linux VPS: Ubuntu 22.04, 1 vCPU, 1 GB RAM, 20 GB SSD
- Cost: ~$4–6/month (DigitalOcean, Linode, Vultr, Hetzner)

### Steps

```bash
# 1. SSH into your server
ssh root@YOUR_SERVER_IP

# 2. Install Docker
curl -fsSL https://get.docker.com | sh

# 3. Upload project (from your local machine)
scp -r ./torv3 root@YOUR_SERVER_IP:/opt/torv3
# OR: git clone if you pushed to GitHub

# 4. Configure
cd /opt/torv3
cp .env.example .env
nano .env   # Set SECRET_KEY, SITE_NAME

# 5. Start
docker compose up -d

# 6. Get .onion address (after ~30s)
docker compose exec tor cat /var/lib/tor/hidden_service/hostname

# 7. Add to .env, restart app
echo "ONION_ADDRESS=<address>.onion" >> .env
docker compose restart app

# 8. Enable auto-start on reboot (Docker does this automatically
#    when restart: unless-stopped is set in docker-compose.yml)
systemctl enable docker
```

### Firewall (optional hardening)

```bash
# Block all inbound except SSH — the .onion doesn't need open ports
ufw default deny incoming
ufw allow ssh
ufw enable
```

---

## 12. Common Tasks

### Update after code changes

```bash
docker compose build app
docker compose up -d --no-deps app
```

### View live logs

```bash
docker compose logs -f          # both containers
docker compose logs -f app      # app only
docker compose logs -f tor      # tor only
```

### Stop everything

```bash
docker compose down
```

### Wipe all uploaded files

```bash
docker volume rm torv3_app_data
docker compose up -d
```

### Check container health

```bash
docker compose ps
```

### Run a one-off Python command inside the app container

```bash
docker compose exec app python3 -c "import app; print(app.SITE_NAME)"
```

### Manually delete a specific file

```bash
# Find the fid from the share URL, e.g. F0YX6uwou7g
docker compose exec app sh -c "rm /app/data/F0YX6uwou7g /app/data/F0YX6uwou7g.json"
```

### Change the max upload size

Edit `.env`:
```
MAX_FILE_MB=500
```
Then restart:
```bash
docker compose restart app
```

---

## 13. Troubleshooting

### Share links show `127.0.0.1:5000/...` instead of `.onion`

`ONION_ADDRESS` is not set in `.env`. Fix:
```bash
# Get your address
docker compose exec tor cat /var/lib/tor/hidden_service/hostname
# Add to .env
echo "ONION_ADDRESS=<address>" >> .env
docker compose restart app
```

### Port 5000 already in use

Something else is bound to 5000 on your machine. Either kill it:
```bash
# Linux/macOS
lsof -i :5000 | awk 'NR>1 {print $2}' | xargs kill
# Windows
netstat -ano | findstr :5000    # find PID
taskkill /PID <PID> /F
```
Or change the host port in `docker-compose.yml`:
```yaml
ports:
  - "127.0.0.1:5001:5000"   # now at localhost:5001
```

### Tor takes too long to bootstrap

Normal bootstrap is 20–60 seconds. If it hangs past 3 minutes:
```bash
docker compose logs tor    # look for error lines
docker compose restart tor
```
On some VPS providers, UDP is blocked which can slow Tor. Try adding to
`tor/torrc`:
```
UseBridges 0
```

### File upload fails with 413

The file exceeds `MAX_FILE_MB`. Increase it in `.env` and rebuild:
```bash
# .env
MAX_FILE_MB=500
docker compose restart app
```

### `bcrypt` import error on Windows (local dev)

Make sure you installed deps with the **same** Python that runs the app:
```bat
where python
python -m pip install -r requirements.txt
python app.py
```

### Docker says "network already exists"

```bash
docker compose down
docker network prune
docker compose up -d
```

### Permission denied on tor_data volume

The entrypoint script (`tor/entrypoint.sh`) fixes permissions on start. If
it fails, run:
```bash
docker compose exec --user root tor sh -c "chown -R tor:tor /var/lib/tor && chmod 700 /var/lib/tor/hidden_service"
docker compose restart tor
```

---

## Security Checklist for Production

- [ ] `SECRET_KEY` is a 32+ byte random hex string
- [ ] `.env` is **not** committed to git (it's in `.gitignore`)
- [ ] `tor_key_backup.tar.gz` is stored encrypted, off-server
- [ ] `debug=False` in `app.py` (it is by default)
- [ ] App container NOT exposed to the internet (no `0.0.0.0` in `ports`)
- [ ] Server firewall blocks all ports except SSH
- [ ] Docker and OS packages are up to date
- [ ] `MAX_FILE_MB` and disk quota set appropriately

---

## Adding New Features

**Adding a new route:**
1. Add the route function in `app.py`
2. Create a template in `templates/`
3. Add any new CSS classes to `static/style.css`
4. Rebuild: `docker compose build app && docker compose up -d --no-deps app`

**Adding a new expiry option:**

In `app.py`, edit `EXPIRY_OPTIONS`:
```python
EXPIRY_OPTIONS = {
    "1":    ("1 hour",   1),
    "24":   ("24 hours", 24),
    "168":  ("7 days",   168),
    "720":  ("30 days",  720),
    "2160": ("90 days",  2160),   # ← add this
}
```

**Changing the theme colour:**

In `static/style.css`, update the CSS variables:
```css
:root {
  --accent:   #7c3aed;   /* purple → change to any hex */
  --accent-h: #6d28d9;   /* slightly darker for hover */
}
```

---

*Built with Flask · Tor · Docker · Zero tracking*

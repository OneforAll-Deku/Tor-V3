import io
import json
import logging
import os
import secrets
import threading
import time
from pathlib import Path

import bcrypt
from flask import (Flask, abort, flash, redirect,
                   render_template, request, send_file, url_for)
from werkzeug.utils import secure_filename

# ── Configuration ────────────────────────────────────────────────────────────

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", secrets.token_hex(32))

DATA_DIR = Path(os.environ.get("DATA_DIR", "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_MB = int(os.environ.get("MAX_FILE_MB", "100"))
DEFAULT_EXPIRY_H = int(os.environ.get("EXPIRY_HOURS", "168"))  # 7 days
SITE_NAME = os.environ.get("SITE_NAME", "TorV3")
ONION_ADDRESS = os.environ.get("ONION_ADDRESS", "")

app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_MB * 1024 * 1024

# Disable Flask's default request logging so no IPs appear in logs
log = logging.getLogger("werkzeug")
log.setLevel(logging.ERROR)

EXPIRY_OPTIONS = {
    "1": ("1 hour", 1),
    "24": ("24 hours", 24),
    "168": ("7 days", 168),
    "720": ("30 days", 720),
}

# ── Helpers ───────────────────────────────────────────────────────────────────


def fpath(fid: str) -> Path:
    return DATA_DIR / fid


def mpath(fid: str) -> Path:
    return DATA_DIR / f"{fid}.json"


def load_meta(fid: str):
    p = mpath(fid)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def save_meta(fid: str, meta: dict) -> None:
    mpath(fid).write_text(json.dumps(meta), encoding="utf-8")


def purge(fid: str) -> None:
    for p in (fpath(fid), mpath(fid)):
        try:
            p.unlink(missing_ok=True)
        except Exception:
            pass


def human_size(n: int) -> str:
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"


def valid_fid(fid: str) -> bool:
    return 4 <= len(fid) <= 32 and fid.replace("-", "").replace("_", "").isalnum()


# ── Background cleanup ────────────────────────────────────────────────────────


def _cleanup_loop():
    while True:
        now = time.time()
        for mp in list(DATA_DIR.glob("*.json")):
            try:
                meta = json.loads(mp.read_text(encoding="utf-8"))
                if meta.get("expires_at", 0) < now:
                    purge(mp.stem)
            except Exception:
                pass
        time.sleep(3600)


threading.Thread(target=_cleanup_loop, daemon=True).start()

# ── Routes ────────────────────────────────────────────────────────────────────


@app.route("/")
def index():
    return render_template(
        "landing.html",
        expiry_options=EXPIRY_OPTIONS,
        default_expiry=str(DEFAULT_EXPIRY_H),
        max_mb=MAX_FILE_MB,
        site_name=SITE_NAME,
    )


@app.route("/upload", methods=["GET", "POST"])
def upload():
    if request.method == "GET":
        return render_template(
            "index.html",
            max_mb=MAX_FILE_MB,
            expiry_options=EXPIRY_OPTIONS,
            default_expiry=str(DEFAULT_EXPIRY_H),
            site_name=SITE_NAME,
        )

    f = request.files.get("file")
    if not f or f.filename == "":
        flash("Please select a file to upload.")
        return redirect(url_for("upload"))

    original_name = secure_filename(f.filename) or "file"
    fid = secrets.token_urlsafe(8)

    # Password
    pw = request.form.get("password", "").strip()
    pw_hash = bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode() if pw else None

    # Expiry
    expiry_key = request.form.get("expiry", str(DEFAULT_EXPIRY_H))
    _, expiry_h = EXPIRY_OPTIONS.get(expiry_key, ("7 days", DEFAULT_EXPIRY_H))
    expiry_label = EXPIRY_OPTIONS.get(expiry_key, ("7 days", DEFAULT_EXPIRY_H))[0]
    expires_at = time.time() + expiry_h * 3600

    # Burn after read
    burn = "burn" in request.form

    # Save file
    fp = fpath(fid)
    f.save(str(fp))
    size = fp.stat().st_size

    save_meta(fid, {
        "name": original_name,
        "size": size,
        "uploaded_at": time.time(),
        "expires_at": expires_at,
        "expiry_label": expiry_label,
        "pw_hash": pw_hash,
        "burn": burn,
    })

    if ONION_ADDRESS:
        share_url = f"http://{ONION_ADDRESS}" + url_for("file_page", fid=fid)
    else:
        share_url = request.host_url.rstrip("/") + url_for("file_page", fid=fid)
    return render_template(
        "uploaded.html",
        fid=fid,
        name=original_name,
        size=human_size(size),
        share_url=share_url,
        expiry_label=expiry_label,
        burn=burn,
        onion=ONION_ADDRESS,
        site_name=SITE_NAME,
    )


@app.route("/<fid>", methods=["GET", "POST"])
def file_page(fid):
    if not valid_fid(fid):
        abort(404)

    meta = load_meta(fid)
    if not meta or meta.get("expires_at", 0) < time.time():
        if meta:
            purge(fid)
        abort(404)

    pw_required = bool(meta.get("pw_hash"))
    error = None

    if request.method == "POST":
        # Validate password if needed
        if pw_required:
            pw = request.form.get("password", "").encode()
            if not bcrypt.checkpw(pw, meta["pw_hash"].encode()):
                error = "Incorrect password."
                return render_template(
                    "download.html",
                    meta=meta,
                    fid=fid,
                    pw_required=True,
                    error=error,
                    human_size=human_size,
                    site_name=SITE_NAME,
                )

        # Serve the file
        file_path = fpath(fid)
        download_name = meta["name"]

        if meta.get("burn"):
            # Open file before deleting so streaming works cross-platform
            import platform
            if platform.system() == "Windows":  # read fully into memory first
                data = file_path.read_bytes()
                purge(fid)
                return send_file(
                    io.BytesIO(data),
                    as_attachment=True,
                    download_name=download_name,
                )
            else:  # Linux/macOS (Docker): open fd, then unlink — inode persists
                file_obj = open(str(file_path), "rb")
                purge(fid)
                return send_file(
                    file_obj,
                    as_attachment=True,
                    download_name=download_name,
                )

        return send_file(str(file_path), as_attachment=True, download_name=download_name)

    return render_template(
        "download.html",
        meta=meta,
        fid=fid,
        pw_required=pw_required,
        error=error,
        human_size=human_size,
        site_name=SITE_NAME,
    )


# ── Error handlers ────────────────────────────────────────────────────────────


@app.errorhandler(404)
def not_found(_):
    return render_template(
        "error.html",
        code=404,
        message="File not found or has expired.",
        site_name=SITE_NAME,
    ), 404


@app.errorhandler(413)
def too_large(_):
    return render_template(
        "error.html",
        code=413,
        message=f"File too large. Maximum allowed size is {MAX_FILE_MB} MB.",
        site_name=SITE_NAME,
    ), 413


@app.errorhandler(500)
def server_error(_):
    return render_template(
        "error.html",
        code=500,
        message="Something went wrong on our end.",
        site_name=SITE_NAME,
    ), 500


# ── Security headers ──────────────────────────────────────────────────────────


@app.after_request
def set_security_headers(resp):
    resp.headers.update({
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": (
            "default-src 'self'; style-src 'self' 'unsafe-inline';"
            " script-src 'self' 'unsafe-inline' 'unsafe-eval'"
        ),
        "Permissions-Policy": "geolocation=(), camera=(), microphone=()",
    })
    return resp


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    app.run(host="127.0.0.1", port=port, debug=False)

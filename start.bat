@echo off
REM ─────────────────────────────────────────────────────────────────────────────
REM  start.bat — Quick local start without Docker (Windows)
REM
REM  Requirements:
REM    1. Python 3.9+   https://python.org/downloads
REM    2. Tor for Windows  https://www.torproject.org/download/tor/
REM       (Extract tor.exe somewhere and add it to PATH, or set TOR_PATH below)
REM ─────────────────────────────────────────────────────────────────────────────

setlocal enabledelayedexpansion

REM ── Configure paths ──────────────────────────────────────────────────────────
set ROOT=%~dp0
set TOR_PATH=tor
REM If tor.exe is not on PATH, set the full path:
REM set TOR_PATH=C:\Tools\Tor\tor.exe

REM ── Install Python deps ───────────────────────────────────────────────────────
echo [*] Installing Python dependencies...
pip install -q -r "%ROOT%requirements.txt"
if errorlevel 1 (
    echo [!] pip install failed. Make sure Python and pip are installed.
    pause & exit /b 1
)

REM ── Create directories ────────────────────────────────────────────────────────
if not exist "%ROOT%data"                    mkdir "%ROOT%data"
if not exist "%ROOT%tor_data"               mkdir "%ROOT%tor_data"
if not exist "%ROOT%tor_data\hidden_service" mkdir "%ROOT%tor_data\hidden_service"

REM ── Write torrc ───────────────────────────────────────────────────────────────
set TORRC=%ROOT%tor_data\torrc
(
echo SocksPort 0
echo Log notice stdout
echo DataDirectory %ROOT%tor_data
echo HiddenServiceDir %ROOT%tor_data\hidden_service
echo HiddenServicePort 80 127.0.0.1:5000
echo HiddenServiceVersion 3
) > "%TORRC%"

REM ── Start Flask in a new window ───────────────────────────────────────────────
echo [*] Starting Flask app on 127.0.0.1:5000...
start "TorV3 - App" cmd /k "python "%ROOT%app.py""

REM ── Start Tor ─────────────────────────────────────────────────────────────────
echo [*] Starting Tor hidden service...
echo [*] Your .onion address will appear in the Tor window once it bootstraps.
echo [*] Check: %ROOT%tor_data\hidden_service\hostname

start "TorV3 - Tor" cmd /k "%TOR_PATH% -f "%TORRC%""

echo.
echo Both services started in separate windows.
echo Once Tor bootstraps (100%%), open:
echo   %ROOT%tor_data\hidden_service\hostname
echo to find your .onion address.
echo.
pause

#!/usr/bin/env python3
"""Create an authenticated temporary Cloudflare quick tunnel to llama-server."""
from __future__ import annotations

import json
import os
import re
import secrets
import signal
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

KEY_FILE = Path("/content/qwen4-api.key")
TUNNEL_PID_FILE = Path("/content/qwen4-tunnel.pid")
TUNNEL_LOG = Path("/content/qwen4-tunnel.log")
INFO_FILE = Path("/content/qwen4-tunnel.json")
BIN = Path("/content/cloudflared")
PORT = int(os.environ.get("PORT", "8000"))


def ensure_key():
    if KEY_FILE.exists() and KEY_FILE.stat().st_size > 0:
        return KEY_FILE.read_text().strip()
    key = "sk-qwen4-" + secrets.token_hex(18)
    fd = os.open(KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as f:
        f.write(key)
    os.chmod(KEY_FILE, 0o600)
    return key


def ensure_binary():
    if BIN.exists() and os.access(BIN, os.X_OK):
        return
    url = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64"
    tmp = BIN.with_suffix(".tmp")
    subprocess.run(["curl", "-fL", "--retry", "3", "--connect-timeout", "15", "--max-time", "180", url, "-o", str(tmp)], check=True)
    os.chmod(tmp, 0o755)
    tmp.replace(BIN)


def stop_old():
    if not TUNNEL_PID_FILE.exists():
        return
    try:
        pid = int(TUNNEL_PID_FILE.read_text().strip())
        os.killpg(pid, signal.SIGTERM)
        time.sleep(1)
    except Exception:
        pass
    TUNNEL_PID_FILE.unlink(missing_ok=True)


def main():
    if os.environ.get("ACTION", "tunnel") == "key":
        ensure_key()
        print(json.dumps({"api_key_file": str(KEY_FILE), "bytes": KEY_FILE.stat().st_size}), flush=True)
        return
    ensure_binary()
    ensure_key()
    stop_old()
    with TUNNEL_LOG.open("w", encoding="utf-8") as log:
        proc = subprocess.Popen(
            [str(BIN), "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{PORT}"],
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    TUNNEL_PID_FILE.write_text(str(proc.pid))
    url = ""
    deadline = time.time() + 120
    while time.time() < deadline:
        text = TUNNEL_LOG.read_text(encoding="utf-8", errors="replace")
        match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", text)
        if match:
            url = match.group(0)
            break
        if proc.poll() is not None:
            raise RuntimeError(f"cloudflared exited rc={proc.returncode}; see {TUNNEL_LOG}")
        time.sleep(1)
    if not url:
        raise TimeoutError(f"no tunnel URL; see {TUNNEL_LOG}")

    key = KEY_FILE.read_text().strip()
    # Verify auth: 401 without key, 200 with key.
    try:
        urllib.request.urlopen(url + "/v1/models", timeout=10)
        raise RuntimeError("expected 401 without API key")
    except urllib.error.HTTPError as exc:
        if exc.code != 401:
            raise RuntimeError(f"expected 401 without API key, got {exc.code}")
    req = urllib.request.Request(url + "/v1/models", headers={"Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=15) as resp:
        models = json.load(resp)
    info = {
        "public_url": url,
        "api_base": url + "/v1",
        "model": ((models.get("data") or [{}])[0] or {}).get("id"),
        "api_key_file": str(KEY_FILE),
        "tunnel_pid": proc.pid,
        "created_unix": int(time.time()),
    }
    INFO_FILE.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()

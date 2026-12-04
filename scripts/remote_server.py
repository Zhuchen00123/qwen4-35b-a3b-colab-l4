#!/usr/bin/env python3
"""Start/stop/status helper for llama-server inside a Colab VM."""
from __future__ import annotations

import json
import os
import signal
import subprocess
import time
import urllib.request
from pathlib import Path

PID_FILE = Path("/content/qwen4-server.pid")
LOG_FILE = Path("/content/qwen4-server.log")
SCRIPT = Path("/content/start_server.sh")
PORT = int(os.environ.get("PORT", "8000"))


def read_pid():
    if not PID_FILE.exists():
        return None
    try:
        return int(PID_FILE.read_text().strip())
    except Exception:
        return None


def alive(pid):
    if not pid:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def health():
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=3) as resp:
            return resp.status == 200, resp.read().decode("utf-8", "replace")
    except Exception as exc:
        return False, str(exc)


def start(wait=900):
    pid = read_pid()
    if alive(pid):
        ok, detail = health()
        print(json.dumps({"action": "start", "already_running": True, "pid": pid, "healthy": ok, "detail": detail}))
        return
    if not SCRIPT.exists():
        raise FileNotFoundError(SCRIPT)
    env = os.environ.copy()
    with LOG_FILE.open("a", encoding="utf-8") as log:
        log.write(f"\n===== start {time.strftime('%Y-%m-%d %H:%M:%S')} =====\n")
        log.flush()
        proc = subprocess.Popen(["bash", str(SCRIPT)], stdout=log, stderr=subprocess.STDOUT, env=env, start_new_session=True)
    PID_FILE.write_text(str(proc.pid))
    print(json.dumps({"action": "start", "pid": proc.pid, "log": str(LOG_FILE), "env": {k: env[k] for k in ["CTX", "CACHE_MIB", "CPU_SHARE", "MTP_DEPTH", "THREADS", "BATCH_SIZE", "UBATCH_SIZE", "PORT"] if k in env}}), flush=True)
    if wait <= 0:
        print(json.dumps({"action": "start", "wait": 0, "returned": True}), flush=True)
        return
    deadline = time.time() + wait
    last = None
    while time.time() < deadline:
        ok, detail = health()
        if ok:
            print(json.dumps({"action": "start", "ready": True, "pid": proc.pid, "health": detail}), flush=True)
            return
        if proc.poll() is not None:
            raise RuntimeError(f"server exited rc={proc.returncode}; see {LOG_FILE}")
        last = detail
        time.sleep(3)
    raise TimeoutError(f"server not ready after {wait}s; last={last}; see {LOG_FILE}")


def stop():
    pid = read_pid()
    if not alive(pid):
        PID_FILE.unlink(missing_ok=True)
        print(json.dumps({"action": "stop", "running": False}))
        return
    os.killpg(pid, signal.SIGTERM)
    deadline = time.time() + 30
    while time.time() < deadline and alive(pid):
        time.sleep(1)
    if alive(pid):
        os.killpg(pid, signal.SIGKILL)
    PID_FILE.unlink(missing_ok=True)
    print(json.dumps({"action": "stop", "stopped_pid": pid}))


def status():
    pid = read_pid()
    ok, detail = health()
    out = {"action": "status", "pid": pid, "alive": alive(pid), "healthy": ok, "health": detail}
    if pid and alive(pid):
        out["nvidia_smi"] = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,memory.used,utilization.gpu", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
        out["memory"] = subprocess.run(["free", "-g"], capture_output=True, text=True).stdout.strip()
        out["server_rss"] = subprocess.run(["ps", "-o", "pid,rss,vsz,etime,cmd", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    action = os.environ.get("ACTION", "status")
    if action == "start":
        start(int(os.environ.get("WAIT", "900")))
    elif action == "stop":
        stop()
    elif action == "status":
        status()
    else:
        raise SystemExit(f"unknown ACTION={action}")

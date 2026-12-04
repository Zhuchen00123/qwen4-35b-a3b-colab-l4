#!/usr/bin/env python3
"""Run one MTP depth benchmark entirely inside the Colab VM."""
from __future__ import annotations

import importlib.util
import json
import os
import signal
import subprocess
import time
import urllib.request
from pathlib import Path

DEPTH = int(os.environ.get("MTP_DEPTH", "1"))
CTX = os.environ.get("CTX", "131072")
CACHE_MIB = os.environ.get("CACHE_MIB", "12288")
CPU_SHARE = os.environ.get("CPU_SHARE", "0.0")
THREADS = os.environ.get("THREADS", "8")
BATCH_SIZE = os.environ.get("BATCH_SIZE", "2048")
UBATCH_SIZE = os.environ.get("UBATCH_SIZE", "256")
REPEAT = int(os.environ.get("BENCH_REPEAT", "3"))
MAX_TOKENS = int(os.environ.get("BENCH_MAX_TOKENS", "256"))
BASE = "http://127.0.0.1:8000"
PID_FILE = Path("/content/qwen4-server.pid")
LOG_FILE = Path("/content/qwen4-server.log")
OUT_FILE = Path(f"/content/mtp-depth{DEPTH}.json")
STATUS_FILE = Path(f"/content/mtp-depth{DEPTH}-status.json")

spec = importlib.util.spec_from_file_location("bench_server", "/content/bench_server.py")
bench = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(bench)


def stop_old():
    if not PID_FILE.exists():
        return
    try:
        pid = int(PID_FILE.read_text().strip())
        os.killpg(pid, signal.SIGTERM)
        for _ in range(30):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
            time.sleep(1)
        try:
            os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    except Exception as exc:
        print(f"stop_old: {exc}", flush=True)
    PID_FILE.unlink(missing_ok=True)


def healthy():
    try:
        with urllib.request.urlopen(BASE + "/health", timeout=3) as resp:
            return resp.status == 200
    except Exception:
        return False


def start():
    env = os.environ.copy()
    env.update({
        "CTX": CTX,
        "CACHE_MIB": CACHE_MIB,
        "CPU_SHARE": CPU_SHARE,
        "MTP_DEPTH": str(DEPTH),
        "THREADS": THREADS,
        "BATCH_SIZE": BATCH_SIZE,
        "UBATCH_SIZE": UBATCH_SIZE,
        "PORT": "8000",
    })
    with LOG_FILE.open("a", encoding="utf-8") as log:
        log.write(f"\n===== mtp depth {DEPTH} {time.strftime('%Y-%m-%d %H:%M:%S')} =====\n")
        log.flush()
        proc = subprocess.Popen(["bash", "/content/start_server.sh"], stdout=log, stderr=subprocess.STDOUT, env=env, start_new_session=True)
    PID_FILE.write_text(str(proc.pid))
    deadline = time.time() + 900
    while time.time() < deadline:
        if healthy():
            return proc
        if proc.poll() is not None:
            raise RuntimeError(f"server exited rc={proc.returncode}; see {LOG_FILE}")
        time.sleep(3)
    raise TimeoutError(f"server not ready; see {LOG_FILE}")


def resource_status(pid):
    gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,memory.used,utilization.gpu", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
    ps = subprocess.run(["ps", "-o", "pid,rss,vsz,etime,cmd", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return {"gpu": gpu, "ps": ps}


def main():
    stop_old()
    proc = start()
    cases = [
        ("zh", "用三句话解释 MoE 模型为什么推理快，但训练成本高。", "off"),
        ("math", "计算 17 × 23，并给出逐步验算。", "off"),
        ("code", "写一个 Python 函数 `running_median(nums)`，支持在线加入数字并返回当前中位数。只给代码和简短说明。", "off"),
        ("reasoning", "一个笼子里有鸡和兔，共 35 个头、94 条腿。鸡和兔各多少只？请简要推理。", "off"),
    ]
    results = {}
    for name, prompt, reasoning in cases:
        rows = []
        for i in range(REPEAT):
            row = bench.chat(BASE, prompt, MAX_TOKENS, reasoning)
            row["run"] = i + 1
            rows.append(row)
            print(f"[depth={DEPTH} {name}] run={i + 1} tok/s={row['client_tok_s']} tokens={row['completion_tokens']} elapsed={row['elapsed_s']}s", flush=True)
        results[name] = rows
    OUT_FILE.write_text(json.dumps({"depth": DEPTH, "cases": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    STATUS_FILE.write_text(json.dumps(resource_status(proc.pid), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[depth={DEPTH}] saved {OUT_FILE}", flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Provision a fresh Colab VM: build llama.cpp CUDA and download Q5_K_M assets."""
from __future__ import annotations

import concurrent.futures
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path("/content")
LLAMA = ROOT / "llama.cpp"
MODEL_DIR = ROOT / "Qwen4-35B-A3B-GGUF"
REPO = "unsloth/Qwen4-35B-A3B-GGUF"
QUANT = "UD-Q5_K_M"


def run(cmd, *, cwd=None, env=None, log_name=None):
    print(f"\n[setup] $ {' '.join(map(str, cmd))}", flush=True)
    if log_name is None:
        subprocess.run(cmd, cwd=cwd, env=env, check=True)
        return
    log_path = ROOT / log_name
    with log_path.open("w", encoding="utf-8") as log:
        proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        assert proc.stdout is not None
        for line in proc.stdout:
            print(line, end="", flush=True)
            log.write(line)
            log.flush()
        rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"command failed ({rc}): {' '.join(map(str, cmd))}; see {log_path}")


def probe():
    print("== environment ==", flush=True)
    run(["bash", "-lc", "uname -a; nproc; free -g | head -3; df -h /content; nvidia-smi --query-gpu=name,memory.total,driver_version,compute_cap --format=csv,noheader; nvcc --version | tail -2; python3 -V"])


def build_llama():
    print("\n[setup] cloning llama.cpp", flush=True)
    if LLAMA.exists():
        run(["rm", "-rf", str(LLAMA)])
    run(["git", "clone", "--depth", "1", "https://github.com/ggml-org/llama.cpp", str(LLAMA)], log_name="clone-llama.log")
    run(["git", "rev-parse", "HEAD"], cwd=LLAMA)
    run([
        "cmake", "-S", str(LLAMA), "-B", str(LLAMA / "build"),
        "-DGGML_CUDA=ON",
        "-DCMAKE_CUDA_ARCHITECTURES=89",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DLLAMA_CURL=OFF",
        "-DLLAMA_BUILD_TESTS=OFF",
        "-DBUILD_SHARED_LIBS=OFF",
    ], log_name="cmake-llama.log")
    run(["cmake", "--build", str(LLAMA / "build"), "--target", "llama-server", "llama-bench", "-j", "8"], log_name="build-llama.log")
    run([str(LLAMA / "build/bin/llama-server"), "--version"])
    run([str(LLAMA / "build/bin/llama-bench"), "--version"])


def download_model():
    print("\n[setup] downloading model assets", flush=True)
    from huggingface_hub import snapshot_download

    path = snapshot_download(
        repo_id=REPO,
        local_dir=str(MODEL_DIR),
        allow_patterns=[f"{QUANT}/*", "mmproj-BF16.gguf"],
        max_workers=8,
    )
    print(f"[setup] snapshot path: {path}", flush=True)
    for p in sorted(MODEL_DIR.rglob("*")):
        if p.is_file():
            print(f"[setup] {p.relative_to(MODEL_DIR)}\t{p.stat().st_size / 1e9:.3f} GB", flush=True)


def main():
    probe()
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        build_future = pool.submit(build_llama)
        download_future = pool.submit(download_model)
        build_future.result()
        download_future.result()
    print("\n[setup] READY", flush=True)


if __name__ == "__main__":
    main()

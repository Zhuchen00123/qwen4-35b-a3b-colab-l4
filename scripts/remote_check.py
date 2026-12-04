#!/usr/bin/env python3
import subprocess
from pathlib import Path

for p in [
    Path('/content/llama.cpp/build/bin/llama-server'),
    Path('/content/llama.cpp/build/bin/llama-bench'),
    Path('/content/Qwen4-35B-A3B-GGUF/UD-Q5_K_M/Qwen4-35B-A3B-UD-Q5_K_M-00001-of-00002.gguf'),
    Path('/content/Qwen4-35B-A3B-GGUF/UD-Q5_K_M/Qwen4-35B-A3B-UD-Q5_K_M-00002-of-00002.gguf'),
    Path('/content/Qwen4-35B-A3B-GGUF/mmproj-BF16.gguf'),
]:
    print(p, p.exists(), p.stat().st_size if p.exists() else '')

for cmd in [
    '/content/llama.cpp/build/bin/llama-server --version',
    '/content/llama.cpp/build/bin/llama-bench --version',
    'nvidia-smi --query-gpu=name,memory.total,memory.used --format=csv,noheader',
    'free -g | head -3',
]:
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    print('$', cmd, 'rc=', r.returncode)
    print(r.stdout)
    print(r.stderr)

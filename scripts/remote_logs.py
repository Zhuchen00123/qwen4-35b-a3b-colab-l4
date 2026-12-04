#!/usr/bin/env python3
from pathlib import Path
import os
for name in ['qwen4-server.log', 'qwen4-server.pid']:
    p = Path('/content') / name
    print(f'===== {p} exists={p.exists()} size={p.stat().st_size if p.exists() else 0} =====')
    if p.exists():
        text = p.read_text(encoding='utf-8', errors='replace')
        print(text[-12000:])

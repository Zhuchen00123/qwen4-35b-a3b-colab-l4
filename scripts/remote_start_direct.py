#!/usr/bin/env python3
import os
import subprocess
from pathlib import Path

log = Path('/content/qwen4-server.log')
pidfile = Path('/content/qwen4-server.pid')
with log.open('a', encoding='utf-8') as f:
    f.write('\n===== direct start =====\n')
    f.flush()
    proc = subprocess.Popen(['bash', '/content/start_server.sh'], stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
pidfile.write_text(str(proc.pid))
print('started', proc.pid, flush=True)

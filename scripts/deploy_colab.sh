#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export PATH="/srv/dsh/runtime/bin:$PATH"

# shellcheck disable=SC1091
source config/final.env

for cmd in colab python3 git cmake; do
  command -v "$cmd" >/dev/null || { echo "missing command: $cmd" >&2; exit 1; }
done

echo "[deploy] allocating ${GPU} on ${ACCOUNT}"
ready=0
for i in $(seq 1 6); do
  echo "[deploy] allocation attempt $i"
  if colab -a "$ACCOUNT" new -s "$SESSION" --gpu "$GPU"; then
    ready=1
    break
  fi
  sleep 20
done
[[ "$ready" == "1" ]] || { echo "[deploy] allocation failed" >&2; exit 1; }

echo "[deploy] uploading scripts"
colab upload -s "$SESSION" scripts/remote_setup.py /content/remote_setup.py
colab upload -s "$SESSION" scripts/start_server.sh /content/start_server.sh
colab upload -s "$SESSION" scripts/remote_server.py /content/remote_server.py
colab upload -s "$SESSION" scripts/bench_server.py /content/bench_server.py
colab upload -s "$SESSION" scripts/needle_test.py /content/needle_test.py
colab upload -s "$SESSION" scripts/remote_tunnel.py /content/remote_tunnel.py

echo "[deploy] building llama.cpp and downloading ${MODEL_QUANT}"
colab exec -s "$SESSION" -f scripts/remote_setup.py --timeout 0

echo "[deploy] creating API key"
colab exec -s "$SESSION" -f scripts/remote_tunnel.py --env ACTION=key --timeout 60

echo "[deploy] starting tuned server"
colab exec -s "$SESSION" -f scripts/remote_server.py \
  --env ACTION=start --env WAIT=0 \
  --env CTX="$CTX" --env CACHE_MIB="$CACHE_MIB" --env CPU_SHARE="$CPU_SHARE" \
  --env MTP_DEPTH="$MTP_DEPTH" --env THREADS="$THREADS" \
  --env BATCH_SIZE="$BATCH_SIZE" --env UBATCH_SIZE="$UBATCH_SIZE" \
  --env KV_TYPE="$KV_TYPE" --env PORT="$PORT" --env HOST="$HOST" \
  --env API_KEY_FILE=/content/qwen4-api.key --timeout 60

echo "[deploy] waiting for /health"
healthy=0
for i in $(seq 1 120); do
  status="$(colab exec -s "$SESSION" -f scripts/remote_server.py --env ACTION=status --timeout 60 2>&1 || true)"
  if grep -q '"healthy": true' <<<"$status"; then
    printf '%s\n' "$status"
    healthy=1
    break
  fi
  sleep 10
done
[[ "$healthy" == "1" ]] || { echo "[deploy] server did not become healthy" >&2; exit 1; }

if [[ "${START_TUNNEL:-0}" == "1" ]]; then
  echo "[deploy] opening authenticated Cloudflare quick tunnel"
  colab exec -s "$SESSION" -f scripts/remote_tunnel.py --timeout 0
  colab download -s "$SESSION" /content/qwen4-tunnel.json results/qwen4-tunnel.json
  colab download -s "$SESSION" /content/qwen4-api.key results/qwen4-api.key
  echo "[deploy] tunnel metadata saved to results/qwen4-tunnel.json"
fi

echo "[deploy] ready: session=$SESSION port=$PORT ctx=$CTX cache_mib=$CACHE_MIB mtp=$MTP_DEPTH"
echo "[deploy] stop with: colab stop -s $SESSION"

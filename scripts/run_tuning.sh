#!/usr/bin/env bash
set -euo pipefail

export PATH="/srv/dsh/runtime/bin:$PATH"
SESSION="${SESSION:-colab-qwen4}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RESULTS="$ROOT/results"
mkdir -p "$RESULTS"

remote_exec() {
  colab exec -s "$SESSION" "$@"
}

run_config() {
  local name="$1"
  shift
  local -a env_args=()
  local kv
  for kv in "$@"; do
    env_args+=(--env "$kv")
  done

  echo "===== $name: stop ====="
  remote_exec -f scripts/remote_server.py --env ACTION=stop --timeout 120 "${env_args[@]}" | tee "$RESULTS/${name}-stop.log"

  echo "===== $name: start ====="
  remote_exec -f scripts/remote_server.py --env ACTION=start --env WAIT=0 --timeout 60 "${env_args[@]}" 2>&1 | tee "$RESULTS/${name}-start.log"

  echo "===== $name: wait-ready ====="
  ready=0
  for i in $(seq 1 120); do
    status_out="$(remote_exec -f scripts/remote_server.py --env ACTION=status --timeout 60 2>&1 || true)"
    printf '%s\n' "$status_out" | tee "$RESULTS/${name}-status.log"
    if printf '%s\n' "$status_out" | grep -q '"healthy": true'; then
      ready=1
      break
    fi
    if printf '%s\n' "$status_out" | grep -q '"alive": false'; then
      echo "server process exited before becoming ready" >&2
      exit 1
    fi
    sleep 10
  done
  if [[ "$ready" != "1" ]]; then
    echo "server did not become ready" >&2
    exit 1
  fi

  echo "===== $name: benchmark ====="
  remote_exec -f scripts/bench_server.py --env "BENCH_OUT=/content/bench-${name}.json" --env BENCH_REPEAT=2 --env BENCH_MAX_TOKENS=160 --env BENCH_SKIP_IMAGE=1 --timeout 0 2>&1 | tee "$RESULTS/${name}-bench.log"

  colab download -s "$SESSION" "/content/bench-${name}.json" "$RESULTS/${name}.json" >/dev/null
  echo "===== $name: done ====="
}

case "${1:-all}" in
  cache4)
    run_config cache4_mtp1_share025 CTX=131072 CACHE_MIB=4096 CPU_SHARE=0.25 MTP_DEPTH=1 THREADS=8 BATCH_SIZE=2048 UBATCH_SIZE=256
    ;;
  cache8)
    run_config cache8_mtp1_share025 CTX=131072 CACHE_MIB=8192 CPU_SHARE=0.25 MTP_DEPTH=1 THREADS=8 BATCH_SIZE=2048 UBATCH_SIZE=256
    ;;
  cache12)
    run_config cache12_mtp1_share025 CTX=131072 CACHE_MIB=12288 CPU_SHARE=0.25 MTP_DEPTH=1 THREADS=8 BATCH_SIZE=2048 UBATCH_SIZE=256
    ;;
  cache12share0)
    run_config cache12_mtp1_share000 CTX=131072 CACHE_MIB=12288 CPU_SHARE=0.0 MTP_DEPTH=1 THREADS=8 BATCH_SIZE=2048 UBATCH_SIZE=256
    ;;
  cache14)
    run_config cache14_mtp1_share000 CTX=131072 CACHE_MIB=14000 CPU_SHARE=0.0 MTP_DEPTH=1 THREADS=8 BATCH_SIZE=2048 UBATCH_SIZE=256
    ;;
  cache15)
    run_config cache15_mtp1_share000 CTX=131072 CACHE_MIB=15360 CPU_SHARE=0.0 MTP_DEPTH=1 THREADS=8 BATCH_SIZE=2048 UBATCH_SIZE=256
    ;;
  nomtp)
    run_config cache12_nomtp_share000 CTX=131072 CACHE_MIB=12288 CPU_SHARE=0.0 MTP_DEPTH=0 THREADS=8 BATCH_SIZE=2048 UBATCH_SIZE=256
    ;;
  mtp2)
    run_config cache8_mtp2_share025 CTX=131072 CACHE_MIB=8192 CPU_SHARE=0.25 MTP_DEPTH=2 THREADS=8 BATCH_SIZE=2048 UBATCH_SIZE=256
    ;;
  share0)
    run_config cache8_mtp1_share000 CTX=131072 CACHE_MIB=8192 CPU_SHARE=0.0 MTP_DEPTH=1 THREADS=8 BATCH_SIZE=2048 UBATCH_SIZE=256
    ;;
  share50)
    run_config cache8_mtp1_share050 CTX=131072 CACHE_MIB=8192 CPU_SHARE=0.5 MTP_DEPTH=1 THREADS=8 BATCH_SIZE=2048 UBATCH_SIZE=256
    ;;
  ctx32)
    run_config cache8_mtp1_ctx32k CTX=32768 CACHE_MIB=8192 CPU_SHARE=0.25 MTP_DEPTH=1 THREADS=8 BATCH_SIZE=2048 UBATCH_SIZE=256
    ;;
  ctx256)
    run_config cache10_nomtp_ctx256k CTX=262144 CACHE_MIB=10240 CPU_SHARE=0.0 MTP_DEPTH=0 THREADS=8 BATCH_SIZE=2048 UBATCH_SIZE=256
    ;;
  ctx256_12g)
    run_config cache12_mtp1_ctx256k CTX=262144 CACHE_MIB=12288 CPU_SHARE=0.0 MTP_DEPTH=1 THREADS=8 BATCH_SIZE=2048 UBATCH_SIZE=256
    ;;
  batch1k)
    run_config cache8_mtp1_batch1k CTX=131072 CACHE_MIB=8192 CPU_SHARE=0.25 MTP_DEPTH=1 THREADS=8 BATCH_SIZE=1024 UBATCH_SIZE=256
    ;;
  all)
    "$0" cache4
    "$0" cache8
    "$0" cache12
    "$0" cache12share0
    "$0" cache14
    "$0" nomtp
    "$0" mtp2
    "$0" share0
    "$0" share50
    "$0" ctx32
    "$0" ctx256
    "$0" batch1k
    ;;
  *)
    echo "usage: $0 {cache4|cache8|cache12|cache12share0|cache14|nomtp|mtp2|share0|share50|ctx32|ctx256|batch1k|all}" >&2
    exit 2
    ;;
esac

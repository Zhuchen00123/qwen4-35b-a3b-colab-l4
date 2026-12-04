#!/usr/bin/env bash
set -euo pipefail

export PATH="/srv/dsh/runtime/bin:$PATH"
SESSION="${SESSION:-colab-qwen4}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RESULTS="$ROOT/results/mtp"
mkdir -p "$RESULTS"

CTX="${CTX:-131072}"
CACHE_MIB="${CACHE_MIB:-12288}"
CPU_SHARE="${CPU_SHARE:-0.0}"
THREADS="${THREADS:-8}"
BATCH_SIZE="${BATCH_SIZE:-2048}"
UBATCH_SIZE="${UBATCH_SIZE:-256}"
REPEAT="${REPEAT:-3}"
MAX_TOKENS="${MAX_TOKENS:-256}"

for depth in ${DEPTHS:-0 1 2 3 4}; do
  echo "===== MTP depth $depth ====="
  colab exec -s "$SESSION" -f scripts/remote_mtp_one.py \
    --env MTP_DEPTH="$depth" \
    --env CTX="$CTX" --env CACHE_MIB="$CACHE_MIB" --env CPU_SHARE="$CPU_SHARE" \
    --env THREADS="$THREADS" --env BATCH_SIZE="$BATCH_SIZE" --env UBATCH_SIZE="$UBATCH_SIZE" \
    --env BENCH_REPEAT="$REPEAT" --env BENCH_MAX_TOKENS="$MAX_TOKENS" \
    --timeout 0 2>&1 | tee "$RESULTS/mtp-depth${depth}-run.log"

  colab download -s "$SESSION" "/content/mtp-depth${depth}.json" "$RESULTS/mtp-depth${depth}.json" >/dev/null
  colab download -s "$SESSION" "/content/mtp-depth${depth}-status.json" "$RESULTS/mtp-depth${depth}-status.json" >/dev/null || true
done

python3 "$ROOT/scripts/analyze_mtp.py"

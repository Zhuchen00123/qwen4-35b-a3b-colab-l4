#!/usr/bin/env bash
set -euo pipefail

LLAMA_BIN="${LLAMA_BIN:-/content/llama.cpp/build/bin/llama-server}"
MODEL="${MODEL:-/content/Qwen4-35B-A3B-GGUF/UD-Q5_K_M/Qwen4-35B-A3B-UD-Q5_K_M-00001-of-00002.gguf}"
MMPROJ="${MMPROJ:-/content/Qwen4-35B-A3B-GGUF/mmproj-BF16.gguf}"
CTX="${CTX:-262144}"
CACHE_MIB="${CACHE_MIB:-12288}"
CPU_SHARE="${CPU_SHARE:-0.0}"
MTP_DEPTH="${MTP_DEPTH:-1}"
THREADS="${THREADS:-8}"
BATCH_SIZE="${BATCH_SIZE:-2048}"
UBATCH_SIZE="${UBATCH_SIZE:-256}"
PORT="${PORT:-8000}"
HOST="${HOST:-127.0.0.1}"
KV_TYPE="${KV_TYPE:-q8_0}"
API_KEY_FILE="${API_KEY_FILE:-}"
if [[ -z "$API_KEY_FILE" && -f /content/qwen4-api.key ]]; then
  API_KEY_FILE="/content/qwen4-api.key"
fi

args=(
  -m "$MODEL"
  --mmproj "$MMPROJ"
  -ngl 99
  --cpu-moe
  --fit off
  --moe-cache-mib "$CACHE_MIB"
  --moe-cache-cpu-share "$CPU_SHARE"
  -fa on
  --jinja
  --load-mode mmap
  --lazy-mode off
  -ot per_layer_token_embd=CPU
  -c "$CTX"
  --cache-type-k "$KV_TYPE"
  --cache-type-v "$KV_TYPE"
  -np 1
  -t "$THREADS"
  -b "$BATCH_SIZE"
  -ub "$UBATCH_SIZE"
  --alias Qwen4-35B-A3B
  --slots
  --temp 1.0
  --top-p 0.95
  --top-k 20
  --min-p 0.0
)

if [[ "$MTP_DEPTH" != "0" ]]; then
  args+=(--spec-type draft-mtp --spec-draft-n-max "$MTP_DEPTH")
fi

if [[ -n "$API_KEY_FILE" ]]; then
  args+=(--api-key-file "$API_KEY_FILE")
fi

args+=(--metrics --host "$HOST" --port "$PORT")

printf '%q ' "${args[@]}"
printf '\n'
exec "$LLAMA_BIN" "${args[@]}"

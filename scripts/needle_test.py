#!/usr/bin/env python3
"""Blind needle retrieval smoke test for long-context validation."""
from __future__ import annotations

import argparse
import json
import os
import time
import urllib.request
from pathlib import Path

BASE = os.environ.get("BASE", "http://127.0.0.1:8000")
API_KEY_FILE = os.environ.get("API_KEY_FILE", "/content/qwen4-api.key")
NEEDLE = "蓝鲸计划的内部代号是 QWEN4-BLUE-9417。"


def post(payload, timeout=1200):
    headers = {"Content-Type": "application/json"}
    if Path(API_KEY_FILE).exists():
        headers["Authorization"] = "Bearer " + Path(API_KEY_FILE).read_text().strip()
    req = urllib.request.Request(BASE + "/v1/chat/completions", data=json.dumps(payload).encode(), headers=headers)
    started = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.load(resp)
    return body, time.perf_counter() - started


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chars", type=int, default=180000)
    ap.add_argument("--position", choices=["begin", "middle", "end"], default="middle")
    ap.add_argument("--out", default=os.environ.get("NEEDLE_OUT", "/content/qwen4-needle.json"))
    args, _ = ap.parse_known_args()

    filler_unit = "这是一段用于长上下文检索测试的填充文本，内容不包含目标代号。"
    filler = (filler_unit * (args.chars // len(filler_unit) + 1))[: args.chars]
    if args.position == "begin":
        prompt = NEEDLE + "\n" + filler
    elif args.position == "end":
        prompt = filler + "\n" + NEEDLE
    else:
        mid = len(filler) // 2
        prompt = filler[:mid] + "\n" + NEEDLE + "\n" + filler[mid:]
    prompt += "\n\n问题：蓝鲸计划的内部代号是什么？只回答代号，不要解释。"

    payload = {
        "model": "qwen4",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 48,
        "temperature": 0.0,
        "top_p": 1.0,
        "reasoning_effort": "off",
        "cache_prompt": False,
        "stream": False,
    }
    body, elapsed = post(payload)
    content = (((body.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
    result = {
        "chars": len(prompt),
        "position": args.position,
        "elapsed_s": round(elapsed, 3),
        "expected": "QWEN4-BLUE-9417",
        "content": content,
        "pass": "QWEN4-BLUE-9417" in content,
        "usage": body.get("usage"),
        "timings": body.get("timings"),
    }
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    if not result["pass"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()

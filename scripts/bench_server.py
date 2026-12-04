#!/usr/bin/env python3
"""Functional + latency smoke benchmark for a running llama-server."""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import statistics
import time
import urllib.error
import urllib.request
from pathlib import Path


def request_json(url: str, payload: dict, timeout: int = 600):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    started = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8")
    elapsed = time.perf_counter() - started
    return json.loads(body), elapsed


def wait_ready(base: str, timeout: int):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(base + "/health", timeout=5) as resp:
                if resp.status == 200:
                    return
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(2)
    raise RuntimeError(f"server did not become ready: {last}")


def chat(base: str, prompt: str, max_tokens: int, reasoning: str = "off", image_data_uri: str | None = None):
    if image_data_uri:
        content = [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": image_data_uri}},
        ]
    else:
        content = prompt
    payload = {
        "model": "qwen4",
        "messages": [{"role": "user", "content": content}],
        "max_tokens": max_tokens,
        "temperature": 0.0,
        "top_p": 1.0,
        "reasoning_effort": reasoning,
        "cache_prompt": False,
        "stream": False,
    }
    body, elapsed = request_json(base + "/v1/chat/completions", payload)
    choice = body.get("choices", [{}])[0]
    message = choice.get("message", {})
    usage = body.get("usage", {})
    completion_tokens = usage.get("completion_tokens")
    return {
        "elapsed_s": round(elapsed, 4),
        "completion_tokens": completion_tokens,
        "client_tok_s": round(completion_tokens / elapsed, 3) if completion_tokens else None,
        "content": message.get("content"),
        "reasoning_content": message.get("reasoning_content"),
        "finish_reason": choice.get("finish_reason"),
        "timings": body.get("timings"),
        "usage": usage,
    }


def solid_png_data_uri(rgb=(220, 30, 30)) -> str:
    try:
        from PIL import Image
    except ImportError:
        return ""
    im = Image.new("RGB", (128, 128), rgb)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--out", default=os.environ.get("BENCH_OUT", "/content/qwen4-bench.json"))
    ap.add_argument("--max-tokens", type=int, default=int(os.environ.get("BENCH_MAX_TOKENS", "192")))
    ap.add_argument("--repeat", type=int, default=int(os.environ.get("BENCH_REPEAT", "3")))
    ap.add_argument("--skip-image", action="store_true", default=os.environ.get("BENCH_SKIP_IMAGE", "0") == "1")
    args, _ = ap.parse_known_args()

    wait_ready(args.base, 900)
    cases = [
        ("zh", "用三句话解释 MoE 模型为什么推理快，但训练成本高。", "off"),
        ("math", "计算 17 × 23，并给出逐步验算。", "off"),
        ("code", "写一个 Python 函数 `running_median(nums)`，支持在线加入数字并返回当前中位数。只给代码和简短说明。", "off"),
        ("reasoning", "一个笼子里有鸡和兔，共 35 个头、94 条腿。鸡和兔各多少只？请简要推理。", "off"),
    ]
    selected = {x.strip() for x in os.environ.get("BENCH_CASES", "zh,math,code,reasoning,image").split(",") if x.strip()}
    cases = [c for c in cases if c[0] in selected]
    results = {}
    for name, prompt, reasoning in cases:
        rows = []
        for i in range(args.repeat):
            row = chat(args.base, prompt, args.max_tokens, reasoning)
            row["run"] = i + 1
            rows.append(row)
            print(f"[{name}] run={i + 1} tok/s={row['client_tok_s']} tokens={row['completion_tokens']} elapsed={row['elapsed_s']}s", flush=True)
        results[name] = rows

    if not args.skip_image and "image" in selected:
        uri = solid_png_data_uri()
        if uri:
            rows = []
            for i in range(args.repeat):
                row = chat(args.base, "这张图片是什么颜色？只回答颜色名称。", 32, "off", uri)
                row["run"] = i + 1
                rows.append(row)
                print(f"[image] run={i + 1} content={row['content']!r} tok/s={row['client_tok_s']}", flush=True)
            results["image"] = rows
        else:
            results["image"] = {"skipped": "PIL unavailable"}

    speeds = [r["client_tok_s"] for rows in results.values() if isinstance(rows, list) for r in rows if r.get("client_tok_s")]
    summary = {
        "base": args.base,
        "cases": results,
        "summary": {
            "runs": len(speeds),
            "median_tok_s": round(statistics.median(speeds), 3) if speeds else None,
            "min_tok_s": round(min(speeds), 3) if speeds else None,
            "max_tok_s": round(max(speeds), 3) if speeds else None,
        },
    }
    Path(args.out).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary["summary"], ensure_ascii=False), flush=True)
    print(f"[bench] saved {args.out}", flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Summarize MTP depth sweep benchmarks and output consistency."""
from __future__ import annotations

import json
import re
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "results" / "mtp"


def load_depth(depth: int):
    p = DIR / f"mtp-depth{depth}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def rows(data):
    for case, items in (data or {}).get("cases", {}).items():
        if isinstance(items, list):
            for i, item in enumerate(items):
                yield case, i, item


def main():
    depths = sorted(int(m.group(1)) for p in DIR.glob("mtp-depth*.json") if (m := re.fullmatch(r"mtp-depth(\d+)", p.stem)))
    reference = load_depth(0) or load_depth(1)
    ref_map = {(case, i): (item.get("content") or "") for case, i, item in rows(reference)} if reference else {}

    summary = {}
    for depth in depths:
        data = load_depth(depth)
        items = list(rows(data))
        client = [r["client_tok_s"] for _, _, r in items if r.get("client_tok_s")]
        server = [(r.get("timings") or {}).get("predicted_per_second") for _, _, r in items if (r.get("timings") or {}).get("predicted_per_second")]
        draft_n = sum((r.get("timings") or {}).get("draft_n", 0) for _, _, r in items)
        accepted = sum((r.get("timings") or {}).get("draft_n_accepted", 0) for _, _, r in items)
        predicted_n = sum((r.get("timings") or {}).get("predicted_n", 0) for _, _, r in items)
        matches = []
        for case, i, item in items:
            if (case, i) in ref_map:
                matches.append((item.get("content") or "") == ref_map[(case, i)])

        status_json = DIR / f"mtp-depth{depth}-status.json"
        status_log = DIR / f"mtp-depth{depth}-status.log"
        if status_json.exists():
            status_data = json.loads(status_json.read_text(encoding="utf-8"))
            status_text = (status_data.get("gpu") or "") + "\n" + (status_data.get("ps") or "")
        elif status_log.exists():
            raw_status = status_log.read_text(encoding="utf-8", errors="replace")
            try:
                status_data = json.loads(raw_status)
                status_text = (status_data.get("nvidia_smi") or "") + "\n" + (status_data.get("server_rss") or "")
            except Exception:
                status_text = raw_status
        else:
            status_text = ""
        vram = re.search(r"NVIDIA L4, 23034 MiB, (\d+) MiB", status_text)
        rss = re.search(r"\n\s*\d+\s+(\d+)\s+\d+\s+\S+\s+", status_text)
        if not rss:
            rss = re.search(r"server_rss.*?\\n\s*\d+\s+(\d+)", status_text)
        summary[depth] = {
            "runs": len(items),
            "client_median_tok_s": round(statistics.median(client), 3) if client else None,
            "client_min_tok_s": round(min(client), 3) if client else None,
            "client_max_tok_s": round(max(client), 3) if client else None,
            "server_median_tok_s": round(statistics.median(server), 3) if server else None,
            "draft_n": draft_n,
            "draft_n_accepted": accepted,
            "acceptance_rate": round(accepted / draft_n, 5) if draft_n else None,
            "mean_draft_length": round(predicted_n / draft_n, 4) if draft_n else None,
            "exact_match_vs_depth0": round(sum(matches) / len(matches), 5) if matches else None,
            "vram_mib": int(vram.group(1)) if vram else None,
            "rss_kib": int(rss.group(1)) if rss else None,
        }

    out = DIR / "summary.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("depth\tclient_med\tserver_med\tacceptance\tmean_len\tmatch\tvram_MiB\trss_GB")
    for depth, row in summary.items():
        print(
            f"{depth}\t{row['client_median_tok_s']}\t{row['server_median_tok_s']}\t"
            f"{row['acceptance_rate']}\t{row['mean_draft_length']}\t{row['exact_match_vs_depth0']}\t"
            f"{row['vram_mib']}\t{round((row['rss_kib'] or 0) / 1024 / 1024, 2)}"
        )
    print(f"saved {out}")


if __name__ == "__main__":
    main()

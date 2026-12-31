#!/usr/bin/env python3
"""swipe.py - rank collected videos by own-channel outlier multiple (v2.0).

Improvements over v1:
- Proper argparse CLI (safe regardless of flag order)
- Separates Shorts (<=60s) and Long-form (>60s) into distinct median buckets so Shorts
  never skew a channel's long-form baseline (or vice versa)
- Deduplicates repeated video URLs/titles within a channel
- Optional leave-one-out median (--loo) to avoid inflating baseline on small samples
- Computes views/day velocity when upload_date/age_days is available
- Summarizes outlier formula counts and median multiple per formula
"""

import argparse
import json
import os
import re
import statistics
import sys
from typing import Any, Dict, List, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
from yt_common import load_hooks, read_json  # noqa: E402

FORMULAS = load_hooks(os.path.join(HERE, "..", "yt-script", "hooks.json"))


def classify(title: str) -> str:
    scored = []
    for f in FORMULAS:
        n = sum(1 for p in f.get("match", []) if re.search(p, title, re.I))
        if n:
            scored.append((n, f["name"]))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return scored[0][1] if scored else "Unclassified"


def bucket_of(v: Dict[str, Any]) -> str:
    dur = v.get("duration")
    if dur is None:
        return "unknown"
    try:
        return "short" if float(dur) <= 60 else "long"
    except (ValueError, TypeError):
        return "unknown"


def analyze(rows: List[Dict[str, Any]], min_mult: float = 1.5, min_per_channel: int = 4, loo: bool = False) -> Dict[str, Any]:
    groups: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    seen = set()
    deduped = 0
    for r in rows:
        ch = str(r.get("channel", "?")).strip() or "?"
        title = str(r.get("title", "")).strip()
        url = str(r.get("url", "")).strip()
        key = (ch.lower(), url.lower() if url else title.lower())
        if key in seen:
            deduped += 1
            continue
        seen.add(key)
        b = bucket_of(r)
        groups.setdefault((ch, b), []).append(r)

    outliers: List[Dict[str, Any]] = []
    thin: List[Dict[str, Any]] = []

    for (ch, b), vids in groups.items():
        if len(vids) < min_per_channel:
            thin.append({"channel": ch, "bucket": b, "count": len(vids)})
            continue
        views = [float(v.get("views", 0) or 0) for v in vids]
        overall_med = statistics.median(views) if views else 0.0
        for idx, v in enumerate(vids):
            val = float(v.get("views", 0) or 0)
            if loo and len(views) > 1:
                others = views[:idx] + views[idx + 1:]
                med = statistics.median(others)
            else:
                med = overall_med
            mult = (val / med) if med > 0 else 0.0
            if mult >= min_mult:
                age = v.get("age_days")
                vpd = round(val / float(age), 1) if age and float(age) > 0 else None
                outliers.append({
                    "channel": ch,
                    "bucket": b,
                    "title": str(v.get("title", "")),
                    "views": int(val),
                    "median": int(round(med)),
                    "multiple": round(mult, 2),
                    "views_per_day": vpd,
                    "formula": classify(str(v.get("title", ""))),
                    "url": str(v.get("url", "")),
                })

    outliers.sort(key=lambda r: -r["multiple"])
    formula_stats: Dict[str, List[float]] = {}
    for r in outliers:
        formula_stats.setdefault(r["formula"], []).append(r["multiple"])
    summary = [
        {"formula": f, "count": len(ms), "median_multiple": round(statistics.median(ms), 2)}
        for f, ms in formula_stats.items()
    ]
    summary.sort(key=lambda x: (-x["count"], -x["median_multiple"]))

    return {
        "input_videos": len(rows),
        "deduplicated": deduped,
        "min_multiple": min_mult,
        "leave_one_out": loo,
        "outliers": outliers,
        "skipped_thin_buckets": thin,
        "formula_summary": summary,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Rank videos by own-channel outlier multiple (v2.0).")
    ap.add_argument("json_file", help="Collected videos JSON file")
    ap.add_argument("--min", type=float, default=1.5, dest="min_mult", help="Minimum outlier multiple (default: 1.5)")
    ap.add_argument("--min-vids", type=int, default=4, help="Minimum videos per channel+format bucket (default: 4)")
    ap.add_argument("--loo", action="store_true", help="Use leave-one-out median")
    ap.add_argument("--json", action="store_true", help="Output JSON")
    args = ap.parse_args()

    if not os.path.exists(args.json_file):
        sys.exit(f"error: file not found: {args.json_file}")
    raw = read_json(args.json_file)
    rows = raw.get("videos", []) if isinstance(raw, dict) else raw
    res = analyze(rows, min_mult=args.min_mult, min_per_channel=args.min_vids, loo=args.loo)

    if args.json:
        print(json.dumps(res, indent=2))
        return

    print(f"\n  {res['input_videos']} videos ({res['deduplicated']} dupes removed), outliers >= {args.min_mult}x\n")
    for r in res["outliers"][:25]:
        vpd = f"  {r['views_per_day']:,.0f}/day" if r["views_per_day"] is not None else ""
        print(f"    {r['multiple']:5.2f}x [{r['bucket']:<7}] {r['views']:>9,} vs {r['median']:>9,} med  {r['channel'][:20]:<20} {r['title'][:46]}{vpd}")
        print(f"            {r['formula']}")
    if not res["outliers"]:
        print("    nothing cleared the threshold - collect more videos per channel or lower --min")
    if res["skipped_thin_buckets"]:
        print(f"\n  skipped {len(res['skipped_thin_buckets'])} thin bucket(s) (<{args.min_vids} videos):")
        print("    " + ", ".join(f"{x['channel']}[{x['bucket']}] ({x['count']})" for x in res["skipped_thin_buckets"][:8]))
    if res["formula_summary"]:
        print("\n  formulas among outliers")
        for s in res["formula_summary"]:
            print(f"    {s['count']:2d}x  {s['formula']} (median {s['median_multiple']}x)")
    print()


if __name__ == "__main__":
    main()

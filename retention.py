#!/usr/bin/env python3
"""retention.py - YouTube Studio audience-retention analyzer (v2.0).

Improvements over v1:
- Proper argparse CLI (safe when --duration precedes the CSV path)
- Detects hook leak (first 30s), cliffs (sharp drops), steady slide rate,
  outro leak (last 10%), and REWATCH SPIKES (retention rising -> replay-worthy Short moments!)
- Aligns both cliffs and rewatch spikes with transcript quotes when --transcript is passed
- Never invents metrics; clearly marks when duration is unavailable
"""

import argparse
import csv
import json
import os
import sys
from typing import Any, Dict, List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
from yt_common import load_transcript  # noqa: E402


def load_csv(path: str) -> List[Tuple[float, float]]:
    rows: List[Tuple[float, float]] = []
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as fh:
        for r in csv.reader(fh):
            vals: List[float] = []
            for c in r:
                cleaned = c.strip().replace("%", "").replace(",", "")
                try:
                    vals.append(float(cleaned))
                except ValueError:
                    continue
            if len(vals) >= 2:
                rows.append((vals[0], vals[1]))
    rows.sort(key=lambda x: x[0])
    return rows


def analyze(path: str, duration: Optional[float] = None, transcript: Optional[str] = None) -> Dict[str, Any]:
    rows = load_csv(path)
    if len(rows) < 8:
        raise ValueError("could not read at least 8 numeric data points from that CSV")

    xs = [r[0] for r in rows]
    ys = [r[1] for r in rows]
    pct_axis = max(xs) <= 100.5

    def at_sec(x: float) -> Optional[float]:
        if not pct_axis:
            return round(x, 1)
        if duration:
            return round(x / 100.0 * duration, 1)
        return None

    start = ys[0] if ys[0] > 0 else 100.0
    cutoff = 30.0 if not pct_axis else (30.0 / duration * 100.0 if duration else 10.0)
    hook_points = [y for x, y in rows if x <= cutoff]
    hook_end = min(hook_points) if hook_points else start
    hook_leak = start - hook_end

    drops = []
    spikes = []
    for i in range(1, len(rows)):
        d = ys[i - 1] - ys[i]
        span = max(1e-6, xs[i] - xs[i - 1])
        if d >= 0:
            drops.append((d / span, xs[i - 1], xs[i], d))
        else:
            gain = -d
            if gain >= 0.5:
                spikes.append({"from": round(xs[i - 1], 2), "to": round(xs[i], 2), "gained": round(gain, 2), "at_seconds": at_sec(xs[i - 1])})

    drops.sort(key=lambda z: (-z[0], -z[3]))
    cliffs = [
        {"from": round(a1, 2), "to": round(b1, 2), "lost": round(d, 2), "at_seconds": at_sec(a1)}
        for _, a1, b1, d in drops[:5]
        if d > 0.8
    ]
    spikes.sort(key=lambda s: -s["gained"])
    spikes = spikes[:3]

    mid = [slope for slope, x0, _, _ in drops if x0 > cutoff and x0 < (xs[-1] * 0.9)]
    slide = sum(mid) / len(mid) if mid else 0.0

    # Outro leak (last 10% of the curve)
    outro_cut = xs[-1] * 0.9
    outro_pts = [y for x, y in rows if x >= outro_cut]
    outro_leak = (outro_pts[0] - outro_pts[-1]) if len(outro_pts) >= 2 else 0.0

    cues = load_transcript(transcript) if (transcript and os.path.exists(transcript)) else []

    def quote_at(sec: Optional[float]) -> str:
        if not cues or sec is None:
            return ""
        near = [q[2] for q in cues if q[0] <= sec + 4 and q[1] >= sec - 4]
        return " ".join(near)[:140]

    for c in cliffs:
        q = quote_at(c["at_seconds"])
        if q:
            c["said"] = q
    for s in spikes:
        q = quote_at(s["at_seconds"])
        if q:
            s["said"] = q

    verdict = "healthy" if hook_leak < 25 else "leaking" if hook_leak < 40 else "severe"
    return {
        "source": path,
        "points": len(rows),
        "axis": "percent" if pct_axis else "seconds",
        "start": round(start, 2),
        "end": round(ys[-1], 2),
        "hook_leak": round(hook_leak, 2),
        "hook_verdict": verdict,
        "cliffs": cliffs,
        "rewatch_spikes": spikes,
        "slide_per_unit": round(slide, 3),
        "outro_leak": round(outro_leak, 2),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Analyze YouTube Studio audience retention CSV (v2.0).")
    ap.add_argument("csv_file", help="Path to Studio audience-retention CSV export")
    ap.add_argument("--duration", type=float, default=None, help="Video duration in seconds")
    ap.add_argument("--transcript", default=None, help="Optional .srt/.vtt/.json transcript for quote alignment")
    ap.add_argument("--json", action="store_true", help="Output JSON")
    args = ap.parse_args()

    if not os.path.exists(args.csv_file):
        sys.exit(f"error: file not found: {args.csv_file}")
    try:
        out = analyze(args.csv_file, duration=args.duration, transcript=args.transcript)
    except ValueError as exc:
        sys.exit(f"error: {exc}")

    if args.json:
        print(json.dumps(out, indent=2))
        return

    print(f"\n  {out['source']}   {out['points']} points ({out['axis']} axis)   {out['start']:.1f}% -> {out['end']:.1f}%\n")
    print(f"  HOOK LEAK   {out['hook_leak']:.1f}% lost in opening   [{out['hook_verdict']}]")
    print("  CLIFFS      steep drops")
    for c in out["cliffs"]:
        where = f"{c['at_seconds']:.0f}s" if c["at_seconds"] is not None else f"{c['from']}"
        extra = f'   "{c["said"]}"' if c.get("said") else ""
        print(f"    -{c['lost']:5.1f}%  at {where:>8}{extra}")
    if not out["cliffs"]:
        print("    none steeper than 0.8%")
    if out["rewatch_spikes"]:
        print("\n  REWATCH     replay spikes (strong Shorts/highlight candidates)")
        for s in out["rewatch_spikes"]:
            where = f"{s['at_seconds']:.0f}s" if s["at_seconds"] is not None else f"{s['from']}"
            extra = f'   "{s["said"]}"' if s.get("said") else ""
            print(f"    +{s['gained']:5.1f}%  at {where:>8}{extra}")
    print(f"\n  SLIDE       {out['slide_per_unit']:.3f}% per {out['axis']} unit across the middle")
    print(f"  OUTRO LEAK  {out['outro_leak']:.1f}% lost in final 10%\n")


if __name__ == "__main__":
    main()

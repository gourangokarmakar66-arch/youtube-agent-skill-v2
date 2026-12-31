#!/usr/bin/env python3
"""deadair.py - overlap-safe edit decision list from a timestamped transcript (v2.0).

Improvements over v1:
- Proper argparse CLI (safe with any filename/order)
- Interval merging so overlapping FILLER/DEAD/REPEAT cuts are NEVER double-counted
- Zero-duration safety
- Speaking pace (WPM) summary
- Optional --ffmpeg output printing a copy-paste FFmpeg select/aselect keep-range expression
"""

import argparse
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
from yt_common import load_transcript, merge_intervals, tokenize  # noqa: E402

FILLER_ONLY = re.compile(
    r"^[\s,.;:!?-]*((um+|uh+|er+|ah+|hmm+|so|okay|ok|right|yeah|yep|like|anyway|"
    r"basically|actually|literally|you know|i mean|let me see|hold on)[\s,.;:!?-]*)+$",
    re.I,
)


def parse_ts(s: str) -> float:
    from yt_common import parse_ts as _p
    return _p(s)


def load(path: str) -> List[Tuple[float, float, str]]:
    return load_transcript(path)


def analyze(path: str, floor: float = 0.45, pad: Optional[float] = None) -> Dict[str, Any]:
    cues = load_transcript(path)
    if not cues:
        raise ValueError("no cues found - expected .srt, .vtt, or Whisper .json")
    dur = max(0.0, cues[-1][1])
    keep_pad = (floor / 2.0) if pad is None else max(0.0, pad)

    raw_cuts: List[Dict[str, Any]] = []
    total_words = 0
    speech_dur = 0.0

    for i, (s, e, t) in enumerate(cues):
        total_words += len(tokenize(t))
        speech_dur += max(0.0, e - s)
        if FILLER_ONLY.match(t) and e > s:
            raw_cuts.append({"kind": "FILLER", "start": round(s, 3), "end": round(e, 3), "why": t.strip()[:48]})
        if i:
            gap = s - cues[i - 1][1]
            if gap > floor:
                cs = round(cues[i - 1][1] + keep_pad, 3)
                ce = round(s - keep_pad, 3)
                if ce > cs:
                    raw_cuts.append({"kind": "DEAD", "start": cs, "end": ce, "why": f"{gap:.2f}s gap"})
        if t.strip() and not FILLER_ONLY.match(t):
            j = i - 1
            while j >= 0 and (FILLER_ONLY.match(cues[j][2]) or not cues[j][2].strip()):
                j -= 1
            if j >= 0:
                a1 = tokenize(cues[j][2], keep_apostrophe=False)[:5]
                b1 = tokenize(t, keep_apostrophe=False)[:5]
                if len(a1) >= 3 and a1 == b1 and cues[j][1] > cues[j][0]:
                    raw_cuts.append({
                        "kind": "REPEAT",
                        "start": round(cues[j][0], 3),
                        "end": round(cues[j][1], 3),
                        "why": f'restart of "{" ".join(a1)}"',
                    })

    raw_cuts.sort(key=lambda c: c["start"])
    merged = merge_intervals([(c["start"], c["end"]) for c in raw_cuts])
    removed = sum(b - a for a, b in merged)
    out_dur = max(0.0, dur - removed)
    pct = (removed / dur * 100.0) if dur > 0 else 0.0
    wpm = round(total_words / (speech_dur / 60.0), 1) if speech_dur > 0 else 0.0

    # Keep segments for FFmpeg helper
    keeps: List[Tuple[float, float]] = []
    cursor = 0.0
    for a, b in merged:
        if a > cursor:
            keeps.append((round(cursor, 3), round(a, 3)))
        cursor = max(cursor, b)
    if dur > cursor:
        keeps.append((round(cursor, 3), round(dur, 3)))

    return {
        "source": path,
        "duration": round(dur, 3),
        "cues": len(cues),
        "words": total_words,
        "speech_wpm": wpm,
        "floor": floor,
        "cuts": raw_cuts,
        "merged_cut_intervals": [(round(a, 3), round(b, 3)) for a, b in merged],
        "keep_intervals": keeps,
        "removed": round(removed, 3),
        "out": round(out_dur, 3),
        "pct_removed": round(pct, 1),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate overlap-safe EDL from transcript (v2.0).")
    ap.add_argument("transcript", help="Path to .srt, .vtt, or Whisper .json")
    ap.add_argument("--floor", type=float, default=0.45, help="Dead-air threshold in seconds (default: 0.45)")
    ap.add_argument("--pad", type=float, default=None, help="Breath padding kept on each side (default: floor/2)")
    ap.add_argument("--json", action="store_true", help="Output JSON")
    ap.add_argument("--ffmpeg", action="store_true", help="Print FFmpeg select/aselect keep expression")
    args = ap.parse_args()

    if not os.path.exists(args.transcript):
        sys.exit(f"error: file not found: {args.transcript}")
    try:
        res = analyze(args.transcript, floor=args.floor, pad=args.pad)
    except ValueError as exc:
        sys.exit(f"error: {exc}")

    if args.json:
        print(json.dumps(res, indent=2))
        return

    print(f"\n  {res['source']}   {res['duration']:.2f}s in, {res['cues']} cues, {res['speech_wpm']:.0f} WPM, floor {args.floor}s\n")
    for c in res["cuts"]:
        print(f"    {c['kind']:<7} {c['start']:8.2f} -> {c['end']:8.2f}   {c['end']-c['start']:5.2f}s   {c['why']}")
    print(f"\n  {len(res['cuts'])} cut flag(s) ({len(res['merged_cut_intervals'])} merged range(s)), "
          f"{res['removed']:.2f}s removed, {res['out']:.2f}s out ({res['pct_removed']:.1f}% shorter)\n")
    if args.ffmpeg and res["keep_intervals"]:
        expr = "+".join(f"between(t,{a},{b})" for a, b in res["keep_intervals"])
        print("  FFmpeg keep filter (review before running):")
        print(f"    -vf \"select='{expr}',setpts=N/FRAME_RATE/TB\" -af \"aselect='{expr}',asetpts=N/SR/TB\"\n")


if __name__ == "__main__":
    main()

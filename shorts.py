#!/usr/bin/env python3
"""shorts.py - find self-contained 20-55s Short candidates inside a long video transcript (NEW in v2.0).

Scores contiguous transcript windows using:
- Self-contained opening (does not start with dangling pronouns/conjunctions like "and", "so", "that's why")
- Hook strength of the opening line (reuses yt-script/hookscore.py)
- Clean closing punctuation (. ! ?)
- Word density / speaking pace

Usage:
    python3 shorts.py transcript.srt
    python3 shorts.py transcript.srt --min-sec 20 --max-sec 55 --top 5 --json
"""

import argparse
import json
import os
import re
import sys
from typing import Any, Dict, List

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
sys.path.insert(0, os.path.join(HERE, "..", "yt-script"))
from yt_common import format_mmss, load_transcript, tokenize  # noqa: E402
from hookscore import score as score_hook  # noqa: E402

DANGLING_START = re.compile(r"^(and|but|so|because|which|that'?s why|it also|this also|then)\b", re.I)


def find_candidates(
    path: str,
    min_sec: float = 20.0,
    max_sec: float = 55.0,
    top: int = 5,
) -> List[Dict[str, Any]]:
    cues = load_transcript(path)
    if not cues:
        raise ValueError("no cues found in transcript")

    candidates: List[Dict[str, Any]] = []
    n = len(cues)
    for i in range(n):
        start_t = cues[i][0]
        first_line = cues[i][2].strip()
        if not first_line:
            continue
        best_j = None
        for j in range(i, n):
            dur = cues[j][1] - start_t
            if dur > max_sec:
                break
            if dur >= min_sec:
                last_txt = cues[j][2].strip()
                if last_txt.endswith((".", "!", "?")):
                    best_j = j
        if best_j is None:
            continue

        end_t = cues[best_j][1]
        dur = end_t - start_t
        span_text = " ".join(c[2] for c in cues[i:best_j + 1])
        wc = len(tokenize(span_text))
        hs = score_hook(first_line)
        s = hs["verdict"]
        notes: List[str] = []
        if DANGLING_START.match(first_line):
            s -= 18
            notes.append("rewrite first line (dangling transition)")
        else:
            s += 8
        if cues[best_j][2].strip().endswith((".", "!", "?")):
            s += 8
        wpm = wc / (dur / 60.0) if dur > 0 else 0
        if 120 <= wpm <= 190:
            s += 8
        elif wpm < 95:
            s -= 10
            notes.append("slow pace - trim pauses")

        candidates.append({
            "start": round(start_t, 2),
            "end": round(end_t, 2),
            "label": f"{format_mmss(start_t)}-{format_mmss(end_t)}",
            "duration": round(dur, 1),
            "words": wc,
            "wpm": round(wpm, 1),
            "opening_line": first_line,
            "closing_line": cues[best_j][2].strip(),
            "hook_score": hs["verdict"],
            "score": max(0, min(100, round(s))),
            "notes": notes,
        })

    # Greedy non-overlapping top selection
    candidates.sort(key=lambda c: (-c["score"], c["start"]))
    picked: List[Dict[str, Any]] = []
    for cand in candidates:
        if len(picked) >= top:
            break
        if all(cand["end"] <= p["start"] or cand["start"] >= p["end"] for p in picked):
            picked.append(cand)
    return picked


def main() -> None:
    ap = argparse.ArgumentParser(description="Extract self-contained Short candidates from transcript (v2.0).")
    ap.add_argument("transcript", help="Path to .srt, .vtt, or Whisper .json")
    ap.add_argument("--min-sec", type=float, default=20.0, help="Min Short duration (default: 20s)")
    ap.add_argument("--max-sec", type=float, default=55.0, help="Max Short duration (default: 55s)")
    ap.add_argument("--top", type=int, default=5, help="Max candidates to return (default: 5)")
    ap.add_argument("--json", action="store_true", help="Output JSON")
    args = ap.parse_args()

    if not os.path.exists(args.transcript):
        sys.exit(f"error: file not found: {args.transcript}")
    try:
        out = find_candidates(args.transcript, min_sec=args.min_sec, max_sec=args.max_sec, top=args.top)
    except ValueError as exc:
        sys.exit(f"error: {exc}")

    if args.json:
        print(json.dumps(out, indent=2))
        return

    print(f"\n  Top {len(out)} Short candidate(s) from {args.transcript}\n")
    for idx, c in enumerate(out, 1):
        note_str = f"  [{'; '.join(c['notes'])}]" if c["notes"] else ""
        print(f"  {idx}. {c['label']} ({c['duration']}s, score {c['score']}, hook {c['hook_score']}, {c['wpm']:.0f} WPM){note_str}")
        print(f"     OPEN : {c['opening_line'][:100]}")
        print(f"     CLOSE: {c['closing_line'][:100]}")
    print()


if __name__ == "__main__":
    main()

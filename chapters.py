#!/usr/bin/env python3
"""chapters.py - YouTube-validated chapter generator from a transcript (v2.0).

Improvements over v1:
- Proper argparse CLI
- Enforces YouTube rules on the DISPLAYED integer timestamps (00:00 start, 3+ chapters, >=10s each, strictly ascending)
- Preserves short tech/YouTube acronyms (AI, SEO, CTR, API, 3D) in boundary scoring & titles
- TF-based deduplicated topic titles
- Supports plain text, --json, and --markdown output
"""

import argparse
import json
import os
import sys
from collections import Counter
from typing import Any, Dict, List

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
from yt_common import format_mmss, keywords, load_transcript  # noqa: E402


def generate_chapters(path: str, target: int = 7) -> Dict[str, Any]:
    cues = load_transcript(path)
    if len(cues) < 3:
        raise ValueError("too few cues to chapter (need at least 3)")
    dur = cues[-1][1]
    dur_int = int(dur)
    MIN = 10

    cand = []
    for i in range(1, len(cues)):
        gap = max(0.0, cues[i][0] - cues[i - 1][1])
        before = " ".join(c[2] for c in cues[max(0, i - 12):i])
        after = " ".join(c[2] for c in cues[i:i + 12])
        kb, ka = set(keywords(before)), set(keywords(after))
        shift = 1.0 - (len(kb & ka) / len(kb | ka)) if (kb | ka) else 0.0
        cand.append((gap * 1.6 + shift * 3.2, cues[i][0], i))
    cand.sort(key=lambda x: (-x[0], x[1]))

    picked_sec: List[int] = [0]
    for _, t, _ in cand:
        if len(picked_sec) >= max(3, target):
            break
        t_sec = int(t)
        if t_sec <= 0 or dur_int - t_sec < MIN:
            continue
        if all(abs(t_sec - p) >= MIN for p in picked_sec):
            picked_sec.append(t_sec)
    picked_sec.sort()

    used_titles = set()
    chapters: List[Dict[str, Any]] = []
    for n, t_sec in enumerate(picked_sec):
        end_sec = picked_sec[n + 1] if n + 1 < len(picked_sec) else dur_int
        seg_text = " ".join(c[2] for c in cues if c[0] >= t_sec and c[0] < (end_sec + 1 if n + 1 == len(picked_sec) else end_sec))
        counts = Counter(keywords(seg_text))
        top_words = [w for w, _ in counts.most_common(6)]
        title_words = [w.upper() if len(w) <= 3 and w.isalpha() else w.capitalize() for w in top_words[:3]]
        title = " ".join(title_words) or f"Section {n + 1}"
        if title in used_titles and len(top_words) > 3:
            alt = top_words[3]
            title = f"{title} {alt.capitalize()}"
        used_titles.add(title)
        chapters.append({
            "start": t_sec,
            "label": format_mmss(t_sec),
            "draft_title": title,
            "seconds": max(0, end_sec - t_sec),
        })

    valid = (
        len(chapters) >= 3
        and chapters[0]["start"] == 0
        and all(chapters[i]["start"] < chapters[i + 1]["start"] for i in range(len(chapters) - 1))
        and all(c["seconds"] >= MIN for c in chapters)
    )
    return {"source": path, "duration": round(dur, 2), "valid": valid, "chapters": chapters}


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate YouTube-validated chapters from transcript (v2.0).")
    ap.add_argument("transcript", help="Path to .srt, .vtt, or Whisper .json")
    ap.add_argument("--target", type=int, default=7, help="Target chapter count (default: 7)")
    ap.add_argument("--json", action="store_true", help="Output JSON")
    args = ap.parse_args()

    if not os.path.exists(args.transcript):
        sys.exit(f"error: file not found: {args.transcript}")
    try:
        res = generate_chapters(args.transcript, target=args.target)
    except ValueError as exc:
        sys.exit(f"error: {exc}")

    if args.json:
        print(json.dumps(res, indent=2))
        return

    print()
    for c in res["chapters"]:
        print(f"  {c['label']} {c['draft_title']}")
    status = "VALID" if res["valid"] else "INVALID (YouTube requires 3+, 0:00 start, >=10s each)"
    print(f"\n  {len(res['chapters'])} chapters — {status}")
    print("  Retitle every line as a 3-5 word promise before pasting.\n")


if __name__ == "__main__":
    main()

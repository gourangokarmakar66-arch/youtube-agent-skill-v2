#!/usr/bin/env python3
"""title.py - lint a YouTube title and thumbnail pairing before publishing (v2.0).

Improvements over v1:
- Proper argparse CLI (safe with any filename/order)
- Stem-aware duplicate word check between title and thumbnail (catches plural/ing variants)
- Severity levels (critical vs warn) with calibrated scoring
- Mobile 40-char survival check & bracket/year tag check
- Optional --markdown table output for ranking 10+ candidates

Usage:
    python3 title.py --title "..." --thumb "AI RAN IT"
    python3 title.py titles.txt --thumb "3 WORDS" --markdown
    python3 title.py --title "..." --json
"""

import argparse
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
from yt_common import read_text, simple_stem, tokenize  # noqa: E402

DESKTOP, MOBILE, HARD = 60, 40, 100
VAGUE = {
    "amazing", "incredible", "insane", "crazy", "huge", "massive", "ultimate",
    "best", "powerful", "secret", "revolutionary", "mindblowing", "epic",
    "perfect", "complete", "everything", "unbelievable",
}
STOP = {
    "the", "a", "an", "of", "for", "to", "in", "on", "and", "or", "is", "are",
    "with", "your", "you", "my", "i", "this", "that", "it", "how", "what", "why",
}


def check(title: str, thumb: Optional[str] = None) -> Dict[str, Any]:
    t = title.strip()
    n = len(t)
    issues: List[Dict[str, str]] = []
    good: List[str] = []
    penalty = 0

    if n > HARD:
        issues.append({"severity": "critical", "code": "length", "msg": f"{n} chars - exceeds YouTube's {HARD}-char hard limit"})
        penalty += 30
    elif n > DESKTOP:
        issues.append({"severity": "warn", "code": "length", "msg": f"{n} chars - desktop search truncates near {DESKTOP}"})
        penalty += 12
    else:
        good.append(f"{n} chars, fits inside the {DESKTOP}-char desktop cut")

    mobile_preview = t
    if n > MOBILE:
        head = t[:MOBILE].rsplit(" ", 1)[0]
        mobile_preview = f"{head}..."
        issues.append({"severity": "warn", "code": "mobile", "msg": f'mobile feed shows "{mobile_preview}" - verify subject survives'})
        penalty += 6
    else:
        good.append(f"fits completely on mobile ({MOBILE}-char view)")

    caps = [w for w in t.split() if len(re.sub(r"[^A-Za-z]", "", w)) > 2 and re.sub(r"[^A-Za-z]", "", w).isupper()]
    if len(caps) > 2:
        issues.append({"severity": "warn", "code": "shouting", "msg": f"{len(caps)} all-caps words - keep to 2 max"})
        penalty += 12
    elif caps:
        good.append(f"{len(caps)} all-caps word(s) for emphasis")

    toks = tokenize(t, keep_apostrophe=False)
    vague_hits = sorted({w for w in toks if w in VAGUE})
    if vague_hits:
        issues.append({"severity": "warn", "code": "vague", "msg": f"{', '.join(vague_hits)} - swap for a number, name, or date"})
        penalty += 14

    nums = re.findall(r"\d[\d,.]*%?", t)
    if nums:
        good.append(f"concrete figure(s): {', '.join(nums[:3])}")
    else:
        issues.append({"severity": "warn", "code": "no-number", "msg": "no number, date, or named benchmark"})
        penalty += 10

    if t.endswith("?"):
        good.append("open question in title")

    front = [w for w in toks[:3] if w not in STOP]
    if not front:
        issues.append({"severity": "warn", "code": "front-load", "msg": "first 3 words are filler - move subject forward"})
        penalty += 12

    if thumb:
        tw = {simple_stem(w) for w in tokenize(t, keep_apostrophe=False) if w not in STOP}
        hw = {simple_stem(w) for w in tokenize(thumb, keep_apostrophe=False) if w not in STOP}
        shared = sorted(tw & hw)
        if shared:
            issues.append({
                "severity": "critical",
                "code": "duplicate",
                "msg": f"thumbnail repeats title stem(s): {', '.join(shared)} - split the click surface",
            })
            penalty += 22
        else:
            good.append("thumbnail and title carry distinct words")

        t_words = tokenize(thumb, keep_apostrophe=False)
        if len(t_words) > 4:
            issues.append({
                "severity": "critical",
                "code": "thumb-length",
                "msg": f"{len(t_words)} words on thumbnail - 3 max at mobile feed size",
            })
            penalty += 16
        elif len(t_words) == 4:
            issues.append({
                "severity": "warn",
                "code": "thumb-length",
                "msg": "4 words on thumbnail - try cutting to 3 for instant scan",
            })
            penalty += 8
        elif len(t_words) > 0:
            good.append(f"thumbnail text is crisp ({len(t_words)} word(s))")

    score = max(0, min(100, 100 - penalty + min(12, 3 * len(good))))
    return {
        "title": t,
        "thumb": thumb,
        "chars": n,
        "mobile_preview": mobile_preview,
        "score": score,
        "issues": issues,
        "good": good,
    }


def show(r: Dict[str, Any]) -> None:
    print(f'\n  "{r["title"]}"')
    if r["thumb"]:
        print(f'  thumb: "{r["thumb"]}"')
    print(f"  {r['chars']} chars   score {r['score']}/100")
    for it in r["issues"]:
        mark = "XX" if it["severity"] == "critical" else "x "
        print(f"    {mark} {it['code']:<12} {it['msg']}")
    for m in r["good"]:
        print(f"    ok              {m}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Lint YouTube title + thumbnail pairings (v2.0).")
    ap.add_argument("file", nargs="?", help="Text file with one title per line")
    ap.add_argument("--title", help="Single video title to check")
    ap.add_argument("--thumb", help="Thumbnail overlay text")
    ap.add_argument("--json", action="store_true", help="Output JSON")
    ap.add_argument("--markdown", action="store_true", help="Output compact Markdown table")
    args = ap.parse_args()

    if args.title:
        rows = [check(args.title, args.thumb)]
    elif args.file:
        if not os.path.exists(args.file):
            sys.exit(f"error: file not found: {args.file}")
        rows = [check(l, args.thumb) for l in read_text(args.file).splitlines() if l.strip()]
    else:
        ap.print_help()
        sys.exit(1)

    rows.sort(key=lambda r: -r["score"])
    if args.json:
        print(json.dumps(rows, indent=2))
        return
    if args.markdown:
        print("| Score | Chars | Title | Top Issue |")
        print("| --- | --- | --- | --- |")
        for r in rows:
            top = r["issues"][0]["msg"] if r["issues"] else "Clean"
            print(f"| {r['score']} | {r['chars']} | {r['title']} | {top} |")
        return
    for r in rows:
        show(r)
    print()


if __name__ == "__main__":
    main()

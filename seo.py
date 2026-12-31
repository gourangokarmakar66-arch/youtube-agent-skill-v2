#!/usr/bin/env python3
"""seo.py - validate YouTube description, tags, hashtags, and query alignment (NEW in v2.0).

Checks:
- Target search query coverage in title and first 2 lines (above the fold, ~150 chars)
- Description total length (YouTube limit: 5,000 chars)
- Tag count and combined character budget (YouTube limit: 500 chars)
- Hashtag count (flags >3 as clutter)
- Simple keyword stuffing check

Usage:
    python3 seo.py --title "..." --desc desc.txt --queries "youtube retention,fix hook" --tags "retention,youtube tips"
    python3 seo.py --title "..." --desc-text "..." --queries "q1,q2" --json
"""

import argparse
import json
import os
import re
import sys
from collections import Counter
from typing import Any, Dict, List

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
from yt_common import keywords, read_text, simple_stem  # noqa: E402

DESC_MAX = 5000
FOLD_CHARS = 150
TAG_CHAR_MAX = 500


def analyze_seo(
    title: str,
    description: str,
    queries: List[str],
    tags: List[str],
) -> Dict[str, Any]:
    desc = description.strip()
    first_lines = "\n".join(desc.splitlines()[:2]).strip()
    fold = desc[:FOLD_CHARS]
    issues: List[str] = []
    good: List[str] = []

    if len(desc) > DESC_MAX:
        issues.append(f"description exceeds YouTube's {DESC_MAX}-char limit ({len(desc)} chars)")
    elif len(desc) < 120:
        issues.append(f"description is very short ({len(desc)} chars) - add summary, links, and chapters")
    else:
        good.append(f"description length OK ({len(desc)}/{DESC_MAX} chars)")

    # Hashtags
    hashtags = re.findall(r"(?<!\w)#[A-Za-z0-9_]+", desc)
    if len(hashtags) > 3:
        issues.append(f"{len(hashtags)} hashtags found - stick to 3 max to avoid clutter")
    elif hashtags:
        good.append(f"{len(hashtags)} hashtag(s) used")

    # Tags (500-char YouTube budget)
    clean_tags = [t.strip() for t in tags if t.strip()]
    tag_chars = sum(len(t) for t in clean_tags) + max(0, len(clean_tags) - 1)
    if tag_chars > TAG_CHAR_MAX:
        issues.append(f"tags exceed YouTube's {TAG_CHAR_MAX}-char budget ({tag_chars} chars)")
    if len(clean_tags) > 15:
        issues.append(f"{len(clean_tags)} tags - 15 focused disambiguation tags is plenty")
    elif clean_tags:
        good.append(f"{len(clean_tags)} tags ({tag_chars}/{TAG_CHAR_MAX} chars)")

    # Query alignment
    title_stems = {simple_stem(w) for w in keywords(title)}
    fold_stems = {simple_stem(w) for w in keywords(first_lines + " " + fold)}
    query_report = []
    for q in queries:
        qs = [simple_stem(w) for w in keywords(q)]
        if not qs:
            continue
        in_title = sum(1 for w in qs if w in title_stems) / len(qs)
        in_fold = sum(1 for w in qs if w in fold_stems) / len(qs)
        ok = in_title >= 0.5 and in_fold >= 0.5
        query_report.append({
            "query": q,
            "title_coverage": round(in_title, 2),
            "above_fold_coverage": round(in_fold, 2),
            "ok": ok,
        })
        if not ok:
            issues.append(f'query "{q}" weak in title ({int(in_title*100)}%) or first 2 lines ({int(in_fold*100)}%)')

    # Stuffing check on non-stop keywords
    kws = keywords(desc)
    stuffed = []
    if len(kws) >= 25:
        counts = Counter(kws)
        for w, c in counts.most_common(3):
            if c / len(kws) > 0.12 and c >= 5:
                stuffed.append(f"{w} ({c}x)")
        if stuffed:
            issues.append(f"possible keyword stuffing: {', '.join(stuffed)}")

    score = max(0, min(100, 100 - 15 * len(issues) + 5 * len(good)))
    return {
        "title": title,
        "desc_chars": len(desc),
        "hashtags": hashtags,
        "tag_count": len(clean_tags),
        "tag_chars": tag_chars,
        "queries": query_report,
        "score": score,
        "issues": issues,
        "good": good,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Validate YouTube SEO metadata (v2.0).")
    ap.add_argument("--title", required=True, help="Video title")
    ap.add_argument("--desc", help="Path to description text file")
    ap.add_argument("--desc-text", help="Inline description text")
    ap.add_argument("--queries", default="", help="Comma-separated target search queries")
    ap.add_argument("--tags", default="", help="Comma-separated tags")
    ap.add_argument("--json", action="store_true", help="Output JSON")
    args = ap.parse_args()

    if args.desc and os.path.exists(args.desc):
        desc = read_text(args.desc)
    elif args.desc_text is not None:
        desc = args.desc_text
    else:
        sys.exit("error: provide --desc FILE or --desc-text TEXT")

    queries = [q.strip() for q in args.queries.split(",") if q.strip()]
    tags = [t.strip() for t in args.tags.split(",") if t.strip()]
    res = analyze_seo(args.title, desc, queries, tags)

    if args.json:
        print(json.dumps(res, indent=2))
        return

    print(f"\n  SEO CHECK   score {res['score']}/100   desc {res['desc_chars']} chars   tags {res['tag_count']} ({res['tag_chars']}/500 chars)\n")
    for q in res["queries"]:
        flag = "OK" if q["ok"] else "MISS"
        print(f"    [{flag:<4}] \"{q['query']}\"  title={int(q['title_coverage']*100)}%  above-fold={int(q['above_fold_coverage']*100)}%")
    for it in res["issues"]:
        print(f"    x  {it}")
    for g in res["good"]:
        print(f"    ok {g}")
    print()


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""hookscore.py - score a YouTube hook before you waste a take on it (v2.0).

Five core properties (0-100 each), weakest-link weighted (60% mean + 40% weakest), PLUS:
- Optional --title click-confirmation check (verifies the hook confirms the title's subject)
- Channel-intro leak detector ("hey guys welcome back", "before we get started", etc.)
- Spoken duration estimate at configurable WPM (default 150 wpm)
- Validated 21-formula classifier from hooks.json

Usage:
    python3 hookscore.py hooks.txt
    python3 hookscore.py --hook "one line" --title "Your Video Title"
    python3 hookscore.py --json --wpm 155 hooks.txt
"""

import argparse
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
from yt_common import load_hooks, keywords, read_text, simple_stem, tokenize  # noqa: E402

FORMULAS = load_hooks(os.path.join(HERE, "hooks.json"))

FILLER = {
    "basically", "actually", "literally", "just", "really", "very", "so", "kind",
    "sort", "like", "guys", "hey", "welcome", "today", "video", "subscribe", "channel",
}
VAGUE = {
    "amazing", "incredible", "insane", "crazy", "huge", "massive", "game", "changer",
    "secret", "powerful", "ultimate", "best", "revolutionary", "mind", "blowing",
    "unbelievable", "epic",
}
CONCRETE = re.compile(
    r"\b(\d[\d,.]*\s?(%|k|m|b|x|s|h|ms)?|\$\d[\d,.]*|\d+\s?(second|minute|hour|day|week|month|year)s?)\b",
    re.I,
)
YOU = re.compile(r"\b(you|your|you're|youre|yourself)\b", re.I)
STAKE = re.compile(
    r"\b(lose|lost|wasting|waste|quit|fail|broke|cost|risk|before|stop|never|die|dying|dead|wrong|mistake)\b",
    re.I,
)
CURIOSITY = re.compile(
    r"\b(why|how|what|which|until|before|but|nobody|almost|except|reason|actually|really|instead)\b",
    re.I,
)
INTRO_LEAK = re.compile(
    r"\b(hey guys|what'?s up|welcome back|before we (get started|begin|dive)|in this video i will|don'?t forget to subscribe|hit the bell|my name is)\b",
    re.I,
)

FIX = {
    "SPECIFICITY": "swap one adjective for a number, a name, or a date",
    "ADDRESS": "say 'you' in the first six words",
    "STAKES": "name what it costs them to keep doing it the current way",
    "CURIOSITY": "cut the half of the sentence that answers itself",
    "BREVITY": "aim for 9-24 words (~4-10s at 150 wpm); read it aloud in one breath",
}


def specificity(t: str) -> int:
    w = tokenize(t)
    if not w:
        return 0
    nums = len(CONCRETE.findall(t))
    vague = sum(1 for x in w if x in VAGUE)
    filler = sum(1 for x in w if x in FILLER)
    s = 34 + nums * 22 - vague * 16 - filler * 5
    s += min(18, 6 * sum(1 for x in t.split()[1:] if x[:1].isupper()))
    return max(0, min(100, s))


def address(t: str) -> int:
    n = len(YOU.findall(t))
    first = 30 if YOU.search(" ".join(t.split()[:6])) else 0
    return max(0, min(100, 26 + n * 20 + first))


def stakes(t: str) -> int:
    n = len(STAKE.findall(t))
    return max(0, min(100, 22 + n * 26 + (14 if CONCRETE.search(t) else 0)))


def curiosity(t: str) -> int:
    n = len(CURIOSITY.findall(t))
    q = 18 if t.strip().endswith("?") else 0
    closed = -18 if re.search(r"\b(because|so that|which means)\b", t, re.I) else 0
    return max(0, min(100, 24 + n * 17 + q + closed))


def brevity(t: str) -> int:
    n = len(tokenize(t))
    if n == 0:
        return 0
    if 9 <= n <= 24:
        return 100
    if n < 9:
        return max(30, 100 - (9 - n) * 11)
    return max(10, 100 - (n - 24) * 7)


PROPS = [
    ("SPECIFICITY", specificity),
    ("ADDRESS", address),
    ("STAKES", stakes),
    ("CURIOSITY", curiosity),
    ("BREVITY", brevity),
]


def classify(t: str) -> Tuple[str, int, List[str]]:
    scored = []
    for f in FORMULAS:
        hits = sum(1 for p in f.get("match", []) if re.search(p, t, re.I))
        if hits:
            scored.append((hits, f["name"]))
    scored.sort(key=lambda x: (-x[0], x[1]))
    if not scored:
        return "Unclassified", 0, []
    return scored[0][1], scored[0][0], [name for _, name in scored[:3]]


def check_click_confirmation(hook: str, title: str) -> Dict[str, Any]:
    tk = {simple_stem(w) for w in keywords(title)}
    hk = {simple_stem(w) for w in keywords(hook)}
    overlap = sorted(tk & hk)
    ratio = round(len(overlap) / len(tk), 2) if tk else 0.0
    return {
        "title": title,
        "confirmed": len(overlap) > 0,
        "overlap": overlap,
        "coverage": ratio,
    }


def score(t: str, title: Optional[str] = None, wpm: int = 150) -> Dict[str, Any]:
    t = t.strip()
    parts = {name: fn(t) for name, fn in PROPS}
    vals = list(parts.values())
    raw_verdict = 0.6 * (sum(vals) / len(vals)) + 0.4 * min(vals)

    warnings: List[str] = []
    intro_hit = INTRO_LEAK.search(t)
    if intro_hit:
        raw_verdict -= 18
        warnings.append(f'intro-leak: "{intro_hit.group(0)}" causes 0:08-0:30 drop-offs')

    click_check = None
    if title:
        click_check = check_click_confirmation(t, title)
        if not click_check["confirmed"]:
            raw_verdict -= 10
            warnings.append("click-mismatch: hook does not echo any subject keyword from the title")

    verdict = max(0, min(100, round(raw_verdict)))
    wc = len(tokenize(t))
    est_seconds = round((wc / max(60, wpm)) * 60, 1)
    fname, hits, alts = classify(t)
    weakest = min(parts, key=parts.get)

    return {
        "hook": t,
        "word_count": wc,
        "est_seconds": est_seconds,
        "properties": parts,
        "verdict": verdict,
        "band": "STRONG" if verdict >= 72 else "WORKABLE" if verdict >= 55 else "WEAK",
        "formula": fname,
        "matched": hits,
        "alt_formulas": alts[1:],
        "weakest": weakest,
        "fix": FIX[weakest],
        "warnings": warnings,
        "click_confirmation": click_check,
    }


def print_report(r: Dict[str, Any]) -> None:
    print(f"\n  {r['hook']}")
    print(f"  {'-' * min(72, max(20, len(r['hook'])))}")
    for k, v in r["properties"].items():
        print(f"    {k:<12} {v:3d}  {'#' * (v // 5)}")
    print(f"    {'VERDICT':<12} {r['verdict']:3d}  {r['band']}   ({r['word_count']} words, ~{r['est_seconds']}s)")
    if r["matched"]:
        extra = f"  | also: {', '.join(r['alt_formulas'])}" if r["alt_formulas"] else ""
        print(f"    formula      {r['formula']} ({r['matched']} pattern{'s' if r['matched'] != 1 else ''}){extra}")
    else:
        print("    formula      Unclassified (usually a summary, not a hook)")
    print(f"    weakest      {r['weakest']} - {r['fix']}")
    if r["click_confirmation"] is not None:
        cc = r["click_confirmation"]
        state = "OK" if cc["confirmed"] else "MISS"
        detail = f"overlap={', '.join(cc['overlap'])}" if cc["overlap"] else "no shared topic words"
        print(f"    title-sync   [{state}] {detail} ({int(cc['coverage']*100)}% coverage)")
    for w in r["warnings"]:
        print(f"    ! warning    {w}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Score YouTube hooks (v2.0 heuristic panel).")
    ap.add_argument("file", nargs="?", help="Text file with one hook per line")
    ap.add_argument("--hook", help="Score a single hook string")
    ap.add_argument("--title", help="Video title to verify click confirmation")
    ap.add_argument("--wpm", type=int, default=150, help="Speaking rate for duration estimate (default: 150)")
    ap.add_argument("--json", action="store_true", help="Output JSON")
    args = ap.parse_args()

    if args.hook:
        lines = [args.hook]
    elif args.file:
        if not os.path.exists(args.file):
            sys.exit(f"error: file not found: {args.file}")
        lines = [l.strip() for l in read_text(args.file).splitlines() if l.strip()]
    else:
        ap.print_help()
        sys.exit(1)

    if not lines:
        sys.exit("error: no hooks provided")

    out = [score(t, title=args.title, wpm=args.wpm) for t in lines]
    out.sort(key=lambda r: -r["verdict"])

    if args.json:
        print(json.dumps(out, indent=2))
        return

    for r in out:
        print_report(r)
    if len(out) > 1:
        print(f"\n  winner: {out[0]['hook']}  ({out[0]['verdict']}, {out[0]['band']})\n")


if __name__ == "__main__":
    main()

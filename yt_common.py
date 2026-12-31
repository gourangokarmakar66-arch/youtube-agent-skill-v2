#!/usr/bin/env python3
"""yt_common.py - Shared zero-dependency utilities for YouTube Agent Skills v2.

Provides:
- UTF-8 safe file reading (JSON, text)
- SRT / VTT / Whisper JSON transcript loading & timestamp formatting
- Interval merging (prevents double-counting overlapping EDL cuts)
- Lightweight stemming & tokenization preserving numbers and short tech acronyms (AI, SEO, 3D, CTR)
- Cross-platform voice profile & channel config discovery (Gemini, Claude, local repo, env vars)
- Validated hooks.json loader
"""

import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_HOOKS_PATH = os.path.join(REPO_ROOT, "skills", "yt-script", "hooks.json")

STOPWORDS = {
    "the", "a", "an", "of", "for", "to", "in", "on", "and", "or", "is", "are",
    "was", "were", "be", "been", "being", "with", "this", "that", "it", "its",
    "as", "at", "by", "from", "you", "your", "youre", "i", "my", "we", "our",
    "they", "them", "their", "he", "she", "his", "her", "but", "so", "if",
    "then", "than", "there", "here", "what", "which", "who", "how", "when",
    "where", "why", "not", "no", "yes", "do", "does", "did", "just", "really",
    "very", "like", "about", "into", "over", "out", "up", "down", "can",
    "could", "will", "would", "should", "have", "has", "had", "get", "got",
    "make", "made", "go", "going", "went", "one", "two", "also", "more",
    "some", "any", "all", "very", "much", "too", "only", "even", "now",
}

SHORT_KEEP = {
    "ai", "ar", "vr", "xr", "3d", "4k", "8k", "hd", "ui", "ux", "seo", "ctr",
    "avd", "rpm", "cpm", "api", "cli", "pdf", "csv", "srt", "vtt", "sql", "css",
    "llm", "gpt", "mcp", "tts", "sfx", "bgm", "edl", "fps", "diy", "faq", "roi",
    "b2b", "ios", "mac", "app", "ads",
}


def read_text(path: str) -> str:
    """Read a text file as UTF-8 with safe replacement."""
    with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
        return fh.read()


def read_json(path: str) -> Any:
    """Read a JSON file as UTF-8."""
    with open(path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def parse_ts(s: str) -> float:
    """Parse SRT/VTT timestamp ('HH:MM:SS,mmm' or 'MM:SS.mmm') into seconds."""
    s = s.strip().replace(",", ".")
    parts = s.split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    return float(parts[0])


def format_mmss(t: float) -> str:
    """Format seconds as M:SS or H:MM:SS using floor integer seconds."""
    sec = max(0, int(t))
    h, m, s = sec // 3600, (sec % 3600) // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def format_mmss_pad(t: float) -> str:
    """Format seconds as MM:SS or H:MM:SS (e.g. 00:00)."""
    sec = max(0, int(t))
    h, m, s = sec // 3600, (sec % 3600) // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def load_transcript(path: str) -> List[Tuple[float, float, str]]:
    """Load timestamped cues from .srt, .vtt, or Whisper-style .json."""
    raw = read_text(path)
    if path.lower().endswith(".json"):
        data = json.loads(raw)
        segs = data.get("segments", data if isinstance(data, list) else [])
        out: List[Tuple[float, float, str]] = []
        for s in segs:
            txt = (s.get("text") or "").strip()
            if not txt:
                continue
            start = float(s.get("start", 0.0))
            end = float(s.get("end", start))
            if end >= start:
                out.append((start, end, txt))
        out.sort(key=lambda c: c[0])
        return out

    cues: List[List[Any]] = []
    cur: Optional[List[Any]] = None
    ts_re = re.compile(r"^\s*(\d[\d:.,]+)\s*-->\s*(\d[\d:.,]+)")
    tag_re = re.compile(r"<[^>]+>")
    for line in raw.splitlines():
        m = ts_re.match(line)
        if m:
            start, end = parse_ts(m.group(1)), parse_ts(m.group(2))
            cur = [start, max(start, end), []]
            cues.append(cur)
        elif cur is not None:
            stripped = line.strip()
            if not stripped:
                cur = None
                continue
            if stripped.isdigit() and not cur[2]:
                continue
            if stripped.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")):
                continue
            cleaned = tag_re.sub("", stripped).strip()
            if cleaned:
                cur[2].append(cleaned)

    result = [(a, b, " ".join(parts)) for a, b, parts in cues if parts]
    result.sort(key=lambda c: c[0])
    return result


def simple_stem(word: str) -> str:
    """Tiny deterministic English suffix stripper for duplicate/query matching."""
    w = word.lower().strip("'")
    if len(w) <= 3:
        return w
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("ing") and len(w) > 5:
        return w[:-3]
    if w.endswith("ed") and len(w) > 4:
        return w[:-2]
    if w.endswith("es") and len(w) > 4 and w[-3] in "sxzho":
        return w[:-2]
    if w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        return w[:-1]
    return w


def tokenize(text: str, keep_apostrophe: bool = True) -> List[str]:
    """Lowercase alphanumeric tokens preserving digits and optional apostrophes."""
    pat = r"[a-z0-9']+" if keep_apostrophe else r"[a-z0-9]+"
    return re.findall(pat, (text or "").lower())


def keywords(text: str, min_len: int = 3) -> List[str]:
    """Extract content keywords preserving short tech/YouTube acronyms."""
    out = []
    for tok in tokenize(text, keep_apostrophe=False):
        if tok in STOPWORDS:
            continue
        if tok in SHORT_KEEP or len(tok) >= min_len or any(ch.isdigit() for ch in tok):
            out.append(tok)
    return out


def merge_intervals(intervals: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    """Merge overlapping or touching [start, end] intervals."""
    valid = sorted((a, b) for a, b in intervals if b > a)
    if not valid:
        return []
    merged: List[List[float]] = [[valid[0][0], valid[0][1]]]
    for s, e in valid[1:]:
        if s <= merged[-1][1]:
            if e > merged[-1][1]:
                merged[-1][1] = e
        else:
            merged.append([s, e])
    return [(a, b) for a, b in merged]


def load_hooks(path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Load hook formulas from hooks.json."""
    target = path or DEFAULT_HOOKS_PATH
    data = read_json(target)
    return data.get("hooks", [])


def find_voice_profile() -> Optional[str]:
    """Locate voice.md across env var, repo, Gemini, and Claude paths."""
    candidates = [
        os.environ.get("YOUTUBE_VOICE_PATH", ""),
        os.path.join(os.getcwd(), "voice.md"),
        os.path.expanduser("~/.gemini/youtube/voice.md"),
        os.path.expanduser("~/.claude/youtube/voice.md"),
        os.path.join(REPO_ROOT, "templates", "voice.md"),
    ]
    for p in candidates:
        if p and os.path.isfile(p):
            return p
    return None


def find_channel_config() -> Optional[str]:
    """Locate channel.json across env var, cwd, Gemini, Claude, and repo templates."""
    candidates = [
        os.environ.get("YOUTUBE_CHANNEL_CONFIG", ""),
        os.path.join(os.getcwd(), "channel.json"),
        os.path.expanduser("~/.gemini/youtube/channel.json"),
        os.path.expanduser("~/.claude/youtube/channel.json"),
        os.path.join(REPO_ROOT, "templates", "channel.json"),
    ]
    for p in candidates:
        if p and os.path.isfile(p):
            return p
    return None

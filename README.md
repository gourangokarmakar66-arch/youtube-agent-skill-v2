# YouTube Agent Skills (v2.0)

Eleven zero-dependency skills and **8 Python 3 tools** that run a YouTube channel workflow across
**Gemini** and **Claude Code**. Based on the original MIT-licensed
[youtube-agent-skill](https://github.com/Jakeschincariol/youtube-agent-skill) by Jake Schincariol,
substantially upgraded for accuracy, bug fixes, shared architecture, testing, and Gemini compatibility.

**Nothing publishes automatically.** Every skill drafts, lints, analyzes, and hands you a
copy-ready block ending with: **ship it, or change it?**

## What's New in v2.0

- **Shared library (`lib/yt_common.py`):** unified UTF-8 transcript/JSON/CSV parsing, interval
  merging, stemming, short-acronym preservation (`AI`, `SEO`, `CTR`, `API`, `3D`), and cross-platform
  voice/config discovery.
- **2 brand-new Python tools:**
  - `skills/yt-seo/seo.py` — validates above-the-fold query coverage, description length, tag budget
    (500 chars), hashtag cap (3 max), and stuffing.
  - `skills/yt-shorts/shorts.py` — extracts self-contained 20–55s Short candidates with hook scores,
    dangling-start checks, and WPM pacing.
- **6 substantially upgraded Python tools:** bug fixes (CLI `argparse`, overlapping EDL cut
  double-counting, displayed-second chapter validation, zero-duration guards, UTF-8 encoding), plus
  click-confirmation checks (`hookscore.py --title`), intro-leak penalties, Shorts/Long-form bucket
  separation & leave-one-out medians (`swipe.py --loo`), rewatch spike detection (`retention.py`),
  and FFmpeg keep-range export (`deadair.py --ffmpeg`).
- **Automated test suite (`tests/test_all.py`):** covers all 8 tools, `lib/yt_common.py`, and
  `hooks.json` regex validity.
- **Gemini & Claude compatible:** shared `templates/channel.json`, `templates/voice.md`,
  `templates/thumbnail-brief.md`, `templates/weekly-plan.md`, `templates/workflows.md`, and
  `docs/GEMINI_SETUP.md`.

## The 11 Skills

| Skill | Tool(s) | What it does |
| --- | --- | --- |
| `yt-script` | `hookscore.py`, `hooks.json` | 5 hooks off 21 formulas scored with click-confirmation & intro-leak checks, plus beat-by-beat script |
| `yt-package` | `title.py` | Title + thumbnail pairing linted for truncation, stem-aware duplication, and severity |
| `yt-edit` | `deadair.py` | Overlap-safe EDL (dead air, filler, retakes), WPM stats, and FFmpeg keep filter |
| `yt-chapters` | `chapters.py` | YouTube-valid chapter boundaries checked on integer display timestamps |
| `yt-retention` | `retention.py` | Hook leak, cliffs, slide rate, outro leak, and **rewatch spikes** with transcript quotes |
| `yt-viral` | `swipe.py` | Niche outliers by own-channel median (Shorts vs Long-form separated), LOO option, velocity |
| `yt-seo` | `seo.py` *(new)* | Description fold, 500-char tag budget, hashtag cap, and query alignment validator |
| `yt-shorts` | `shorts.py` *(new)* | Non-overlapping 20–55s Short candidates scored for standalone openings & hook strength |
| `yt-comment` | — | Triage into Questions / Corrections / Praise / Bait + concise voice-matched replies |
| `yt-plan` | — | Realistic weekly upload plan sized to available hours & half-made assets |
| `yt-audit` | *(chains tools)* | Channel review ending in **ONE** highest-leverage fix |

## Quick Start

```bash
# Run the test suite
python3 -m unittest discover -s tests -v

# Example tool runs
python3 skills/yt-script/hookscore.py --hook "97% of channels quit before video 30. Here is why." --title "Why 97% of Channels Quit"
python3 skills/yt-package/title.py --title "I Fixed 40% Hook Drop in 7 Days" --thumb "ZERO INTRO"
python3 skills/yt-edit/deadair.py transcript.srt --floor 0.45 --ffmpeg
python3 skills/yt-chapters/chapters.py transcript.srt --target 7
python3 skills/yt-retention/retention.py retention.csv --duration 600 --transcript transcript.srt
python3 skills/yt-viral/swipe.py collected.json --min 2.0 --loo
python3 skills/yt-seo/seo.py --title "..." --desc desc.txt --queries "q1,q2" --tags "t1,t2"
python3 skills/yt-shorts/shorts.py transcript.srt --min-sec 20 --max-sec 55 --top 5
```

## License & Attribution

MIT License — Copyright (c) 2026 Jake Schincariol (original v1.0). See [`LICENSE`](LICENSE).
All v2.0 upgrades are documented in [`CHANGELOG.md`](CHANGELOG.md).

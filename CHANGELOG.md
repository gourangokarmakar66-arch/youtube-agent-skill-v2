# Changelog

## v2.0.0

### Added
- `lib/yt_common.py`: shared zero-dependency library (UTF-8 I/O, SRT/VTT/Whisper JSON loader,
  interval merging, stemming, acronym-preserving tokenizer, Gemini/Claude voice & config discovery).
- `skills/yt-seo/seo.py`: validates description length, above-the-fold query coverage, 500-char tag
  budget, hashtag count, and keyword stuffing.
- `skills/yt-shorts/shorts.py`: extracts non-overlapping 20–55s Short candidates scored via
  `hookscore.py`, dangling-opening detection, and WPM pacing.
- `templates/channel.json`, `templates/thumbnail-brief.md`, `templates/weekly-plan.md`,
  `templates/workflows.md`.
- `docs/GEMINI_SETUP.md` and `docs/LIMITATIONS.md`.
- `tests/test_all.py`: automated unit + CLI integration test suite.

### Fixed
- **All 6 original Python tools:** replaced brittle manual `sys.argv` filtering with `argparse`
  (fixes numeric-filename drops, flag-before-path bugs, and missing-arg `IndexError` crashes) and
  enforced UTF-8 file reading.
- **`deadair.py`:** merged overlapping `FILLER`/`DEAD`/`REPEAT` intervals so removed time is never
  double-counted; guarded against zero duration; added WPM and `--ffmpeg` keep-filter export.
- **`chapters.py`:** validated YouTube rules (`0:00` start, 3+ chapters, `>=10s` each, strictly
  ascending) against *displayed integer seconds*; preserved short acronyms (`AI`, `SEO`, `CTR`).
- **`title.py`:** stem-aware title/thumbnail duplicate detection; critical vs. warn severities;
  `--markdown` table output.
- **`hookscore.py`:** added `--title` click-confirmation check, channel-intro leak penalty, WPM
  duration estimate, and fixed duplicate `m` in `CONCRETE` regex.
- **`hooks.json`:** fixed duplicate `ed` typo in `the-teardown` regex and broadened
  `someone-elses-result` pattern.
- **`retention.py`:** added rewatch spike detection (`>= +0.5%`), outro leak metric (final 10%),
  and safe `--duration` flag ordering.
- **`swipe.py`:** separated Shorts (`<=60s`) and Long-form (`>60s`) median buckets; added URL/title
  deduplication, `--loo` leave-one-out median, `views_per_day` velocity, and formula median summary.

### Preserved
- All 11 original skills (`yt-audit`, `yt-chapters`, `yt-comment`, `yt-edit`, `yt-package`,
  `yt-plan`, `yt-retention`, `yt-script`, `yt-seo`, `yt-shorts`, `yt-viral`).
- Original MIT License and attribution to Jake Schincariol.
- Strict human-approval gate (nothing publishes automatically) and no fabricated analytics policy.

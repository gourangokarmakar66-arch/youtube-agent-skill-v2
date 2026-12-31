# Known Limitations & Missing Integrations

Honest documentation of what this pack does **not** do:

1. **No automatic YouTube publishing or OAuth API integration.** Every skill outputs copy-ready
   text or JSON and ends with the human-approval gate (`ship it, or change it?`).
2. **No built-in YouTube Analytics API or scraper.** `retention.py` reads exported Studio CSVs;
   `swipe.py` reads publicly collected JSON (e.g., from `yt-dlp --flat-playlist -J` or manual input).
3. **`hookscore.py` is a heuristic, not a virality predictor.** A low score reliably flags weak
   drafts; a high score does not guarantee views.
4. **`swipe.py` formula matching reads title wording only.** It cannot prove why a video succeeded
   (thumbnails, topic timing, watch history, and promotion all affect views).
5. **`deadair.py` and `shorts.py` read transcripts, not video pixels.** Silent visual demos,
   screen-recordings, and B-roll will look like "dead air" in a transcript — always review cuts
   against actual footage before rendering.
6. **English-primary heuristics.** Stemming, stopwords, filler regexes, and `hooks.json` patterns
   are tuned for English transcripts and titles.
7. **No automatic thumbnail image analysis.** Thumbnail visual legibility checks at ~168px mobile
   width require human review or a vision-capable model inspecting the rendered image.
8. **Optional external tools not bundled:** `yt-dlp` (for public listing collection), `ffmpeg`
   (for media rendering), and Whisper (for transcription). All 8 Python scripts themselves run on
   clean Python 3 stdlib with zero external dependencies.

# End-to-End YouTube Production Workflows

All 11 skills chain cleanly together. Use the workflow that matches what you're doing today.

## Workflow A: New Anchor Video (Idea → Upload-Ready)

1. **`/yt-viral`** — Collect public competitor videos (4+ per channel, Shorts separated from
   Long-form) and run `swipe.py --min 2.0` to spot outlier formats.
2. **`/yt-package`** — Write 10 title + thumbnail pairings and lint them with `title.py`. Lock the
   promise **before** scripting.
3. **`/yt-script`** — Write 5 hooks off `hooks.json`, score them with `hookscore.py --title "..."`
   (verifies click confirmation!), keep the top 2, and write the full beat-by-beat script.
4. *(Record footage & generate transcript `.srt` / `.vtt` / Whisper `.json`)*
5. **`/yt-edit`** — Run `deadair.py transcript.srt --floor 0.45 --ffmpeg` to get an overlap-free
   EDL (and optional FFmpeg filter helper).
6. **`/yt-chapters`** — Run `chapters.py transcript.srt --target 7` to generate YouTube-valid
   chapter boundaries, then retitle each line as a 3–5 word promise.
7. **`/yt-seo`** — Run `seo.py` to validate target queries in title + first 2 description lines,
   500-char tag budget, and hashtag limits.
8. **`/yt-shorts`** — Run `shorts.py transcript.srt` to surface self-contained 20–55s Short
   candidates, rewrite each first line, and score with `hookscore.py`.

## Workflow B: Post-Publish Review (48h – 7d After Upload)

1. **`/yt-comment`** — Triage comments (Questions / Corrections / Praise / Bait), draft concise
   voice-matched replies, and pick ONE comment to pin.
2. **`/yt-retention`** — Export Studio Audience Retention CSV and run
   `retention.py retention.csv --duration <sec> --transcript transcript.srt` to spot hook leaks,
   cliffs, slide rate, and rewatch spikes (bonus Shorts candidates!).
3. **`/yt-audit`** — Periodically review the last 10 uploads and commit to **ONE** single fix.

## Workflow C: Weekly Operating Rhythm

- Run **`/yt-plan`** with your real available hours and half-made assets.
- Default sustainable cadence: **1 Anchor + 1 Cheap/Reactive + 3 Shorts cut from the Anchor**.

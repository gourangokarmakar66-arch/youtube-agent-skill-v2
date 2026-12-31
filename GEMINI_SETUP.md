# Using YouTube Agent Skills v2.0 with Gemini

## Voice & Channel Config Discovery

Every script and skill checks these locations in order:

1. `YOUTUBE_VOICE_PATH` / `YOUTUBE_CHANNEL_CONFIG` environment variables
2. Current working directory (`./voice.md`, `./channel.json`)
3. Gemini directory (`~/.gemini/youtube/voice.md`, `~/.gemini/youtube/channel.json`)
4. Claude directory (`~/.claude/youtube/voice.md`, `~/.claude/youtube/channel.json`)
5. Bundled repo defaults (`templates/voice.md`, `templates/channel.json`)

## Recommended Gemini Tool Pairings

- **Fact-checking & trend discovery (`yt-viral`, `yt-script`, `yt-seo`):** pair with live web search
  so dates, claims, and named references are verified — never guessed.
- **Thumbnail concepts (`yt-package`):** write `templates/thumbnail-brief.md` first, then generate
  concept art separately if desired (keep crisp overlay text separate when exact typography matters).
- **Rendering & audio (`yt-edit`, `yt-shorts`):** pair `deadair.py --ffmpeg` output with local
  FFmpeg or your `ffmpeg-skill` / `earshot` / `real-sound` workflows.
- **Transcripts (`yt-edit`, `yt-chapters`, `yt-shorts`, `yt-retention`):** provide `.srt`, `.vtt`,
  or Whisper `.json` exports.

## Zero External Dependencies

All 8 Python tools run on Python 3 standard library only — no `pip install` required.

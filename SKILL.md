---
name: yt-audit
description: Audit a YouTube channel end to end - packaging set, mobile thumbnails, first 15 seconds, upload consistency, and retention shape - ending in ONE highest-leverage fix instead of twenty. Use for "audit my channel", "why isn't my channel growing", or a pasted channel URL.
---

# yt-audit (v2.0)

An audit that lists twenty problems avoids committing to the one that matters. End in **ONE fix**.

## Before you write

1. Load the creator's voice profile (`~/.gemini/youtube/voice.md`, `~/.claude/youtube/voice.md`,
   `$YOUTUBE_VOICE_PATH`, or `templates/voice.md`).
2. Never invent channel stats, CTR, RPM, retention, or growth numbers. Only cite figures supplied
   by the user or verified directly from public listings.

## Audit sequence (stop as soon as the root bottleneck is clear)

1. **Last 10 titles as a set:** run through `../yt-package/title.py --markdown`. Look for format
   monotony (every title shaped the same) and mobile 40-char truncation.
2. **Thumbnails at mobile feed size (~168px wide):** if 3+ are unreadable or cluttered, that's the
   fix — stop here.
3. **First 15 seconds of the latest 3 videos:** score transcripts with
   `../yt-script/hookscore.py --title "<video title>"` to catch intro leaks and title mismatches.
4. **Consistency, not raw frequency:** erratic bursts followed by silence hurt momentum more than
   a modest steady cadence.
5. **Retention CSV (if available):** run `../yt-retention/retention.py`.

## What to hand back

- **The ONE fix** to execute this week (with concrete action steps)
- **3 specific things already working** (no generic flattery)
- **What NOT to change yet** and why

## The gate

Nothing publishes automatically. End with a copy-ready block and: **ship it, or change it?**

# Thumbnail Brief Template

Use with `/yt-package` (and `skills/yt-package/title.py`) before generating or designing any
thumbnail.

## Pairing Check

- **Exact Video Title:** (copy verbatim)
- **Thumbnail Text (max 3 words):** (must NOT repeat key words from the title)
- **Combined Promise (1 sentence):** What the viewer expects after clicking

## Visual Concept

- **Primary Focal Subject (1 hero only):** Face / object / screenshot / graphic
- **Emotion / Expression (if person):** Specific, readable at 168px mobile feed width
- **Background & Contrast:** What creates clear figure-ground separation
- **Color Palette (max 3 colors):** Dominant / secondary / accent
- **Typography:** Font style, weight, placement (avoid bottom-right timestamp zone!)

## Originality Check (Per-Video)

- [ ] Different layout/composition from your last 3 uploads
- [ ] Different hook words from the title (verified via `title.py --thumb`)
- [ ] Readable at mobile feed size (~168×94 px)
- [ ] Bottom-right corner kept clear for YouTube's duration badge
- [ ] Zero fabricated screenshots, fake analytics, or misleading clickbait

## Optional Gemini Preview Prompt

If generating concept art with Gemini image generation, describe ONLY the visual scene, lighting,
composition, and focal object — add crisp text overlays separately if needed for exact legibility.

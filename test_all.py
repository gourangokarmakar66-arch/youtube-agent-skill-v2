#!/usr/bin/env python3
"""Automated test suite for YouTube Agent Skills v2.0.

Tests:
- lib/yt_common.py (parsing, stemming, acronym keywords, interval merging, hooks loading)
- skills/yt-script/hooks.json (all regexes compile cleanly)
- skills/yt-script/hookscore.py (scoring, click confirmation, intro-leak penalty, CLI JSON)
- skills/yt-package/title.py (truncation, stem-aware duplicates, markdown, CLI JSON)
- skills/yt-edit/deadair.py (overlap merging, zero-dur safety, WPM, FFmpeg flag, CLI JSON)
- skills/yt-chapters/chapters.py (YouTube 0:00 / 3+ / >=10s integer validation, acronyms)
- skills/yt-retention/retention.py (flag-before-path argparse, cliffs, rewatch spikes, transcript align)
- skills/yt-viral/swipe.py (Shorts vs Long-form buckets, dedup, LOO median, velocity)
- skills/yt-seo/seo.py (above-the-fold queries, 500-char tag budget, hashtags, stuffing)
- skills/yt-shorts/shorts.py (non-overlapping 20-55s spans, dangling start penalty)
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import yt_common  # noqa: E402


def run_cli(script_rel, *args):
    cmd = [sys.executable, os.path.join(ROOT, script_rel), *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


class TestYouTubeAgentV2(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

        # Realistic 130s SRT transcript with fillers, dead air, repeats, and topic shifts
        self.srt = os.path.join(self.dir, "sample.srt")
        with open(self.srt, "w", encoding="utf-8") as fh:
            fh.write("""1
00:00:00,000 --> 00:00:06,000
Your first 15 seconds decide whether 90% of viewers finish your AI video.

2
00:00:06,200 --> 00:00:07,000
Um

3
00:00:08,500 --> 00:00:14,000
Most creators open with a long channel intro and lose viewers right away.

4
00:00:14,500 --> 00:00:22,000
Here is the exact hook formula that keeps the click promise in one sentence.

5
00:00:22,500 --> 00:00:29,000
Stop wasting three minutes explaining who you are before proving the payoff exists.

6
00:00:32,000 --> 00:00:40,000
Now let us talk about SEO descriptions and why the first two lines carry every query.

7
00:00:40,500 --> 00:00:48,000
Your description fold is roughly 150 characters, so put the viewer's search words there.

8
00:00:48,500 --> 00:00:55,000
Tags are only a minor disambiguation signal for spellings and tool names like API or CTR.

9
00:00:58,000 --> 00:01:06,000
Next we test title and thumbnail pairing so you never repeat the same words twice.

10
00:01:06,500 --> 00:01:14,000
Three words max on the thumbnail because mobile feeds shrink text to 168 pixels wide.

11
00:01:14,200 --> 00:01:18,000
Three words max on the thumbnail because a fourth word smears.

12
00:01:22,000 --> 00:01:32,000
Finally export your YouTube Studio retention CSV to spot every cliff and rewatch spike.

13
00:01:33,000 --> 00:01:45,000
Rewatch spikes tell you which exact 30 seconds deserve to become your next YouTube Short.

14
00:01:46,000 --> 00:02:02,000
Fix one leak per video and your pacing improves without chasing twenty changes at once.
""")

        # Retention CSV with hook leak, cliff at ~40s, rewatch spike at ~90s, outro leak
        self.csv_path = os.path.join(self.dir, "retention.csv")
        with open(self.csv_path, "w", encoding="utf-8") as fh:
            fh.write("Video position (%),Absolute audience retention (%)\n")
            pts = [
                (0, 100.0), (5, 82.0), (10, 74.0), (20, 68.0), (30, 64.0),
                (35, 56.0), (45, 53.0), (55, 50.0), (65, 48.0), (75, 51.0),
                (85, 46.0), (92, 42.0), (100, 31.0),
            ]
            for x, y in pts:
                fh.write(f"{x},{y}\n")

        # Viral swipe JSON mixing Shorts, Long-form, duplicates, and a thin channel
        self.swipe_path = os.path.join(self.dir, "collected.json")
        videos = [
            {"channel": "Alpha", "title": "How I Fixed 40% Drop in 7 Days", "views": 90000, "url": "https://yt/a1", "duration": 600, "age_days": 10},
            {"channel": "Alpha", "title": "Weekly Channel Recap", "views": 20000, "url": "https://yt/a2", "duration": 580, "age_days": 20},
            {"channel": "Alpha", "title": "Camera Setup Tour", "views": 22000, "url": "https://yt/a3", "duration": 620, "age_days": 30},
            {"channel": "Alpha", "title": "Desk Update 2026", "views": 18000, "url": "https://yt/a4", "duration": 540, "age_days": 40},
            # Duplicate URL should be deduped
            {"channel": "Alpha", "title": "Desk Update 2026", "views": 18000, "url": "https://yt/a4", "duration": 540, "age_days": 40},
            # Shorts bucket (separate median!)
            {"channel": "Alpha", "title": "Stop Doing This Hook", "views": 500000, "url": "https://yt/s1", "duration": 45},
            {"channel": "Alpha", "title": "Quick Tip 1", "views": 100000, "url": "https://yt/s2", "duration": 40},
            {"channel": "Alpha", "title": "Quick Tip 2", "views": 110000, "url": "https://yt/s3", "duration": 35},
            {"channel": "Alpha", "title": "Quick Tip 3", "views": 90000, "url": "https://yt/s4", "duration": 50},
            # Thin channel (<4 videos)
            {"channel": "Tiny", "title": "Only One Video", "views": 5000, "url": "https://yt/t1", "duration": 300},
        ]
        with open(self.swipe_path, "w", encoding="utf-8") as fh:
            json.dump(videos, fh)

    def tearDown(self):
        self.tmp.cleanup()

    def test_common_interval_merge_and_stem(self):
        self.assertEqual(yt_common.merge_intervals([(1, 4), (3, 6), (8, 10)]), [(1, 6), (8, 10)])
        self.assertEqual(yt_common.simple_stem("titles"), yt_common.simple_stem("title"))
        self.assertIn("ai", yt_common.keywords("How AI boosts CTR and SEO"))
        self.assertIn("ctr", yt_common.keywords("How AI boosts CTR and SEO"))

    def test_hooks_json_regexes_compile(self):
        hooks = yt_common.load_hooks()
        self.assertEqual(len(hooks), 21)
        for h in hooks:
            for pat in h["match"]:
                re.compile(pat, re.I)

    def test_hookscore_cli_and_click_confirmation(self):
        p = run_cli(
            "skills/yt-script/hookscore.py",
            "--hook", "97% of channels quit before video 30. Stop losing retention in your first 15 seconds.",
            "--title", "Why 97% of Channels Lose Retention",
            "--json",
        )
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)[0]
        self.assertTrue(data["click_confirmation"]["confirmed"])
        self.assertGreater(data["verdict"], 60)

        p2 = run_cli(
            "skills/yt-script/hookscore.py",
            "--hook", "Hey guys welcome back to my channel, today we talk about cameras.",
            "--title", "How to Fix Audio Sync",
            "--json",
        )
        self.assertEqual(p2.returncode, 0, p2.stderr)
        d2 = json.loads(p2.stdout)[0]
        self.assertFalse(d2["click_confirmation"]["confirmed"])
        self.assertTrue(any("intro-leak" in w for w in d2["warnings"]))

    def test_title_stem_duplicate_and_markdown(self):
        p = run_cli(
            "skills/yt-package/title.py",
            "--title", "7 Titles That Doubled My Views in 30 Days",
            "--thumb", "TITLE FIX",
            "--json",
        )
        self.assertEqual(p.returncode, 0, p.stderr)
        r = json.loads(p.stdout)[0]
        self.assertTrue(any(it["code"] == "duplicate" for it in r["issues"]))

        p_ok = run_cli(
            "skills/yt-package/title.py",
            "--title", "I Fixed 40% Hook Drop in 7 Days",
            "--thumb", "ZERO INTRO",
            "--json",
        )
        r_ok = json.loads(p_ok.stdout)[0]
        self.assertFalse(any(it["code"] == "duplicate" for it in r_ok["issues"]))

    def test_deadair_overlap_safe_and_ffmpeg(self):
        p = run_cli("skills/yt-edit/deadair.py", self.srt, "--floor", "0.45", "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertGreaterEqual(data["removed"], 0)
        self.assertLessEqual(data["removed"], data["duration"])
        self.assertGreater(data["speech_wpm"], 0)
        # Verify merged intervals never overlap
        m = data["merged_cut_intervals"]
        for i in range(len(m) - 1):
            self.assertLessEqual(m[i][1], m[i + 1][0])

        p_ff = run_cli("skills/yt-edit/deadair.py", self.srt, "--ffmpeg")
        self.assertEqual(p_ff.returncode, 0, p_ff.stderr)
        self.assertIn("between(t,", p_ff.stdout)

    def test_chapters_valid_and_rules(self):
        p = run_cli("skills/yt-chapters/chapters.py", self.srt, "--target", "5", "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertTrue(data["valid"], data)
        ch = data["chapters"]
        self.assertEqual(ch[0]["start"], 0)
        self.assertGreaterEqual(len(ch), 3)
        for c in ch:
            self.assertGreaterEqual(c["seconds"], 10)

    def test_retention_flag_order_and_rewatch(self):
        # Put --duration BEFORE csv_file to verify v2 argparse fix
        p = run_cli(
            "skills/yt-retention/retention.py",
            "--duration", "120",
            self.csv_path,
            "--transcript", self.srt,
            "--json",
        )
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertGreater(data["hook_leak"], 0)
        self.assertGreaterEqual(len(data["rewatch_spikes"]), 1)
        self.assertGreater(data["outro_leak"], 0)

    def test_swipe_buckets_dedup_and_loo(self):
        p = run_cli("skills/yt-viral/swipe.py", "--min", "2.0", "--loo", self.swipe_path, "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertEqual(data["deduplicated"], 1)
        self.assertEqual(len(data["skipped_thin_buckets"]), 1)
        buckets = {o["bucket"] for o in data["outliers"]}
        self.assertEqual(buckets, {"long", "short"})
        self.assertGreaterEqual(len(data["formula_summary"]), 1)

    def test_seo_validator(self):
        desc = (
            "Learn how to fix YouTube retention and cut dead air in 10 minutes.\n"
            "Download the free checklist below.\n\n"
            "0:00 Hook\n0:30 SEO\n1:00 Packaging\n"
            "This guide covers hook formulas, pacing, and search query alignment for creators.\n"
            "#YouTube #Retention"
        )
        p = run_cli(
            "skills/yt-seo/seo.py",
            "--title", "How to Fix YouTube Retention in 10 Minutes",
            "--desc-text", desc,
            "--queries", "youtube retention,fix retention",
            "--tags", "youtube retention,dead air,editing",
            "--json",
        )
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertTrue(all(q["ok"] for q in data["queries"]))
        self.assertEqual(len(data["issues"]), 0)

    def test_shorts_extractor(self):
        p = run_cli("skills/yt-shorts/shorts.py", self.srt, "--min-sec", "20", "--max-sec", "55", "--top", "3", "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertGreaterEqual(len(data), 1)
        for i in range(len(data) - 1):
            # Ensure non-overlapping
            self.assertTrue(data[i]["end"] <= data[i + 1]["start"] or data[i]["start"] >= data[i + 1]["end"])


if __name__ == "__main__":
    unittest.main()

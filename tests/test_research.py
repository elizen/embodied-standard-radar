"""Unit tests for deep research helpers (VTT, timedtext, arXiv section parser, thesis bank)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from radar.adapters import HttpResponse
from radar.research import (
    _extract_caption_tracks_from_html,
    extract_arxiv_id,
    extract_youtube_id,
    fetch_youtube_transcript,
    load_theses,
    parse_paper_sections,
    parse_timedtext_xml,
    parse_vtt_transcript,
    save_theses,
)


class TestResearchHelpers(unittest.TestCase):
    def test_id_extractors(self) -> None:
        self.assertEqual(extract_youtube_id("https://www.youtube.com/watch?v=ZEheHVY89Iw"), "ZEheHVY89Iw")
        self.assertEqual(extract_youtube_id("https://youtu.be/RW2ExRs1U3o?t=12"), "RW2ExRs1U3o")
        self.assertEqual(extract_youtube_id("hj4gCmnuCgM"), "hj4gCmnuCgM")
        self.assertEqual(extract_youtube_id("https://example.com/no-video"), "")

        self.assertEqual(extract_arxiv_id("https://arxiv.org/abs/2612.41454v1"), "2612.41454v1")
        self.assertEqual(extract_arxiv_id("2612.40954"), "2612.40954")
        self.assertEqual(extract_arxiv_id("invalid"), "")

    def test_parse_vtt_dedupes_rolling_captions(self) -> None:
        vtt = """WEBVTT

00:00:01.000 --> 00:00:03.000
Hello <c>world</c>

00:00:03.000 --> 00:00:05.000
Hello world this is robotics

00:00:05.000 --> 00:00:07.000
this is robotics testing data

00:00:40.000 --> 00:00:42.000
Second paragraph begins here.
"""
        segs = parse_vtt_transcript(vtt, merge_window_sec=30)
        self.assertEqual(len(segs), 2)
        self.assertEqual(segs[0]["timestamp"], "00:01")
        self.assertIn("Hello world this is robotics testing data", segs[0]["text"])
        self.assertEqual(segs[0]["text"].count("robotics"), 1)
        self.assertEqual(segs[1]["timestamp"], "00:40")

    def test_caption_tracks_fallback_and_timedtext_xml(self) -> None:
        watch_html = (
            '<html><title>Test Talk - YouTube</title>'
            '<script>var x = {"captionTracks":[{"baseUrl":"https://www.youtube.com/api/timedtext?v=abc\\u0026lang=en","languageCode":"en","kind":"asr"}]};</script>'
            '</html>'
        )
        tracks = _extract_caption_tracks_from_html(watch_html)
        self.assertEqual(len(tracks), 1)
        self.assertEqual(tracks[0]["languageCode"], "en")

        xml = (
            '<transcript>'
            '<text start="0.0" dur="3.0">First line about VLA.</text>'
            '<text start="5.0" dur="3.0">Second line &amp; video supervision.</text>'
            '<text start="45.0" dur="3.0">Later section.</text>'
            '</transcript>'
        )
        segs = parse_timedtext_xml(xml, merge_window_sec=30)
        self.assertEqual(len(segs), 2)
        self.assertIn("video supervision", segs[0]["text"])

        def fake_fetcher(url: str, **kw) -> HttpResponse:
            if "timedtext" in url:
                return HttpResponse(url, 200, {}, xml.encode(), xml, 10)
            return HttpResponse(url, 200, {}, watch_html.encode(), watch_html, 10)

        with tempfile.TemporaryDirectory() as tmp:
            res = fetch_youtube_transcript(
                "https://www.youtube.com/watch?v=abcdefghijk",
                output_dir=tmp,
                use_ytdlp=False,
                fetcher=fake_fetcher,
            )
            self.assertTrue(res["ok"])
            self.assertEqual(res["fetched_via"], "caption_tracks_xml")
            self.assertTrue(Path(res["output_path"]).is_file())

    def test_parse_paper_sections_ignores_inline_citations(self) -> None:
        sample = """Title Here
Abstract
This paper studies world action models versus VLA.
results on RoboLab-120 [5] show strong improvements.

2. Method
We pair a video backbone with a 638M action expert.

4. Experiments
Table 1 compares LIBERO scores across controlled runs.

5. Limitations
Latency spikes 4.8x when generating future frames online.

6. Conclusion
Video supervision drives data scaling improvements.

References
[1] Some citation.
"""
        secs = parse_paper_sections(sample)
        self.assertIn("world action models", secs["abstract"])
        self.assertIn("638M action expert", secs["method"])
        self.assertIn("Table 1 compares", secs["experiments"])
        self.assertNotIn("results on RoboLab-120", secs["experiments"])
        self.assertIn("4.8x", secs["limitations"])
        self.assertIn("data scaling", secs["conclusion"])
        self.assertNotIn("Some citation", secs["conclusion"])

    def test_theses_roundtrip_and_real_dossier_validity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            payload = {
                "version": 1,
                "updated_at": "2026-12-28",
                "theses": [
                    {
                        "id": "t1",
                        "slug": "t1",
                        "category": "模型路线",
                        "title": "测试命题",
                        "core_question": "核心问题？",
                        "verdict": "阶段判断。",
                        "confidence": "高",
                        "pro_evidence": [{"claim": "正方", "source": "源", "date": "2026-12-28", "url": "https://example.com/a"}],
                        "counter_evidence": [{"claim": "反方", "source": "源2", "date": "2026-12-28", "url": "javascript:alert(1)"}],
                        "open_questions": ["待验证"],
                        "watch_metrics": ["指标"],
                        "related_standards": ["GB/Z 318-2026"],
                    }
                ],
            }
            p = save_theses(payload, library_dir=tmp)
            self.assertTrue(p.is_file())
            loaded = load_theses(library_dir=tmp)
            self.assertEqual(len(loaded["theses"]), 1)
            self.assertEqual(loaded["theses"][0]["pro_evidence"][0]["url"], "https://example.com/a")
            self.assertEqual(loaded["theses"][0]["counter_evidence"][0]["url"], "")

        # Validate the real committed thesis bank
        real = load_theses()
        self.assertGreaterEqual(len(real["theses"]), 6)
        for t in real["theses"]:
            self.assertTrue(t["verdict"])
            self.assertGreaterEqual(len(t["pro_evidence"]), 2)
            self.assertGreaterEqual(len(t["counter_evidence"]), 1)


if __name__ == "__main__":
    unittest.main()

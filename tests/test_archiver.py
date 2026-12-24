"""Unit tests for AI-first full-text archiver (Jina -> defuddle -> direct + SAMR/arXiv)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from radar.adapters import HttpFetchError, HttpResponse
from radar.archiver import archive_item, html_to_markdown, parse_frontmatter_quick


def _resp(url: str, text: str = "", raw: bytes | None = None, status: int = 200, ctype: str = "text/markdown") -> HttpResponse:
    b = raw if raw is not None else text.encode("utf-8")
    return HttpResponse(
        url=url,
        status_code=status,
        headers={"content-type": ctype},
        raw_bytes=b,
        text=text if raw is None else "",
        latency_ms=15,
    )


class TestArchiver(unittest.TestCase):
    def test_jina_primary_frontmatter_and_idempotency(self) -> None:
        long_md = "# Humanoid Factory Rollout\n\n" + ("Detailed technical report on mass production. " * 20)
        calls: list[tuple[str, dict[str, str]]] = []

        def fake_fetcher(url: str, **kw: Any) -> HttpResponse:
            calls.append((url, dict(kw.get("headers") or {})))
            if url.startswith("https://r.jina.ai/"):
                return _resp(url, long_md)
            raise AssertionError(f"Unexpected fallback call: {url}")

        item = {
            "project_key": "title:abc123",
            "title": "Figure 03 量产进展",
            "track": "industry",
            "level": "产业",
            "status": "产业动态",
            "org": "Figure AI",
            "source_name": "Figure News",
            "published_at": "2026-12-22",
            "url": "https://www.figure.ai/news/figure-03",
            "tags": ["人形机器人", "量产"],
        }
        with tempfile.TemporaryDirectory() as tmp:
            sdir = Path(tmp) / "sources"
            with mock.patch.dict(os.environ, {"JINA_API_KEY": "test-jina-token"}):
                res1 = archive_item(item, sdir, rank=1, fetcher=fake_fetcher, jina_delay=0.0)
            self.assertEqual(res1.fetched_via, "jina")
            self.assertFalse(res1.skipped_existing)
            self.assertTrue(res1.archive_path.is_file())
            self.assertEqual(calls[0][1].get("Authorization"), "Bearer test-jina-token")

            content = res1.archive_path.read_text(encoding="utf-8")
            self.assertTrue(content.startswith("---\n"))
            fm = parse_frontmatter_quick(content)
            self.assertEqual(fm["fetched_via"], "jina")
            self.assertEqual(fm["project_key"], "title:abc123")
            self.assertEqual(fm["tags"], ["人形机器人", "量产"])
            self.assertIn("Humanoid Factory Rollout", content)

            # Second run without force=True skips network fetch completely
            res2 = archive_item(item, sdir, rank=1, fetcher=fake_fetcher, jina_delay=0.0)
            self.assertTrue(res2.skipped_existing)
            self.assertEqual(len(calls), 1)

    def test_jina_blocked_falls_back_to_defuddle_then_direct_html(self) -> None:
        item = {
            "project_key": "title:fb1",
            "title": "EU AI Office Robotics Guidance",
            "track": "policy",
            "url": "https://digital-strategy.ec.europa.eu/en/news/robotics",
        }
        defuddle_body = "# EU AI Office\n\n" + ("Clean markdown extracted via defuddle proxy service. " * 12)

        # Case A: Jina returns Cloudflare wall -> defuddle succeeds
        def fetcher_defuddle(url: str, **kw: Any) -> HttpResponse:
            if url.startswith("https://r.jina.ai/"):
                return _resp(url, "Just a moment... Verify you are human " + ("x" * 300))
            if url.startswith("https://defuddle.md/"):
                return _resp(url, defuddle_body)
            raise AssertionError("Should not reach direct fetch when defuddle succeeds")

        with tempfile.TemporaryDirectory() as tmp:
            res = archive_item(item, Path(tmp), rank=2, fetcher=fetcher_defuddle, jina_delay=0.0)
            self.assertEqual(res.fetched_via, "defuddle")
            self.assertIn("defuddle proxy", res.archive_path.read_text(encoding="utf-8"))

        # Case B: Jina errors + defuddle SSL EOF -> Direct HTML-to-Markdown succeeds
        direct_html = (
            "<html><body><nav>Menu</nav><article><h1>EU Robotics Policy</h1>"
            "<p>" + ("Embodied AI safety compliance requirements for industrial deployment. " * 8) + "</p>"
            "<ul><li>Risk assessment</li><li>Audit trail</li></ul>"
            "</article><footer>Copyright</footer></body></html>"
        )

        def fetcher_direct(url: str, **kw: Any) -> HttpResponse:
            if url.startswith("https://r.jina.ai/") or url.startswith("https://defuddle.md/"):
                raise HttpFetchError("SSL EOF / 429", http_status=429)
            return _resp(url, direct_html, ctype="text/html; charset=utf-8")

        with tempfile.TemporaryDirectory() as tmp:
            res = archive_item(item, Path(tmp), rank=3, fetcher=fetcher_direct, jina_delay=0.0)
            self.assertEqual(res.fetched_via, "direct_html")
            txt = res.archive_path.read_text(encoding="utf-8")
            self.assertIn("# EU Robotics Policy", txt)
            self.assertIn("- Risk assessment", txt)
            self.assertNotIn("Menu", txt)

    def test_samr_detail_metadata_and_pdf_download(self) -> None:
        detail_html = """
        <html><body><script>
        var _initDetailedData = {
            "stdCode": "GB/T 48316-2026",
            "planCode": "20263154-T-604",
            "cnName": "人形机器人 通用安全要求",
            "enName": "Humanoid robot - General safety requirements",
            "stateName": "征求意见",
            "tcName": "全国机器人标准化技术委员会(SAC/TC591)",
            "draftUnitName": "北京人形机器人创新中心、中国电子技术标准化研究院",
            "drafterName": "王工、李工",
            "scope": "本文件规定了人形机器人的电气与机械安全通用要求。"
        };
        </script>
        <a href="/gb/search/downFile?id=AABB11223344&docType=draft">征求意见稿</a>
        </body></html>
        """
        fake_pdf = b"%PDF-1.7\n" + (b"0" * 1024)

        def fake_fetcher(url: str, **kw: Any) -> HttpResponse:
            if "gbDetailed" in url:
                return _resp(url, detail_html, ctype="text/html; charset=utf-8")
            if "docType=draft" in url or "rfc" in url:
                return _resp(url, raw=fake_pdf, ctype="application/pdf")
            if "docType=explanation" in url:
                # Simulate an HTML error page instead of PDF -> must be rejected!
                return _resp(url, "<html>Error: file not ready</html>", ctype="text/html")
            raise HttpFetchError("Not found", http_status=404)

        item = {
            "project_key": "std:GB/T 48316-2026",
            "title": "人形机器人 通用安全要求",
            "track": "standard",
            "level": "国标",
            "std_code": "GB/T 48316-2026",
            "plan_code": "20263154-T-604",
            "status": "征求意见",
            "url": "https://std.samr.gov.cn/gb/search/gbDetailed?id=AABB11223344",
            "attachments": [],
        }

        with tempfile.TemporaryDirectory() as tmp:
            sdir = Path(tmp) / "sources"
            res = archive_item(item, sdir, rank=1, fetcher=fake_fetcher, jina_delay=0.0)
            self.assertEqual(res.fetched_via, "samr_detail")
            self.assertEqual(len(res.local_attachments), 1)
            pdf_file = sdir / res.local_attachments[0]
            self.assertTrue(pdf_file.is_file())
            self.assertTrue(pdf_file.read_bytes().startswith(b"%PDF-1.7"))

            md = res.archive_path.read_text(encoding="utf-8")
            self.assertIn("北京人形机器人创新中心", md)
            self.assertIn("王工、李工", md)
            self.assertIn("本文件规定了人形机器人的电气与机械安全通用要求", md)

    def test_arxiv_special_handler_records_pdf_url(self) -> None:
        arxiv_html = """
        <html><body>
          <div class="authors">Authors: <a href="#">Alice Zhang</a>, <a href="#">Bob Lin</a></div>
          <blockquote class="abstract">Abstract: We introduce a dexterous whole-body humanoid control policy trained with sim-to-real reinforcement learning.</blockquote>
          <table><tr><td class="tablecell subjects">Robotics (cs.RO)</td></tr></table>
        </body></html>
        """

        def fake_fetcher(url: str, **kw: Any) -> HttpResponse:
            if url.startswith("https://r.jina.ai/") or url.startswith("https://defuddle.md/"):
                raise HttpFetchError("Rate limit", http_status=429)
            return _resp(url, arxiv_html, ctype="text/html")

        item = {
            "project_key": "title:arxiv1",
            "title": "DexWholeBody: Sim-to-Real Humanoid Policy",
            "track": "tech",
            "url": "https://arxiv.org/abs/2612.99999v1",
        }
        with tempfile.TemporaryDirectory() as tmp:
            res = archive_item(item, Path(tmp), rank=5, fetcher=fake_fetcher, jina_delay=0.0)
            self.assertEqual(res.fetched_via, "direct_html")
            self.assertEqual(res.pdf_url, "https://arxiv.org/pdf/2612.99999v1")
            md = res.archive_path.read_text(encoding="utf-8")
            self.assertIn("https://arxiv.org/pdf/2612.99999v1", md)
            self.assertIn("Alice Zhang", md)
            self.assertIn("sim-to-real reinforcement learning", md)

    def test_html_to_markdown_helper(self) -> None:
        md = html_to_markdown(
            "<html><body><main><h2>Title</h2><p>Read <a href='/doc'>spec</a>.</p></main></body></html>",
            base_url="https://example.org/",
        )
        self.assertIn("## Title", md)
        self.assertIn("[spec](https://example.org/doc)", md)


if __name__ == "__main__":
    unittest.main()

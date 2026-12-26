"""Unit tests for pluggable source adapters (mocked/fixture payloads, zero network)."""

from __future__ import annotations

import gzip
import json
import sys
import unittest
import urllib.parse
from pathlib import Path
from typing import Any

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from radar.adapters import (
    HttpFetchError,
    HttpResponse,
    _decode_bytes,
    _decompress_bytes,
    fetch_source,
)
from radar.models import SourceConfig


def _mock_resp(url: str, text: str, status: int = 200) -> HttpResponse:
    raw = text.encode("utf-8")
    return HttpResponse(
        url=url,
        status_code=status,
        headers={"content-type": "text/html; charset=utf-8"},
        raw_bytes=raw,
        text=text,
        latency_ms=42,
    )


class TestAdapters(unittest.TestCase):
    def test_samr_gb_api_and_detail_enrichment(self) -> None:
        list_payload = {
            "total": 2,
            "rows": [
                {
                    "id": "ABCDEF1234567890",
                    "C_C_NAME": "<font color='red'>人形机器人</font> 通用技术条件",
                    "C_STD_CODE": "GB/T 48316-2026",
                    "C_PLAN_CODE": "20250123-T-604",
                    "STATUS_NAME": "征求意见",
                    "CD_NAME": "全国机器人标准化技术委员会",
                    "ISSUE_DATE": "2026-03-10",
                    "TABLE_NAME": "GB_PLAN",
                },
                {
                    "id": "9988776655443322",
                    "C_C_NAME": "具身智能测试数据集规范",
                    "C_STD_CODE": "YD/T 5123-2026",
                    "STATUS_NAME": "现行",
                    "CD_NAME": "工信部人工智能标委会",
                    "SYS_INPUTIME": "2026-02-18 10:20:30",
                    "TABLE_NAME": "HB_STD",
                },
            ],
        }
        detail_html = """
        <html><body><script>
        var _initDetailedData = {"cnName": "人形机器人 通用技术条件", "draftUnitName": "中国电子技术标准化研究院、北京人形机器人创新中心", "drafterName": "张三、李四"};
        </script>
        <a href="/gb/search/downFile?id=ABCDEF1234567890&docType=draft">征求意见稿</a>
        </body></html>
        """

        def fake_fetcher(url: str, **kwargs: Any) -> HttpResponse:
            if "gbDetailed" in url:
                return _mock_resp(url, detail_html)
            if "stdHBDetailed" in url:
                return _mock_resp(url, "<html><body><table><tr><td>主要起草单位</td><td>中国信通院，清华大学</td></tr></table></body></html>")
            return _mock_resp(url, json.dumps(list_payload, ensure_ascii=False))

        src = SourceConfig(
            id="samr-gb",
            name="全国标准信息公共服务平台",
            track="standard",
            adapter="samr_gb_api",
            url="https://std.samr.gov.cn/gb/search/gbAdvancedSearchPage",
            params={"queries": [{"tid": 1, "q": "人形机器人"}]},
        )

        res = fetch_source(src, fetcher=fake_fetcher, enrich_details=True)
        self.assertIsNone(res.error)
        self.assertEqual(res.http_status, 200)
        self.assertEqual(len(res.items), 2)

        first = res.items[0]
        self.assertEqual(first.title, "人形机器人 通用技术条件")
        self.assertEqual(first.std_code, "GB/T 48316-2026")
        self.assertEqual(first.plan_code, "20250123-T-604")
        self.assertEqual(first.status, "征求意见")
        self.assertEqual(first.published_at, "2026-03-10")
        self.assertEqual(first.drafting_orgs, ["中国电子技术标准化研究院", "北京人形机器人创新中心"])
        self.assertEqual(len(first.attachments), 2)
        self.assertIn("docType=draft", first.attachments[0]["url"])

        second = res.items[1]
        self.assertEqual(second.level, "行标")
        self.assertIn("stdHBDetailed", second.url)
        self.assertEqual(second.drafting_orgs, ["中国信通院", "清华大学"])

    def test_arxiv_api_atom_parsing(self) -> None:
        arxiv_xml = """<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
          <entry>
            <id>http://arxiv.org/abs/2603.12345v1</id>
            <published>2026-03-15T18:00:00Z</published>
            <title>Whole-Body Control for Humanoid Robots
              with Vision-Language-Action Models</title>
            <summary>We propose a unified VLA controller for bipedal humanoid manipulation.</summary>
            <author><name>Alice Wang</name></author>
            <author><name>Bob Chen</name></author>
            <author><name>Carol Liu</name></author>
            <author><name>Dave Zhang</name></author>
            <link rel="alternate" type="text/html" href="http://arxiv.org/abs/2603.12345v1"/>
            <link title="pdf" rel="related" type="application/pdf" href="http://arxiv.org/pdf/2603.12345v1"/>
            <arxiv:primary_category term="cs.RO"/>
            <category term="cs.AI"/>
          </entry>
        </feed>
        """
        src = SourceConfig(
            id="arxiv-humanoid",
            name="arXiv Robotics",
            track="tech",
            adapter="arxiv_api",
            url="https://export.arxiv.org/api/query",
            params={"search_query": "all:humanoid"},
        )
        res = fetch_source(src, fetcher=lambda url, **kw: _mock_resp(url, arxiv_xml))
        self.assertIsNone(res.error)
        self.assertEqual(len(res.items), 1)
        item = res.items[0]
        self.assertEqual(item.title, "Whole-Body Control for Humanoid Robots with Vision-Language-Action Models")
        self.assertEqual(item.url, "https://arxiv.org/abs/2603.12345v1")
        self.assertEqual(item.published_at, "2026-03-15")
        self.assertEqual(item.org, "Alice Wang, Bob Chen, Carol Liu et al.")
        self.assertEqual(item.attachments[0]["url"], "https://arxiv.org/pdf/2603.12345v1")
        self.assertIn("cs.RO", item.tags)
        self.assertIn("arXiv:2603.12345v1", item.tags)

    def test_atom_rss_both_formats(self) -> None:
        rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0" xmlns:dc="http://purl.org/dc/elements/1.1/">
          <channel>
            <title>DeepMind Robotics Blog</title>
            <item>
              <title>Gemini Robotics for Dexterous Humanoids</title>
              <link>https://deepmind.google/blog/gemini-robotics</link>
              <pubDate>Sun, 15 Mar 2026 09:30:00 GMT</pubDate>
              <dc:creator>Google DeepMind</dc:creator>
              <description>&lt;p&gt;Embodied AI advances for bimanual manipulation.&lt;/p&gt;</description>
              <category>Robotics</category>
              <enclosure url="https://deepmind.google/media/paper.pdf" type="application/pdf"/>
            </item>
          </channel>
        </rss>
        """
        src = SourceConfig(
            id="deepmind-rss",
            name="DeepMind Blog",
            track="tech",
            adapter="atom_rss",
            url="https://deepmind.google/blog/rss.xml",
        )
        res = fetch_source(src, fetcher=lambda url, **kw: _mock_resp(url, rss_xml))
        self.assertIsNone(res.error)
        self.assertEqual(len(res.items), 1)
        self.assertEqual(res.items[0].published_at, "2026-03-15")
        self.assertEqual(res.items[0].org, "Google DeepMind")
        self.assertEqual(res.items[0].attachments[0]["url"], "https://deepmind.google/media/paper.pdf")

    def test_github_releases_atom_and_json(self) -> None:
        atom_xml = """<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <title>v0.4.2</title>
            <link rel="alternate" href="https://github.com/huggingface/lerobot/releases/tag/v0.4.2"/>
            <updated>2026-03-18T12:00:00Z</updated>
            <content type="html">&lt;p&gt;Added humanoid teleoperation support.&lt;/p&gt;</content>
          </entry>
        </feed>
        """
        src_atom = SourceConfig(
            id="gh-lerobot",
            name="GitHub Embodied Releases",
            track="tech",
            adapter="github_releases",
            url="https://github.com/huggingface/lerobot/releases.atom",
            params={"repos": ["huggingface/lerobot"]},
        )
        res = fetch_source(src_atom, fetcher=lambda url, **kw: _mock_resp(url, atom_xml))
        self.assertIsNone(res.error)
        self.assertEqual(len(res.items), 1)
        self.assertEqual(res.items[0].title, "huggingface/lerobot v0.4.2")
        self.assertEqual(res.items[0].status, "版本发布")
        self.assertEqual(res.items[0].published_at, "2026-03-18")

        rest_json = json.dumps(
            [
                {
                    "tag_name": "v2.1.0",
                    "name": "IsaacLab v2.1.0",
                    "html_url": "https://github.com/isaac-sim/IsaacLab/releases/tag/v2.1.0",
                    "published_at": "2026-03-19T04:00:00Z",
                    "body": "Dexterous hand benchmark updates.",
                }
            ]
        )
        src_json = SourceConfig(
            id="gh-isaac",
            name="IsaacLab",
            track="tech",
            adapter="github_releases",
            url="https://api.github.com/repos/isaac-sim/IsaacLab/releases",
        )
        res_j = fetch_source(src_json, fetcher=lambda url, **kw: _mock_resp(url, rest_json))
        self.assertIsNone(res_j.error)
        self.assertEqual(len(res_j.items), 1)
        self.assertEqual(res_j.items[0].title, "IsaacLab v2.1.0")

    def test_json_api_nested_path_and_url_template(self) -> None:
        payload = {
            "code": 200,
            "data": {
                "list": [
                    {
                        "articleId": "9001",
                        "articleTitle": "工信部AI标委会具身智能工作组启动标准制定",
                        "publishTime": 1773532800000,
                        "deptName": "MIIT TC1",
                    }
                ]
            },
        }
        src = SourceConfig(
            id="miit-tc1",
            name="工信部AI标委会",
            track="committee",
            adapter="json_api",
            url="https://miittc1.caict.ac.cn/api/news",
            homepage="https://miittc1.caict.ac.cn/",
            params={
                "items_path": "data.list",
                "url_template": "/news/{articleId}",
                "field_map": {
                    "title": "articleTitle",
                    "published_at": "publishTime",
                    "org": "deptName",
                },
            },
        )
        res = fetch_source(src, fetcher=lambda url, **kw: _mock_resp(url, json.dumps(payload)))
        self.assertIsNone(res.error)
        self.assertEqual(len(res.items), 1)
        self.assertEqual(res.items[0].url, "https://miittc1.caict.ac.cn/news/9001")
        self.assertEqual(res.items[0].published_at, "2026-03-15")
        self.assertEqual(res.items[0].org, "MIIT TC1")

    def test_html_list_block_dates_title_attr_and_filters(self) -> None:
        sample_html = """
        <html><body>
          <nav><a href="/about.html">关于我们</a></nav>
          <ul class="news-list">
            <li>
              <a href="/202603/t20260312_1001.html" title="关于公开征求《人形机器人安全标准》意见的通知">关于公开征求《人形机器人安全...</a>
              <span class="date">2026-03-12</span>
            </li>
            <li>
              <a href="/202603/t20260308_1002.html">具身智能数据接口标准立项公示</a>
            </li>
            <li>
              <a href="https://www.kats.go.kr/external">韩国标准局友情链接</a>
            </li>
          </ul>
        </body></html>
        """
        src = SourceConfig(
            id="samr-bzjss",
            name="市监总局标准技术司",
            track="policy",
            adapter="html_list",
            url="https://www.samr.gov.cn/bzjss/",
            params={
                "same_domain_only": True,
                "deny_url_regex": ["/about\\.html$"],
            },
        )
        res = fetch_source(src, fetcher=lambda url, **kw: _mock_resp(url, sample_html))
        self.assertIsNone(res.error)
        self.assertEqual(len(res.items), 2)
        self.assertEqual(res.items[0].title, "关于公开征求《人形机器人安全标准》意见的通知")
        self.assertEqual(res.items[0].published_at, "2026-03-12")
        # Second link gets date extracted from URL t20260308_1002.html!
        self.assertEqual(res.items[1].published_at, "2026-03-08")

    def test_gzip_and_gb18030_decoding(self) -> None:
        raw_cn = "<html><head><meta charset='gbk'></head><body>人形机器人国家标准</body></html>".encode("gb18030")
        gz = gzip.compress(raw_cn)
        decompressed = _decompress_bytes(gz, "gzip")
        decoded = _decode_bytes(decompressed)
        self.assertIn("人形机器人国家标准", decoded)

    def test_http_error_reported_cleanly(self) -> None:
        def failing_fetcher(url: str, **kw: Any) -> HttpResponse:
            raise HttpFetchError("HTTP 521: Origin Down", http_status=521, latency_ms=250)

        src = SourceConfig(
            id="broken",
            name="Broken",
            track="policy",
            adapter="html_list",
            url="https://broken.example.org/",
        )
        res = fetch_source(src, fetcher=failing_fetcher)
        self.assertIsNotNone(res.error)
        self.assertEqual(res.http_status, 521)
        self.assertEqual(res.latency_ms, 250)

    def test_samr_iso_search_and_gb_pdf_attachments(self) -> None:
        iso_html = """
        <div class="panel panel-default post">
          <div class="panel-heading">
            <a tid="V_SCPS_S_ISO_STANDARD_VIEW" pid="ISO999111"><sacinfo>ISO</sacinfo>/IEC TS 42119-3:2026</a>
            <span class="s-status">现行</span>
          </div>
          <div class="panel-body">
            <p>标准英文名称：Artificial intelligence — Testing of AI — Part 3</p>
            <p>国际组织机构：ISO/IEC JTC 1/SC 42</p>
            <p>发布于 2026-12-01</p>
          </div>
        </div>
        """
        iso_src = SourceConfig(
            id="iso-sc42",
            name="ISO SC42",
            track="standard",
            adapter="samr_gb_api",
            url="https://std.samr.gov.cn/search/isoPage",
            params={
                "mode": "iso_search",
                "queries": ["ISO/IEC JTC 1/SC 42"],
                "page_size": 20,
                "default_level": "国际",
                "default_org": "ISO/IEC JTC 1/SC 42",
                "card_split_marker": '<div class="panel panel-default post"',
                "detail_url_template": "https://std.samr.gov.cn/gj/search/gjDetailed?id={pid}",
            },
        )
        iso_res = fetch_source(iso_src, fetcher=lambda url, **kw: _mock_resp(url, iso_html))
        self.assertIsNone(iso_res.error)
        self.assertEqual(len(iso_res.items), 1)
        iso_item = iso_res.items[0]
        self.assertEqual(iso_item.std_code, "ISO/IEC TS 42119-3:2026")
        self.assertEqual(iso_item.url, "https://std.samr.gov.cn/gj/search/gjDetailed?id=ISO999111")
        self.assertEqual(iso_item.published_at, "2026-12-01")
        self.assertIn("Testing of AI", iso_item.title)

        gb_payload = {
            "total": 1,
            "rows": [
                {
                    "id": "PLAN001",
                    "C_C_NAME": "<sacinfo>人形机器人</sacinfo> 电气安全要求",
                    "C_PLAN_CODE": "20261234-Q-339",
                    "STATE": "征求意见",
                    "TA_CODE": "TC591",
                    "DRAFT_UNIT": "北京人形机器人创新中心，机械工业仪器仪表综合技术经济研究所",
                    "SEND_DATE": "2026-12-05",
                    "BUZ_RFCFILE_PATH": "/files/draft 01.pdf",
                    "BUZ_COIFILE_PATH": "/files/explain 01.pdf",
                }
            ],
        }
        gb_src = SourceConfig(
            id="samr-gb-plans",
            name="国标计划",
            track="standard",
            adapter="samr_gb_api",
            url="https://std.samr.gov.cn/gb/search/gbAdvancedSearchPage",
            params={
                "mode": "advanced_search",
                "tid": 1,
                "query_field": "std_p8",
                "queries": ["人形机器人"],
                "detail_url_template": "https://std.samr.gov.cn/gb/search/gbDetailed?id={id}",
                "download_url_prefix": "https://std.samr.gov.cn/dcpspTools/gbPlan/download?path=",
            },
        )
        gb_res = fetch_source(gb_src, fetcher=lambda url, **kw: _mock_resp(url, json.dumps(gb_payload)))
        self.assertIsNone(gb_res.error)
        self.assertEqual(len(gb_res.items), 1)
        it = gb_res.items[0]
        self.assertEqual(it.title, "人形机器人 电气安全要求")
        self.assertEqual(it.published_at, "2026-12-05")
        self.assertEqual(len(it.drafting_orgs), 2)
        self.assertEqual(len(it.attachments), 2)
        self.assertIn("dcpspTools/gbPlan/download?path=%2Ffiles%2Fdraft%2001.pdf", it.attachments[0]["url"])

    def test_html_list_jpaas_json_html_and_comment_stripping(self) -> None:
        jpaas_payload = {
            "data": {
                "html": (
                    "<!-- <li><a href='/art/2026/art_dup.html' title='注释中的重复条目'>dup</a></li> -->"
                    "<div><a href='/art/2026/art_abcdef12.html' title='工信部关于\u200b人形机器人强标立项公示'>"
                    "工信部关于人形机器人...</a><span>2026-12-10</span></div>"
                )
            }
        }
        src = SourceConfig(
            id="miit-kjs",
            name="MIIT",
            track="committee",
            adapter="html_list",
            url="https://www.miit.gov.cn/api-gateway/jpaas",
            params={
                "json_html_path": "data.html",
                "base_url": "https://www.miit.gov.cn",
                "link_include_regex": r"/art/\d{4}/art_[a-f0-9]+\.html",
                "prefer_title_attr": True,
                "date_regex": r"(\d{4}-\d{2}-\d{2})",
                "default_org": "工信部科技司",
            },
        )
        res = fetch_source(src, fetcher=lambda url, **kw: _mock_resp(url, json.dumps(jpaas_payload)))
        self.assertIsNone(res.error)
        self.assertEqual(len(res.items), 1)
        self.assertEqual(res.items[0].title, "工信部关于 人形机器人强标立项公示")
        self.assertEqual(res.items[0].published_at, "2026-12-10")
        self.assertEqual(res.items[0].org, "工信部科技司")

    def test_github_releases_title_prefix_and_json_field_map_url_template(self) -> None:
        atom_xml = """<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <title>v0.7.1</title>
            <link rel="alternate" href="https://github.com/huggingface/lerobot/releases/tag/v0.7.1"/>
            <updated>2026-12-10T10:00:00Z</updated>
          </entry>
        </feed>
        """
        gh_src = SourceConfig(
            id="gh-lerobot",
            name="LeRobot",
            track="tech",
            adapter="github_releases",
            url="https://github.com/huggingface/lerobot/releases.atom",
            params={"repo": "huggingface/lerobot", "title_prefix": "LeRobot", "default_org": "Hugging Face"},
        )
        gh_res = fetch_source(gh_src, fetcher=lambda url, **kw: _mock_resp(url, atom_xml))
        self.assertEqual(gh_res.items[0].title, "LeRobot v0.7.1")
        self.assertEqual(gh_res.items[0].org, "Hugging Face")

        tc1_payload = {
            "page": {
                "list": [
                    {
                        "id": "42",
                        "standardCnName": "人工智能 具身智能测评规范",
                        "releasedDate": "2026-11-20",
                        "standardNum": "YD/T 6770-2026",
                        "draftUnitName": "中国信通院、智元机器人",
                    }
                ]
            }
        }
        tc1_src = SourceConfig(
            id="miit-tc1-std",
            name="MIIT TC1",
            track="standard",
            adapter="json_api",
            url="https://miittc1.caict.ac.cn/api/mh/home/standardQueryList",
            params={
                "items_path": "page.list",
                "default_org": "MIIT TC1",
                "field_map": {
                    "id": "id",
                    "title": "standardCnName",
                    "url_template": "https://miittc1.caict.ac.cn/standardDetail?id={id}",
                    "published_at": "releasedDate",
                    "std_code": "standardNum",
                    "drafting_orgs": "draftUnitName",
                },
            },
        )
        tc1_res = fetch_source(tc1_src, fetcher=lambda url, **kw: _mock_resp(url, json.dumps(tc1_payload)))
        self.assertEqual(len(tc1_res.items), 1)
        self.assertEqual(tc1_res.items[0].url, "https://miittc1.caict.ac.cn/standardDetail?id=42")
        self.assertEqual(tc1_res.items[0].drafting_orgs, ["中国信通院", "智元机器人"])

    def test_json_api_dot_paths_hf_daily_papers_and_templates(self) -> None:
        hf_payload = [
            {
                "publishedAt": "2026-12-22T09:15:00.000Z",
                "paper": {
                    "id": "2612.11223",
                    "title": "DexHumanoid: Whole-Body Vision-Language-Action Control",
                    "summary": "A unified VLA foundation model for dexterous humanoid robots.",
                    "authors": [
                        {"name": "Jane Doe"},
                        {"name": "John Smith"},
                        {"name": "Li Wei"},
                        {"name": "Chen Yu"},
                    ],
                    "ai_keywords": ["humanoid", "VLA"],
                },
            }
        ]
        src = SourceConfig(
            id="hf-daily-papers",
            name="Hugging Face Daily Papers",
            track="tech",
            adapter="json_api",
            url="https://huggingface.co/api/daily_papers",
            homepage="https://huggingface.co/papers",
            params={
                "default_level": "论文",
                "field_map": {
                    "id": "paper.id",
                    "title": "paper.title",
                    "summary": "paper.summary",
                    "published_at": "publishedAt",
                    "org": "paper.authors",
                    "tags": "paper.ai_keywords",
                    "url_template": "https://huggingface.co/papers/{paper.id}",
                    "pdf_url_template": "https://arxiv.org/pdf/{paper.id}",
                },
            },
        )
        res = fetch_source(src, fetcher=lambda url, **kw: _mock_resp(url, json.dumps(hf_payload)))
        self.assertIsNone(res.error)
        self.assertEqual(len(res.items), 1)
        it = res.items[0]
        self.assertEqual(it.title, "DexHumanoid: Whole-Body Vision-Language-Action Control")
        self.assertEqual(it.url, "https://huggingface.co/papers/2612.11223")
        self.assertEqual(it.published_at, "2026-12-22")
        self.assertEqual(it.org, "Jane Doe, John Smith, Li Wei et al.")
        self.assertIn("humanoid", it.tags)
        self.assertEqual(it.attachments[0]["url"], "https://arxiv.org/pdf/2612.11223")

    def test_english_month_dates_html_cards_and_iso8859_gb18030_fallback(self) -> None:
        from radar.models import parse_date

        self.assertEqual(parse_date("December 22, 2026"), "2026-12-22")
        self.assertEqual(parse_date("Dec. 5, 2026"), "2026-12-05")
        self.assertEqual(parse_date("22 December 2026"), "2026-12-22")
        self.assertEqual(parse_date("Sept 3rd, 2026"), "2026-09-03")
        self.assertEqual(parse_date("12/23/2026"), "2026-12-23")
        self.assertEqual(parse_date("https://www.robot-china.com/news/202612/24/97862.html"), "2026-12-24")

        card_html = """
        <html><body>
          <div class="news-card">
            <time datetime="2026-12-21T08:00:00Z">December 21, 2026</time>
            <a href="/news/figure-03-mass-production">Figure unveils Figure 03 humanoid factory line</a>
          </div>
          <div class="news-card">
            <span>Dec 19, 2026</span>
            <a href="/news/agility-digit-deploy">Agility Robotics expands Digit commercial deployment</a>
          </div>
        </body></html>
        """
        src = SourceConfig(
            id="oem-news",
            name="OEM News",
            track="industry",
            adapter="html_list",
            url="https://www.example.com/news",
            params={"link_include_regex": r"/news/"},
        )
        res = fetch_source(src, fetcher=lambda url, **kw: _mock_resp(url, card_html))
        self.assertIsNone(res.error)
        self.assertEqual(len(res.items), 2)
        self.assertEqual(res.items[0].published_at, "2026-12-21")
        self.assertEqual(res.items[1].published_at, "2026-12-19")

        # Server mislabels GB18030 bytes with weak ISO-8859-1 Content-Type header
        raw_gb = "<html><body>机器人大讲堂：人形机器人量产突破</body></html>".encode("gb18030")
        decoded = _decode_bytes(raw_gb, header_charset="ISO-8859-1")
        self.assertIn("人形机器人量产突破", decoded)

        # Numeric status enums (e.g. TC260 status: 2) should normalize to "" so default_status applies
        from radar.models import normalize_status

        self.assertEqual(normalize_status("2"), "")
        self.assertEqual(normalize_status("征求意见"), "征求意见")

    def test_std_miit_api_publicity_plans_and_published(self) -> None:
        from radar.pipeline import FilteringRules, classify_item

        def fake_fetcher(url, *, method="GET", params=None, headers=None, body=None, timeout=20, encoding=None):
            body_text = (body or b"").decode("utf-8")
            if url.endswith("/queryNoticeByPage"):
                req = json.loads(body_text)
                ntype = req.get("noticeType", "")
                if ntype == "xmgs":
                    payload = {
                        "code": 0,
                        "data": {
                            "records": [
                                {
                                    "noticeId": "122113162358170-2026",
                                    "title": "关于公开征求《路由器设备节能技术要求》等21项行业标准报批意见的公示",
                                    "noticeType": "bpgs",
                                    "displayTime": "2026-12-23 08:00:00.000000",
                                    "endTime": "2027-01-21 00:00:00.000000",
                                },
                                {
                                    "noticeId": "26121711571100701379",
                                    "title": "关于公开征求《人形机器人某某》等2项行业标准计划项目意见的公示",
                                    "noticeType": "lxgs",
                                    "displayTime": "2026-12-17 00:00:00.000000",
                                    "endTime": "2027-01-16 00:00:00.000000",
                                },
                            ],
                            "total": 2,
                        },
                    }
                elif "bzlx" in ntype:
                    payload = {
                        "code": 0,
                        "data": {
                            "records": [
                                {
                                    "noticeId": "261104110725GEx8xVJs",
                                    "title": "2026年第五批行业标准制修订计划",
                                    "noticeType": "bzlx",
                                    "displayTime": "2026-10-28 00:00:00.000000",
                                },
                                {
                                    "noticeId": "missing-ann-batch",
                                    "title": "无批次号测试",
                                    "noticeType": "bzlx",
                                    "displayTime": "2026-10-01 00:00:00.000000",
                                },
                            ],
                            "total": 2,
                        },
                    }
                else:
                    payload = {
                        "code": 0,
                        "data": {
                            "records": [
                                {
                                    "noticeId": "261117160222KfzfdU33",
                                    "title": "中华人民共和国工业和信息化部公告（2026年 第30号）",
                                    "noticeType": "bzfb",
                                    "displayTime": "2026-11-10 00:00:00.000000",
                                }
                            ],
                            "total": 1,
                        },
                    }
                return _mock_resp(url, json.dumps(payload, ensure_ascii=False))

            form = dict(urllib.parse.parse_qsl(body_text))
            if url.endswith("/gsBatch/queryGsProjectInfoByPage"):
                payload = {
                    "code": 0,
                    "data": {
                        "total": 2,
                        "records": [
                            {
                                "bpiJhno": "2026-0578T-SJ",
                                "piStandardname": "人形机器人 整机通用技术要求",
                                "piTechnicalfocus": "人形机器人与具身智能标准化技术委员会\u200c",
                                "piDraftingunit": "人形机器人（上海）有限公司、智元创新（上海）科技股份有限公司、宇树科技股份有限公司",
                                "industryName": "电子",
                                "piPeriod": "12",
                            },
                            {
                                "bpiJhno": "2026-0690T-YD",
                                "piStandardname": "路由器设备节能技术要求",
                                "piTechnicalfocus": "中国通信标准化协会",
                                "piDraftingunit": "中国移动通信集团有限公司",
                                "industryName": "通信",
                                "piPeriod": "12",
                            },
                        ],
                    },
                }
                return _mock_resp(url, json.dumps(payload, ensure_ascii=False))

            if url.endswith("/KjsLxgsyjProject/queryGsProjectInfoByPage"):
                payload = {
                    "code": 0,
                    "data": {
                        "total": 2,
                        "records": [
                            {
                                "piProjectcode": "120210254497553-2026",
                                "piProjectname": "仿生机器人用连接器 第1部分：通用技术要求",
                                "piTechnicalfocus": "全国电子设备用机电元件标准化技术委员会",
                                "piDraftingunit": "四川华丰科技股份有限公司",
                                "piHyname": "电子",
                            },
                            {
                                "piProjectcode": "120299999999999-2026",
                                "piProjectname": "普通化肥包装袋通用要求",
                                "piTechnicalfocus": "全国化肥标委会",
                                "piDraftingunit": "某化工研究院",
                                "piHyname": "化工",
                            },
                        ],
                    },
                }
                return _mock_resp(url, json.dumps(payload, ensure_ascii=False))

            if url.endswith("/KjsLxgsyjProject/queryNoticeInfo"):
                ann = "202605" if form.get("noticeId") == "261104110725GEx8xVJs" else ""
                return _mock_resp(url, json.dumps({"code": 0, "data": {"announcementnumber": ann}}))

            if url.endswith("/projectRevision/queryGsBaoPiInfoByPage"):
                assert form.get("announcementNumber") == "202605"
                payload = {
                    "code": 0,
                    "data": {
                        "total": 1,
                        "objects": [
                            {
                                "bpiJhno": "2026-1809T-SJ",
                                "piProjectname": "人形机器人与具身智能 多模态数据集技术规范 第1部分：技术通则",
                                "piTechnicalfocus": "人形机器人与具身智能标准化技术委员会\u200c",
                                "piDraftingunit": "中国电子技术标准化研究院、智元创新",
                                "piHyname": "电子",
                                "piPeriod": 12,
                            }
                        ],
                    },
                }
                return _mock_resp(url, json.dumps(payload, ensure_ascii=False))

            if url.endswith("/projectReview/queryGsReviewInfoByPage"):
                payload = {
                    "code": 0,
                    "data": {
                        "total": 1,
                        "records": [
                            {
                                "standardNum": "SJ/T 12357-2026",
                                "fsiName": "人形机器人与具身智能 灵巧手技术规范",
                                "fsiUnitname": "人形机器人与具身智能标准化技术委员会",
                                "fsiCyunit": "上海人工智能研究院有限公司、宇树科技股份有限公司",
                                "fsiHy": "电子",
                            }
                        ],
                    },
                }
                return _mock_resp(url, json.dumps(payload, ensure_ascii=False))

            raise AssertionError(f"Unexpected URL: {url}")

        # 1. Publicity mode (bpgs + lxgs)
        pub_src = SourceConfig(
            id="std-miit-publicity",
            name="工信部标准信息平台 · 项目公示",
            track="standard",
            adapter="std_miit_api",
            url="https://std.miit.gov.cn/kjsStandproject/front/project/notice/queryNoticeByPage",
            level="行标",
            require_domain_match=True,
            params={"mode": "publicity", "batch_delay": 0},
        )
        pub_res = fetch_source(pub_src, fetcher=fake_fetcher)
        self.assertIsNone(pub_res.error)
        self.assertEqual(len(pub_res.items), 4)

        heis_item = pub_res.items[0]
        self.assertEqual(heis_item.plan_code, "2026-0578T-SJ")
        self.assertEqual(heis_item.status, "正在审批")
        self.assertEqual(heis_item.org, "人形机器人与具身智能标准化技术委员会")
        self.assertEqual(len(heis_item.drafting_orgs), 3)
        self.assertIn("2027-01-21", heis_item.summary)
        self.assertNotIn("路由器", heis_item.summary)

        # Internal submission ID in lxgs must NOT become official plan_code
        bionic_item = pub_res.items[2]
        self.assertEqual(bionic_item.plan_code, "")
        self.assertEqual(bionic_item.raw_payload.get("submission_code"), "120210254497553-2026")
        self.assertEqual(bionic_item.status, "拟立项")

        # Unrelated fertilizer item inside a batch whose batch title mentions "人形机器人"
        # MUST NOT leak batch_title into summary and MUST be filtered out by classify_item
        rules = FilteringRules.from_dict(
            {"core_keywords": ["人形机器人", "仿生机器人", "人形机器人与具身智能"], "related_keywords": []}
        )
        kept = [classify_item(it, pub_src, rules) for it in pub_res.items]
        kept_titles = [k.title for k in kept if k is not None]
        self.assertEqual(
            kept_titles,
            ["人形机器人 整机通用技术要求", "仿生机器人用连接器 第1部分：通用技术要求"],
        )

        # 2. Plans mode (bzlx, skipping batches without announcementNumber)
        plan_src = SourceConfig(
            id="std-miit-plans",
            name="工信部标准信息平台 · 计划下达",
            track="standard",
            adapter="std_miit_api",
            url="https://std.miit.gov.cn/kjsStandproject/front/project/notice/queryNoticeByPage",
            level="行标",
            require_domain_match=True,
            params={"mode": "plans", "batch_delay": 0},
        )
        plan_res = fetch_source(plan_src, fetcher=fake_fetcher)
        self.assertIsNone(plan_res.error)
        self.assertEqual(len(plan_res.items), 1)
        self.assertEqual(plan_res.items[0].plan_code, "2026-1809T-SJ")
        self.assertEqual(plan_res.items[0].status, "立项")

        # 3. Published mode (bzfb)
        rel_src = SourceConfig(
            id="std-miit-published",
            name="工信部标准信息平台 · 批准发布",
            track="standard",
            adapter="std_miit_api",
            url="https://std.miit.gov.cn/kjsStandproject/front/project/notice/queryNoticeByPage",
            level="行标",
            require_domain_match=True,
            params={"mode": "published", "batch_delay": 0},
        )
        rel_res = fetch_source(rel_src, fetcher=fake_fetcher)
        self.assertIsNone(rel_res.error)
        self.assertEqual(len(rel_res.items), 1)
        self.assertEqual(rel_res.items[0].std_code, "SJ/T 12357-2026")
        self.assertEqual(rel_res.items[0].status, "已发布")

    def test_samr_suggestion_plan_and_miit_gb_and_html_batch_drill(self) -> None:
        from radar.auditor import format_audit_markdown, run_self_audit
        from radar.pipeline import FilteringRules, classify_item
        import tempfile

        # 1. SAMR gbSuggestionPlanPage mode
        def samr_sug_fetcher(url, *, method="GET", params=None, headers=None, body=None, timeout=20, encoding=None):
            payload = {
                "total": 2,
                "rows": [
                    {
                        "id": "61A1ACD5953D44D8E06397BE0A0A32AB",
                        "C_C_NAME": "人工智能 智能体身份标识码",
                        "PLAN_CODE": "2026004466",
                        "STD_NATURE": "强制性",
                        "END_DATE": "2027-01-01",
                    },
                    {
                        "id": "61A23ACC2EB18AF0E06397BE0A0ADC21",
                        "C_C_NAME": "工业智能模型与系统 世界模型 第1部分：总体框架",
                        "PLAN_CODE": "2026006740",
                        "STD_NATURE": "推荐性",
                        "END_DATE": "2027-01-01",
                    },
                ],
            }
            return _mock_resp(url, json.dumps(payload, ensure_ascii=False))

        sug_src = SourceConfig(
            id="samr-gb-suggestion-publicity",
            name="国标委拟立项公示",
            track="standard",
            adapter="samr_gb_api",
            url="https://std.samr.gov.cn/gb/search/gbSuggestionPlanPage",
            level="国标",
            params={"mode": "suggestion_plan", "state": 0},
        )
        sug_res = fetch_source(sug_src, fetcher=samr_sug_fetcher)
        self.assertIsNone(sug_res.error)
        self.assertEqual(len(sug_res.items), 2)
        self.assertEqual(sug_res.items[0].plan_code, "")
        self.assertEqual(sug_res.items[0].raw_payload.get("proposal_code"), "2026004466")
        self.assertIn("强制性国标", sug_res.items[0].summary)
        self.assertIn("2027-01-01", sug_res.items[0].summary)
        self.assertEqual(sug_res.items[0].status, "拟立项")

        # 2. MIIT GB publicity (gb_notice_types -> /kjsGbStandproject/)
        def miit_gb_fetcher(url, *, method="GET", params=None, headers=None, body=None, timeout=20, encoding=None):
            body_text = (body or b"").decode("utf-8")
            if "/kjsStandproject/front/project/notice/queryNoticeByPage" in url:
                return _mock_resp(url, json.dumps({"code": 0, "data": {"records": [], "total": 0}}))
            if "/kjsGbStandproject/gb/front/project/notice/queryNoticeByPage" in url:
                req = json.loads(body_text)
                if req.get("noticeType") == "tgb_bpgs":
                    return _mock_resp(
                        url,
                        json.dumps(
                            {
                                "code": 0,
                                "data": {
                                    "total": 1,
                                    "records": [
                                        {
                                            "noticeId": "gb-batch-1",
                                            "noticeType": "tgb_bpgs",
                                            "title": "关于公开征求《某某》等2项推荐性国标报批意见的公示",
                                            "displayTime": "2026-12-20 00:00:00",
                                            "endTime": "2027-01-20 00:00:00",
                                        }
                                    ],
                                },
                            },
                            ensure_ascii=False,
                        ),
                    )
                return _mock_resp(url, json.dumps({"code": 0, "data": {"records": [], "total": 0}}))
            if "/kjsGbStandproject/front/zxd/gsBatch/queryGsProjectInfoByPage" in url:
                return _mock_resp(
                    url,
                    json.dumps(
                        {
                            "code": 0,
                            "data": {
                                "total": 1,
                                "records": [
                                    {
                                        "bpiJhno": "20261234-T-339",
                                        "piStandardname": "人形机器人 核心控制器接口规范",
                                        "piTechnicalfocus": "人形机器人与具身智能标准化技术委员会",
                                        "piDraftingunit": "中国电子技术标准化研究院",
                                    }
                                ],
                            },
                        },
                        ensure_ascii=False,
                    ),
                )
            raise AssertionError(f"Unexpected URL: {url}")

        miit_src = SourceConfig(
            id="std-miit-publicity",
            name="工信部标准信息平台",
            track="standard",
            adapter="std_miit_api",
            url="https://std.miit.gov.cn/kjsStandproject/front/project/notice/queryNoticeByPage",
            level="行标",
            params={"mode": "publicity", "gb_notice_types": ["qgb_bpgs", "tgb_bpgs"], "batch_delay": 0},
        )
        miit_res = fetch_source(miit_src, fetcher=miit_gb_fetcher)
        self.assertIsNone(miit_res.error)
        self.assertEqual(len(miit_res.items), 1)
        self.assertEqual(miit_res.items[0].level, "国标")
        self.assertEqual(miit_res.items[0].plan_code, "20261234-T-339")
        self.assertEqual(miit_res.items[0].status, "正在审批")

        # 3. html_list packaged-notice drill-down (expand_batch_regex)
        list_html = """
        <div class="ll"><a href="/xw/zqyj/art/2026/art_abc123.html" title="关于征求《淀粉糖分类通则》等2项推荐性国家标准（报批稿）意见的通知">关于征求《淀粉糖分类通则》等2项推荐性国家标准（报批稿）意见的通知</a></div><div class="lr">2026-12-20</div>
        """
        detail_html = """
        <html><body>
        <a href="/attach/1.pdf">1.淀粉糖分类通则（报批稿）.pdf</a>
        <a href="/attach/2.pdf">2.人形机器人 关节模组安全规范（报批稿）.pdf</a>
        <a href="/attach/form.docx">3.意见反馈表.docx</a>
        </body></html>
        """

        def html_drill_fetcher(url, *, method="GET", params=None, headers=None, body=None, timeout=20, encoding=None):
            if "art_abc123.html" in url:
                return _mock_resp(url, detail_html)
            return _mock_resp(url, list_html)

        sac_src = SourceConfig(
            id="sac-zqyj",
            name="国家标准委征求意见",
            track="standard",
            adapter="html_list",
            url="https://www.sac.gov.cn/xw/zqyj/index.html",
            level="国标",
            require_domain_match=True,
            params={
                "base_url": "https://www.sac.gov.cn",
                "item_regex": r'<div\s+class="ll">\s*<a\s+href="(?P<url>/xw/zqyj/art/\d{4}/art_[a-f0-9]+\.html)"[^>]*title="(?P<title>[^"]+)"[^>]*>.*?</a>\s*</div>\s*<div\s+class="lr">\s*(?P<date>\d{4}-\d{2}-\d{2})\s*</div>',
                "expand_batch_regex": r"等\s*\d+\s*项.*报批稿",
                "max_batch_drills": 5,
            },
        )
        drill_res = fetch_source(sac_src, fetcher=html_drill_fetcher)
        self.assertIsNone(drill_res.error)
        # 1 parent + 2 standard children (意见反馈表 skipped)
        self.assertEqual(len(drill_res.items), 3)
        rules = FilteringRules.from_dict({"core_keywords": ["人形机器人"], "related_keywords": []})
        kept = [classify_item(it, sac_src, rules) for it in drill_res.items]
        kept_items = [k for k in kept if k is not None]
        self.assertEqual(len(kept_items), 1)
        self.assertEqual(kept_items[0].title, "人形机器人 关节模组安全规范")
        self.assertEqual(kept_items[0].status, "正在审批")
        self.assertEqual(kept_items[0].attachments[0]["url"], "https://www.sac.gov.cn/attach/2.pdf")

        # 4. Self-audit smoke test on temp DB
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "audit.db"
            rep = run_self_audit(db_path=db_path)
            md = format_audit_markdown(rep)
            self.assertIn("雷达自检审计报告", md)
            self.assertGreater(rep.enabled_sources, 60)

    def test_youtube_rss_filters_shorts_and_promo_noise(self) -> None:
        yt_atom = """<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns:yt="http://www.youtube.com/xml/schemas/2015"
              xmlns:media="http://search.yahoo.com/mrss/"
              xmlns="http://www.w3.org/2005/Atom">
          <title>Dwarkesh Podcast</title>
          <entry>
            <yt:videoId>abcDEF12345</yt:videoId>
            <title>Sergey Levine — Why Generalist Robot Foundation Models Are Finally Working</title>
            <link rel="alternate" href="https://www.youtube.com/watch?v=abcDEF12345"/>
            <author><name>Dwarkesh Patel</name></author>
            <published>2026-12-20T16:00:00+00:00</published>
            <media:group>
              <media:description>Deep conversation with Sergey Levine on VLA models and embodied intelligence.
Subscribe to our newsletter: https://example.com
00:00 Intro</media:description>
            </media:group>
          </entry>
          <entry>
            <yt:videoId>short123456</yt:videoId>
            <title>Quick Robot Clip #Shorts</title>
            <link rel="alternate" href="https://www.youtube.com/shorts/short123456"/>
            <author><name>Dwarkesh Patel</name></author>
            <published>2026-12-21T16:00:00+00:00</published>
          </entry>
          <entry>
            <yt:videoId>promo999999</yt:videoId>
            <title>Merry Christmas Holiday Greetings From Our Robot</title>
            <link rel="alternate" href="https://www.youtube.com/watch?v=promo999999"/>
            <author><name>Demo Lab</name></author>
            <published>2026-12-24T16:00:00+00:00</published>
          </entry>
        </feed>
        """
        src = SourceConfig(
            id="yt-dwarkesh",
            name="Dwarkesh Podcast",
            track="tech",
            adapter="youtube_rss",
            url="https://www.youtube.com/feeds/videos.xml?channel_id=UCXl4i9dYBrFOabk0xGmbkRA",
            level="视频",
            params={"video_category": "大佬访谈"},
        )
        res = fetch_source(src, fetcher=lambda url, **kw: _mock_resp(url, yt_atom))
        self.assertIsNone(res.error)
        self.assertEqual(len(res.items), 1)
        it = res.items[0]
        self.assertEqual(it.url, "https://www.youtube.com/watch?v=abcDEF12345")
        self.assertEqual(it.status, "大佬访谈")
        self.assertEqual(it.level, "视频")
        self.assertIn("VLA models", it.summary)
        self.assertNotIn("Subscribe", it.summary)


if __name__ == "__main__":
    unittest.main()

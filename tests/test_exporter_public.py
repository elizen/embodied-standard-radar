"""Tests for public front-of-house site sanitization (export_public_site)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from radar.exporter import export_public_site, sanitize_editorial_markdown, sanitize_public_markdown


class PublicSiteExportTests(unittest.TestCase):
    def test_sanitize_public_markdown_strips_archive_hints(self) -> None:
        raw = (
            "统计周期：2026-12-18 ~ 2026-12-24 | 全文归档：12 条（核心必读 8 条） | 赛道分布：标准 3\n"
            "- 元数据：2026-12-07 | 工信部 | 归档文件：`sources/01_test.md`\n"
            "- [查看原文](https://example.org/a)\n"
        )
        cleaned = sanitize_public_markdown(raw)
        self.assertNotIn("sources/01_test.md", cleaned)
        self.assertNotIn("全文归档", cleaned)
        self.assertIn("https://example.org/a", cleaned)
        self.assertIn("赛道分布：标准 3", cleaned)

    def test_export_public_site_omits_backstage_files_and_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            site = root / "site"
            data = site / "data"
            assets = site / "assets"
            data.mkdir(parents=True)
            assets.mkdir(parents=True)
            (site / "index.html").write_text(
                '<html><head><link rel="stylesheet" href="./assets/app.css" /><meta name="radar-ext-fonts" content="./assets/fonts.css" /></head><script src="./assets/app.js"></script></html>',
                encoding="utf-8",
            )
            (assets / "app.css").write_text("body{}", encoding="utf-8")
            (assets / "fonts.css").write_text("@font-face{font-family:'Inter';src:url('./fonts/inter.woff2') format('woff2')}", encoding="utf-8")
            (assets / "fonts").mkdir()
            (assets / "fonts" / "inter.woff2").write_bytes(b"wOF2dummy")
            (assets / "app.js").write_text("// js", encoding="utf-8")

            (data / "meta.json").write_text(
                json.dumps(
                    {
                        "generated_at": "2026-12-24T12:00:00+08:00",
                        "run_id": 29,
                        "total_items": 2,
                        "total_projects": 2,
                        "new_items_count": 1,
                        "status_changes_count": 0,
                        "healthy_sources": 64,
                        "degraded_sources": 0,
                        "error_sources": 0,
                        "tracks": {"committee": 0, "standard": 1, "policy": 0, "industry": 1, "tech": 0},
                        "feedback_summary": {"up_count": 1, "down_count": 1},
                        "digests_count": {"weekly": 1, "monthly": 0},
                    }
                ),
                encoding="utf-8",
            )
            (data / "radar.json").write_text(
                json.dumps(
                    {
                        "generated_at": "2026-12-24T12:00:00+08:00",
                        "items": [
                            {
                                "id": "1",
                                "project_key": "std:GB/Z 312-2026",
                                "track": "standard",
                                "title": "具身智能 智能化分级",
                                "url": "https://std.samr.gov.cn/1",
                                "score": 92,
                                "weight_delta": 8,
                                "downweight_reasons": [],
                                "is_new": True,
                                "feedback": {"vote": "up", "reason": ""},
                            },
                            {
                                "id": "2",
                                "project_key": "title:noise",
                                "track": "industry",
                                "title": "低质水文",
                                "url": "https://example.com/noise",
                                "score": 10,
                                "weight_delta": -30,
                                "downweight_reasons": ["差评模式"],
                                "is_new": True,
                                "feedback": {"vote": "down", "reason": "偏花边水文"},
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )
            (data / "sources.json").write_text(json.dumps({"sources": [{"id": "secret"}]}), encoding="utf-8")
            (data / "feedback_profile.json").write_text(json.dumps({"stats": {"down_count": 1}}), encoding="utf-8")
            (data / "changes.json").write_text(
                json.dumps({"generated_at": "2026-12-24T12:00:00+08:00", "new_items": [{"id": "1"}], "status_changes": []}),
                encoding="utf-8",
            )
            (data / "digests.json").write_text(
                json.dumps(
                    {
                        "generated_at": "2026-12-24T12:00:00+08:00",
                        "weekly": [
                            {
                                "key": "2026-W52",
                                "period": "weekly",
                                "title": "周报",
                                "item_count": 1,
                                "archived_count": 1,
                                "markdown": "正文 | 归档文件：`sources/01_a.md`",
                                "items": [
                                    {
                                        "title": "具身智能",
                                        "url": "https://std.samr.gov.cn/1",
                                        "local_file": "sources/01_a.md",
                                        "archive_file": "sources/01_a.md",
                                        "archived_file": "sources/01_a.md",
                                        "fetched_via": "jina",
                                        "archive_badge": "已归档 · Jina",
                                        "local_attachments": ["sources/a.pdf"],
                                        "score": 90,
                                    }
                                ],
                            }
                        ],
                        "monthly": [],
                    }
                ),
                encoding="utf-8",
            )

            (site / "sw.js").write_text("const PRECACHE_URLS = /*__SW_PRECACHE__*/[];const V='__SW_VERSION__';", encoding="utf-8")
            out = root / "dist-public"
            export_public_site(site, out)

            self.assertTrue((out / "index.html").is_file())
            self.assertTrue((out / "assets" / "app.js").is_file())
            self.assertTrue((out / ".nojekyll").is_file())
            self.assertTrue((out / "_redirects").is_file())
            self.assertTrue((out / "_headers").is_file())
            pub_html = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn('<style id="radar-inline-css">', pub_html)
            self.assertRegex(pub_html, r"\./assets/app\.js\?v=[0-9a-f]{10}")
            self.assertRegex(pub_html, r"\./assets/fonts\.css\?v=[0-9a-f]{10}")
            self.assertTrue((out / "assets" / "fonts" / "inter.woff2").is_file())
            sw_out = (out / "sw.js").read_text(encoding="utf-8")
            self.assertIn("/assets/fonts/inter.woff2", sw_out)
            self.assertNotIn("/assets/fonts.css", sw_out)
            self.assertNotIn("/*__SW_PRECACHE__*/", sw_out)
            self.assertNotIn("// js", (out / "assets" / "app.js").read_text(encoding="utf-8"))
            self.assertIn('rel="modulepreload"', pub_html)
            self.assertTrue((out / "data" / "bootstrap.json").is_file())
            self.assertTrue((out / "data" / "videos.json").is_file())
            headers_txt = (out / "_headers").read_text(encoding="utf-8")
            self.assertIn("immutable", headers_txt)
            self.assertFalse((out / "data" / "sources.json").exists())
            self.assertFalse((out / "data" / "feedback_profile.json").exists())

            pub_meta = json.loads((out / "data" / "meta.json").read_text(encoding="utf-8"))
            self.assertNotIn("run_id", pub_meta)
            self.assertNotIn("healthy_sources", pub_meta)
            self.assertNotIn("feedback_summary", pub_meta)
            self.assertEqual(pub_meta["total_projects"], 1)
            self.assertEqual(pub_meta["tracks"]["standard"], 1)
            self.assertEqual(pub_meta["tracks"]["industry"], 0)

            pub_radar = json.loads((out / "data" / "radar.json").read_text(encoding="utf-8"))
            self.assertEqual(len(pub_radar["items"]), 1)
            kept = pub_radar["items"][0]
            for secret_key in ("feedback", "weight_delta", "downweight_reasons", "score", "is_new"):
                self.assertNotIn(secret_key, kept)

            pub_changes = json.loads((out / "data" / "changes.json").read_text(encoding="utf-8"))
            self.assertEqual(pub_changes["new_items"], [])

            pub_digests = json.loads((out / "data" / "digests.json").read_text(encoding="utf-8"))
            w = pub_digests["weekly"][0]
            self.assertNotIn("archived_count", w)
            self.assertNotIn("sources/01_a.md", w["markdown"])
            self.assertNotIn("local_file", w["items"][0])
            self.assertNotIn("fetched_via", w["items"][0])
            self.assertNotIn("archive_badge", w["items"][0])

    def test_publish_public_to_edge_orders_meta_last_and_skips_backstage(self) -> None:
        from radar.exporter import publish_public_to_edge

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            data_dir.mkdir()
            for fname in ("meta.json", "radar.json", "changes.json", "digests.json", "sources.json", "feedback_profile.json"):
                (data_dir / fname).write_text(json.dumps({"file": fname}), encoding="utf-8")

            calls: list[tuple[str, str]] = []

            def fake_uploader(url: str, body: bytes, headers: dict[str, str], timeout: int) -> tuple[int, str]:
                self.assertEqual(headers.get("Authorization"), "Bearer test-secret-123")
                calls.append((url, json.loads(body.decode("utf-8"))["file"]))
                return 200, json.dumps({"ok": True, "updated_at": "2026-12-26T06:00:00Z"})

            res = publish_public_to_edge(
                data_dir,
                endpoint="https://robotics.elizen.me/data/_sync",
                token="test-secret-123",
                uploader=fake_uploader,
            )
            self.assertEqual(len(res), 4)
            uploaded_files = [f for _, f in calls]
            # Must upload data payloads first, meta.json last, and never backstage JSONs
            self.assertEqual(uploaded_files, ["radar.json", "changes.json", "digests.json", "meta.json"])

    def test_sanitize_editorial_markdown_strips_kitchen_lines(self) -> None:
        raw = (
            "# 具身智能周报\n"
            "**统计周期**：2026-12-18 ~ 2026-12-24 | **全文归档**：10 条 | **赛道分布**：标准 4\n"
            "- **元数据**：2026-12-20 | 工信部 | 归档文件：`sources/01.md`\n"
            "## 一、核心观察（深度逐篇解读）\n"
            "正文第一段。\n"
        )
        cleaned = sanitize_editorial_markdown(raw)
        self.assertNotIn("统计周期", cleaned)
        self.assertNotIn("全文归档", cleaned)
        self.assertNotIn("赛道分布", cleaned)
        self.assertNotIn("元数据", cleaned)
        self.assertNotIn("sources/01.md", cleaned)
        self.assertNotIn("深度逐篇解读", cleaned)
        self.assertIn("正文第一段。", cleaned)

    def test_two_tier_export_isolates_pro_data_and_locks_archive_digests(self) -> None:
        from radar.exporter import publish_public_to_edge

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            site = root / "site"
            data = site / "data"
            assets = site / "assets"
            data.mkdir(parents=True)
            assets.mkdir(parents=True)
            (site / "index.html").write_text('<html><script src="./assets/app.js"></script></html>', encoding="utf-8")
            (assets / "app.js").write_text("// ok", encoding="utf-8")

            (data / "meta.json").write_text(json.dumps({"generated_at": "2026-12-26T12:00:00+08:00"}), encoding="utf-8")
            (data / "changes.json").write_text(json.dumps({"new_items": [], "status_changes": []}), encoding="utf-8")
            (data / "radar.json").write_text(
                json.dumps(
                    {
                        "generated_at": "2026-12-26T12:00:00+08:00",
                        "items": [
                            {
                                "id": "std-1",
                                "project_key": "std:GB/T 1000-2026",
                                "track": "standard",
                                "relevance": "core",
                                "level": "国标",
                                "status": "正在审批",
                                "title": "人形机器人 安全要求",
                                "summary": "公示截止 2027-01-15",
                                "org": "SAC/TC591",
                                "drafting_orgs": ["单位A", "单位B", "单位C", "单位D", "单位E"],
                                "events": [
                                    {"date": "2026-08-01", "type": "立项"},
                                    {"date": "2026-12-20", "type": "正在审批"},
                                ],
                                "url": "https://std.samr.gov.cn/1",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            (data / "digests.json").write_text(
                json.dumps(
                    {
                        "generated_at": "2026-12-26T12:00:00+08:00",
                        "weekly": [
                            {"key": "2026-W52", "title": "最新周报", "markdown": "第一段最新周报内容。\n\n第二段深度内容。", "items": []},
                            {"key": "2026-W51", "title": "往期周报", "markdown": "往期第一段。\n\n往期第二段。\n\n往期机密第三段。", "items": []},
                        ],
                        "monthly": [
                            {"key": "2026-12", "title": "12月月报", "markdown": "月报第一段。\n\n月报第二段。\n\n月报机密第三段。", "items": []},
                        ],
                    }
                ),
                encoding="utf-8",
            )

            out_pub = root / "dist-public"
            out_pro = root / "dist-pro"
            export_public_site(site, out_pub, pro_dir=out_pro)

            # Pro files MUST exist in dist-pro and NEVER in dist-public
            self.assertTrue((out_pro / "pro-standards.json").is_file())
            self.assertTrue((out_pro / "pro-digests.json").is_file())
            self.assertFalse((out_pub / "data" / "pro-standards.json").exists())
            self.assertFalse((out_pub / "data" / "pro-digests.json").exists())
            self.assertFalse((out_pub / "data" / "sources.json").exists())
            self.assertFalse((out_pub / "data" / "feedback_profile.json").exists())

            # Public Policy & Standards are 100% unlocked (full drafting_orgs, full events, & public standards.json)
            self.assertTrue((out_pub / "data" / "standards.json").is_file())
            pub_stds_file = json.loads((out_pub / "data" / "standards.json").read_text(encoding="utf-8"))
            self.assertEqual(pub_stds_file["total"], 1)
            self.assertEqual(len(pub_stds_file["items"][0]["drafting_orgs"]), 5)
            self.assertEqual(len(pub_stds_file["items"][0]["events"]), 2)

            pub_radar = json.loads((out_pub / "data" / "radar.json").read_text(encoding="utf-8"))
            std_pub = pub_radar["items"][0]
            self.assertEqual(std_pub["drafting_orgs"], ["单位A", "单位B", "单位C", "单位D", "单位E"])
            self.assertEqual(std_pub["drafting_orgs_count"], 5)
            self.assertEqual(std_pub["drafting_orgs_preview"], ["单位A", "单位B", "单位C"])
            self.assertEqual(len(std_pub["events"]), 2)
            self.assertEqual(pub_radar["standards_summary"]["total"], 1)
            self.assertEqual(pub_radar["public_standards"]["total"], 1)

            # Public digests: latest weekly unlocked; older weekly + monthly locked without full text
            pub_dig = json.loads((out_pub / "data" / "digests.json").read_text(encoding="utf-8"))
            self.assertFalse(pub_dig["weekly"][0]["locked"])
            self.assertIn("第二段深度内容", pub_dig["weekly"][0]["markdown"])
            self.assertTrue(pub_dig["weekly"][1]["locked"])
            self.assertEqual(pub_dig["weekly"][1]["markdown"], "")
            self.assertNotIn("往期机密第三段", pub_dig["weekly"][1]["preview_markdown"])
            self.assertTrue(pub_dig["monthly"][0]["locked"])
            self.assertEqual(pub_dig["monthly"][0]["markdown"], "")
            self.assertNotIn("月报机密第三段", pub_dig["monthly"][0]["preview_markdown"])

            # Verify bootstrap.json includes hourly_pulse, tab_rollups, public_standards, and stays compact
            pub_boot = json.loads((out_pub / "data" / "bootstrap.json").read_text(encoding="utf-8"))
            self.assertIn("counts", pub_boot)
            self.assertIn("hourly_pulse", pub_boot)
            self.assertIn("window_24h", pub_boot["hourly_pulse"])
            self.assertIn("recent_increments", pub_boot["hourly_pulse"])
            self.assertIn("tab_rollups", pub_boot)
            self.assertEqual(set(pub_boot["tab_rollups"].keys()), {"framework", "market", "standards", "videos"})
            self.assertIn("public_standards", pub_boot)
            self.assertTrue(pub_boot["has_weekly_digest"])
            self.assertEqual(pub_boot["items"][0]["drafting_orgs_count"], 5)

            # Pro payloads keep full drafting_orgs, full events, and full monthly markdown
            pro_std = json.loads((out_pro / "pro-standards.json").read_text(encoding="utf-8"))
            self.assertEqual(len(pro_std["items"][0]["drafting_orgs"]), 5)
            self.assertEqual(len(pro_std["items"][0]["events"]), 2)
            pro_dig = json.loads((out_pro / "pro-digests.json").read_text(encoding="utf-8"))
            self.assertFalse(pro_dig["monthly"][0]["locked"])
            self.assertIn("月报机密第三段", pro_dig["monthly"][0]["markdown"])

            # Edge publish with pro_dir uploads Pro files first, includes standards.json, and meta.json last
            uploaded: list[str] = []

            def fake_up(url: str, body: bytes, headers: dict[str, str], timeout: int) -> tuple[int, str]:
                uploaded.append(url.rsplit("/", 1)[-1])
                return 200, json.dumps({"ok": True})

            publish_public_to_edge(out_pub / "data", pro_dir=out_pro, token="tok", uploader=fake_up)
            self.assertEqual(
                uploaded,
                [
                    "pro-standards.json",
                    "pro-digests.json",
                    "llms.txt",
                    "llms-full.txt",
                    "feed.xml",
                    "openapi.json",
                    "videos.json",
                    "standards.json",
                    "bootstrap.json",
                    "framework.json",
                    "theses.json",
                    "taxonomy.json",
                    "radar.json",
                    "changes.json",
                    "digests.json",
                    "meta.json",
                ],
            )

            # Verify AI-native root files & locked-digest redlines in dist-public
            for root_file in ("llms.txt", "llms-full.txt", "feed.xml", "openapi.json"):
                self.assertTrue((out_pub / root_file).is_file(), f"Missing {root_file}")
            self.assertTrue((out_pub / "data" / "framework.json").is_file())
            self.assertTrue((out_pub / "data" / "theses.json").is_file())
            self.assertTrue((out_pub / "data" / "taxonomy.json").is_file())
            self.assertFalse((out_pub / "data" / "feedback.json").exists())

            llms_full = (out_pub / "llms-full.txt").read_text(encoding="utf-8")
            self.assertIn("单位A、单位B、单位C、单位D、单位E（共 5 家）", llms_full)
            self.assertNotIn("往期机密第三段", llms_full)
            self.assertNotIn("月报机密第三段", llms_full)

            import xml.etree.ElementTree as ET
            atom_root = ET.fromstring((out_pub / "feed.xml").read_text(encoding="utf-8"))
            self.assertTrue(atom_root.tag.endswith("feed"))
            self.assertNotIn("月报机密第三段", (out_pub / "feed.xml").read_text(encoding="utf-8"))

            openapi = json.loads((out_pub / "openapi.json").read_text(encoding="utf-8"))
            self.assertEqual(openapi["openapi"], "3.1.0")
            for ep in (
                "/api/v1/pulse",
                "/api/v1/framework",
                "/api/v1/market",
                "/api/v1/standards",
                "/api/v1/deadlines",
                "/api/v1/theses",
                "/api/v1/taxonomy",
                "/api/v1/compliance",
                "/api/leads/subscribe",
                "/api/v1/pro/standards",
                "/api/v1/pro/digests",
            ):
                self.assertIn(ep, openapi["paths"])

    def test_frontpage_bootstrap_special_and_theses_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            site = root / "site"
            data = site / "data"
            assets = site / "assets"
            cfg = root / "config"
            data.mkdir(parents=True)
            assets.mkdir(parents=True)
            cfg.mkdir(parents=True)
            (site / "index.html").write_text('<html><script src="./assets/app.js"></script></html>', encoding="utf-8")
            (assets / "app.js").write_text("// ok", encoding="utf-8")

            (cfg / "editorial.json").write_text(
                json.dumps(
                    {
                        "cover_key": "2026-12-special",
                        "featured_video_id": "ZEheHVY89Iw",
                        "featured_video_takeaway": "真实物理世界不存在干净抽象。",
                        "editor_notes": {
                            "std:GB/T 1000-2026": "主编注：关键标准。",
                            "secret:nonexistent": "不应泄露。",
                        },
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (data / "meta.json").write_text(json.dumps({"generated_at": "2026-12-28T12:00:00+08:00"}), encoding="utf-8")
            (data / "changes.json").write_text(json.dumps({"new_items": [], "status_changes": []}), encoding="utf-8")
            (data / "radar.json").write_text(
                json.dumps(
                    {
                        "generated_at": "2026-12-28T12:00:00+08:00",
                        "items": [
                            {
                                "id": "std-1",
                                "project_key": "std:GB/T 1000-2026",
                                "track": "standard",
                                "relevance": "core",
                                "level": "国标",
                                "status": "拟立项",
                                "title": "世界模型 第3部分",
                                "summary": "截止 2027-01-01",
                                "org": "SAC",
                                "drafting_orgs": ["单位A", "单位B"],
                                "url": "https://std.samr.gov.cn/1",
                            },
                            {
                                "id": "vid-1",
                                "project_key": "vid:ZEheHVY89Iw",
                                "track": "tech",
                                "relevance": "core",
                                "level": "视频",
                                "status": "大佬访谈",
                                "title": "Sergey Levine Interview",
                                "org": "Dwarkesh Podcast",
                                "url": "https://www.youtube.com/watch?v=ZEheHVY89Iw",
                            },
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (data / "digests.json").write_text(
                json.dumps(
                    {
                        "generated_at": "2026-12-28T12:00:00+08:00",
                        "special": [
                            {
                                "key": "2026-12-special",
                                "period": "special",
                                "title": "创刊专题",
                                "headline": "跨过演示期",
                                "deck": "核心导读",
                                "kicker": "创刊专题 · COVER SPECIAL",
                                "anchors": ["285号", "W-WAM"],
                                "reading_time_min": 9,
                                "featured": True,
                                "free_full": True,
                                "markdown": "## 一、总表\n\n公开全文。",
                                "items": [],
                            },
                            {
                                "key": "2026-11-pro-special",
                                "period": "special",
                                "title": "往期付费专题",
                                "free_full": False,
                                "markdown": "第一段。\n\n第二段。\n\n机密第三段。",
                                "items": [],
                            },
                        ],
                        "weekly": [{"key": "2026-W52", "title": "周报", "markdown": "周报全文。", "items": []}],
                        "monthly": [{"key": "2026-12", "title": "月报", "markdown": "月报一段。\n\n二段。\n\n三段。", "items": []}],
                        "theses": [{"id": "t1", "category": "模型路线", "title": "命题一", "verdict": "判断一"}],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            out_pub = root / "dist-public"
            out_pro = root / "dist-pro"
            export_public_site(site, out_pub, pro_dir=out_pro, editorial_path=cfg / "editorial.json")

            boot = json.loads((out_pub / "data" / "bootstrap.json").read_text(encoding="utf-8"))
            fp = boot["frontpage"]
            self.assertEqual(fp["cover"]["key"], "2026-12-special")
            self.assertEqual(fp["cover"]["headline"], "跨过演示期")
            self.assertTrue(fp["cover"]["free_full"])
            self.assertEqual(fp["featured_video"]["video_id"], "ZEheHVY89Iw")
            self.assertEqual(fp["featured_video"]["takeaway"], "真实物理世界不存在干净抽象。")
            self.assertEqual(len(fp["pillars"]), 4)
            self.assertEqual([p["code"] for p in fp["pillars"]], ["01", "02", "03", "04"])
            self.assertEqual([p["id"] for p in fp["pillars"]], ["agi", "tech_industry", "market", "standard_policy"])
            self.assertEqual(fp["pillars"][0]["target_view"], "market")
            self.assertEqual(fp["pillars"][0]["target_sub"], "agi")
            self.assertEqual(fp["pillars"][1]["target_view"], "framework")
            self.assertEqual(fp["pillars"][1]["target_sub"], "matrix")
            self.assertEqual(fp["pillars"][2]["target_view"], "market")
            self.assertEqual(fp["pillars"][2]["target_sub"], "shipments")
            self.assertEqual(fp["pillars"][3]["target_view"], "standards")
            self.assertEqual(fp["pillars"][3]["target_sub"], "policy-lens")
            self.assertTrue(all(not str(p["headline_metric"]).endswith("→") for p in fp["pillars"]))
            self.assertEqual(len(fp["dossiers"]), 3)
            self.assertEqual(fp["dossiers"][0]["kind"], "view")
            self.assertEqual(fp["dossiers"][0]["target_view"], "framework")
            self.assertEqual(fp["dossiers"][0]["target_tab"], "matrix")
            self.assertIn("重点方向落地进度与工程卡点评估", fp["dossiers"][0]["title"])
            self.assertEqual(fp["dossiers"][1]["kind"], "view")
            self.assertEqual(fp["dossiers"][1]["target_view"], "market")
            self.assertEqual(fp["dossiers"][1]["target_tab"], "shipments")
            self.assertEqual(fp["dossiers"][2]["kind"], "view")
            self.assertEqual(fp["dossiers"][2]["target_view"], "standards")
            self.assertEqual(fp["dossiers"][2]["target_tab"], "policy-lens")
            self.assertEqual(len(fp["deadlines"]), 1)
            self.assertIn("std:GB/T 1000-2026", fp["editor_notes"])
            self.assertNotIn("secret:nonexistent", fp["editor_notes"])

            dig = json.loads((out_pub / "data" / "digests.json").read_text(encoding="utf-8"))
            self.assertFalse(dig["special"][0]["locked"])
            self.assertIn("公开全文", dig["special"][0]["markdown"])
            self.assertTrue(dig["special"][1]["locked"])
            self.assertNotIn("机密第三段", dig["special"][1]["preview_markdown"])
            self.assertEqual(len(dig["theses"]), 1)

            pro_dig = json.loads((out_pro / "pro-digests.json").read_text(encoding="utf-8"))
            self.assertFalse(pro_dig["special"][1]["locked"])
            self.assertIn("机密第三段", pro_dig["special"][1]["markdown"])

            # Verify ~1,100-char 30% preview hook on realistic long locked report
            from radar.exporter import _extract_preview_markdown
            long_md = (
                "# 2027 量产与合规实操手册\n\n"
                "## 一、开篇摘要与五类构型总表\n\n"
                + ("本报告基于一线整机厂与零部件供应商实测数据，逐项梳理端侧控制延迟、连续运行故障率、高倍率电池运输鉴定及欧盟机械法规强制时间表。" * 4)
                + "\n\n| 构型 | 主要场景 | 关键门槛 |\n| :--- | :--- | :--- |\n"
                "| 轮式双臂 | 汽配与3C上下料 | 腰臂包络与连续两班倒节拍 |\n"
                "| 双足人形 | 仓储料箱搬运 | 动态平衡耗电与跌倒防护 |\n\n"
                + "\n\n".join(
                    f"## 第{idx}章 会员专享深度章节\n\n" + ("付费正文详细拆解内容与内部尽调核对清单。" * 18)
                    for idx in range(2, 9)
                )
            )
            hook_preview = _extract_preview_markdown(long_md)
            self.assertGreaterEqual(len(hook_preview), 450)
            self.assertLessEqual(len(hook_preview), 1400)
            self.assertIn("| 轮式双臂 |", hook_preview)
            self.assertNotIn("第7章 会员专享深度章节", hook_preview)

    def test_export_all_writes_root_ai_artifacts_only_when_site_index_present(self) -> None:
        from radar.exporter import export_all
        from radar.models import NormalizedItem, SourceConfig
        from radar.storage import RadarStorage

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = root / "test.db"
            site = root / "site"
            site_data = site / "data"
            site.mkdir(parents=True)
            (site / "index.html").write_text("<html></html>", encoding="utf-8")

            with RadarStorage(db_path) as storage:
                storage.sync_sources(
                    [
                        SourceConfig(
                            id="samr",
                            name="SAMR",
                            track="standard",
                            adapter="samr_gb_api",
                            url="https://std.samr.gov.cn/",
                        )
                    ]
                )
                run_id = storage.start_run(1)
                storage.upsert_item(
                    NormalizedItem(
                        project_key="std:GB/T 99999-2026",
                        source_id="samr",
                        source_name="SAMR",
                        track="standard",
                        relevance="core",
                        level="国标",
                        std_code="GB/T 99999-2026",
                        plan_code="",
                        status="正在审批",
                        title="人形机器人 电气与熔断安全通用规范",
                        title_norm="人形机器人电气与熔断安全通用规范",
                        summary="公示截止 2027-01-20",
                        org="SAC/TC591",
                        drafting_orgs=["公开单位一", "公开单位二", "公开单位三", "未公开起草单位四"],
                        published_at="2026-12-26",
                        url="https://std.samr.gov.cn/99999",
                        attachments=[],
                        tags=["人形机器人"],
                    ),
                    run_id=run_id,
                )
                storage.finish_run(
                    run_id,
                    healthy_sources=1,
                    degraded_sources=0,
                    error_sources=0,
                    new_items_count=1,
                    status_changes_count=0,
                )
                paths = export_all(
                    storage,
                    site_data,
                    generated_at="2026-12-28T10:00:00+08:00",
                    feedback_path=root / "fb.json",
                    library_dir=root / "empty_lib",
                )

            self.assertIn("theses", paths)
            self.assertIn("taxonomy", paths)
            self.assertIn("standards", paths)
            self.assertIn("llms_txt", paths)
            self.assertTrue((site_data / "standards.json").is_file())
            self.assertTrue((site / "llms.txt").is_file())
            self.assertTrue((site / "llms-full.txt").is_file())
            self.assertTrue((site / "feed.xml").is_file())
            self.assertTrue((site / "openapi.json").is_file())
            self.assertIn("未公开起草单位四", (site / "llms-full.txt").read_text(encoding="utf-8"))
            meta_saved = json.loads((site_data / "meta.json").read_text(encoding="utf-8"))
            self.assertIn("hourly_pulse", meta_saved)
            self.assertGreaterEqual(len(meta_saved["hourly_pulse"]["recent_increments"]), 1)

    def test_public_reports_and_dossiers_have_zero_kitchen_leaks_or_ai_jargon(self) -> None:
        from radar.exporter import sanitize_editorial_markdown

        # Verify sanitizer strips backstage phrasing
        dirty = (
            "## 二、防遗漏高信号盲区（Under-the-Radar Picks）\n"
            "根据本雷达库 2026-12-28 实时快照（含 4 条防遗漏盲区线索），每小时增量如下。\n"
            "- 某条目（[查看原文](https://example.com)，归档：`sources/01_test.md`）\n"
            "- *归档范围如实说明*：仅捕获导航壳 `metadata_fallback`\n"
        )
        cleaned = sanitize_editorial_markdown(dirty)
        for bad in ("本雷达库", "雷达库", "实时快照", "每小时增量", "防遗漏盲区", "sources/01_", "metadata_fallback"):
            self.assertNotIn(bad, cleaned)

        # Verify real repo public-facing dossiers & special reports are spotless
        repo_root = Path(__file__).resolve().parent.parent
        kitchen_terms = (
            "本雷达库",
            "雷达库",
            "实时快照",
            "4 份长访谈",
            "3 篇 arXiv PDF",
            "每小时增量",
            "防遗漏盲区",
            "sources/01_",
        )
        banned_ai_terms = (
            "透视", "外溢", "共振", "吞噬", "破壁", "底牌", "卖铲", "聪明钱",
            "马太效应", "薄壳", "去水", "第一性原理", "争鸣", "权力图谱",
            "开发者中枢", "协议矩阵", "情报流", "赋能", "抓手", "心智", "闭环矩阵", "叙事",
        )
        checked_paths = [
            repo_root / "library" / "dossiers" / "theses.json",
            repo_root / "library" / "dossiers" / "framework.json",
            repo_root / "library" / "weekly" / "2026-W52" / "manifest.json",
            repo_root / "library" / "monthly" / "2026-12" / "manifest.json",
            repo_root / "library" / "specials" / "2026-12-embodied-inflection" / "manifest.json",
            repo_root / "library" / "specials" / "2026-12-embodied-inflection" / "REPORT.md",
            repo_root / "library" / "specials" / "2027-01-four-dimensional-essence" / "manifest.json",
            repo_root / "library" / "specials" / "2027-01-four-dimensional-essence" / "REPORT.md",
            repo_root / "library" / "specials" / "2027-01-commercial-compliance-playbook" / "manifest.json",
            repo_root / "library" / "specials" / "2027-01-commercial-compliance-playbook" / "REPORT.md",
        ]
        for path in checked_paths:
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            for k in kitchen_terms:
                if k == "sources/01_" and path.name == "manifest.json" and path.parent.parent.name in ("weekly", "monthly"):
                    continue  # internal archive metadata stripped during export-public
                self.assertNotIn(k, text, f"Kitchen leak '{k}' found in {path}")
            for w in banned_ai_terms:
                self.assertNotIn(w, text, f"Banned AI word '{w}' found in {path}")


if __name__ == "__main__":
    unittest.main()

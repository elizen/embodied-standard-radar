"""Unit tests for noise filtering, relevance classification, pipeline runs, and JSON export contract."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from radar.adapters import HttpResponse
from radar.models import RawItem, SourceConfig
from radar.pipeline import FilteringRules, classify_item, run_update

SAMPLE_FILTERING = {
    "core_keywords": ["人形机器人", "具身智能", "灵巧手", "humanoid", "embodied ai", "vla"],
    "related_keywords": ["机器人", "人工智能", "大模型", "dexterous"],
    "stage_keywords": {
        "拟立项": ["拟立项", "立项公示"],
        "征求意见": ["征求意见", "公开征求"],
        "正在审批": ["报批公示", "正在审批", "正在批准"],
        "即将实施": ["即将实施"],
        "现行": ["现行", "批准发布"],
        "废止": ["废止"],
    },
    "exclude_url_patterns": [r"kats\.go\.kr", r"bsigroup\.com", r"beian\.miit\.gov\.cn"],
    "exclude_title_patterns": [r"^联系我们$", r"^网站地图$", r"^首页$", r"跳舞|整活|春晚|搞笑|Video Friday:"],
    "industry_tag_keywords": {
        "融资": ["融资", "领投", "raises", "series a", "series b", "funding"],
        "并购": ["并购", "收购", "acquisition"],
        "IPO": ["IPO", "上市"],
        "量产": ["量产", "下线", "mass production"],
        "商业化": ["商业化", "部署", "deployment", "partnership"],
        "供应链": ["供应链", "减速器", "丝杠", "actuator"],
        "新品发布": ["新品", "正式发布", "unveils", "launches"],
    },
}


class TestFilteringAndClassification(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = FilteringRules.from_dict(SAMPLE_FILTERING)
        self.broad_source = SourceConfig(
            id="samr-portal",
            name="SAMR",
            track="policy",
            adapter="html_list",
            url="https://www.samr.gov.cn/bzjss/",
            level="国家",
            require_domain_match=True,
        )
        self.targeted_source = SourceConfig(
            id="lerobot-gh",
            name="LeRobot",
            track="tech",
            adapter="github_releases",
            url="https://github.com/huggingface/lerobot/releases.atom",
            level="开源",
            require_domain_match=False,
            params={"default_relevance": "core"},
        )

    def test_rejects_generic_standard_noise(self) -> None:
        raw = RawItem(
            source_id="samr-portal",
            source_name="SAMR",
            track="policy",
            title="市场监管总局关于发布食品安全国家标准的公告",
            url="https://www.samr.gov.cn/bzjss/202603/t1.html",
        )
        self.assertIsNone(classify_item(raw, self.broad_source, self.rules))

    def test_rejects_excluded_url_and_title_noise(self) -> None:
        raw_url_noise = RawItem(
            source_id="samr-portal",
            source_name="SAMR",
            track="policy",
            title="人形机器人国际合作链接",
            url="https://www.kats.go.kr/humanoid",
        )
        self.assertIsNone(classify_item(raw_url_noise, self.broad_source, self.rules))

        raw_title_noise = RawItem(
            source_id="lerobot-gh",
            source_name="LeRobot",
            track="tech",
            title="联系我们",
            url="https://example.org/contact",
        )
        self.assertIsNone(classify_item(raw_title_noise, self.targeted_source, self.rules))

    def test_ascii_word_boundary_prevents_substring_false_positives(self) -> None:
        # "vla" must NOT match "Vladivostok" or "overlap"
        false_pos = RawItem(
            source_id="samr-portal",
            source_name="SAMR",
            track="tech",
            title="Overlap analysis of Vladivostok port logistics",
            url="https://example.org/port",
        )
        self.assertIsNone(classify_item(false_pos, self.broad_source, self.rules))

        # "vla" MUST match standalone token
        true_pos = RawItem(
            source_id="samr-portal",
            source_name="SAMR",
            track="tech",
            title="Fast VLA policy for bimanual manipulation",
            url="https://example.org/vla-paper",
        )
        norm = classify_item(true_pos, self.broad_source, self.rules)
        self.assertIsNotNone(norm)
        assert norm is not None
        self.assertEqual(norm.relevance, "core")

    def test_core_vs_related_and_stage_and_code_extraction(self) -> None:
        raw_core = RawItem(
            source_id="samr-portal",
            source_name="SAMR",
            track="standard",
            title="关于对《人形机器人安全要求》（GB/T 48316-2026）公开征求意见的通知",
            url="https://www.samr.gov.cn/bzjss/202603/t20260315_1.html",
            published_at="2026-03-15",
        )
        norm = classify_item(raw_core, self.broad_source, self.rules)
        self.assertIsNotNone(norm)
        assert norm is not None
        self.assertEqual(norm.relevance, "core")
        self.assertEqual(norm.status, "征求意见")
        self.assertEqual(norm.std_code, "GB/T 48316-2026")
        self.assertEqual(norm.project_key, "std:GB/T 48316-2026")

        raw_rel = RawItem(
            source_id="samr-portal",
            source_name="SAMR",
            track="policy",
            title="工业机器人安全规范报批公示",
            url="https://www.samr.gov.cn/bzjss/202603/t20260316_2.html",
        )
        norm_rel = classify_item(raw_rel, self.broad_source, self.rules)
        self.assertIsNotNone(norm_rel)
        assert norm_rel is not None
        self.assertEqual(norm_rel.relevance, "related")
        self.assertEqual(norm_rel.status, "正在审批")

    def test_min_relevance_core_drops_related_items(self) -> None:
        core_only_blog = SourceConfig(
            id="nvidia-blog",
            name="NVIDIA Blog",
            track="tech",
            adapter="atom_rss",
            url="https://developer.nvidia.com/blog/feed/",
            require_domain_match=True,
            params={"min_relevance": "core"},
        )
        generic_ai = RawItem(
            source_id="nvidia-blog",
            source_name="NVIDIA Blog",
            track="tech",
            title="New robot simulation benchmark for industrial arms",
            url="https://developer.nvidia.com/blog/generic-robot/",
        )
        # Matches "robot" (related) only -> dropped because min_relevance="core"!
        self.assertIsNone(classify_item(generic_ai, core_only_blog, self.rules))

        core_item = RawItem(
            source_id="nvidia-blog",
            source_name="NVIDIA Blog",
            track="tech",
            title="Training bipedal humanoids with VLA policies",
            url="https://developer.nvidia.com/blog/humanoid-vla/",
        )
        norm = classify_item(core_item, core_only_blog, self.rules)
        self.assertIsNotNone(norm)
        assert norm is not None
        self.assertEqual(norm.relevance, "core")

    def test_industry_track_auto_tagging_and_anti_fluff_across_all_sources(self) -> None:
        industry_src = SourceConfig(
            id="tc-robotics",
            name="TechCrunch Robotics",
            track="industry",
            adapter="atom_rss",
            url="https://techcrunch.com/category/robotics/feed/",
            require_domain_match=False,
        )
        # Anti-fluff MUST block even when require_domain_match=False
        fluff = RawItem(
            source_id="tc-robotics",
            source_name="TechCrunch Robotics",
            track="industry",
            title="人形机器人登春晚大跳舞整活引热议",
            url="https://example.org/fluff",
        )
        self.assertIsNone(classify_item(fluff, industry_src, self.rules))

        # Capital / commercialization tags automatically applied
        funding_item = RawItem(
            source_id="tc-robotics",
            source_name="TechCrunch Robotics",
            track="industry",
            title="Figure AI raises $500M Series B for humanoid mass production deployment",
            url="https://techcrunch.com/2026/12/20/figure-raises/",
            published_at="2026-12-20",
        )
        norm = classify_item(funding_item, industry_src, self.rules)
        self.assertIsNotNone(norm)
        assert norm is not None
        self.assertEqual(norm.track, "industry")
        self.assertEqual(norm.status, "产业动态")
        self.assertIn("融资", norm.tags)
        self.assertIn("量产", norm.tags)
        self.assertIn("商业化", norm.tags)

        # Industry capital tags MUST NOT leak onto non-industry tracks (e.g. "data acquisition" -> 并购)
        tech_src = SourceConfig(
            id="arxiv-embodied",
            name="arXiv",
            track="tech",
            adapter="arxiv_api",
            url="https://export.arxiv.org/api/query",
            require_domain_match=False,
        )
        paper = RawItem(
            source_id="arxiv-embodied",
            source_name="arXiv",
            track="tech",
            title="Skill Acquisition and Data Acquisition for Dexterous Humanoid Robots",
            url="https://arxiv.org/abs/2612.11111",
        )
        norm_paper = classify_item(paper, tech_src, self.rules)
        self.assertIsNotNone(norm_paper)
        assert norm_paper is not None
        self.assertNotIn("并购", norm_paper.tags)


class TestPipelineAndExportContract(unittest.TestCase):
    def test_multi_run_pipeline_and_json_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg_path = root / "sources.json"
            db_path = root / "state" / "standards.db"
            out_dir = root / "site" / "data"

            cfg = {
                "filtering": SAMPLE_FILTERING,
                "sources": [
                    {
                        "id": "samr-gb-core",
                        "name": "国标公开平台",
                        "track": "standard",
                        "level": "国标",
                        "adapter": "samr_gb_api",
                        "url": "https://std.samr.gov.cn/gb/search/gbAdvancedSearchPage",
                        "homepage": "https://std.samr.gov.cn/",
                        "enabled": True,
                        "require_domain_match": False,
                        "params": {"queries": [{"tid": 1, "q": "人形机器人"}]},
                    },
                    {
                        "id": "policy-portal",
                        "name": "政策发布门户",
                        "track": "policy",
                        "level": "国家",
                        "adapter": "html_list",
                        "url": "https://www.samr.gov.cn/bzjss/",
                        "homepage": "https://www.samr.gov.cn/bzjss/",
                        "enabled": True,
                        "require_domain_match": True,
                        "params": {"same_domain_only": True},
                    },
                ],
            }
            cfg_path.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")

            # --- Run 1: initial discovery ---
            def fetcher_run1(url: str, **kw: Any) -> HttpResponse:
                if "std.samr.gov.cn" in url:
                    body = json.dumps(
                        {
                            "total": 1,
                            "rows": [
                                {
                                    "id": "1111222233334444",
                                    "C_C_NAME": "人形机器人整机安全规范",
                                    "C_PLAN_CODE": "20263154-T-604",
                                    "STATUS_NAME": "征求意见",
                                    "CD_NAME": "SAC/TC591",
                                    "ISSUE_DATE": "2026-03-10",
                                }
                            ],
                        }
                    )
                    return HttpResponse(url, 200, {}, body.encode(), body, 50)
                html_doc = """
                <ul>
                  <li><a href="/bzjss/202603/t20260311_1.html">关于推动具身智能标准体系建设的指导意见</a><span>2026-03-11</span></li>
                  <li><a href="/bzjss/202603/t20260311_2.html">食品安全国家标准通用通则</a><span>2026-03-11</span></li>
                </ul>
                """
                return HttpResponse(url, 200, {}, html_doc.encode(), html_doc, 40)

            rep1 = run_update(
                config_path=cfg_path,
                db_path=db_path,
                output_dir=out_dir,
                fetcher=fetcher_run1,
                max_workers=1,
                feedback_path=root / "feedback.json",
                library_dir=root / "library",
            )
            self.assertEqual(rep1.healthy_sources, 2)
            self.assertEqual(rep1.new_items_count, 2)  # Noise item dropped!
            self.assertEqual(rep1.status_changes_count, 0)

            meta1 = json.loads((out_dir / "meta.json").read_text(encoding="utf-8"))
            radar1 = json.loads((out_dir / "radar.json").read_text(encoding="utf-8"))
            sources1 = json.loads((out_dir / "sources.json").read_text(encoding="utf-8"))
            changes1 = json.loads((out_dir / "changes.json").read_text(encoding="utf-8"))
            fb_prof1 = json.loads((out_dir / "feedback_profile.json").read_text(encoding="utf-8"))
            digests1 = json.loads((out_dir / "digests.json").read_text(encoding="utf-8"))

            # Verify exact contract keys (including hourly_pulse rollup)
            self.assertEqual(
                set(meta1.keys()),
                {
                    "generated_at",
                    "run_id",
                    "total_items",
                    "total_projects",
                    "new_items_count",
                    "status_changes_count",
                    "healthy_sources",
                    "degraded_sources",
                    "error_sources",
                    "tracks",
                    "feedback_summary",
                    "digests_count",
                    "hourly_pulse",
                },
            )
            self.assertIn("window_24h", meta1["hourly_pulse"])
            self.assertIn("recent_increments", meta1["hourly_pulse"])
            self.assertEqual(
                set(meta1["tracks"].keys()),
                {"committee", "standard", "policy", "industry", "tech"},
            )
            self.assertEqual(meta1["digests_count"], {"weekly": 0, "monthly": 0, "special": 0})
            self.assertEqual(fb_prof1["stats"]["up_count"], 0)
            self.assertEqual(digests1["weekly"], [])
            self.assertEqual(meta1["total_projects"], 2)
            self.assertEqual(meta1["new_items_count"], 2)
            self.assertEqual(len(radar1["items"]), 2)
            self.assertTrue(all(it["is_new"] for it in radar1["items"]))
            self.assertEqual(len(sources1["sources"]), 2)
            self.assertEqual(len(changes1["new_items"]), 2)

            required_item_keys = {
                "id",
                "project_key",
                "track",
                "relevance",
                "level",
                "std_code",
                "plan_code",
                "status",
                "title",
                "summary",
                "org",
                "drafting_orgs",
                "published_at",
                "first_seen",
                "last_seen",
                "source_id",
                "source_name",
                "url",
                "attachments",
                "tags",
                "is_new",
                "events",
                "score",
                "weight_delta",
                "downweight_reasons",
                "feedback",
            }
            self.assertTrue(required_item_keys.issubset(set(radar1["items"][0].keys())))

            # --- Run 2: status change on standard + policy portal returns 0 items (degraded!) ---
            def fetcher_run2(url: str, **kw: Any) -> HttpResponse:
                if "std.samr.gov.cn" in url:
                    body = json.dumps(
                        {
                            "total": 1,
                            "rows": [
                                {
                                    "id": "1111222233334444",
                                    "C_C_NAME": "人形机器人整机安全规范",
                                    "C_STD_CODE": "GB/T 48316-2026",
                                    "C_PLAN_CODE": "20263154-T-604",
                                    "STATUS_NAME": "正在批准",
                                    "CD_NAME": "SAC/TC591",
                                    "ISSUE_DATE": "2026-03-20",
                                }
                            ],
                        }
                    )
                    return HttpResponse(url, 200, {}, body.encode(), body, 55)
                # Empty HTML -> degraded, but existing policy project must NOT be deleted!
                return HttpResponse(url, 200, {}, b"<html><body></body></html>", "<html><body></body></html>", 30)

            rep2 = run_update(
                config_path=cfg_path,
                db_path=db_path,
                output_dir=out_dir,
                fetcher=fetcher_run2,
                max_workers=1,
                feedback_path=root / "feedback.json",
                library_dir=root / "library",
            )
            self.assertEqual(rep2.healthy_sources, 1)
            self.assertEqual(rep2.degraded_sources, 1)
            self.assertEqual(rep2.new_items_count, 0)
            self.assertEqual(rep2.status_changes_count, 1)
            self.assertEqual(rep2.total_projects, 2)

            changes2 = json.loads((out_dir / "changes.json").read_text(encoding="utf-8"))
            self.assertEqual(len(changes2["status_changes"]), 1)
            sc = changes2["status_changes"][0]
            self.assertEqual(sc["old_status"], "征求意见")
            self.assertEqual(sc["new_status"], "正在审批")


if __name__ == "__main__":
    unittest.main()

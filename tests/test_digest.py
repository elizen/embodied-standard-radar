"""Unit tests for weekly/monthly digest selection, non-clobbering REPORT.md, and digests.json export."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from typing import Any

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from radar.adapters import HttpResponse
from radar.digest import build_digest, compute_date_window, list_digests, select_digest_items
from radar.exporter import export_all
from radar.feedback import FeedbackEngine
from radar.models import NormalizedItem, SourceConfig, compute_project_key, normalize_title_key
from radar.storage import RadarStorage


def _seed_storage(storage: RadarStorage) -> None:
    specs = [
        # standard (6 items, including GB/Z & ISO)
        ("samr-gb-plans", "standard", "国标", "std:GB/T 48316-2026", "GB/T 48316-2026", "20260001-T-604", "征求意见", "人形机器人通用安全要求", "2026-12-22"),
        ("samr-gbz-registry", "standard", "国标", "std:GB/Z 320-2026", "GB/Z 320-2026", "", "拟立项", "具身智能数据采集接口指导性技术文件", "2026-12-21"),
        ("iso-tc299-standards", "standard", "国际", "std:ISO 10218-1:2026", "ISO 10218-1:2026", "", "现行", "ISO/TC 299 Robotics safety requirements", "2026-12-19"),
        ("samr-hb-standards", "standard", "行标", "std:YD/T 6770-2026", "YD/T 6770-2026", "", "即将实施", "具身智能模型测评行标", "2026-12-15"),
        ("samr-db-standards", "standard", "地标", "std:DB31/T 1707-2026", "DB31/T 1707-2026", "", "现行", "上海人形机器人数据集管理规范", "2026-12-10"),
        ("sac-zqyj", "standard", "国标", "plan:20269999-Q-339", "", "20269999-Q-339", "征求意见", "人形机器人信息安全强制性国家标准", "2026-12-23"),
        # committee (4 items)
        ("sac-tc591-plans", "committee", "标委会", "title:c1", "", "20268888-T-604", "拟立项", "TC591人形机器人分委会启动灵巧手标准起草", "2026-12-22"),
        ("tc260-consult", "committee", "标委会", "title:c2", "", "", "征求意见", "全国网安标委TC260发布具身智能安全治理指南", "2026-12-20"),
        ("miit-tc1-news", "committee", "标委会", "title:c3", "", "", "标委会动态", "工信部AI标委会召开具身智能工作组年度会议", "2026-12-18"),
        ("itu-news", "committee", "国际", "title:c4", "", "", "标委会动态", "ITU-T FG-EAI publishes embodied AI taxonomy draft", "2026-12-12"),
        # policy (4 items)
        ("miit-kjs-wjfb", "policy", "部委", "title:p1", "", "", "政策发布", "工信部印发人形机器人创新发展专项行动通知", "2026-12-23"),
        ("beijing-jxj-policy", "policy", "地方", "title:p2", "", "", "政策发布", "北京市经信局发布具身智能产业高质量发展行动方案", "2026-12-21"),
        ("eu-ai-office", "policy", "国际", "title:p3", "", "", "政策发布", "EU Digital Strategy updates AI Act robotics guidelines", "2026-12-14"),
        ("gov-cn-policies", "policy", "国家级", "title:p4", "", "", "政策发布", "国务院关于推进人工智能+制造业融合发展的指导意见", "2026-12-08"),
        # industry (5 items, 1 will be downvoted)
        ("techcrunch-robotics", "industry", "产业", "title:i1", "", "", "产业动态", "Figure AI raises $500M Series B for humanoid mass production", "2026-12-23"),
        ("unitree-news", "industry", "产业", "title:i2", "", "", "产业动态", "宇树科技正式发布新一代工业级人形机器人并启动量产交付", "2026-12-22"),
        ("agibot-news", "industry", "产业", "title:i3", "", "", "产业动态", "智元机器人完成新一轮融资加速商业化部署", "2026-12-20"),
        ("ifr-news", "industry", "产业", "title:i4", "", "", "产业动态", "IFR reports surge in humanoid supply chain investment", "2026-12-11"),
        ("noisy-industry", "industry", "产业", "title:i5-down", "", "", "产业动态", "人形机器人参加综艺节目搞笑花絮", "2026-12-23"),
        # tech (4 items)
        ("hf-daily-papers", "tech", "论文", "title:t1", "", "", "预印本", "Whole-Body VLA Control for Bimanual Humanoids", "2026-12-23"),
        ("gh-huggingface-lerobot", "tech", "开源", "title:t2", "", "", "版本发布", "LeRobot v0.8.0 adds native humanoid teleoperation", "2026-12-22"),
        ("weekly-robotics", "tech", "社区", "title:t3", "", "", "前沿动态", "Weekly Robotics #340: Dexterous tactile hands", "2026-12-19"),
        ("arxiv-embodied-humanoid", "tech", "论文", "title:t4", "", "", "预印本", "Sim-to-Real Contact-Rich Manipulation for Bipedal Robots", "2026-12-09"),
    ]

    sources = {}
    for sid, track, level, *_ in specs:
        if sid not in sources:
            sources[sid] = SourceConfig(
                id=sid,
                name=f"Src {sid}",
                track=track,
                adapter="html_list",
                url=f"https://example.org/{sid}",
                level=level,
            )
    storage.sync_sources(list(sources.values()))
    run_id = storage.start_run(total_sources=len(sources))

    for idx, (sid, track, level, pkey, std_c, plan_c, status, title, pub) in enumerate(specs, start=1):
        tags = ["人形机器人"]
        if track == "industry" and "融资" in title or "raises" in title:
            tags.append("融资")
        if "量产" in title or "mass production" in title:
            tags.append("量产")
        item = NormalizedItem(
            project_key=compute_project_key(std_c, plan_c, title, f"https://example.org/{sid}/{idx}"),
            source_id=sid,
            source_name=f"Src {sid}",
            track=track,
            relevance="core",
            level=level,
            std_code=std_c,
            plan_code=plan_c,
            status=status,
            title=title,
            title_norm=normalize_title_key(title),
            summary=f"摘要：{title}",
            org=f"Org {sid}",
            drafting_orgs=[],
            published_at=pub,
            url=f"https://example.org/{sid}/{idx}",
            attachments=[],
            tags=tags,
        )
        # Override project_key only when explicit non-code key used for test clarity
        if not std_c and not plan_c:
            item.project_key = pkey
        storage.upsert_item(item, run_id=run_id, seen_at="2026-12-24T09:00:00+08:00")

    storage.finish_run(
        run_id,
        healthy_sources=len(sources),
        degraded_sources=0,
        error_sources=0,
        new_items_count=len(specs),
        status_changes_count=0,
    )


class TestDigestEngine(unittest.TestCase):
    def test_date_window_weekly_and_monthly(self) -> None:
        ws, we = compute_date_window("weekly", "2026-W52", reference_date=date(2026, 12, 24))
        self.assertEqual((ws.isoformat(), we.isoformat()), ("2026-12-18", "2026-12-24"))

        ms, me = compute_date_window("monthly", "2026-12", reference_date=date(2026, 12, 24))
        self.assertEqual((ms.isoformat(), me.isoformat()), ("2026-12-01", "2026-12-24"))

    def test_weekly_and_monthly_selection_and_non_clobber_report_and_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = root / "test.db"
            fb_path = root / "feedback.json"
            lib_dir = root / "library"
            out_dir = root / "site_data"

            # Downvote the noisy item so digest selection MUST exclude it
            fb = FeedbackEngine(feedback_path=fb_path)
            fb.record_vote(
                "title:i5-down",
                "down",
                reason="偏花边水文",
                title="人形机器人参加综艺节目搞笑花絮",
                source_id="noisy-industry",
                track="industry",
            )

            def mock_archive_fetcher(url: str, **kw: Any) -> HttpResponse:
                body = f"# Archived {url}\n\n" + ("Rich archived content for deep reading. " * 15)
                return HttpResponse(url, 200, {"content-type": "text/markdown"}, body.encode(), body, 10)

            with RadarStorage(db_path) as storage:
                _seed_storage(storage)

                # 1. Build weekly 2026-W52 with archiving
                w_res = build_digest(
                    storage,
                    period="weekly",
                    key="2026-W52",
                    archive=True,
                    library_dir=lib_dir,
                    feedback_path=fb_path,
                    fetcher=mock_archive_fetcher,
                    jina_delay=0.0,
                    reference_date=date(2026, 12, 24),
                )
                w_manifest = w_res["manifest"]
                self.assertEqual(w_manifest["item_count"], 12)
                self.assertEqual(w_manifest["archived_count"], 12)
                self.assertEqual(w_manifest["track_counts"], {"committee": 2, "standard": 3, "policy": 2, "industry": 3, "tech": 2})

                # Downvoted item excluded!
                w_keys = {it["project_key"] for it in w_manifest["items"]}
                self.assertNotIn("title:i5-down", w_keys)

                # 3-4 under_the_radar items tagged
                utr = [it for it in w_manifest["items"] if it["section"] == "under_the_radar"]
                self.assertGreaterEqual(len(utr), 3)
                self.assertLessEqual(len(utr), 4)
                self.assertTrue(w_res["report_written"])

                # 2. Hand-edit REPORT.md -> rebuild MUST NOT clobber it!
                report_path = w_res["report_path"]
                custom_md = "# 精编深度周报 · 2026-W52\n\n> 这是编辑团队基于原文精编的深度周报摘要，覆盖五大核心赛道。\n\n正文内容。"
                report_path.write_text(custom_md, encoding="utf-8")

                w_res2 = build_digest(
                    storage,
                    period="weekly",
                    key="2026-W52",
                    archive=False,
                    force_report=False,
                    library_dir=lib_dir,
                    feedback_path=fb_path,
                    reference_date=date(2026, 12, 24),
                )
                self.assertFalse(w_res2["report_written"])
                self.assertEqual(report_path.read_text(encoding="utf-8"), custom_md)

                # 3. Build monthly 2026-12 (18 items across all 5 tracks)
                m_res = build_digest(
                    storage,
                    period="monthly",
                    key="2026-12",
                    archive=False,
                    library_dir=lib_dir,
                    feedback_path=fb_path,
                    reference_date=date(2026, 12, 24),
                )
                m_manifest = m_res["manifest"]
                self.assertEqual(m_manifest["item_count"], 18)
                self.assertNotIn("title:i5-down", {it["project_key"] for it in m_manifest["items"]})
                self.assertTrue(all(m_manifest["track_counts"][t] >= 2 for t in ("standard", "committee", "policy", "industry", "tech")))

                # 4. Export all -> digests.json picks up hand-crafted REPORT.md title/summary & meta.json has digests_count
                export_all(storage, out_dir, feedback_path=fb_path, library_dir=lib_dir)
                digests_json = json.loads((out_dir / "digests.json").read_text(encoding="utf-8"))
                meta_json = json.loads((out_dir / "meta.json").read_text(encoding="utf-8"))

                self.assertEqual(meta_json["digests_count"], {"weekly": 1, "monthly": 1, "special": 0})
                self.assertEqual(len(digests_json["weekly"]), 1)
                self.assertEqual(digests_json["weekly"][0]["title"], "精编深度周报 · 2026-W52")
                self.assertIn("精编的深度周报摘要", digests_json["weekly"][0]["summary"])
                self.assertEqual(digests_json["weekly"][0]["markdown"], custom_md)
                self.assertEqual(len(digests_json["monthly"]), 1)
                self.assertEqual(digests_json["monthly"][0]["key"], "2026-12")

    def test_select_excludes_heavily_downweighted_noise(self) -> None:
        items = [
            {
                "project_key": "k-bad",
                "track": "industry",
                "title": "Noisy",
                "source_id": "noisy",
                "published_at": "2026-12-23",
                "score": 15,
                "weight_delta": -25,
                "feedback": None,
            },
            {
                "project_key": "k-good",
                "track": "industry",
                "title": "Good",
                "source_id": "good",
                "published_at": "2026-12-23",
                "score": 85,
                "weight_delta": 0,
                "feedback": None,
            },
        ]
        selected, _, _ = select_digest_items(
            items, period="weekly", key="2026-W52", limit=5, reference_date=date(2026, 12, 24)
        )
        self.assertEqual([x["project_key"] for x in selected], ["k-good"])


if __name__ == "__main__":
    unittest.main()

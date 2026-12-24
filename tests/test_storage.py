"""Unit tests for SQLite storage, identity merging, event timelines, and health tracking."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from radar.models import (
    NormalizedItem,
    SourceConfig,
    compute_project_key,
    normalize_code,
    normalize_title_key,
    safe_url,
)
from radar.storage import DEFAULT_DB_PATH, RadarStorage, resolve_db_path


def _make_source(sid: str = "samr-gb", adapter: str = "samr_gb_api", track: str = "standard") -> SourceConfig:
    return SourceConfig(
        id=sid,
        name=f"Source {sid}",
        track=track,
        adapter=adapter,
        url=f"https://example.org/{sid}",
        homepage=f"https://example.org/{sid}",
        level="国标",
    )


def _make_item(
    *,
    source_id: str = "samr-gb",
    source_name: str = "Source samr-gb",
    track: str = "standard",
    relevance: str = "core",
    level: str = "国标",
    std_code: str = "",
    plan_code: str = "",
    status: str = "征求意见",
    title: str = "人形机器人通用安全要求",
    summary: str = "测试摘要",
    org: str = "SAC/TC591",
    drafting_orgs: list[str] | None = None,
    published_at: str | None = "2026-03-10",
    url: str = "https://std.samr.gov.cn/gb/search/gbDetailed?id=ABC123",
    attachments: list[dict[str, str]] | None = None,
    tags: list[str] | None = None,
) -> NormalizedItem:
    nc = normalize_code(std_code)
    np = normalize_code(plan_code)
    return NormalizedItem(
        project_key=compute_project_key(nc, np, title, url),
        source_id=source_id,
        source_name=source_name,
        track=track,
        relevance=relevance,
        level=level,
        std_code=nc,
        plan_code=np,
        status=status,
        title=title,
        title_norm=normalize_title_key(title),
        summary=summary,
        org=org,
        drafting_orgs=drafting_orgs or [],
        published_at=published_at,
        url=url,
        attachments=attachments or [],
        tags=tags or ["人形机器人"],
        raw_payload={"title": title},
    )


class TestModelsAndPaths(unittest.TestCase):
    def test_resolve_db_path_precedence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cli_path = Path(tmp) / "nested" / "cli.db"
            env_path = Path(tmp) / "env" / "env.db"

            with mock.patch.dict(os.environ, {"STANDARD_TRACKER_DB": str(env_path)}):
                resolved_cli = resolve_db_path(cli_path)
                self.assertEqual(resolved_cli, cli_path)
                self.assertTrue(cli_path.parent.is_dir())

                resolved_env = resolve_db_path(None)
                self.assertEqual(resolved_env, env_path)
                self.assertTrue(env_path.parent.is_dir())

            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("STANDARD_TRACKER_DB", None)
                self.assertEqual(resolve_db_path(None), DEFAULT_DB_PATH)

    def test_safe_url_validation(self) -> None:
        self.assertEqual(safe_url("https://std.samr.gov.cn/gb/1"), "https://std.samr.gov.cn/gb/1")
        self.assertEqual(safe_url("https://example.com/@user/post"), "https://example.com/@user/post")
        self.assertEqual(safe_url("javascript:alert(1)"), "")
        self.assertEqual(safe_url("data:text/html,hi"), "")
        self.assertEqual(safe_url("https://user:pass@example.com/x"), "")
        self.assertEqual(safe_url("https://@example.com/x"), "")
        self.assertEqual(safe_url("https://:@example.com/x"), "")


class TestRadarStorage(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test.db"
        self.storage = RadarStorage(self.db_path)

    def tearDown(self) -> None:
        self.storage.close()
        self._tmp.cleanup()

    def test_schema_tables_created(self) -> None:
        tables = {
            r[0]
            for r in self.storage.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        expected = {"sources", "projects", "items", "events", "fetch_runs", "source_runs"}
        self.assertTrue(expected.issubset(tables))

    def test_project_identity_merging_and_key_upgrade(self) -> None:
        src_news = _make_source("miit-news", adapter="html_list", track="policy")
        src_samr = _make_source("samr-gb", adapter="samr_gb_api", track="standard")
        self.storage.sync_sources([src_news, src_samr])

        # Run 1: discovered as a plan with plan_code only
        run1 = self.storage.start_run(total_sources=2)
        item1 = _make_item(
            source_id="miit-news",
            source_name="MIIT",
            track="policy",
            relevance="related",
            plan_code="20263154-T-604",
            status="征求意见",
            title="人形机器人通用安全要求",
            published_at="2026-03-01",
            url="https://www.miit.gov.cn/notice/1.html",
            tags=["机器人"],
        )
        key1, is_new1, sc1 = self.storage.upsert_item(item1, run_id=run1, source_adapter="html_list")
        self.assertEqual(key1, "plan:20263154-T-604")
        self.assertTrue(is_new1)
        self.assertIsNone(sc1)

        # Run 2: authoritative SAMR source publishes std_code + advances status to 正在审批
        run2 = self.storage.start_run(total_sources=2)
        item2 = _make_item(
            source_id="samr-gb",
            source_name="SAMR",
            track="standard",
            relevance="core",
            std_code="gb/t  48316—2026",
            plan_code="20263154-T-604",
            status="正在审批",
            title="人形机器人通用安全要求",
            drafting_orgs=["北京人形机器人创新中心", "中国电子技术标准化研究院"],
            published_at="2026-03-20",
            url="https://std.samr.gov.cn/gb/search/gbDetailed?id=DEF456",
            attachments=[{"label": "编制说明", "url": "https://std.samr.gov.cn/gb/search/downFile?id=DEF456&docType=explanation"}],
            tags=["人形机器人"],
        )
        key2, is_new2, sc2 = self.storage.upsert_item(item2, run_id=run2, source_adapter="samr_gb_api")
        self.assertEqual(key2, "std:GB/T 48316-2026")
        self.assertFalse(is_new2)
        self.assertIsNotNone(sc2)
        assert sc2 is not None
        self.assertEqual(sc2.old_status, "征求意见")
        self.assertEqual(sc2.new_status, "正在审批")

        # Verify single merged project, 2 items, 2 events (history preserved!)
        projects = self.storage.list_projects()
        self.assertEqual(len(projects), 1)
        proj = projects[0]
        self.assertEqual(proj["project_key"], "std:GB/T 48316-2026")
        self.assertEqual(proj["plan_code"], "20263154-T-604")
        self.assertEqual(proj["relevance"], "core")
        self.assertEqual(proj["status"], "正在审批")
        self.assertEqual(proj["track"], "standard")
        self.assertFalse(proj["is_new"])  # discovered in run1, latest is run2
        self.assertEqual(len(proj["events"]), 2)
        self.assertEqual(len(proj["drafting_orgs"]), 2)
        self.assertEqual(len(proj["attachments"]), 1)

        changes = self.storage.get_status_changes(run_id=run2)
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["old_status"], "征求意见")
        self.assertEqual(changes[0]["new_status"], "正在审批")

        # Verify total evidence items = 2, projects = 1
        stats = self.storage.get_stats()
        self.assertEqual(stats["total_projects"], 1)
        self.assertEqual(stats["total_items"], 2)

    def test_no_status_regression_from_older_secondary_source(self) -> None:
        src_samr = _make_source("samr-gb", adapter="samr_gb_api")
        src_news = _make_source("news", adapter="html_list")
        self.storage.sync_sources([src_samr, src_news])

        run1 = self.storage.start_run(2)
        self.storage.upsert_item(
            _make_item(
                source_id="samr-gb",
                std_code="GB/T 48316-2026",
                status="现行",
                url="https://std.samr.gov.cn/gb/1",
            ),
            run_id=run1,
            source_adapter="samr_gb_api",
        )
        run2 = self.storage.start_run(2)
        _, _, sc = self.storage.upsert_item(
            _make_item(
                source_id="news",
                std_code="GB/T 48316-2026",
                status="征求意见",
                url="https://news.example.org/old-notice",
            ),
            run_id=run2,
            source_adapter="html_list",
        )
        self.assertIsNone(sc)
        proj = self.storage.list_projects()[0]
        self.assertEqual(proj["status"], "现行")
        self.assertEqual(len(proj["events"]), 2)  # Historical evidence still recorded!

    def test_degraded_detection_and_consecutive_failures(self) -> None:
        src = _make_source("tc28", adapter="html_list", track="committee")
        self.storage.sync_sources([src])

        # Run 1: healthy with items
        r1 = self.storage.start_run(1)
        self.storage.upsert_item(
            _make_item(source_id="tc28", title="全国信标委具身智能工作组会议", url="https://nits.org.cn/1"),
            run_id=r1,
        )
        rep1 = self.storage.record_source_run(
            r1, src, http_status=200, latency_ms=120, fetched_count=5, kept_count=1, new_count=1, error=None, checked_at="2026-03-10T08:00:00+08:00"
        )
        self.assertEqual(rep1.status, "ok")
        self.assertEqual(rep1.consecutive_failures, 0)
        self.assertEqual(rep1.last_success, "2026-03-10T08:00:00+08:00")

        # Run 2: HTTP 200 with 0 fetched items -> degraded! History NOT deleted!
        r2 = self.storage.start_run(1)
        rep2 = self.storage.record_source_run(
            r2, src, http_status=200, latency_ms=110, fetched_count=0, kept_count=0, new_count=0, error=None, checked_at="2026-03-10T14:00:00+08:00"
        )
        self.assertEqual(rep2.status, "degraded")
        self.assertEqual(rep2.consecutive_failures, 1)
        self.assertEqual(rep2.last_success, "2026-03-10T08:00:00+08:00")
        self.assertEqual(len(self.storage.list_projects()), 1)

        # Run 3: HTTP 503 error -> error, failures=2
        r3 = self.storage.start_run(1)
        rep3 = self.storage.record_source_run(
            r3, src, http_status=503, latency_ms=300, fetched_count=0, kept_count=0, new_count=0, error="HTTP 503", checked_at="2026-03-10T20:00:00+08:00"
        )
        self.assertEqual(rep3.status, "error")
        self.assertEqual(rep3.consecutive_failures, 2)
        self.assertEqual(rep3.last_success, "2026-03-10T08:00:00+08:00")

        # Run 4: Recovery -> ok, failures reset to 0
        r4 = self.storage.start_run(1)
        rep4 = self.storage.record_source_run(
            r4, src, http_status=200, latency_ms=95, fetched_count=6, kept_count=2, new_count=0, error=None, checked_at="2026-03-11T08:00:00+08:00"
        )
        self.assertEqual(rep4.status, "ok")
        self.assertEqual(rep4.consecutive_failures, 0)
        self.assertEqual(rep4.last_success, "2026-03-11T08:00:00+08:00")

    def test_sorting_date_desc_and_core_tiebreaker(self) -> None:
        src = _make_source("s1")
        self.storage.sync_sources([src])
        run1 = self.storage.start_run(1)
        self.storage.upsert_item(
            _make_item(source_id="s1", title="相关旧条目", relevance="related", published_at="2026-03-15", url="https://e.org/1"),
            run_id=run1,
        )
        self.storage.upsert_item(
            _make_item(source_id="s1", title="核心同日条目", relevance="core", published_at="2026-03-15", url="https://e.org/2"),
            run_id=run1,
        )
        self.storage.upsert_item(
            _make_item(source_id="s1", title="最新相关条目", relevance="related", published_at="2026-03-20", url="https://e.org/3"),
            run_id=run1,
        )
        ordered = [p["title"] for p in self.storage.list_projects()]
        self.assertEqual(ordered, ["最新相关条目", "核心同日条目", "相关旧条目"])

    def test_search_projects(self) -> None:
        src = _make_source("s1")
        self.storage.sync_sources([src])
        run1 = self.storage.start_run(1)
        self.storage.upsert_item(
            _make_item(
                source_id="s1",
                title="灵巧手力控接口规范",
                std_code="GB/T 99999-2026",
                org="全国机器人标委会",
                drafting_orgs=["宇树科技"],
                url="https://e.org/hand",
            ),
            run_id=run1,
        )
        self.assertEqual(len(self.storage.search_projects("灵巧手")), 1)
        self.assertEqual(len(self.storage.search_projects("99999")), 1)
        self.assertEqual(len(self.storage.search_projects("宇树")), 1)
        self.assertEqual(len(self.storage.search_projects("不存在的词")), 0)

    def test_same_run_cross_source_merge_keeps_events_without_spurious_status_change(self) -> None:
        src_plan = _make_source("samr-gb-plans", adapter="samr_gb_api", track="standard")
        src_std = _make_source("samr-gb-standards", adapter="samr_gb_api", track="standard")
        self.storage.sync_sources([src_plan, src_std])

        run1 = self.storage.start_run(2)
        self.storage.upsert_item(
            _make_item(
                source_id="samr-gb-plans",
                std_code="GB/T 48316-2026",
                status="正在审批",
                url="https://std.samr.gov.cn/gb/search/gbDetailed?id=PLAN1",
            ),
            run_id=run1,
            source_adapter="samr_gb_api",
        )
        _, is_new, sc = self.storage.upsert_item(
            _make_item(
                source_id="samr-gb-standards",
                std_code="GB/T 48316-2026",
                status="即将实施",
                url="https://std.samr.gov.cn/gb/search/gbDetailed?id=STD1",
            ),
            run_id=run1,
            source_adapter="samr_gb_api",
        )
        self.assertFalse(is_new)
        self.assertIsNone(sc)  # Same-run cold-start merge should NOT emit a between-run status_change
        proj = self.storage.list_projects()[0]
        self.assertEqual(proj["status"], "即将实施")
        self.assertEqual(proj["source_id"], "samr-gb-standards")
        self.assertEqual(len(proj["events"]), 2)
        self.assertEqual(self.storage.get_status_changes(run_id=run1), [])

        # Run 2: repeat samr-gb-plans -> samr-gb-standards order must be 100% idempotent (0 status changes)
        run2 = self.storage.start_run(2)
        _, is_new_a, sc_a = self.storage.upsert_item(
            _make_item(
                source_id="samr-gb-plans",
                std_code="GB/T 48316-2026",
                status="正在审批",
                url="https://std.samr.gov.cn/gb/search/gbDetailed?id=PLAN1",
            ),
            run_id=run2,
            source_adapter="samr_gb_api",
        )
        _, is_new_b, sc_b = self.storage.upsert_item(
            _make_item(
                source_id="samr-gb-standards",
                std_code="GB/T 48316-2026",
                status="即将实施",
                url="https://std.samr.gov.cn/gb/search/gbDetailed?id=STD1",
            ),
            run_id=run2,
            source_adapter="samr_gb_api",
        )
        self.assertFalse(is_new_a)
        self.assertFalse(is_new_b)
        self.assertIsNone(sc_a)
        self.assertIsNone(sc_b)
        self.assertEqual(self.storage.get_status_changes(run_id=run2), [])

        # Run 3: running samr-gb-plans alone must NEVER downgrade 即将实施 -> 正在审批
        run3 = self.storage.start_run(1)
        _, _, sc_c = self.storage.upsert_item(
            _make_item(
                source_id="samr-gb-plans",
                std_code="GB/T 48316-2026",
                status="正在审批",
                url="https://std.samr.gov.cn/gb/search/gbDetailed?id=PLAN1",
            ),
            run_id=run3,
            source_adapter="samr_gb_api",
        )
        self.assertIsNone(sc_c)
        proj_after = self.storage.list_projects()[0]
        self.assertEqual(proj_after["status"], "即将实施")
        self.assertEqual(proj_after["source_id"], "samr-gb-standards")
        self.assertEqual(len(proj_after["events"]), 2)

    def test_standard_track_upgrades_committee_news_on_matching_std_code(self) -> None:
        src_news = _make_source("miit-tc1-news", adapter="json_api", track="committee")
        src_std = _make_source("miit-tc1-standards", adapter="json_api", track="standard")
        self.storage.sync_sources([src_news, src_std])

        run1 = self.storage.start_run(2)
        self.storage.upsert_item(
            _make_item(
                source_id="miit-tc1-news",
                source_name="MIIT TC1 News",
                track="committee",
                std_code="YD/T 7714-2026",
                status="标委会动态",
                title="人工智能 行业标准发布",
                url="https://miittc1.caict.ac.cn/newsDetail?id=10",
            ),
            run_id=run1,
            source_adapter="json_api",
        )
        self.storage.upsert_item(
            _make_item(
                source_id="miit-tc1-standards",
                source_name="MIIT TC1 Standards",
                track="standard",
                std_code="YD/T 7714-2026",
                status="现行",
                title="人工智能 行业标准正式名称",
                url="https://miittc1.caict.ac.cn/standardDetail?id=99",
            ),
            run_id=run1,
            source_adapter="json_api",
        )
        proj = self.storage.list_projects()[0]
        self.assertEqual(proj["track"], "standard")
        self.assertEqual(proj["source_id"], "miit-tc1-standards")
        self.assertEqual(proj["status"], "现行")
        self.assertEqual(len(proj["events"]), 2)

    def test_numeric_old_status_does_not_emit_spurious_status_change(self) -> None:
        src = _make_source("tc260-zqyj", adapter="json_api", track="standard")
        self.storage.sync_sources([src])
        run1 = self.storage.start_run(1)
        self.storage.upsert_item(
            _make_item(
                source_id="tc260-zqyj",
                title="人工智能语料库安全建设指南",
                status="2",
                url="https://www.tc260.org.cn/bzk/1",
            ),
            run_id=run1,
            source_adapter="json_api",
        )
        run2 = self.storage.start_run(1)
        _, _, sc = self.storage.upsert_item(
            _make_item(
                source_id="tc260-zqyj",
                title="人工智能语料库安全建设指南",
                status="征求意见",
                url="https://www.tc260.org.cn/bzk/1",
            ),
            run_id=run2,
            source_adapter="json_api",
        )
        self.assertIsNone(sc)
        self.assertEqual(self.storage.get_status_changes(run_id=run2), [])
        self.assertEqual(self.storage.list_projects()[0]["status"], "征求意见")


if __name__ == "__main__":
    unittest.main()

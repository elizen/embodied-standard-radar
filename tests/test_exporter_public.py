"""Tests for public front-of-house site sanitization (export_public_site)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from radar.exporter import export_public_site, sanitize_public_markdown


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
                '<html><link href="./assets/app.css"><script src="./assets/app.js"></script></html>',
                encoding="utf-8",
            )
            (assets / "app.css").write_text("body{}", encoding="utf-8")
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

            out = root / "dist-public"
            export_public_site(site, out)

            self.assertTrue((out / "index.html").is_file())
            self.assertTrue((out / "assets" / "app.js").is_file())
            self.assertTrue((out / ".nojekyll").is_file())
            self.assertTrue((out / "_redirects").is_file())
            self.assertTrue((out / "_headers").is_file())
            pub_html = (out / "index.html").read_text(encoding="utf-8")
            self.assertRegex(pub_html, r"\./assets/app\.css\?v=[0-9a-f]{10}")
            self.assertRegex(pub_html, r"\./assets/app\.js\?v=[0-9a-f]{10}")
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


if __name__ == "__main__":
    unittest.main()

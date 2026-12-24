"""Unit tests for CLI subcommands and local HTTP server (/api/health, /api/refresh)."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any
from unittest import mock

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from radar.adapters import HttpFetchError, HttpResponse
from radar.cli import create_server, format_table, main
from radar.pipeline import run_update


def _write_test_config(path: Path) -> None:
    cfg = {
        "filtering": {
            "core_keywords": ["人形机器人", "具身智能"],
            "related_keywords": ["机器人"],
            "stage_keywords": {"征求意见": ["征求意见"], "现行": ["现行"]},
            "exclude_url_patterns": [],
            "exclude_title_patterns": [],
        },
        "sources": [
            {
                "id": "src-ok",
                "name": "测试标准源",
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
                "id": "src-fail",
                "name": "异常测试源",
                "track": "policy",
                "level": "国家",
                "adapter": "html_list",
                "url": "https://fail.example.org/",
                "homepage": "https://fail.example.org/",
                "enabled": True,
                "require_domain_match": True,
                "params": {},
            },
        ],
    }
    path.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")


def _fake_fetcher(url: str, **kw: Any) -> HttpResponse:
    if "fail.example.org" in url:
        raise HttpFetchError("HTTP 500: Internal Server Error", http_status=500, latency_ms=80)
    body = json.dumps(
        {
            "total": 2,
            "rows": [
                {
                    "id": "AABBCCDD11223344",
                    "C_C_NAME": "人形机器人接口规范",
                    "C_STD_CODE": "GB/T 50001-2026",
                    "STATUS_NAME": "征求意见",
                    "CD_NAME": "SAC/TC591",
                    "ISSUE_DATE": "2026-03-14",
                },
                {
                    "id": "AABBCCDD55667788",
                    "C_C_NAME": "人形机器人接口规范 第二部分",
                    "C_STD_CODE": "GB/T 50002-2026",
                    "STATUS_NAME": "征求意见",
                    "CD_NAME": "SAC/TC591",
                    "ISSUE_DATE": "2026-03-13",
                },
            ],
        }
    )
    return HttpResponse(url, 200, {}, body.encode(), body, 35)


class TestCLIAndServer(unittest.TestCase):
    def test_format_table_hairline_borders(self) -> None:
        out = format_table(["名称", "状态"], [["人形机器人标准", "正常"]])
        self.assertIn("┌", out)
        self.assertIn("└", out)
        self.assertIn("人形机器人标准", out)

    def test_cli_subcommands_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg_path = root / "sources.json"
            db_path = root / "standards.db"
            out_dir = root / "out"
            _write_test_config(cfg_path)

            # Seed DB via update with partial failure: non-strict -> exit 0, strict -> exit 1
            with mock.patch("radar.pipeline.http_fetch", side_effect=_fake_fetcher):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = main(
                        [
                            "update",
                            "--config",
                            str(cfg_path),
                            "--db",
                            str(db_path),
                            "--output-dir",
                            str(out_dir),
                            "--max-workers",
                            "1",
                        ]
                    )
                self.assertEqual(rc, 0)
                self.assertIn("测试标准源", buf.getvalue())
                self.assertIn("异常测试源", buf.getvalue())

                # Strict mode fails when any source errors
                buf_strict = io.StringIO()
                with redirect_stdout(buf_strict):
                    rc_strict = main(
                        [
                            "update",
                            "--config",
                            str(cfg_path),
                            "--db",
                            str(db_path),
                            "--output-dir",
                            str(out_dir),
                            "--strict",
                            "--max-workers",
                            "1",
                        ]
                    )
                self.assertEqual(rc_strict, 1)

                # All sources failing -> exit 1 even without --strict
                buf_all_fail = io.StringIO()
                with redirect_stdout(buf_all_fail):
                    rc_fail = main(
                        [
                            "update",
                            "--config",
                            str(cfg_path),
                            "--db",
                            str(db_path),
                            "--output-dir",
                            str(out_dir),
                            "--source",
                            "src-fail",
                            "--max-workers",
                            "1",
                        ]
                    )
                self.assertEqual(rc_fail, 1)

            # status
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["status", "--db", str(db_path)]), 0)
            self.assertIn("src-ok", buf.getvalue())
            self.assertIn("src-fail", buf.getvalue())

            # list (including truncated total display)
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(
                    main(["list", "--db", str(db_path), "--track", "standard", "--relevance", "core", "--limit", "1"]),
                    0,
                )
            self.assertIn("共 2 条，展示前 1 条", buf.getvalue())
            self.assertIn("GB/T 50001-2026", buf.getvalue())

            # new (truncated total display on initial run)
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["new", "--db", str(db_path), "--limit", "1"]), 0)
            self.assertIn("最新一轮变动", buf.getvalue())

            # search (truncated total display)
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["search", "接口规范", "--db", str(db_path), "--limit", "1"]), 0)
            self.assertIn("命中 2 条（展示前 1 条）", buf.getvalue())
            self.assertIn("人形机器人接口规范", buf.getvalue())

            # export
            out_dir2 = root / "export2"
            fb_path = root / "feedback.json"
            lib_dir = root / "library"
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(
                    main(
                        [
                            "export",
                            "--db",
                            str(db_path),
                            "--output-dir",
                            str(out_dir2),
                            "--feedback-path",
                            str(fb_path),
                            "--library-dir",
                            str(lib_dir),
                        ]
                    ),
                    0,
                )
            for fname in ("meta.json", "radar.json", "sources.json", "changes.json", "feedback_profile.json", "digests.json"):
                self.assertTrue((out_dir2 / fname).is_file())

            # feedback vote / summary / import / clear
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(
                    [
                        "feedback",
                        "vote",
                        "std:GB/T 50001-2026",
                        "--up",
                        "--db",
                        str(db_path),
                        "--output-dir",
                        str(out_dir2),
                        "--feedback-path",
                        str(fb_path),
                        "--library-dir",
                        str(lib_dir),
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertIn("std:GB/T 50001-2026", buf.getvalue())

            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["feedback", "summary", "--feedback-path", str(fb_path)]), 0)
            self.assertIn("关注 👍 1 条", buf.getvalue())

            import_file = root / "browser_export.json"
            import_file.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "votes": {
                            "std:GB/T 50002-2026": {
                                "vote": "down",
                                "reason": "偏花边水文",
                                "title": "测试水文条目",
                                "source_id": "src-ok",
                                "track": "standard",
                            }
                        },
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(
                    [
                        "feedback",
                        "import",
                        str(import_file),
                        "--db",
                        str(db_path),
                        "--output-dir",
                        str(out_dir2),
                        "--feedback-path",
                        str(fb_path),
                        "--library-dir",
                        str(lib_dir),
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertIn("合并 1 条反馈", buf.getvalue())

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(
                    [
                        "feedback",
                        "clear",
                        "std:GB/T 50002-2026",
                        "--db",
                        str(db_path),
                        "--output-dir",
                        str(out_dir2),
                        "--feedback-path",
                        str(fb_path),
                        "--library-dir",
                        str(lib_dir),
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertIn("已清除反馈记录", buf.getvalue())

            # digest build & list
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(
                    [
                        "digest",
                        "build",
                        "--period",
                        "weekly",
                        "--key",
                        "2026-W52",
                        "--db",
                        str(db_path),
                        "--library-dir",
                        str(lib_dir),
                        "--output-dir",
                        str(out_dir2),
                        "--feedback-path",
                        str(fb_path),
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertTrue((lib_dir / "weekly" / "2026-W52" / "manifest.json").is_file())
            self.assertTrue((lib_dir / "weekly" / "2026-W52" / "REPORT.md").is_file())

            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["digest", "list", "--library-dir", str(lib_dir)]), 0)
            self.assertIn("2026-W52", buf.getvalue())

    def test_local_http_server_health_and_refresh(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            site_dir = root / "site"
            site_dir.mkdir()
            (site_dir / "index.html").write_text("<html><body>Radar UI</body></html>", encoding="utf-8")
            cfg_path = root / "sources.json"
            db_path = root / "standards.db"
            _write_test_config(cfg_path)

            server = create_server(
                host="127.0.0.1",
                port=0,
                site_dir=site_dir,
                db_path=db_path,
                config_path=cfg_path,
                feedback_path=root / "feedback.json",
                library_dir=root / "library",
            )
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()

            try:
                # 1. Static index.html
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("Radar UI", resp.read().decode("utf-8"))

                # 2. GET /api/health
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(resp.headers.get("Cache-Control"), "no-store")
                    health = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(health["ok"])
                    self.assertEqual(health["mode"], "local")
                    self.assertFalse(health["has_data"])

                # 3. POST /api/refresh (mocking http_fetch inside pipeline)
                with mock.patch("radar.pipeline.http_fetch", side_effect=_fake_fetcher):
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{port}/api/refresh",
                        data=b"{}",
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        self.assertEqual(resp.status, 200)
                        body = json.loads(resp.read().decode("utf-8"))
                        self.assertTrue(body["ok"])
                        self.assertEqual(body["total_projects"], 2)
                        self.assertEqual(body["healthy_sources"], 1)

                # 4. Data exported & /api/health reflects has_data=True
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/data/radar.json", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    radar = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(len(radar["items"]), 2)

                # 4b. GET & POST /api/feedback
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/feedback", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    fb_init = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(fb_init["ok"])
                    self.assertEqual(fb_init["votes"], {})

                vote_payload = json.dumps(
                    {
                        "project_key": "std:GB/T 50001-2026",
                        "vote": "down",
                        "reason": "偏花边水文",
                        "title": "机器人舞台花絮",
                        "source_id": "src-ok",
                        "track": "standard",
                    }
                ).encode("utf-8")
                fb_req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/feedback",
                    data=vote_payload,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(fb_req, timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    fb_res = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(fb_res["ok"])
                    self.assertEqual(fb_res["profile"]["stats"]["down_count"], 1)

                # Re-exported radar.json reflects the downvote immediately
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/data/radar.json", timeout=5) as resp:
                    radar_after = json.loads(resp.read().decode("utf-8"))
                    voted_item = [x for x in radar_after["items"] if x["project_key"] == "std:GB/T 50001-2026"][0]
                    self.assertEqual(voted_item["feedback"]["vote"], "down")
                    self.assertLess(voted_item["weight_delta"], 0)

                # Clear vote via POST /api/feedback
                clear_req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/feedback",
                    data=json.dumps({"project_key": "std:GB/T 50001-2026", "vote": "clear"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(clear_req, timeout=5) as resp:
                    fb_clr = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(fb_clr["votes"], {})

                # 5. Unknown POST path returns 404
                bad_req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/nope", data=b"", method="POST"
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(bad_req, timeout=5)
                self.assertEqual(ctx.exception.code, 404)
                ctx.exception.close()
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()

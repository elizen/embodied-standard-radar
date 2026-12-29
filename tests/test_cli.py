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
            for fname in ("meta.json", "radar.json", "standards.json", "sources.json", "changes.json", "feedback_profile.json", "digests.json", "theses.json", "taxonomy.json", "framework.json"):
                self.assertTrue((out_dir2 / fname).is_file())
            # Exporting to non-site folder must not litter parent with root AI artifacts
            self.assertFalse((root / "llms.txt").exists())

            # framework CLI (markdown & json)
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(
                    main(["framework", "--data-dir", str(out_dir2), "--section", "matrix", "--diagnosis", "inflection"]),
                    0,
                )
            self.assertIn("# 具身智能行业判断与出货融资核实台账", buf.getvalue())

            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(
                    main(["framework", "--data-dir", str(out_dir2), "--section", "shipments", "--format", "json"]),
                    0,
                )
            fw_mkt = json.loads(buf.getvalue())
            self.assertTrue(fw_mkt["ok"])
            self.assertGreaterEqual(fw_mkt["counts"]["shipments"], 1)

            # compliance CLI (markdown & json)
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(
                    main(["compliance", "--data-dir", str(out_dir2), "--morphology", "biped_humanoid", "--market", "cn"]),
                    0,
                )
            self.assertIn("# 具身智能产品合规与标准对标底稿", buf.getvalue())

            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(
                    main(
                        [
                            "compliance",
                            "--data-dir",
                            str(out_dir2),
                            "--morphology",
                            "wheeled_dual_arm",
                            "--market",
                            "eu",
                            "--subsystems",
                            "safety_electrical,model_ota",
                            "--format",
                            "json",
                        ]
                    ),
                    0,
                )
            cmp_json = json.loads(buf.getvalue())
            self.assertTrue(cmp_json["ok"])
            self.assertEqual(cmp_json["query"]["market"], "eu")

            # pro-key issue & hash CLI
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(
                    main(["pro-key", "issue", "--label", "QA-Team", "--expires", "2027-12-31", "--json"]),
                    0,
                )
            issued = json.loads(buf.getvalue())
            self.assertTrue(issued["key"].startswith("rbt_live_"))
            self.assertEqual(issued["label"], "QA-Team")
            self.assertEqual(issued["expires_at"], "2027-12-31T23:59:59+00:00")

            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["pro-key", "hash", issued["key"]]), 0)
            self.assertEqual(buf.getvalue().strip(), issued["hash"])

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

                # 5. Live AI-native endpoints, REST API v1, and Billing endpoints on localhost
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/llms.txt", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("text/plain", resp.headers.get("Content-Type") or "")
                    self.assertIn("具身智能与标准动态雷达", resp.read().decode("utf-8"))

                with urllib.request.urlopen(f"http://127.0.0.1:{port}/llms-full.txt", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("50 子门类", resp.read().decode("utf-8"))

                with urllib.request.urlopen(f"http://127.0.0.1:{port}/feed.xml", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("application/atom+xml", resp.headers.get("Content-Type") or "")
                    self.assertIn("<feed", resp.read().decode("utf-8"))

                with urllib.request.urlopen(f"http://127.0.0.1:{port}/openapi.json", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    oa = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(oa["openapi"], "3.1.0")

                for v1_ep in (
                    "/api/v1/pulse",
                    "/api/v1/framework?diagnosis=inflection",
                    "/api/v1/market?section=shipments",
                    "/api/v1/ledgers?section=shipments",
                    "/api/v1/standards",
                    "/api/v1/deadlines?max_days=60",
                    "/api/v1/theses",
                    "/api/v1/theses?lens=agi",
                    "/api/v1/taxonomy?pillar=A",
                    "/api/v1/compliance?morphology=biped_humanoid&market=cn",
                    "/api/billing/plans",
                ):
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}{v1_ep}", timeout=5) as resp:
                        self.assertEqual(resp.status, 200)
                        payload = json.loads(resp.read().decode("utf-8"))
                        self.assertTrue(payload["ok"])

                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/billing/plans", timeout=5) as resp:
                    plans_doc = json.loads(resp.read().decode("utf-8"))
                    pro_tier = [t for t in plans_doc["tiers"] if t["id"] == "pro_annual"][0]
                    team_tier = [t for t in plans_doc["tiers"] if t["id"] == "team_enterprise"][0]
                    self.assertEqual(pro_tier["price_cny"], 299)
                    self.assertEqual(team_tier["price_cny"], 2999)

                # POST /api/leads/subscribe stores subscriber in SQLite and rejects malformed email
                sub_req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/leads/subscribe",
                    data=json.dumps({"email": "reader@example.com", "source": "homepage"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(sub_req, timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    sub_body = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(sub_body["ok"])
                    self.assertFalse(sub_body["already_subscribed"])

                with urllib.request.urlopen(sub_req, timeout=5) as resp2:
                    sub_body2 = json.loads(resp2.read().decode("utf-8"))
                    self.assertTrue(sub_body2["already_subscribed"])

                bad_sub_req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/leads/subscribe",
                    data=json.dumps({"email": "invalid-email"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as bad_sub_ctx:
                    urllib.request.urlopen(bad_sub_req, timeout=5)
                self.assertEqual(bad_sub_ctx.exception.code, 400)
                bad_sub_ctx.exception.close()

                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/ledgers", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    ldg = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(ldg["canonical_source"], "framework.json")
                    self.assertEqual(len(ldg["chains"]), 4)

                with self.assertRaises(urllib.error.HTTPError) as bad_ldg_ctx:
                    urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/ledgers?section=invalid_sec", timeout=5)
                self.assertEqual(bad_ldg_ctx.exception.code, 400)
                bad_ldg_ctx.exception.close()

                with urllib.request.urlopen(f"http://127.0.0.1:{port}/data/framework.json", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    fw_live = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(len(fw_live["chains"]), 4)

                # Unauthenticated Pro v1 endpoint returns 401
                with self.assertRaises(urllib.error.HTTPError) as pro_ctx:
                    urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/pro/standards", timeout=5)
                self.assertEqual(pro_ctx.exception.code, 401)
                pro_ctx.exception.close()

                # POST /api/billing/checkout returns concierge order_ref
                co_req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/billing/checkout",
                    data=json.dumps({"plan": "pro_annual", "email": "qa@example.com"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(co_req, timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    co_body = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(co_body["ok"])
                    self.assertEqual(co_body["mode"], "concierge")
                    self.assertTrue(co_body["order_ref"].startswith("ord_"))

                # 6. GET /thumb/<11-char-yt-id>.jpg proxy, cache hit, offline 404, and strict ID whitelist
                orig_urlopen = urllib.request.urlopen
                upstream_calls: list[str] = []

                class _FakeImgResp:
                    status = 200

                    def __init__(self, payload: bytes) -> None:
                        self._payload = payload

                    def read(self) -> bytes:
                        return self._payload

                    def __enter__(self) -> "_FakeImgResp":
                        return self

                    def __exit__(self, *exc: Any) -> None:
                        return None

                def _selective_urlopen(req_or_url: Any, *a: Any, **kw: Any) -> Any:
                    target = req_or_url.full_url if hasattr(req_or_url, "full_url") else str(req_or_url)
                    if "127.0.0.1" in target:
                        return orig_urlopen(req_or_url, *a, **kw)
                    upstream_calls.append(target)
                    if "ZEheHVY89Iw" in target:
                        return _FakeImgResp(b"\xff\xd8\xff\xe0FAKEJPEG")
                    raise urllib.error.URLError("offline")

                with mock.patch("urllib.request.urlopen", side_effect=_selective_urlopen):
                    with orig_urlopen(f"http://127.0.0.1:{port}/thumb/ZEheHVY89Iw.jpg?q=max", timeout=5) as resp:
                        self.assertEqual(resp.status, 200)
                        self.assertEqual(resp.headers.get("Content-Type"), "image/jpeg")
                        self.assertEqual(resp.read(), b"\xff\xd8\xff\xe0FAKEJPEG")
                    self.assertEqual(len(upstream_calls), 1)
                    self.assertEqual(upstream_calls[0], "https://robotics.elizen.me/thumb/ZEheHVY89Iw.jpg?q=max")

                    # Second fetch hits memory/disk cache without upstream network call
                    with orig_urlopen(f"http://127.0.0.1:{port}/thumb/ZEheHVY89Iw.jpg?q=max", timeout=5) as resp2:
                        self.assertEqual(resp2.status, 200)
                        self.assertEqual(resp2.read(), b"\xff\xd8\xff\xe0FAKEJPEG")
                    self.assertEqual(len(upstream_calls), 1)

                    # Offline fallback across all 3 candidates returns clean 404
                    with self.assertRaises(urllib.error.HTTPError) as off_ctx:
                        orig_urlopen(f"http://127.0.0.1:{port}/thumb/OFFLINE1234.jpg", timeout=5)
                    self.assertEqual(off_ctx.exception.code, 404)
                    off_ctx.exception.close()

                    # Non-11-char ID is strictly rejected with 404 (zero SSRF)
                    with self.assertRaises(urllib.error.HTTPError) as bad_thumb_ctx:
                        orig_urlopen(f"http://127.0.0.1:{port}/thumb/not-valid-id.jpg", timeout=5)
                    self.assertEqual(bad_thumb_ctx.exception.code, 404)
                    bad_thumb_ctx.exception.close()

                # 7. Unknown POST path returns 404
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

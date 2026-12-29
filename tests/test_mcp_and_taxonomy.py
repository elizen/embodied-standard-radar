"""Comprehensive unit & stdio integration tests for taxonomy, compliance engine, Pro keys, and MCP server."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from radar.framework import (
    VALID_CHAIN_IDS,
    build_framework_payload,
    format_framework_markdown,
    load_framework_dossier,
    query_framework_matrix,
    query_market_ledgers,
)
from radar.mcp_server import MCP_PROTOCOL_VERSION, RadarMcpServer, serve_mcp_stream
from radar.taxonomy import (
    COMPLIANCE_MARKETS,
    COMPLIANCE_MORPHOLOGIES,
    COMPLIANCE_SUBSYSTEMS,
    GUIDELINE_REF,
    PILLAR_DEFS,
    SUBCATEGORY_DEFS,
    build_taxonomy_payload,
    classify_standard_subcategory,
    evaluate_compliance,
    generate_pro_key,
    hash_pro_key,
    is_mandatory_standard,
)


def _seed_sample_data_dir(data_dir: Path) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "meta.json").write_text(
        json.dumps({"generated_at": "2026-12-28T12:00:00+08:00"}, ensure_ascii=False),
        encoding="utf-8",
    )
    (data_dir / "radar.json").write_text(
        json.dumps(
            {
                "generated_at": "2026-12-28T12:00:00+08:00",
                "items": [
                    {
                        "id": "plan:20262542-Q-339",
                        "project_key": "plan:20262542-Q-339",
                        "track": "standard",
                        "relevance": "core",
                        "level": "国标",
                        "plan_code": "20262542-Q-339",
                        "status": "正在审批",
                        "title": "工业机器人安全要求 第1部分：整机",
                        "summary": "强制性国家标准｜归口：SAC/TC591",
                        "org": "SAC/TC591",
                        "drafting_orgs": ["单位甲", "单位乙", "单位丙", "保密起草单位丁", "保密起草单位戊"],
                        "published_at": "2026-12-20",
                        "url": "https://std.samr.gov.cn/q1",
                    },
                    {
                        "id": "title:agent-id-q",
                        "project_key": "title:agent-id-q",
                        "track": "standard",
                        "relevance": "core",
                        "level": "国标",
                        "status": "拟立项",
                        "title": "人工智能 智能体身份标识码",
                        "summary": "国标委拟立项公示｜强制性国标｜截止 2027-01-01｜申报号：2026004466",
                        "org": "SAC/TC28",
                        "drafting_orgs": ["中国电子技术标准化研究院"],
                        "published_at": "2026-12-18",
                        "url": "https://std.samr.gov.cn/id-code",
                    },
                    {
                        "id": "plan:2026-0576T-SJ",
                        "project_key": "plan:2026-0576T-SJ",
                        "track": "standard",
                        "relevance": "core",
                        "level": "行标",
                        "plan_code": "2026-0576T-SJ",
                        "status": "正在审批",
                        "title": "人形机器人 数据采集技术要求",
                        "summary": "工信部报批公示（截止 2027-01-21）｜起草单位：66家",
                        "org": "人形机器人与具身智能标准化技术委员会",
                        "drafting_orgs": ["优必选", "北京人形中心", "智元机器人", "私密单位四"],
                        "published_at": "2026-12-21",
                        "url": "https://std.miit.gov.cn/0576",
                    },
                    {
                        "id": "std:GB/Z 312-2026",
                        "project_key": "std:GB/Z 312-2026",
                        "track": "standard",
                        "relevance": "core",
                        "level": "国标",
                        "std_code": "GB/Z 312-2026",
                        "status": "现行",
                        "title": "人工智能 具身智能智能化分级",
                        "summary": "规定具身智能系统分级框架",
                        "org": "SAC/TC28",
                        "drafting_orgs": ["中国电子技术标准化研究院", "上海AI实验室"],
                        "published_at": "2026-12-18",
                        "url": "https://std.samr.gov.cn/312",
                    },
                    {
                        "id": "std:ISO 10218-1:2025",
                        "project_key": "std:ISO 10218-1:2025",
                        "track": "standard",
                        "relevance": "core",
                        "level": "国际",
                        "std_code": "ISO 10218-1:2025",
                        "status": "现行",
                        "title": "Robotics — Safety requirements — Part 1: Industrial robots",
                        "summary": "International safety baseline for industrial robots",
                        "org": "ISO/TC 299",
                        "drafting_orgs": [],
                        "published_at": "2025-02-01",
                        "url": "https://www.iso.org/standard/73933.html",
                    },
                    {
                        "id": "title:downvoted-noise",
                        "project_key": "title:downvoted-noise",
                        "track": "standard",
                        "relevance": "related",
                        "title": "已踩降权噪声条目",
                        "feedback": {"vote": "down", "reason": "不相关"},
                        "url": "https://example.com/down",
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (data_dir / "digests.json").write_text(
        json.dumps(
            {
                "generated_at": "2026-12-28T12:00:00+08:00",
                "special": [
                    {
                        "key": "2027-01-commercial-compliance-playbook",
                        "period": "special",
                        "title": "2027 具身智能量产交付与中外双轨合规实战手册",
                        "headline": "2027 量产交付与双轨合规手册",
                        "deck": "面向研发与法务负责人的实战清单",
                        "free_full": True,
                        "markdown": "## 一、总纲\n\n公开免费专题全文内容。",
                        "items": [],
                    }
                ],
                "weekly": [
                    {
                        "key": "2026-W52",
                        "period": "weekly",
                        "title": "第52周周报",
                        "markdown": "本周免费试读全文。",
                        "items": [],
                    },
                    {
                        "key": "2026-W51",
                        "period": "weekly",
                        "title": "第51周往期周报",
                        "markdown": "往期导读第一段。\n\n往期导读第二段。\n\nPro机密往期周报第三段。",
                        "items": [],
                    },
                ],
                "monthly": [
                    {
                        "key": "2026-12",
                        "period": "monthly",
                        "title": "12月深度月报",
                        "markdown": "月报导读第一段。\n\n月报导读第二段。\n\nPro机密月报正文第三段。",
                        "items": [],
                    }
                ],
                "theses": [
                    {
                        "id": "llm-vs-dedicated-vla",
                        "slug": "llm-vs-dedicated-vla",
                        "lens": "agi",
                        "chain_id": "agi_to_ceiling",
                        "lens_label": "透过 AI / AGI 看上限",
                        "category": "模型路线",
                        "title": "通用大模型是否会替代专用 VLA / WAM？",
                        "core_question": "独立具身模型是否还有存在价值？",
                        "verdict": "分层协同而非单向清场。",
                        "confidence": "中高",
                        "pro_evidence": [{"claim": "ProDigi 94.2%", "source": "arXiv:2612.41434v1", "date": "2026-12-24", "url": "https://arxiv.org/abs/2612.41434v1"}],
                        "counter_evidence": [{"claim": "中位等待4分30秒", "source": "EmbodiedPerf", "date": "2026-12-24", "url": "https://arxiv.org/abs/2612.40954v1"}],
                        "open_questions": ["100ms内实时接触恢复"],
                        "watch_metrics": ["真机非暂停节拍"],
                        "related_standards": ["GB/Z 312-2026"],
                        "updated_at": "2026-12-28",
                    }
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


class TestTaxonomyAndCompliance(unittest.TestCase):
    def test_six_pillars_and_fifty_subcategories_completeness(self) -> None:
        self.assertEqual(len(PILLAR_DEFS), 6)
        self.assertEqual([p["code"] for p in PILLAR_DEFS], ["A", "B", "C", "D", "E", "F"])
        self.assertEqual(len(SUBCATEGORY_DEFS), 50)
        codes = [s["code"] for s in SUBCATEGORY_DEFS]
        self.assertEqual(len(set(codes)), 50)
        self.assertEqual(codes[0], "AA")
        self.assertEqual(codes[-1], "FH")

    def test_deterministic_classification_and_public_redaction(self) -> None:
        self.assertEqual(
            classify_standard_subcategory({"title": "工业智能模型与系统 世界模型 第3部分：核心能力与分级要求"}),
            "BD",
        )
        self.assertEqual(
            classify_standard_subcategory({"plan_code": "2026-0576T-SJ", "title": "人形机器人 数据采集技术要求"}),
            "BB",
        )
        self.assertEqual(
            classify_standard_subcategory({"std_code": "SJ/T 12353-2026", "title": "人形机器人 训练场构建技术规范"}),
            "AD",
        )
        self.assertEqual(
            classify_standard_subcategory({"title": "仿生机器人用连接器 第2部分：RMA系列小型盲插框架式连接器"}),
            "CI",
        )
        self.assertEqual(
            classify_standard_subcategory({"plan_code": "20262886-T-604", "title": "人形机器人 操作系统技术规范", "org": "中国机械工业联合会"}),
            "DC",
        )
        self.assertEqual(
            classify_standard_subcategory({"plan_code": "20262542-Q-339", "title": "工业机器人安全要求 第1部分：整机"}),
            "FB",
        )
        self.assertTrue(is_mandatory_standard({"plan_code": "20262542-Q-339", "title": "工业机器人安全要求"}))
        self.assertTrue(is_mandatory_standard({"std_code": "GB 44240-2024", "title": "电能存储系统用锂蓄电池安全要求"}))
        self.assertFalse(is_mandatory_standard({"std_code": "GB/T 48317.1-2026", "title": "人形机器人技术要求"}))

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "data"
            _seed_sample_data_dir(d)
            radar = json.loads((d / "radar.json").read_text(encoding="utf-8"))
            tax = build_taxonomy_payload(radar["items"], "2026-12-28T12:00:00+08:00", public_safe=True)

            self.assertEqual(tax["guideline_ref"], GUIDELINE_REF)
            self.assertEqual(tax["summary"]["total_pillars"], 6)
            self.assertEqual(tax["summary"]["total_subcategories"], 50)
            self.assertEqual(tax["summary"]["mapped_standards_count"], 5)
            self.assertEqual(tax["summary"]["mandatory_count"], 2)
            self.assertEqual(tax["summary"]["open_deadlines_count"], 2)
            self.assertEqual(
                tax["summary"]["covered_subcategories"] + tax["summary"]["whitespace_subcategories"],
                50,
            )

            serialized = json.dumps(tax, ensure_ascii=False)
            self.assertNotIn("已踩降权噪声条目", serialized)
            self.assertNotIn("保密起草单位丁", serialized)
            self.assertNotIn("all_standard_ids", serialized)

    def test_compliance_engine_across_morphologies_and_markets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "data"
            _seed_sample_data_dir(d)
            radar = json.loads((d / "radar.json").read_text(encoding="utf-8"))
            tax = build_taxonomy_payload(radar["items"], "2026-12-28T12:00:00+08:00", public_safe=True)

            for morph in COMPLIANCE_MORPHOLOGIES:
                for mkt in COMPLIANCE_MARKETS:
                    res = evaluate_compliance(tax, morphology=morph["id"], market=mkt["id"])
                    self.assertTrue(res["ok"])
                    self.assertGreater(len(res["matched_rules"]), 0)
                    self.assertTrue(res["markdown"].startswith("# 具身智能产品合规与标准对标底稿\n"))

            cn_sub = evaluate_compliance(
                tax,
                morphology="biped_humanoid",
                market="cn",
                subsystems=[COMPLIANCE_SUBSYSTEMS[0]["id"], "model_ota"],
            )
            self.assertGreaterEqual(cn_sub["mandatory_count"], 2)
            self.assertTrue(any(dl["deadline"] == "2027-01-01" for dl in cn_sub["urgent_deadlines"]))

    def test_pro_key_generation_and_hashing(self) -> None:
        raw_key, key_hash = generate_pro_key()
        self.assertTrue(raw_key.startswith("rbt_live_"))
        self.assertEqual(len(raw_key), len("rbt_live_") + 32)
        self.assertEqual(len(key_hash), 64)
        self.assertEqual(hash_pro_key(raw_key), key_hash)
        self.assertEqual(hash_pro_key(f"  {raw_key}\n"), key_hash)
        with self.assertRaises(ValueError):
            hash_pro_key("   ")

    def test_four_dimensional_framework_and_market_ledgers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_dir = root / "data"
            empty_lib = root / "empty_lib"
            _seed_sample_data_dir(data_dir)
            radar = json.loads((data_dir / "radar.json").read_text(encoding="utf-8"))

            # Skeleton fallback when library/dossiers/framework.json does not exist
            dossier = load_framework_dossier(library_dir=empty_lib)
            self.assertEqual([c["id"] for c in dossier["chains"]], list(VALID_CHAIN_IDS))

            payload = build_framework_payload(
                radar["items"],
                library_dir=empty_lib,
                generated_at="2026-12-28T12:00:00+08:00",
            )
            self.assertEqual(payload["summary"]["chains_count"], 4)
            self.assertGreaterEqual(payload["summary"]["matrix_tracks_count"], 4)
            self.assertGreaterEqual(payload["summary"]["shipments_count"], 2)
            # Policy decoding links live 2026-0576T-SJ item from radar.json
            pol0 = payload["policy_via_standards"][0]
            self.assertTrue(any("2026-0576T-SJ" in x["code"] for x in pol0["matched_live_items"]))
            # Downvoted noise must never appear in enriched signals
            self.assertNotIn("已踩降权噪声条目", json.dumps(payload, ensure_ascii=False))

            # Query matrix by diagnosis code & plain-Chinese label & chain
            inf_res = query_framework_matrix(payload, diagnosis="inflection")
            self.assertGreaterEqual(inf_res["count"], 1)
            self.assertTrue(all(r["diagnosis_code"] == "inflection" for r in inf_res["cross_matrix"]))
            self.assertTrue(all(r["diagnosis"] == "开始落地" for r in inf_res["cross_matrix"]))
            self.assertIn("recent_signal_count_7d", inf_res["cross_matrix"][0])
            self.assertIn("latest_signals", inf_res["cross_matrix"][0])

            cn_diag = query_framework_matrix(payload, diagnosis="宣传过热")
            self.assertGreaterEqual(cn_diag["count"], 1)
            self.assertTrue(all(r["diagnosis_code"] == "hype_risk" for r in cn_diag["cross_matrix"]))

            self.assertEqual(set(payload["tab_rollups"].keys()), {"framework", "market", "standards", "videos"})
            self.assertIn("recent_signals", payload["market_ledgers"]["shipments"][0])
            self.assertIn("live_deals_stream", payload["market_ledgers"])

            ch_res = query_framework_matrix(payload, chain="standard_to_policy")
            self.assertEqual(len(ch_res["chains"]), 1)
            self.assertEqual(ch_res["chains"][0]["id"], "standard_to_policy")

            with self.assertRaises(ValueError):
                query_framework_matrix(payload, chain="invalid_chain")

            # Query market ledgers
            ship_res = query_market_ledgers(payload, section="shipments", q="Unitree")
            self.assertEqual(ship_res["counts"]["shipments"], 1)
            self.assertEqual(ship_res["counts"]["funding_deals"], 0)

            with self.assertRaises(ValueError):
                query_market_ledgers(payload, section="unknown_section")

            md = format_framework_markdown(payload, section="overview")
            self.assertIn("# 具身智能行业判断与出货融资核实台账", md)
            self.assertIn("企业公开宣传口径", md)

            # Verify load_theses preserves lens, chain_id, lens_label across all 4 lenses
            from radar.research import load_theses
            live_theses_doc = load_theses()
            live_theses = live_theses_doc["theses"]
            self.assertGreaterEqual(len(live_theses), 12)
            lenses_seen = {t["lens"] for t in live_theses}
            self.assertEqual(lenses_seen, {"agi", "tech_industry", "market", "standard_policy"})
            self.assertTrue(all(t.get("chain_id") and t.get("lens_label") for t in live_theses))

    def test_subscribers_table_hourly_pulse_and_zero_banned_ai_jargon(self) -> None:
        from radar.storage import RadarStorage

        with tempfile.TemporaryDirectory() as tmp:
            db_p = Path(tmp) / "subs.db"
            with RadarStorage(db_p) as storage:
                rec1 = storage.add_subscriber("Engineer@Example.com ", source="homepage")
                self.assertEqual(rec1["email"], "engineer@example.com")
                self.assertFalse(rec1["already_subscribed"])
                rec2 = storage.add_subscriber("engineer@example.com", source="reports")
                self.assertTrue(rec2["already_subscribed"])
                self.assertEqual(storage.count_subscribers(), 1)
                with self.assertRaises(ValueError):
                    storage.add_subscriber("not-an-email")
                hp = storage.build_hourly_pulse(ref_ts="2026-12-29T15:00:00+08:00")
                self.assertIn("window_24h", hp)
                self.assertIn("window_7d", hp)
                self.assertIn("recent_increments", hp)

        repo_root = Path(__file__).resolve().parents[1]
        banned_words = (
            "透视", "外溢", "共振", "吞噬", "破壁", "底牌", "卖铲", "聪明钱",
            "马太效应", "极化", "薄壳", "去水", "第一性原理", "争鸣", "权力图谱",
            "开发者中枢", "协议矩阵", "情报流", "赋能", "抓手", "心智", "闭环矩阵", "叙事",
        )
        targets = list((repo_root / "src" / "radar").glob("*.py")) + [repo_root / "README.md"]
        for p in targets:
            txt = p.read_text(encoding="utf-8")
            for w in banned_words:
                self.assertNotIn(w, txt, f"Banned AI-jargon word '{w}' found in {p}")


class TestMcpStdioServer(unittest.TestCase):
    def test_newline_delimited_jsonrpc_and_all_eight_tools(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            _seed_sample_data_dir(data_dir)
            server = RadarMcpServer(data_dir=data_dir)

            requests: list[str] = [
                json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}}),
                json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
                "   {bad malformed json line!!!   ",
                json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"}),
                json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/list"}),
                json.dumps({"jsonrpc": "2.0", "id": 4, "method": "resources/list"}),
                json.dumps({"jsonrpc": "2.0", "id": 5, "method": "resources/read", "params": {"uri": "radar://llms/overview"}}),
                json.dumps({"jsonrpc": "2.0", "id": 6, "method": "resources/read", "params": {"uri": "radar://taxonomy/2026-guidelines"}}),
                json.dumps({"jsonrpc": "2.0", "id": 7, "method": "resources/read", "params": {"uri": "radar://theses/all"}}),
                json.dumps({"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "radar_search", "arguments": {"query": "安全", "track": "standard"}}}),
                json.dumps({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "radar_deadlines", "arguments": {"max_days": 30}}}),
                json.dumps({"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "radar_standard_detail", "arguments": {"identifier": "GB/Z 312-2026"}}}),
                json.dumps({"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "radar_compliance_check", "arguments": {"morphology": "biped_humanoid", "market": "cn"}}}),
                json.dumps({"jsonrpc": "2.0", "id": 12, "method": "tools/call", "params": {"name": "radar_taxonomy_matrix", "arguments": {"pillar": "F", "only_mandatory": True}}}),
                json.dumps({"jsonrpc": "2.0", "id": 13, "method": "tools/call", "params": {"name": "radar_coalition_org", "arguments": {"org": "TC591"}}}),
                json.dumps({"jsonrpc": "2.0", "id": 14, "method": "tools/call", "params": {"name": "radar_theses", "arguments": {"category": "模型路线", "lens": "agi"}}}),
                json.dumps({"jsonrpc": "2.0", "id": 25, "method": "tools/call", "params": {"name": "radar_theses", "arguments": {"lens": "market"}}}),
                json.dumps({"jsonrpc": "2.0", "id": 15, "method": "tools/call", "params": {"name": "radar_latest_digest", "arguments": {"period": "monthly"}}}),
                json.dumps({"jsonrpc": "2.0", "id": 16, "method": "tools/call", "params": {"name": "radar_latest_digest", "arguments": {"period": "special"}}}),
                json.dumps({"jsonrpc": "2.0", "id": 17, "method": " unknown/method".strip()}),
                json.dumps({"jsonrpc": "2.0", "id": 18, "method": "tools/call", "params": {"name": "nonexistent_tool", "arguments": {}}}),
                json.dumps({"jsonrpc": "2.0", "id": 19, "method": "tools/call", "params": {"name": "radar_compliance_check", "arguments": {"market": "mars"}}}),
                json.dumps({"jsonrpc": "2.0", "id": 20, "method": "resources/read", "params": {"uri": "radar://nope"}}),
                json.dumps({"jsonrpc": "2.0", "id": 21, "method": "resources/read", "params": {"uri": "radar://framework/4d-essence"}}),
                json.dumps({"jsonrpc": "2.0", "id": 22, "method": "tools/call", "params": {"name": "radar_framework_diagnose", "arguments": {"diagnosis": "inflection"}}}),
                json.dumps({"jsonrpc": "2.0", "id": 23, "method": "tools/call", "params": {"name": "radar_market_ledger", "arguments": {"section": "shipments"}}}),
                json.dumps({"jsonrpc": "2.0", "id": 24, "method": "tools/call", "params": {"name": "radar_market_ledger", "arguments": {"section": "bogus"}}}),
            ]
            in_buf = io.BytesIO(("\n".join(requests) + "\n").encode("utf-8"))
            out_buf = io.BytesIO()
            rc = serve_mcp_stream(server, in_buf, out_buf)
            self.assertEqual(rc, 0)

            out_lines = [ln for ln in out_buf.getvalue().decode("utf-8").splitlines() if ln.strip()]
            # 27 inputs minus 1 notification = 26 responses
            self.assertEqual(len(out_lines), 26)
            parsed_resps = [json.loads(ln) for ln in out_lines]

            # Parse error from malformed line
            parse_errs = [r for r in parsed_resps if r.get("id") is None]
            self.assertEqual(len(parse_errs), 1)
            self.assertEqual(parse_errs[0]["error"]["code"], -32700)

            by_id: dict[Any, dict[str, Any]] = {r["id"]: r for r in parsed_resps if r.get("id") is not None}
            self.assertEqual(by_id[1]["result"]["protocolVersion"], MCP_PROTOCOL_VERSION)
            self.assertEqual(by_id[2]["result"], {})
            self.assertEqual(len(by_id[3]["result"]["tools"]), 10)
            self.assertEqual(len(by_id[4]["result"]["resources"]), 4)
            self.assertIn("具身智能与标准动态雷达", by_id[5]["result"]["contents"][0]["text"])
            self.assertEqual(json.loads(by_id[6]["result"]["contents"][0]["text"])["summary"]["total_subcategories"], 50)
            self.assertEqual(json.loads(by_id[7]["result"]["contents"][0]["text"])["count"], 1)

            # Verify public standards unlocked in radar_search & radar_coalition_org
            search_res = json.loads(by_id[8]["result"]["content"][0]["text"])
            self.assertGreaterEqual(search_res["total_matched"], 1)

            dl_res = json.loads(by_id[9]["result"]["content"][0]["text"])
            self.assertEqual(dl_res["count"], 2)
            self.assertLessEqual(dl_res["deadlines"][0]["days_left"], dl_res["deadlines"][1]["days_left"])

            det_res = json.loads(by_id[10]["result"]["content"][0]["text"])
            self.assertTrue(det_res["ok"])
            self.assertEqual(det_res["taxonomy_mapping"]["subcategory_code"], "AB")

            cmp_res = json.loads(by_id[11]["result"]["content"][0]["text"])
            self.assertTrue(cmp_res["ok"])
            self.assertGreater(cmp_res["mandatory_count"], 0)

            mat_res = json.loads(by_id[12]["result"]["content"][0]["text"])
            self.assertEqual(len(mat_res["pillars"]), 1)
            self.assertEqual(mat_res["pillars"][0]["code"], "F")

            org_res = json.loads(by_id[13]["result"]["content"][0]["text"])
            self.assertEqual(org_res["matched_count"], 1)
            self.assertEqual(org_res["standards"][0]["drafting_orgs_count"], 5)
            self.assertEqual(len(org_res["standards"][0]["drafting_orgs"]), 5)

            th_res = json.loads(by_id[14]["result"]["content"][0]["text"])
            self.assertEqual(th_res["count"], 1)
            self.assertEqual(th_res["theses"][0]["lens"], "agi")
            th_empty = json.loads(by_id[25]["result"]["content"][0]["text"])
            self.assertEqual(th_empty["count"], 0)

            # Locked monthly digest MUST NOT leak full markdown body
            mo_res = json.loads(by_id[15]["result"]["content"][0]["text"])
            self.assertTrue(mo_res["report"]["locked"])
            self.assertEqual(mo_res["report"]["markdown"], "")
            self.assertNotIn("Pro机密月报正文第三段", by_id[15]["result"]["content"][0]["text"])

            # Unlocked special digest exposes full cleaned markdown
            sp_res = json.loads(by_id[16]["result"]["content"][0]["text"])
            self.assertFalse(sp_res["report"]["locked"])
            self.assertIn("公开免费专题全文内容", sp_res["report"]["markdown"])

            # Clean JSON-RPC error codes & new 4D framework tools/resource
            self.assertEqual(by_id[17]["error"]["code"], -32601)
            self.assertEqual(by_id[18]["error"]["code"], -32602)
            self.assertEqual(by_id[19]["error"]["code"], -32602)
            self.assertEqual(by_id[20]["error"]["code"], -32602)
            fw_res_doc = json.loads(by_id[21]["result"]["contents"][0]["text"])
            self.assertEqual(len(fw_res_doc["chains"]), 4)
            fw_tool_res = json.loads(by_id[22]["result"]["content"][0]["text"])
            self.assertTrue(fw_tool_res["ok"])
            self.assertGreaterEqual(fw_tool_res["count"], 1)
            mkt_tool_res = json.loads(by_id[23]["result"]["content"][0]["text"])
            self.assertTrue(mkt_tool_res["ok"])
            self.assertGreaterEqual(mkt_tool_res["counts"]["shipments"], 1)
            self.assertEqual(by_id[24]["error"]["code"], -32602)

    def test_content_length_framed_jsonrpc_and_subprocess_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            _seed_sample_data_dir(data_dir)
            server = RadarMcpServer(data_dir=data_dir)

            def _frame(obj: dict[str, Any]) -> bytes:
                raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                return f"Content-Length: {len(raw)}\r\nContent-Type: application/vscode-jsonrpc; charset=utf-8\r\n\r\n".encode("ascii") + raw

            stream_bytes = (
                _frame({"jsonrpc": "2.0", "id": 101, "method": "initialize", "params": {}})
                + _frame({"jsonrpc": "2.0", "method": "notifications/initialized"})
                + _frame({"jsonrpc": "2.0", "id": 102, "method": "tools/list"})
            )
            out_buf = io.BytesIO()
            serve_mcp_stream(server, io.BytesIO(stream_bytes), out_buf)
            raw_out = out_buf.getvalue()
            self.assertTrue(raw_out.startswith(b"Content-Length: "))

            # Parse Content-Length framed responses
            reader = io.BytesIO(raw_out)
            framed_resps: list[dict[str, Any]] = []
            while True:
                hdr = reader.readline()
                if not hdr:
                    break
                if hdr.lower().startswith(b"content-length:"):
                    clen = int(hdr.split(b":", 1)[1].strip())
                    while reader.readline() not in (b"\r\n", b"\n", b""):
                        pass
                    framed_resps.append(json.loads(reader.read(clen).decode("utf-8")))
            self.assertEqual(len(framed_resps), 2)
            self.assertEqual(framed_resps[0]["id"], 101)
            self.assertEqual(len(framed_resps[1]["result"]["tools"]), 10)

            # Live subprocess check against `python3 tracker.py mcp --data-dir ...`
            tracker_py = Path(__file__).resolve().parents[1] / "tracker.py"
            stdin_payload = (
                json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
                + "\n"
                + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "radar_taxonomy_matrix", "arguments": {}}})
                + "\n"
            )
            proc = subprocess.run(
                [sys.executable, str(tracker_py), "mcp", "--data-dir", str(data_dir)],
                input=stdin_payload,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
            self.assertEqual(len(lines), 2)
            r1 = json.loads(lines[0])
            r2 = json.loads(lines[1])
            self.assertEqual(r1["result"]["protocolVersion"], MCP_PROTOCOL_VERSION)
            self.assertEqual(r2["result"]["structuredContent"]["summary"]["total_subcategories"], 50)


if __name__ == "__main__":
    unittest.main()

"""Pure Python 3 Stdlib Model Context Protocol (MCP) Server for Embodied AI & Standard Radar.

Protocol compatibility:
  - MCP `protocolVersion: "2024-11-05"` (and 2025+ MCP clients)
  - Transport: `stdio` supporting BOTH newline-delimited JSON-RPC 2.0 and
    LSP-style `Content-Length: <N>\\r\\n\\r\\n<payload>` framed JSON-RPC 2.0.
  - Zero stdout pollution: only valid JSON-RPC responses are written to stdout;
    notifications produce zero stdout output; malformed lines return clean
    JSON-RPC error objects without crashing.
"""

from __future__ import annotations

import io
import json
import re
import sys
from pathlib import Path
from typing import Any, BinaryIO

from .exporter import (
    _extract_preview_markdown,
    _sort_date_key,
    build_llms_txt_content,
    enrich_item_presentation,
    sanitize_editorial_markdown,
)
from .framework import (
    VALID_CHAIN_IDS,
    build_framework_payload,
    query_framework_matrix,
    query_market_ledgers,
)
from .models import now_iso
from .pipeline import PROJECT_ROOT
from .research import load_theses
from .taxonomy import (
    COMPLIANCE_MARKETS,
    COMPLIANCE_MORPHOLOGIES,
    COMPLIANCE_SUBSYSTEMS,
    SUBCATEGORY_DEFS,
    build_taxonomy_payload,
    classify_standard_subcategory,
    evaluate_compliance,
    extract_deadline_info,
    is_mandatory_standard,
    is_tracked_standard,
    parse_ref_datetime,
)

MCP_PROTOCOL_VERSION = "2024-11-05"
MAX_FRAME_BYTES = 16 * 1024 * 1024

_PUBLIC_STRIP_KEYS = (
    "feedback",
    "weight_delta",
    "downweight_reasons",
    "score",
    "is_new",
    "thumbnail_url",
)

_SUBCAT_MAP = {s["code"]: s for s in SUBCATEGORY_DEFS}


def _read_json_file(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
        return obj if isinstance(obj, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _redact_public_item(raw_item: dict[str, Any]) -> dict[str, Any]:
    """Strip internal feedback scoring fields while exposing full public standard details."""
    item = enrich_item_presentation(
        {k: v for k, v in raw_item.items() if k not in _PUBLIC_STRIP_KEYS}
    )
    d_orgs = [str(x).strip() for x in (item.get("drafting_orgs") or []) if str(x).strip()]
    item["drafting_orgs"] = d_orgs
    item["drafting_orgs_count"] = int(item.get("drafting_orgs_count") or len(d_orgs))
    if d_orgs:
        item["drafting_orgs_preview"] = d_orgs[:3]
    elif "drafting_orgs_preview" not in item:
        item["drafting_orgs_preview"] = []

    evs = item.get("events")
    if isinstance(evs, list):
        item["events_count"] = len(evs)
    return item


TOOL_DEFINITIONS: tuple[dict[str, Any], ...] = (
    {
        "name": "radar_search",
        "description": "检索具身智能与标准动态雷达五赛道（标委会/标准/政策/产业资本/前沿技术）公开动态、标准号与计划号。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "检索关键词（匹配标题、标准号、计划号、归口机构、摘要或标签）",
                },
                "track": {
                    "type": "string",
                    "enum": ["all", "committee", "standard", "policy", "industry", "tech"],
                    "description": "赛道筛选（默认 all）",
                },
                "relevance": {
                    "type": "string",
                    "enum": ["all", "core", "related"],
                    "description": "相关度筛选（core 核心必读 / all 全部，默认 all）",
                },
                "status": {
                    "type": "string",
                    "description": "可选生命周期状态筛选（如 拟立项 / 征求意见 / 正在审批 / 现行）",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 50,
                    "description": "返回条数上限（默认 15，最大 50）",
                },
            },
        },
    },
    {
        "name": "radar_deadlines",
        "description": "查询当前处于立项公示、公开征求意见或报批公示窗口期的标准倒计时清单。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "max_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 365,
                    "description": "仅返回剩余天数 <= max_days 的公示项目（默认 90）",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 50,
                    "description": "返回条数上限（默认 25）",
                },
            },
        },
    },
    {
        "name": "radar_standard_detail",
        "description": "按标准号（如 GB/Z 312-2026、SJ/T 12353-2026）、计划号（如 2026-0576T-SJ）、项目 ID 或标题查询单条标准详情及其在 2026 版国家标准体系 50 子门类中的映射位置。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "identifier": {
                    "type": "string",
                    "description": "标准编号、计划号、项目 ID 或标准名称关键词",
                }
            },
            "required": ["identifier"],
        },
    },
    {
        "name": "radar_compliance_check",
        "description": "根据机器人本体构型、目标准入市场（中国大陆/欧盟/北美与国际）和关键子系统生成具身智能产品合规对标清单与 Markdown 底稿。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "morphology": {
                    "type": "string",
                    "enum": [m["id"] for m in COMPLIANCE_MORPHOLOGIES],
                    "description": "机器人本体构型（默认 biped_humanoid）",
                },
                "market": {
                    "type": "string",
                    "enum": [m["id"] for m in COMPLIANCE_MARKETS],
                    "description": "目标市场（cn / eu / global，默认 cn）",
                },
                "subsystems": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "enum": [s["id"] for s in COMPLIANCE_SUBSYSTEMS],
                    },
                    "description": "可选核查子系统列表（留空则核查全部核心子系统）",
                },
            },
        },
    },
    {
        "name": "radar_taxonomy_matrix",
        "description": "查询《国家人形机器人产业标准体系建设指南（2026版）》（工信部联科〔2026〕285号）A-F 六大板块与 50 个二级子门类的标准覆盖度、强制性红线分布及标准空白区（立项机会）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "pillar": {
                    "type": "string",
                    "enum": ["A", "B", "C", "D", "E", "F"],
                    "description": "可选筛选单个一级板块（A..F）",
                },
                "only_whitespace": {
                    "type": "boolean",
                    "description": "仅返回当前尚无存量标准覆盖的空白子门类（立项机会）",
                },
                "only_mandatory": {
                    "type": "boolean",
                    "description": "仅返回包含强制性国标红线的子门类",
                },
            },
        },
    },
    {
        "name": "radar_coalition_org",
        "description": "查询指定标委会（如 SAC/TC591、SAC/TC28、HEIS、MIIT TC1、ISO/TC 299）或起草单位参与的全部公开标准明细与阶段统计。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "org": {
                    "type": "string",
                    "description": "归口标委会或起草单位名称关键词（留空则返回活跃归口组织与主要参与单位排行）",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 50,
                    "description": "返回标准条数上限（默认 20）",
                },
            },
        },
    },
    {
        "name": "radar_theses",
        "description": "查询具身智能长期技术与商业路线分歧台账（核心问题、阶段性判断、正反实证来源、关联标准与 2027 观察指标），支持按四个分析维度（lens）筛选。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "lens": {
                    "type": "string",
                    "description": "可选分析维度筛选（agi / tech_industry / market / standard_policy）",
                },
                "category": {
                    "type": "string",
                    "description": "可选类别筛选（如 模型路线 / 世界模型 / 硬件形态 / 端侧算力 / 数据与仿真）",
                },
                "query": {
                    "type": "string",
                    "description": "可选关键词检索（匹配问题标题、核心问题、结论或证据）",
                },
            },
        },
    },
    {
        "name": "radar_latest_digest",
        "description": "读取公开深度专题（special）、免费周报（weekly）或月报试读导读（加锁深度研报仅返回前 30% 试读内容，不返回完整付费正文）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "period": {
                    "type": "string",
                    "enum": ["special", "weekly", "monthly"],
                    "description": "研报类型（默认 special）",
                },
                "key": {
                    "type": "string",
                    "description": "可选期号或专题标识（如 2027-01-four-dimensional-essence 或 2026-W52）",
                },
            },
        },
    },
    {
        "name": "radar_framework_diagnose",
        "description": "按四个分析维度（AI与大模型、技术与量产、出货与融资、政策与标准）评估细分方向进度（开始落地/卡在工程关/路线在变/宣传过热），并查询现象拆解案例与政策解读。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "diagnosis": {
                    "type": "string",
                    "description": "可选进度状态过滤（inflection / engineering_gap / stack_shift / hype_risk 或 开始落地 / 卡在工程关 / 路线在变 / 宣传过热）",
                },
                "chain": {
                    "type": "string",
                    "enum": list(VALID_CHAIN_IDS),
                    "description": "可选分析维度过滤（agi_to_ceiling / tech_to_industry / market_to_reality / standard_to_policy）",
                },
                "query": {
                    "type": "string",
                    "description": "可选关键词过滤（匹配细分方向、案例或政策解读条目）",
                },
            },
        },
    },
    {
        "name": "radar_market_ledger",
        "description": "查询具身智能出货与融资台账：全球与中国整机厂商宣传订单 vs 已核实交付量（shipments）、一二级市场资金流向与重点融资（funding）、AI 与大模型进展及能力边界（agi）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "section": {
                    "type": "string",
                    "enum": ["all", "shipments", "funding", "agi"],
                    "description": "台账分区筛选（默认 all）",
                },
                "query": {
                    "type": "string",
                    "description": "可选关键词检索（企业名、产品型号、投资方、模型名或区域）",
                },
            },
        },
    },
)

RESOURCE_DEFINITIONS: tuple[dict[str, Any], ...] = (
    {
        "uri": "radar://framework/4d-essence",
        "name": "具身智能行业判断与出货融资核实台账 (framework.json)",
        "description": "AI与大模型、技术与量产、出货与融资、政策与标准四个分析维度、细分方向评估表与整机出货/投融资台账 JSON。",
        "mimeType": "application/json",
    },
    {
        "uri": "radar://llms/overview",
        "name": "具身智能与标准动态雷达全景索引 (llms.txt)",
        "description": "符合 llmstxt.org 规范的雷达全景统计、近期公示窗口、核心辩题与免费专题索引。",
        "mimeType": "text/markdown",
    },
    {
        "uri": "radar://taxonomy/2026-guidelines",
        "name": "国家人形机器人产业标准体系（2026版）6大板块50子门类矩阵",
        "description": "工信部联科〔2026〕285号 A-F 六大板块与 AA-FH 50个二级子门类标准映射及空白区 JSON。",
        "mimeType": "application/json",
    },
    {
        "uri": "radar://theses/all",
        "name": "具身智能长期路线分歧与正反实证台账",
        "description": "跨期追踪的核心辩题、正反一手证据、关联标准与观察指标 JSON。",
        "mimeType": "application/json",
    },
)


class RadarMcpServer:
    """Stateless/data-backed JSON-RPC 2.0 MCP Server engine."""

    def __init__(
        self,
        data_dir: str | Path | None = None,
        *,
        library_dir: str | Path | None = None,
    ) -> None:
        self.data_dir = Path(data_dir) if data_dir else (PROJECT_ROOT / "site" / "data")
        self.library_dir = Path(library_dir) if library_dir else (PROJECT_ROOT / "library")

    def _load_public_items(self) -> tuple[str, list[dict[str, Any]]]:
        radar_doc = _read_json_file(self.data_dir / "radar.json")
        meta_doc = _read_json_file(self.data_dir / "meta.json")
        ts = str(radar_doc.get("generated_at") or meta_doc.get("generated_at") or now_iso())
        out: list[dict[str, Any]] = []
        for raw in radar_doc.get("items") or []:
            if not isinstance(raw, dict):
                continue
            fb = raw.get("feedback")
            if isinstance(fb, dict) and fb.get("vote") == "down":
                continue
            out.append(_redact_public_item(raw))
        out.sort(key=_sort_date_key, reverse=True)
        return ts, out

    def _load_taxonomy(self) -> dict[str, Any]:
        tax_path = self.data_dir / "taxonomy.json"
        if tax_path.is_file():
            loaded = _read_json_file(tax_path)
            if loaded.get("pillars") and loaded.get("compliance_profiles"):
                return loaded
        ts, items = self._load_public_items()
        return build_taxonomy_payload(items, ts, public_safe=True)

    def _load_framework(self) -> dict[str, Any]:
        fw_path = self.data_dir / "framework.json"
        if fw_path.is_file():
            loaded = _read_json_file(fw_path)
            if loaded.get("chains") and loaded.get("market_ledgers"):
                return loaded
        ts, items = self._load_public_items()
        return build_framework_payload(items, library_dir=self.library_dir, generated_at=ts)

    def _load_theses_list(self) -> tuple[str, list[dict[str, Any]]]:
        theses_file = self.data_dir / "theses.json"
        if theses_file.is_file():
            doc = _read_json_file(theses_file)
            if isinstance(doc.get("theses"), list):
                return str(doc.get("updated_at") or doc.get("generated_at") or ""), list(doc["theses"])
        dig_doc = _read_json_file(self.data_dir / "digests.json")
        if isinstance(dig_doc.get("theses"), list) and dig_doc["theses"]:
            return str(dig_doc.get("generated_at") or ""), list(dig_doc["theses"])
        lib_doc = load_theses(library_dir=self.library_dir)
        return str(lib_doc.get("updated_at") or ""), list(lib_doc.get("theses") or [])

    def _load_public_digests(self) -> dict[str, list[dict[str, Any]]]:
        dig_doc = _read_json_file(self.data_dir / "digests.json")
        raw_weekly = [e for e in (dig_doc.get("weekly") or []) if isinstance(e, dict)]
        raw_monthly = [e for e in (dig_doc.get("monthly") or []) if isinstance(e, dict)]
        raw_special = [e for e in (dig_doc.get("special") or []) if isinstance(e, dict)]
        any_sp_free = any(bool(e.get("free_full")) for e in raw_special)

        def _sanitize_entry(entry: dict[str, Any], *, unlocked: bool) -> dict[str, Any]:
            already_locked = entry.get("locked") is True
            allow_full = unlocked and not already_locked
            raw_md = str(entry.get("markdown") or "")
            prev_md = str(entry.get("preview_markdown") or "") or _extract_preview_markdown(raw_md, max_paragraphs=2)
            return {
                "key": str(entry.get("key") or ""),
                "period": str(entry.get("period") or ""),
                "title": str(entry.get("title") or ""),
                "headline": str(entry.get("headline") or entry.get("title") or ""),
                "deck": str(entry.get("deck") or entry.get("summary") or ""),
                "kicker": str(entry.get("kicker") or ""),
                "date_range": str(entry.get("date_range") or ""),
                "reading_time_min": int(entry.get("reading_time_min") or 0),
                "anchors": list(entry.get("anchors") or []),
                "locked": not allow_full,
                "markdown": sanitize_editorial_markdown(raw_md) if allow_full else "",
                "preview_markdown": "" if allow_full else prev_md,
            }

        return {
            "special": [
                _sanitize_entry(e, unlocked=(bool(e.get("free_full")) if any_sp_free else idx == 0))
                for idx, e in enumerate(raw_special)
            ],
            "weekly": [
                _sanitize_entry(e, unlocked=(idx == 0))
                for idx, e in enumerate(raw_weekly)
            ],
            "monthly": [
                _sanitize_entry(e, unlocked=False)
                for e in raw_monthly
            ],
        }

    # -----------------------------------------------------------------------
    # Tool implementations
    # -----------------------------------------------------------------------

    def _tool_radar_search(self, args: dict[str, Any]) -> dict[str, Any]:
        query = str(args.get("query") or "").strip()
        track = str(args.get("track") or "all").strip().lower()
        relevance = str(args.get("relevance") or "all").strip().lower()
        status_filter = str(args.get("status") or "").strip()
        limit_raw = args.get("limit", 15)
        if not isinstance(limit_raw, int) or isinstance(limit_raw, bool) or limit_raw < 1:
            raise ValueError("limit must be a positive integer")
        limit = min(limit_raw, 50)

        if track not in ("all", "committee", "standard", "policy", "industry", "tech"):
            raise ValueError(f"Invalid track: {track}")
        if relevance not in ("all", "core", "related"):
            raise ValueError(f"Invalid relevance: {relevance}")

        ts, items = self._load_public_items()
        tokens = [t.lower() for t in query.split() if t.strip()]
        matched: list[dict[str, Any]] = []

        for it in items:
            it_tracks = it.get("tracks") or [it.get("track")]
            if track != "all" and track not in it_tracks and it.get("track") != track:
                continue
            if relevance != "all" and str(it.get("relevance") or "") != relevance:
                continue
            if status_filter and status_filter not in str(it.get("status") or ""):
                continue
            if tokens:
                hay = " ".join(
                    str(x or "")
                    for x in (
                        it.get("title"),
                        it.get("std_code"),
                        it.get("plan_code"),
                        it.get("org"),
                        it.get("source_name"),
                        it.get("summary"),
                        " ".join(str(t) for t in (it.get("tags") or [])),
                    )
                ).lower()
                if not all(tok in hay for tok in tokens):
                    continue
            matched.append(
                {
                    "id": it.get("id") or it.get("project_key"),
                    "track": it.get("track"),
                    "tracks": it_tracks,
                    "relevance": it.get("relevance"),
                    "code": it.get("std_code") or it.get("plan_code") or "",
                    "status": it.get("status") or "",
                    "title": it.get("title") or "",
                    "org": it.get("org") or it.get("source_name") or "",
                    "published_at": _sort_date_key(it),
                    "summary": str(it.get("summary") or "")[:240],
                    "drafting_orgs_count": it.get("drafting_orgs_count", 0),
                    "drafting_orgs_preview": it.get("drafting_orgs_preview", []),
                    "url": it.get("url") or "",
                }
            )

        return {
            "ok": True,
            "generated_at": ts,
            "query": {"query": query, "track": track, "relevance": relevance, "status": status_filter},
            "total_matched": len(matched),
            "items": matched[:limit],
        }

    def _tool_radar_deadlines(self, args: dict[str, Any]) -> dict[str, Any]:
        max_days = args.get("max_days", 90)
        limit_raw = args.get("limit", 25)
        if not isinstance(max_days, int) or isinstance(max_days, bool) or max_days < 0:
            raise ValueError("max_days must be a non-negative integer")
        if not isinstance(limit_raw, int) or isinstance(limit_raw, bool) or limit_raw < 1:
            raise ValueError("limit must be a positive integer")
        limit = min(limit_raw, 50)

        ts, items = self._load_public_items()
        ref_dt = parse_ref_datetime(ts)
        deadlines: list[dict[str, Any]] = []

        for it in items:
            dl_str, days_left = extract_deadline_info(it, ref_dt)
            if days_left is None or days_left > max_days:
                continue
            sub_code = classify_standard_subcategory(it) if is_tracked_standard(it) else ""
            sub_meta = _SUBCAT_MAP.get(sub_code, {})
            deadlines.append(
                {
                    "id": it.get("id") or it.get("project_key"),
                    "code": it.get("std_code") or it.get("plan_code") or it.get("level") or "标准",
                    "title": it.get("title") or "",
                    "status": it.get("status") or "",
                    "org": it.get("org") or "",
                    "deadline": dl_str,
                    "days_left": days_left,
                    "is_mandatory": is_mandatory_standard(it),
                    "subcategory_code": sub_code,
                    "subcategory_name": sub_meta.get("name", ""),
                    "drafting_orgs_count": it.get("drafting_orgs_count", 0),
                    "url": it.get("url") or "",
                }
            )

        deadlines.sort(key=lambda x: (x["days_left"], x["deadline"], str(x["title"])))
        return {
            "ok": True,
            "ref_date": ts[:10],
            "max_days": max_days,
            "count": len(deadlines),
            "deadlines": deadlines[:limit],
        }

    def _tool_radar_standard_detail(self, args: dict[str, Any]) -> dict[str, Any]:
        ident = str(
            args.get("identifier") or args.get("code") or args.get("id") or args.get("query") or ""
        ).strip()
        if not ident:
            raise ValueError("identifier is required")

        ts, items = self._load_public_items()
        ref_dt = parse_ref_datetime(ts)
        ident_low = ident.lower()
        ident_compact = re.sub(r"\s+", "", ident_low)

        found: dict[str, Any] | None = None
        # 1. Exact ID / project_key / code match
        for it in items:
            candidates = (
                str(it.get("id") or ""),
                str(it.get("project_key") or ""),
                str(it.get("std_code") or ""),
                str(it.get("plan_code") or ""),
            )
            if any(c and (c.lower() == ident_low or re.sub(r"\s+", "", c.lower()) == ident_compact) for c in candidates):
                found = it
                break
        # 2. Substring fallback across standards first, then all items
        if found is None:
            for pool in ([x for x in items if is_tracked_standard(x)], items):
                for it in pool:
                    hay = f"{it.get('id') or ''} {it.get('std_code') or ''} {it.get('plan_code') or ''} {it.get('title') or ''} {it.get('summary') or ''}".lower()
                    if ident_low in hay or ident_compact in re.sub(r"\s+", "", hay):
                        found = it
                        break
                if found is not None:
                    break

        if found is None:
            return {"ok": False, "identifier": ident, "error": f"未找到匹配的标准或动态记录: {ident}"}

        sub_code = classify_standard_subcategory(found) if is_tracked_standard(found) else ""
        sub_meta = _SUBCAT_MAP.get(sub_code, {})
        dl_str, days_left = extract_deadline_info(found, ref_dt)
        return {
            "ok": True,
            "item": found,
            "taxonomy_mapping": {
                "pillar_code": sub_meta.get("pillar", ""),
                "subcategory_code": sub_code,
                "subcategory_name": sub_meta.get("name", ""),
                "subcategory_desc": sub_meta.get("desc", ""),
                "is_mandatory": is_mandatory_standard(found),
            },
            "deadline_info": {
                "deadline": dl_str,
                "days_left": days_left,
                "is_open": days_left is not None,
            },
        }

    def _tool_radar_compliance_check(self, args: dict[str, Any]) -> dict[str, Any]:
        morphology = str(args.get("morphology") or "biped_humanoid").strip()
        market = str(args.get("market") or "cn").strip().lower()
        subsystems = args.get("subsystems")

        valid_morphs = {m["id"] for m in COMPLIANCE_MORPHOLOGIES}
        valid_markets = {m["id"] for m in COMPLIANCE_MARKETS}
        valid_subs = {s["id"] for s in COMPLIANCE_SUBSYSTEMS}

        if morphology not in valid_morphs:
            raise ValueError(f"Invalid morphology '{morphology}'. Expected one of {sorted(valid_morphs)}")
        if market not in valid_markets:
            raise ValueError(f"Invalid market '{market}'. Expected one of {sorted(valid_markets)}")
        if subsystems is not None:
            if isinstance(subsystems, str):
                sub_items = [s.strip() for s in subsystems.split(",") if s.strip()]
            elif isinstance(subsystems, list):
                sub_items = [str(s).strip() for s in subsystems if str(s).strip()]
            else:
                raise ValueError("subsystems must be a list of subsystem IDs or comma-separated string")
            unknown = [s for s in sub_items if s not in valid_subs]
            if unknown:
                raise ValueError(f"Invalid subsystems: {unknown}. Expected subset of {sorted(valid_subs)}")
        else:
            sub_items = None

        tax = self._load_taxonomy()
        return evaluate_compliance(tax, morphology=morphology, market=market, subsystems=sub_items)

    def _tool_radar_taxonomy_matrix(self, args: dict[str, Any]) -> dict[str, Any]:
        pillar = str(args.get("pillar") or "").strip().upper()
        only_ws = bool(args.get("only_whitespace", False))
        only_mand = bool(args.get("only_mandatory", False))
        if pillar and pillar not in ("A", "B", "C", "D", "E", "F"):
            raise ValueError(f"Invalid pillar '{pillar}'. Expected A..F")

        tax = self._load_taxonomy()
        pillars_out: list[dict[str, Any]] = []
        for p in tax.get("pillars") or []:
            if pillar and p.get("code") != pillar:
                continue
            subs = list(p.get("subcategories") or [])
            if only_ws:
                subs = [s for s in subs if s.get("is_whitespace")]
            if only_mand:
                subs = [s for s in subs if int(s.get("mandatory_count") or 0) > 0]
            p_copy = dict(p)
            p_copy["subcategories"] = subs
            pillars_out.append(p_copy)

        return {
            "ok": True,
            "guideline_ref": tax.get("guideline_ref"),
            "generated_at": tax.get("generated_at"),
            "summary": tax.get("summary"),
            "pillars": pillars_out,
        }

    def _tool_radar_coalition_org(self, args: dict[str, Any]) -> dict[str, Any]:
        org_q = str(args.get("org") or "").strip()
        limit_raw = args.get("limit", 20)
        if not isinstance(limit_raw, int) or isinstance(limit_raw, bool) or limit_raw < 1:
            raise ValueError("limit must be a positive integer")
        limit = min(limit_raw, 50)

        ts, items = self._load_public_items()
        stds = [it for it in items if is_tracked_standard(it)]

        if not org_q:
            comm_counts: dict[str, int] = {}
            org_counts: dict[str, int] = {}
            for it in stds:
                comm = str(it.get("org") or "").strip()
                if comm:
                    comm_counts[comm] = comm_counts.get(comm, 0) + 1
                full_orgs = it.get("drafting_orgs") or it.get("drafting_orgs_preview") or []
                for po in full_orgs:
                    po_s = str(po).strip()
                    if po_s:
                        org_counts[po_s] = org_counts.get(po_s, 0) + 1
            return {
                "ok": True,
                "generated_at": ts,
                "org_query": "",
                "total_standards": len(stds),
                "top_committees": [
                    {"name": k, "count": v}
                    for k, v in sorted(comm_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:15]
                ],
                "top_drafting_orgs": [
                    {"name": k, "count": v}
                    for k, v in sorted(org_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:20]
                ],
            }

        q_low = org_q.lower()
        matched: list[dict[str, Any]] = []
        stage_breakdown: dict[str, int] = {}
        for it in stds:
            comm = str(it.get("org") or "")
            full_orgs = [str(x) for x in (it.get("drafting_orgs") or it.get("drafting_orgs_preview") or [])]
            hay = f"{comm} {' '.join(full_orgs)} {it.get('title') or ''} {it.get('summary') or ''}".lower()
            if q_low in hay:
                st = str(it.get("status") or "未标注")
                stage_breakdown[st] = stage_breakdown.get(st, 0) + 1
                matched.append(
                    {
                        "id": it.get("id") or it.get("project_key"),
                        "code": it.get("std_code") or it.get("plan_code") or it.get("level") or "标准",
                        "title": it.get("title") or "",
                        "status": st,
                        "org": comm,
                        "drafting_orgs_count": it.get("drafting_orgs_count", len(full_orgs)),
                        "drafting_orgs": full_orgs,
                        "drafting_orgs_preview": full_orgs[:3],
                        "subcategory_code": classify_standard_subcategory(it),
                        "url": it.get("url") or "",
                    }
                )

        return {
            "ok": True,
            "generated_at": ts,
            "org_query": org_q,
            "matched_count": len(matched),
            "stage_breakdown": stage_breakdown,
            "standards": matched[:limit],
        }

    def _tool_radar_theses(self, args: dict[str, Any]) -> dict[str, Any]:
        lens = str(args.get("lens") or "").strip().lower()
        cat = str(args.get("category") or "").strip().lower()
        q = str(args.get("query") or args.get("q") or "").strip().lower()
        updated_at, theses = self._load_theses_list()

        filtered: list[dict[str, Any]] = []
        for t in theses:
            if not isinstance(t, dict):
                continue
            if lens and lens not in ("all", "全部"):
                tl = str(t.get("lens") or "").strip().lower()
                tc = str(t.get("chain_id") or "").strip().lower()
                tlbl = str(t.get("lens_label") or "").strip().lower()
                if lens != tl and lens != tc and not (tlbl and lens in tlbl):
                    continue
            if cat and cat not in ("all", "全部") and cat not in str(t.get("category") or "").lower():
                continue
            if q:
                hay = json.dumps(t, ensure_ascii=False).lower()
                if q not in hay:
                    continue
            filtered.append(t)

        return {
            "ok": True,
            "updated_at": updated_at,
            "count": len(filtered),
            "theses": filtered,
        }

    def _tool_radar_latest_digest(self, args: dict[str, Any]) -> dict[str, Any]:
        period = str(args.get("period") or "special").strip().lower()
        key = str(args.get("key") or "").strip()
        if period not in ("special", "weekly", "monthly"):
            raise ValueError(f"Invalid period '{period}'. Expected special, weekly, or monthly")

        digests = self._load_public_digests()
        pool = digests.get(period) or []
        if key:
            found = next((e for e in pool if e.get("key") == key), None)
            if found is None:
                for other_p in ("special", "weekly", "monthly"):
                    found = next((e for e in (digests.get(other_p) or []) if e.get("key") == key), None)
                    if found is not None:
                        period = other_p
                        break
            if found is None:
                return {"ok": False, "error": f"未找到指定期号或专题: {key}"}
            return {"ok": True, "period": period, "report": found}

        if not pool:
            for fallback_p in ("special", "weekly", "monthly"):
                if digests.get(fallback_p):
                    pool = digests[fallback_p]
                    period = fallback_p
                    break
        if not pool:
            return {"ok": False, "error": "当前暂无可用研报"}

        return {
            "ok": True,
            "period": period,
            "available_keys": [e.get("key") for e in pool],
            "report": pool[0],
        }

    def _tool_radar_framework_diagnose(self, args: dict[str, Any]) -> dict[str, Any]:
        diagnosis = str(args.get("diagnosis") or "").strip()
        chain = str(args.get("chain") or "").strip()
        q = str(args.get("query") or args.get("q") or "").strip()
        fw = self._load_framework()
        return query_framework_matrix(fw, diagnosis=diagnosis, chain=chain, q=q)

    def _tool_radar_market_ledger(self, args: dict[str, Any]) -> dict[str, Any]:
        section = str(args.get("section") or "all").strip().lower()
        q = str(args.get("query") or args.get("q") or "").strip()
        fw = self._load_framework()
        return query_market_ledgers(fw, section=section, q=q)

    # -----------------------------------------------------------------------
    # Resources & JSON-RPC 2.0 Dispatch
    # -----------------------------------------------------------------------

    def _read_resource(self, uri: str) -> dict[str, Any]:
        if uri == "radar://framework/4d-essence":
            fw = self._load_framework()
            return {
                "uri": uri,
                "mimeType": "application/json",
                "text": json.dumps(fw, ensure_ascii=False, indent=2),
            }

        if uri == "radar://llms/overview":
            llms_file = self.data_dir.parent / "llms.txt"
            if llms_file.is_file():
                txt = llms_file.read_text(encoding="utf-8")
            else:
                ts, items = self._load_public_items()
                tax = self._load_taxonomy()
                fw = self._load_framework()
                _, theses = self._load_theses_list()
                digs = self._load_public_digests()
                txt = build_llms_txt_content(
                    generated_at=ts,
                    public_items=items,
                    taxonomy=tax,
                    theses=theses,
                    public_special=digs["special"],
                    public_weekly=digs["weekly"],
                    framework=fw,
                )
            return {"uri": uri, "mimeType": "text/markdown", "text": txt}

        if uri == "radar://taxonomy/2026-guidelines":
            tax = self._load_taxonomy()
            return {
                "uri": uri,
                "mimeType": "application/json",
                "text": json.dumps(tax, ensure_ascii=False, indent=2),
            }

        if uri == "radar://theses/all":
            updated_at, theses = self._load_theses_list()
            payload = {"version": 1, "updated_at": updated_at, "count": len(theses), "theses": theses}
            return {
                "uri": uri,
                "mimeType": "application/json",
                "text": json.dumps(payload, ensure_ascii=False, indent=2),
            }

        raise ValueError(f"Unknown resource URI: {uri}")

    def handle_message(self, msg: Any) -> dict[str, Any] | list[dict[str, Any]] | None:
        """Process a single JSON-RPC 2.0 message (or batch) and return response or None for notifications."""
        if isinstance(msg, list):
            if not msg:
                return {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32600, "message": "Invalid Request: empty batch"},
                }
            responses = []
            for sub in msg:
                r = self.handle_message(sub)
                if r is not None:
                    responses.append(r)
            return responses if responses else None

        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
            req_id = msg.get("id") if isinstance(msg, dict) else None
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32600, "message": "Invalid JSON-RPC 2.0 request"},
            }

        is_notification = "id" not in msg
        req_id = msg.get("id")
        method = msg.get("method")
        params = msg.get("params")

        if not isinstance(method, str) or not method:
            if is_notification:
                return None
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32600, "message": "Invalid Request: missing method"},
            }

        if params is None:
            params_dict: dict[str, Any] = {}
        elif isinstance(params, dict):
            params_dict = params
        else:
            if is_notification:
                return None
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Invalid params: expected object"},
            }

        # Notifications produce ZERO stdout responses per JSON-RPC 2.0 & MCP spec
        if method.startswith("notifications/"):
            if is_notification:
                return None
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if is_notification:
            return None

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"subscribe": False, "listChanged": False},
                    },
                    "serverInfo": {
                        "name": "embodied-standard-radar",
                        "version": "2.0.0",
                    },
                    "instructions": (
                        "具身智能与标准动态雷达 MCP Server：提供行业判断（AI与大模型、技术与量产、"
                        "整机出货与投融资台账、政策与标准全库）、核心路线分歧、五赛道动态检索与50子门类合规自检。"
                    ),
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": list(TOOL_DEFINITIONS)}}

        if method == "tools/call":
            tool_name = params_dict.get("name")
            tool_args = params_dict.get("arguments")
            if not isinstance(tool_name, str) or not tool_name:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": "Invalid params: tool 'name' is required"},
                }
            if tool_args is None:
                tool_args = {}
            if not isinstance(tool_args, dict):
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": "Invalid params: 'arguments' must be an object"},
                }

            dispatch = {
                "radar_search": self._tool_radar_search,
                "radar_deadlines": self._tool_radar_deadlines,
                "radar_standard_detail": self._tool_radar_standard_detail,
                "radar_compliance_check": self._tool_radar_compliance_check,
                "radar_taxonomy_matrix": self._tool_radar_taxonomy_matrix,
                "radar_coalition_org": self._tool_radar_coalition_org,
                "radar_theses": self._tool_radar_theses,
                "radar_latest_digest": self._tool_radar_latest_digest,
                "radar_framework_diagnose": self._tool_radar_framework_diagnose,
                "radar_market_ledger": self._tool_radar_market_ledger,
            }
            handler = dispatch.get(tool_name)
            if handler is None:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": f"Unknown tool: {tool_name}"},
                }
            try:
                payload = handler(tool_args)
            except ValueError as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": f"Invalid params: {exc}"},
                }
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(payload, ensure_ascii=False, indent=2),
                        }
                    ],
                    "structuredContent": payload,
                    "isError": False,
                },
            }

        if method == "resources/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": list(RESOURCE_DEFINITIONS)}}

        if method == "resources/read":
            uri = params_dict.get("uri")
            if not isinstance(uri, str) or not uri.strip():
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": "Invalid params: 'uri' is required"},
                }
            try:
                res_content = self._read_resource(uri.strip())
            except ValueError as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": str(exc)},
                }
            return {"jsonrpc": "2.0", "id": req_id, "result": {"contents": [res_content]}}

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }


def _write_framed(outstream: BinaryIO, payload: Any, *, content_length_framing: bool) -> None:
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if content_length_framing:
        header = f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii")
        outstream.write(header)
        outstream.write(raw)
    else:
        outstream.write(raw + b"\n")
    outstream.flush()


def serve_mcp_stream(
    server: RadarMcpServer,
    instream: BinaryIO | None = None,
    outstream: BinaryIO | None = None,
) -> int:
    """Run dual-framing stdio event loop (supports both newline JSON-RPC & Content-Length framing)."""
    inp = instream if instream is not None else sys.stdin.buffer
    out = outstream if outstream is not None else sys.stdout.buffer

    while True:
        line = inp.readline()
        if not line:
            break
        stripped = line.strip()
        if not stripped:
            continue

        # Detect LSP/HTTP-style Content-Length header framing
        if stripped.lower().startswith(b"content-length:"):
            try:
                length_str = stripped.split(b":", 1)[1].strip().decode("ascii")
                content_len = int(length_str)
                if content_len < 0 or content_len > MAX_FRAME_BYTES:
                    raise ValueError("Content-Length out of bounds")
            except (ValueError, UnicodeDecodeError):
                # Drain until blank line so stream recovers cleanly
                while True:
                    hdr = inp.readline()
                    if not hdr or hdr in (b"\r\n", b"\n"):
                        break
                _write_framed(
                    out,
                    {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32700, "message": "Parse error: invalid Content-Length"},
                    },
                    content_length_framing=True,
                )
                continue

            # Consume remaining headers up to blank line
            while True:
                hdr = inp.readline()
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break

            body = b""
            remaining = content_len
            while remaining > 0:
                chunk = inp.read(remaining)
                if not chunk:
                    break
                body += chunk
                remaining -= len(chunk)

            try:
                msg = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                _write_framed(
                    out,
                    {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}},
                    content_length_framing=True,
                )
                continue

            resp = server.handle_message(msg)
            if resp is not None:
                _write_framed(out, resp, content_length_framing=True)
            continue

        # Otherwise treat as newline-delimited JSON-RPC 2.0
        try:
            msg = json.loads(stripped.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            _write_framed(
                out,
                {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}},
                content_length_framing=False,
            )
            continue

        resp = server.handle_message(msg)
        if resp is not None:
            _write_framed(out, resp, content_length_framing=False)

    return 0


def run_stdio_mcp_server(
    data_dir: str | Path | None = None,
    *,
    library_dir: str | Path | None = None,
) -> int:
    """Entry point for `python3 tracker.py mcp`."""
    server = RadarMcpServer(data_dir=data_dir, library_dir=library_dir)
    return serve_mcp_stream(server, io.BufferedReader(sys.stdin.buffer) if not hasattr(sys.stdin.buffer, "readline") else sys.stdin.buffer, sys.stdout.buffer)

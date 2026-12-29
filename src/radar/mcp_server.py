"""Pure Python 3 Stdlib Model Context Protocol (MCP) Server for Embodied AI & Standard Radar.

Supports MCP `protocolVersion: "2024-11-05"` (and 2025+ clients) over `stdio` with both
newline-delimited JSON-RPC 2.0 and LSP-style `Content-Length` framed JSON-RPC 2.0.
"""

from __future__ import annotations

from collections import Counter
import io
import json
import re
import sys
from pathlib import Path
from typing import Any, BinaryIO, Sequence

from .exporter import (
    _extract_preview_markdown, _read_json_optional, _sort_date_key,
    build_llms_txt_content, enrich_item_presentation, sanitize_editorial_markdown,
)
from .framework import VALID_CHAIN_IDS, build_framework_payload, query_framework_matrix, query_market_ledgers
from .models import now_iso
from .pipeline import PROJECT_ROOT
from .research import load_theses
from .taxonomy import (
    COMPLIANCE_MARKETS, COMPLIANCE_MORPHOLOGIES, COMPLIANCE_SUBSYSTEMS, SUBCATEGORY_DEFS,
    build_taxonomy_payload, classify_standard_subcategory, evaluate_compliance,
    extract_deadline_info, is_mandatory_standard, is_tracked_standard, parse_ref_datetime,
)

MCP_PROTOCOL_VERSION = "2024-11-05"
MAX_FRAME_BYTES = 16 * 1024 * 1024
_PUBLIC_STRIP_KEYS = ("feedback", "weight_delta", "downweight_reasons", "score", "is_new", "thumbnail_url")
_SUBCAT_MAP = {s["code"]: s for s in SUBCATEGORY_DEFS}


def _redact_public_item(raw_item: dict[str, Any]) -> dict[str, Any]:
    item = enrich_item_presentation({k: v for k, v in raw_item.items() if k not in _PUBLIC_STRIP_KEYS})
    d_orgs = [str(x).strip() for x in (item.get("drafting_orgs") or []) if str(x).strip()]
    item["drafting_orgs"] = d_orgs
    item["drafting_orgs_count"] = int(item.get("drafting_orgs_count") or len(d_orgs))
    if d_orgs or "drafting_orgs_preview" not in item:
        item["drafting_orgs_preview"] = d_orgs[:3]
    if isinstance(item.get("events"), list):
        item["events_count"] = len(item["events"])
    return item


def load_theses_from_dir(data_dir: Path, library_dir: Path | None, default_updated: str = "") -> tuple[str, list[dict[str, Any]]]:
    doc = _read_json_optional(data_dir / "theses.json")
    if isinstance(doc.get("theses"), list) and (doc["theses"] or not default_updated):
        return str(doc.get("updated_at") or doc.get("generated_at") or default_updated), [t for t in doc["theses"] if isinstance(t, dict)]
    dig_doc = _read_json_optional(data_dir / "digests.json")
    if isinstance(dig_doc.get("theses"), list) and dig_doc["theses"]:
        return str(dig_doc.get("generated_at") or default_updated), [t for t in dig_doc["theses"] if isinstance(t, dict)]
    lib_doc = load_theses(library_dir=library_dir)
    return str(lib_doc.get("updated_at") or default_updated), [t for t in (lib_doc.get("theses") or []) if isinstance(t, dict)]


def filter_theses(theses: Sequence[dict[str, Any]], *, lens: str = "", category: str = "", query: str = "") -> list[dict[str, Any]]:
    lq, cq, qq = lens.strip().lower(), category.strip().lower(), query.strip().lower()
    out: list[dict[str, Any]] = []
    for t in theses:
        if not isinstance(t, dict):
            continue
        if lq and lq not in ("all", "全部"):
            tl, tc, tlbl = (str(t.get(k) or "").strip().lower() for k in ("lens", "chain_id", "lens_label"))
            if lq != tl and lq != tc and not (tlbl and lq in tlbl):
                continue
        if cq and cq not in ("all", "全部") and cq not in str(t.get("category") or "").lower():
            continue
        if qq and qq not in json.dumps(t, ensure_ascii=False).lower():
            continue
        out.append(t)
    return out


def _checked_int(val: Any, name: str, *, min_val: int = 1, cap: int | None = None) -> int:
    if not isinstance(val, int) or isinstance(val, bool) or val < min_val:
        raise ValueError(f"{name} must be a {'positive' if min_val >= 1 else 'non-negative'} integer")
    return min(val, cap) if cap is not None else val


def _rpc_ok(req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _rpc_err(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _prop(ptype: str, desc: str, **extra: Any) -> dict[str, Any]:
    return {"type": ptype, "description": desc, **extra}


def _tool_spec(name: str, desc: str, props: dict[str, Any], required: Sequence[str] = ()) -> dict[str, Any]:
    schema: dict[str, Any] = {"type": "object", "properties": props}
    if required:
        schema["required"] = list(required)
    return {"name": name, "description": desc, "inputSchema": schema}


def _res_spec(uri: str, name: str, desc: str, mime: str = "application/json") -> dict[str, str]:
    return {"uri": uri, "name": name, "description": desc, "mimeType": mime}


TOOL_DEFINITIONS: tuple[dict[str, Any], ...] = (
    _tool_spec("radar_search", "检索具身智能与标准动态雷达五赛道（标委会/标准/政策/产业资本/前沿技术）公开动态、标准号与计划号。", {
        "query": _prop("string", "检索关键词（匹配标题、标准号、计划号、归口机构、摘要或标签）"),
        "track": _prop("string", "赛道筛选（默认 all）", enum=["all", "committee", "standard", "policy", "industry", "tech"]),
        "relevance": _prop("string", "相关度筛选（core 核心必读 / all 全部，默认 all）", enum=["all", "core", "related"]),
        "status": _prop("string", "可选生命周期状态筛选（如 拟立项 / 征求意见 / 正在审批 / 现行）"),
        "limit": _prop("integer", "返回条数上限（默认 15，最大 50）", minimum=1, maximum=50),
    }),
    _tool_spec("radar_deadlines", "查询当前处于立项公示、公开征求意见或报批公示窗口期的标准倒计时清单。", {
        "max_days": _prop("integer", "仅返回剩余天数 <= max_days 的公示项目（默认 90）", minimum=0, maximum=365),
        "limit": _prop("integer", "返回条数上限（默认 25）", minimum=1, maximum=50),
    }),
    _tool_spec("radar_standard_detail", "按标准号（如 GB/Z 312-2026、SJ/T 12353-2026）、计划号（如 2026-0576T-SJ）、项目 ID 或标题查询单条标准详情及其在 2026 版国家标准体系 50 子门类中的映射位置。", {
        "identifier": _prop("string", "标准编号、计划号、项目 ID 或标准名称关键词"),
    }, required=("identifier",)),
    _tool_spec("radar_compliance_check", "根据机器人本体构型、目标准入市场（中国大陆/欧盟/北美与国际）和关键子系统生成具身智能产品合规对标清单与 Markdown 底稿。", {
        "morphology": _prop("string", "机器人本体构型（默认 biped_humanoid）", enum=[m["id"] for m in COMPLIANCE_MORPHOLOGIES]),
        "market": _prop("string", "目标市场（cn / eu / global，默认 cn）", enum=[m["id"] for m in COMPLIANCE_MARKETS]),
        "subsystems": _prop("array", "可选核查子系统列表（留空则核查全部核心子系统）", items={"type": "string", "enum": [s["id"] for s in COMPLIANCE_SUBSYSTEMS]}),
    }),
    _tool_spec("radar_taxonomy_matrix", "查询《国家人形机器人产业标准体系建设指南（2026版）》（工信部联科〔2026〕285号）A-F 六大板块与 50 个二级子门类的标准覆盖度、强制性红线分布及标准空白区（立项机会）。", {
        "pillar": _prop("string", "可选筛选单个一级板块（A..F）", enum=["A", "B", "C", "D", "E", "F"]),
        "only_whitespace": _prop("boolean", "仅返回当前尚无存量标准覆盖的空白子门类（立项机会）"),
        "only_mandatory": _prop("boolean", "仅返回包含强制性国标红线的子门类"),
    }),
    _tool_spec("radar_coalition_org", "查询指定标委会（如 SAC/TC591、SAC/TC28、HEIS、MIIT TC1、ISO/TC 299）或起草单位参与的全部公开标准明细与阶段统计。", {
        "org": _prop("string", "归口标委会或起草单位名称关键词（留空则返回活跃归口组织与主要参与单位排行）"),
        "limit": _prop("integer", "返回标准条数上限（默认 20）", minimum=1, maximum=50),
    }),
    _tool_spec("radar_theses", "查询具身智能长期技术与商业路线分歧台账（核心问题、阶段性判断、正反实证来源、关联标准与 2027 观察指标），支持按四个分析维度（lens）筛选。", {
        "lens": _prop("string", "可选分析维度筛选（agi / tech_industry / market / standard_policy）"),
        "category": _prop("string", "可选类别筛选（如 模型路线 / 世界模型 / 硬件形态 / 端侧算力 / 数据与仿真）"),
        "query": _prop("string", "可选关键词检索（匹配问题标题、核心问题、结论或证据）"),
    }),
    _tool_spec("radar_latest_digest", "读取公开深度专题（special）、免费周报（weekly）或月报试读导读（加锁深度研报仅返回前 30% 试读内容，不返回完整付费正文）。", {
        "period": _prop("string", "研报类型（默认 special）", enum=["special", "weekly", "monthly"]),
        "key": _prop("string", "可选期号或专题标识（如 2027-01-four-dimensional-essence 或 2026-W52）"),
    }),
    _tool_spec("radar_framework_diagnose", "按四个分析维度（AI与大模型、技术与量产、出货与融资、政策与标准）评估细分方向进度（开始落地/卡在工程关/路线在变/宣传过热），并查询现象拆解案例与政策解读。", {
        "diagnosis": _prop("string", "可选进度状态过滤（inflection / engineering_gap / stack_shift / hype_risk 或 开始落地 / 卡在工程关 / 路线在变 / 宣传过热）"),
        "chain": _prop("string", "可选分析维度过滤（agi_to_ceiling / tech_to_industry / market_to_reality / standard_to_policy）", enum=list(VALID_CHAIN_IDS)),
        "query": _prop("string", "可选关键词过滤（匹配细分方向、案例或政策解读条目）"),
    }),
    _tool_spec("radar_market_ledger", "查询具身智能出货与融资台账：全球与中国整机厂商宣传订单 vs 已核实交付量（shipments）、一二级市场资金流向与重点融资（funding）、AI 与大模型进展及能力边界（agi）。", {
        "section": _prop("string", "台账分区筛选（默认 all）", enum=["all", "shipments", "funding", "agi"]),
        "query": _prop("string", "可选关键词检索（企业名、产品型号、投资方、模型名或区域）"),
    }),
)

RESOURCE_DEFINITIONS: tuple[dict[str, Any], ...] = (
    _res_spec("radar://framework/4d-essence", "具身智能行业判断与出货融资核实台账 (framework.json)", "AI与大模型、技术与量产、出货与融资、政策与标准四个分析维度、细分方向评估表与整机出货/投融资台账 JSON。"),
    _res_spec("radar://llms/overview", "具身智能与标准动态雷达全景索引 (llms.txt)", "符合 llmstxt.org 规范的雷达全景统计、近期公示窗口、核心辩题与免费专题索引。", "text/markdown"),
    _res_spec("radar://taxonomy/2026-guidelines", "国家人形机器人产业标准体系（2026版）6大板块50子门类矩阵", "工信部联科〔2026〕285号 A-F 六大板块与 AA-FH 50个二级子门类标准映射及空白区 JSON。"),
    _res_spec("radar://theses/all", "具身智能长期路线分歧与正反实证台账", "跨期追踪的核心辩题、正反一手证据、关联标准与观察指标 JSON。"),
)
_KNOWN_TOOLS = {t["name"] for t in TOOL_DEFINITIONS}


class RadarMcpServer:
    """Stateless/data-backed JSON-RPC 2.0 MCP Server engine."""

    def __init__(self, data_dir: str | Path | None = None, *, library_dir: str | Path | None = None) -> None:
        self.data_dir = Path(data_dir) if data_dir else (PROJECT_ROOT / "site" / "data")
        self.library_dir = Path(library_dir) if library_dir else (PROJECT_ROOT / "library")

    def _load_public_items(self) -> tuple[str, list[dict[str, Any]]]:
        radar_doc, meta_doc = _read_json_optional(self.data_dir / "radar.json"), _read_json_optional(self.data_dir / "meta.json")
        ts = str(radar_doc.get("generated_at") or meta_doc.get("generated_at") or now_iso())
        out = [
            _redact_public_item(raw) for raw in (radar_doc.get("items") or [])
            if isinstance(raw, dict) and not (isinstance(raw.get("feedback"), dict) and raw["feedback"].get("vote") == "down")
        ]
        out.sort(key=_sort_date_key, reverse=True)
        return ts, out

    def _load_taxonomy(self) -> dict[str, Any]:
        loaded = _read_json_optional(self.data_dir / "taxonomy.json")
        return loaded if (loaded.get("pillars") and loaded.get("compliance_profiles")) else build_taxonomy_payload(*self._load_public_items()[::-1], public_safe=True)

    def _load_framework(self) -> dict[str, Any]:
        loaded = _read_json_optional(self.data_dir / "framework.json")
        if loaded.get("chains") and loaded.get("market_ledgers"):
            return loaded
        ts, items = self._load_public_items()
        return build_framework_payload(items, library_dir=self.library_dir, generated_at=ts)

    def _load_theses_list(self) -> tuple[str, list[dict[str, Any]]]:
        return load_theses_from_dir(self.data_dir, self.library_dir)

    def _load_public_digests(self) -> dict[str, list[dict[str, Any]]]:
        dig_doc = _read_json_optional(self.data_dir / "digests.json")
        raw = {k: [e for e in (dig_doc.get(k) or []) if isinstance(e, dict)] for k in ("special", "weekly", "monthly")}
        any_sp_free = any(bool(e.get("free_full")) for e in raw["special"])

        def _clean(e: dict[str, Any], unlocked: bool) -> dict[str, Any]:
            allow = unlocked and e.get("locked") is not True
            raw_md = str(e.get("markdown") or "")
            return {
                "key": str(e.get("key") or ""), "period": str(e.get("period") or ""), "title": str(e.get("title") or ""),
                "headline": str(e.get("headline") or e.get("title") or ""), "deck": str(e.get("deck") or e.get("summary") or ""),
                "kicker": str(e.get("kicker") or ""), "date_range": str(e.get("date_range") or ""),
                "reading_time_min": int(e.get("reading_time_min") or 0), "anchors": list(e.get("anchors") or []),
                "locked": not allow, "markdown": sanitize_editorial_markdown(raw_md) if allow else "",
                "preview_markdown": "" if allow else (str(e.get("preview_markdown") or "") or _extract_preview_markdown(raw_md, max_paragraphs=2)),
            }

        return {
            "special": [_clean(e, bool(e.get("free_full")) if any_sp_free else i == 0) for i, e in enumerate(raw["special"])],
            "weekly": [_clean(e, i == 0) for i, e in enumerate(raw["weekly"])],
            "monthly": [_clean(e, False) for e in raw["monthly"]],
        }

    def _tool_radar_search(self, args: dict[str, Any]) -> dict[str, Any]:
        query, status_f = str(args.get("query") or "").strip(), str(args.get("status") or "").strip()
        track, relevance = str(args.get("track") or "all").strip().lower(), str(args.get("relevance") or "all").strip().lower()
        limit = _checked_int(args.get("limit", 15), "limit", min_val=1, cap=50)
        if track not in ("all", "committee", "standard", "policy", "industry", "tech"):
            raise ValueError(f"Invalid track: {track}")
        if relevance not in ("all", "core", "related"):
            raise ValueError(f"Invalid relevance: {relevance}")
        ts, items = self._load_public_items()
        tokens = [t.lower() for t in query.split() if t.strip()]
        matched: list[dict[str, Any]] = []
        for it in items:
            it_tracks = it.get("tracks") or [it.get("track")]
            if (track != "all" and track not in it_tracks and it.get("track") != track) or (relevance != "all" and str(it.get("relevance") or "") != relevance) or (status_f and status_f not in str(it.get("status") or "")):
                continue
            if tokens:
                hay = f"{it.get('title') or ''} {it.get('std_code') or ''} {it.get('plan_code') or ''} {it.get('org') or ''} {it.get('source_name') or ''} {it.get('summary') or ''} {' '.join(str(t) for t in (it.get('tags') or []))}".lower()
                if not all(tok in hay for tok in tokens):
                    continue
            matched.append({
                "id": it.get("id") or it.get("project_key"), "track": it.get("track"), "tracks": it_tracks,
                "relevance": it.get("relevance"), "code": it.get("std_code") or it.get("plan_code") or "",
                "status": it.get("status") or "", "title": it.get("title") or "", "org": it.get("org") or it.get("source_name") or "",
                "published_at": _sort_date_key(it), "summary": str(it.get("summary") or "")[:240],
                "drafting_orgs_count": it.get("drafting_orgs_count", 0), "drafting_orgs_preview": it.get("drafting_orgs_preview", []), "url": it.get("url") or "",
            })
        return {"ok": True, "generated_at": ts, "query": {"query": query, "track": track, "relevance": relevance, "status": status_f}, "total_matched": len(matched), "items": matched[:limit]}

    def _tool_radar_deadlines(self, args: dict[str, Any]) -> dict[str, Any]:
        max_days = _checked_int(args.get("max_days", 90), "max_days", min_val=0)
        limit = _checked_int(args.get("limit", 25), "limit", min_val=1, cap=50)
        ts, items = self._load_public_items()
        ref_dt = parse_ref_datetime(ts)
        deadlines = []
        for it in items:
            dl_str, days_left = extract_deadline_info(it, ref_dt)
            if days_left is not None and days_left <= max_days:
                sub = classify_standard_subcategory(it) if is_tracked_standard(it) else ""
                deadlines.append({
                    "id": it.get("id") or it.get("project_key"), "code": it.get("std_code") or it.get("plan_code") or it.get("level") or "标准",
                    "title": it.get("title") or "", "status": it.get("status") or "", "org": it.get("org") or "", "deadline": dl_str,
                    "days_left": days_left, "is_mandatory": is_mandatory_standard(it), "subcategory_code": sub,
                    "subcategory_name": _SUBCAT_MAP.get(sub, {}).get("name", ""), "drafting_orgs_count": it.get("drafting_orgs_count", 0), "url": it.get("url") or "",
                })
        deadlines.sort(key=lambda x: (x["days_left"], x["deadline"], str(x["title"])))
        return {"ok": True, "ref_date": ts[:10], "max_days": max_days, "count": len(deadlines), "deadlines": deadlines[:limit]}

    def _tool_radar_standard_detail(self, args: dict[str, Any]) -> dict[str, Any]:
        if not (ident := str(args.get("identifier") or args.get("code") or args.get("id") or args.get("query") or "").strip()):
            raise ValueError("identifier is required")
        ts, items = self._load_public_items()
        low, compact = ident.lower(), re.sub(r"\s+", "", ident.lower())
        found = next((it for it in items if any(c and (c.lower() == low or re.sub(r"\s+", "", c.lower()) == compact) for c in (str(it.get(k) or "") for k in ("id", "project_key", "std_code", "plan_code")))), None)
        for pool in (() if found else ([x for x in items if is_tracked_standard(x)], items)):
            found = next((it for it in pool if low in (h := f"{it.get('id') or ''} {it.get('std_code') or ''} {it.get('plan_code') or ''} {it.get('title') or ''} {it.get('summary') or ''}".lower()) or compact in re.sub(r"\s+", "", h)), None)
            if found:
                break
        if not found:
            return {"ok": False, "identifier": ident, "error": f"未找到匹配的标准或动态记录: {ident}"}
        sub = classify_standard_subcategory(found) if is_tracked_standard(found) else ""
        meta = _SUBCAT_MAP.get(sub, {})
        dl_str, days_left = extract_deadline_info(found, parse_ref_datetime(ts))
        return {
            "ok": True, "item": found,
            "taxonomy_mapping": {"pillar_code": meta.get("pillar", ""), "subcategory_code": sub, "subcategory_name": meta.get("name", ""), "subcategory_desc": meta.get("desc", ""), "is_mandatory": is_mandatory_standard(found)},
            "deadline_info": {"deadline": dl_str, "days_left": days_left, "is_open": days_left is not None},
        }

    def _tool_radar_compliance_check(self, args: dict[str, Any]) -> dict[str, Any]:
        morph, market, subs = str(args.get("morphology") or "biped_humanoid").strip(), str(args.get("market") or "cn").strip().lower(), args.get("subsystems")
        v_morphs, v_markets, v_subs = {m["id"] for m in COMPLIANCE_MORPHOLOGIES}, {m["id"] for m in COMPLIANCE_MARKETS}, {s["id"] for s in COMPLIANCE_SUBSYSTEMS}
        if morph not in v_morphs:
            raise ValueError(f"Invalid morphology '{morph}'. Expected one of {sorted(v_morphs)}")
        if market not in v_markets:
            raise ValueError(f"Invalid market '{market}'. Expected one of {sorted(v_markets)}")
        if subs is None:
            sub_items = None
        elif isinstance(subs, (str, list)):
            sub_items = [s.strip() for s in subs.split(",") if s.strip()] if isinstance(subs, str) else [str(s).strip() for s in subs if str(s).strip()]
            if unknown := [s for s in sub_items if s not in v_subs]:
                raise ValueError(f"Invalid subsystems: {unknown}. Expected subset of {sorted(v_subs)}")
        else:
            raise ValueError("subsystems must be a list of subsystem IDs or comma-separated string")
        return evaluate_compliance(self._load_taxonomy(), morphology=morph, market=market, subsystems=sub_items)

    def _tool_radar_taxonomy_matrix(self, args: dict[str, Any]) -> dict[str, Any]:
        pillar = str(args.get("pillar") or "").strip().upper()
        only_ws, only_mand = bool(args.get("only_whitespace", False)), bool(args.get("only_mandatory", False))
        if pillar and pillar not in ("A", "B", "C", "D", "E", "F"):
            raise ValueError(f"Invalid pillar '{pillar}'. Expected A..F")
        tax = self._load_taxonomy()
        pillars = [
            {**p, "subcategories": [s for s in (p.get("subcategories") or []) if (not only_ws or s.get("is_whitespace")) and (not only_mand or int(s.get("mandatory_count") or 0) > 0)]}
            for p in (tax.get("pillars") or []) if not pillar or p.get("code") == pillar
        ]
        return {"ok": True, "guideline_ref": tax.get("guideline_ref"), "generated_at": tax.get("generated_at"), "summary": tax.get("summary"), "pillars": pillars}

    def _tool_radar_coalition_org(self, args: dict[str, Any]) -> dict[str, Any]:
        org_q = str(args.get("org") or "").strip()
        limit = _checked_int(args.get("limit", 20), "limit", min_val=1, cap=50)
        ts, items = self._load_public_items()
        stds = [it for it in items if is_tracked_standard(it)]
        if not org_q:
            comms = Counter(c for it in stds if (c := str(it.get("org") or "").strip()))
            orgs = Counter(o for it in stds for po in (it.get("drafting_orgs") or it.get("drafting_orgs_preview") or []) if (o := str(po).strip()))
            return {
                "ok": True, "generated_at": ts, "org_query": "", "total_standards": len(stds),
                "top_committees": [{"name": k, "count": v} for k, v in sorted(comms.items(), key=lambda kv: (-kv[1], kv[0]))[:15]],
                "top_drafting_orgs": [{"name": k, "count": v} for k, v in sorted(orgs.items(), key=lambda kv: (-kv[1], kv[0]))[:20]],
            }
        q_low, matched, stages = org_q.lower(), [], Counter()
        for it in stds:
            comm, full_orgs = str(it.get("org") or ""), [str(x) for x in (it.get("drafting_orgs") or it.get("drafting_orgs_preview") or [])]
            if q_low in f"{comm} {' '.join(full_orgs)} {it.get('title') or ''} {it.get('summary') or ''}".lower():
                st = str(it.get("status") or "未标注")
                stages[st] += 1
                matched.append({
                    "id": it.get("id") or it.get("project_key"), "code": it.get("std_code") or it.get("plan_code") or it.get("level") or "标准",
                    "title": it.get("title") or "", "status": st, "org": comm, "drafting_orgs_count": it.get("drafting_orgs_count", len(full_orgs)),
                    "drafting_orgs": full_orgs, "drafting_orgs_preview": full_orgs[:3], "subcategory_code": classify_standard_subcategory(it), "url": it.get("url") or "",
                })
        return {"ok": True, "generated_at": ts, "org_query": org_q, "matched_count": len(matched), "stage_breakdown": dict(stages), "standards": matched[:limit]}

    def _tool_radar_theses(self, args: dict[str, Any]) -> dict[str, Any]:
        updated_at, theses = self._load_theses_list()
        filtered = filter_theses(theses, lens=str(args.get("lens") or ""), category=str(args.get("category") or ""), query=str(args.get("query") or args.get("q") or ""))
        return {"ok": True, "updated_at": updated_at, "count": len(filtered), "theses": filtered}

    def _tool_radar_latest_digest(self, args: dict[str, Any]) -> dict[str, Any]:
        period, key = str(args.get("period") or "special").strip().lower(), str(args.get("key") or "").strip()
        if period not in ("special", "weekly", "monthly"):
            raise ValueError(f"Invalid period '{period}'. Expected special, weekly, or monthly")
        digests = self._load_public_digests()
        pool = digests.get(period) or []
        if key:
            found = next((e for e in pool if e.get("key") == key), None)
            for other_p in (() if found else ("special", "weekly", "monthly")):
                if found := next((e for e in (digests.get(other_p) or []) if e.get("key") == key), None):
                    period = other_p
                    break
            return {"ok": True, "period": period, "report": found} if found else {"ok": False, "error": f"未找到指定期号或专题: {key}"}
        for fp in (() if pool else ("special", "weekly", "monthly")):
            if digests.get(fp):
                pool, period = digests[fp], fp
                break
        return {"ok": True, "period": period, "available_keys": [e.get("key") for e in pool], "report": pool[0]} if pool else {"ok": False, "error": "当前暂无可用研报"}

    def _tool_radar_framework_diagnose(self, args: dict[str, Any]) -> dict[str, Any]:
        return query_framework_matrix(self._load_framework(), diagnosis=str(args.get("diagnosis") or "").strip(), chain=str(args.get("chain") or "").strip(), q=str(args.get("query") or args.get("q") or "").strip())

    def _tool_radar_market_ledger(self, args: dict[str, Any]) -> dict[str, Any]:
        return query_market_ledgers(self._load_framework(), section=str(args.get("section") or "all").strip().lower(), q=str(args.get("query") or args.get("q") or "").strip())

    def _read_resource(self, uri: str) -> dict[str, Any]:
        if uri == "radar://framework/4d-essence":
            return {"uri": uri, "mimeType": "application/json", "text": json.dumps(self._load_framework(), ensure_ascii=False, indent=2)}
        if uri == "radar://llms/overview":
            llms_file = self.data_dir.parent / "llms.txt"
            if llms_file.is_file():
                txt = llms_file.read_text(encoding="utf-8")
            else:
                ts, items = self._load_public_items()
                _, theses = self._load_theses_list()
                digs = self._load_public_digests()
                txt = build_llms_txt_content(generated_at=ts, public_items=items, taxonomy=self._load_taxonomy(), theses=theses, public_special=digs["special"], public_weekly=digs["weekly"], framework=self._load_framework())
            return {"uri": uri, "mimeType": "text/markdown", "text": txt}
        if uri == "radar://taxonomy/2026-guidelines":
            return {"uri": uri, "mimeType": "application/json", "text": json.dumps(self._load_taxonomy(), ensure_ascii=False, indent=2)}
        if uri == "radar://theses/all":
            updated_at, theses = self._load_theses_list()
            return {"uri": uri, "mimeType": "application/json", "text": json.dumps({"version": 1, "updated_at": updated_at, "count": len(theses), "theses": theses}, ensure_ascii=False, indent=2)}
        raise ValueError(f"Unknown resource URI: {uri}")

    def handle_message(self, msg: Any) -> dict[str, Any] | list[dict[str, Any]] | None:
        if isinstance(msg, list):
            return ([r for sub in msg if (r := self.handle_message(sub)) is not None] or None) if msg else _rpc_err(None, -32600, "Invalid Request: empty batch")
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
            return _rpc_err(msg.get("id") if isinstance(msg, dict) else None, -32600, "Invalid JSON-RPC 2.0 request")
        is_notif, req_id, method, params = "id" not in msg, msg.get("id"), msg.get("method"), msg.get("params")
        if not isinstance(method, str) or not method:
            return None if is_notif else _rpc_err(req_id, -32600, "Invalid Request: missing method")
        if params is not None and not isinstance(params, dict):
            return None if is_notif else _rpc_err(req_id, -32602, "Invalid params: expected object")
        params_dict = params or {}
        if method.startswith("notifications/") or is_notif:
            return None if is_notif else _rpc_ok(req_id, {})
        if method == "initialize":
            return _rpc_ok(req_id, {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}, "resources": {"subscribe": False, "listChanged": False}},
                "serverInfo": {"name": "embodied-standard-radar", "version": "2.0.0"},
                "instructions": "具身智能与标准动态雷达 MCP Server：提供行业判断（AI与大模型、技术与量产、整机出货与投融资台账、政策与标准全库）、核心路线分歧、五赛道动态检索与50子门类合规自检。",
            })
        if method == "ping":
            return _rpc_ok(req_id, {})
        if method == "tools/list":
            return _rpc_ok(req_id, {"tools": list(TOOL_DEFINITIONS)})
        if method == "resources/list":
            return _rpc_ok(req_id, {"resources": list(RESOURCE_DEFINITIONS)})
        if method == "resources/read":
            uri = params_dict.get("uri")
            if not isinstance(uri, str) or not uri.strip():
                return _rpc_err(req_id, -32602, "Invalid params: 'uri' is required")
            try:
                return _rpc_ok(req_id, {"contents": [self._read_resource(uri.strip())]})
            except ValueError as exc:
                return _rpc_err(req_id, -32602, str(exc))
        if method == "tools/call":
            tool_name, tool_args = params_dict.get("name"), params_dict.get("arguments")
            if not isinstance(tool_name, str) or not tool_name:
                return _rpc_err(req_id, -32602, "Invalid params: tool 'name' is required")
            if tool_args is not None and not isinstance(tool_args, dict):
                return _rpc_err(req_id, -32602, "Invalid params: 'arguments' must be an object")
            if tool_name not in _KNOWN_TOOLS:
                return _rpc_err(req_id, -32602, f"Unknown tool: {tool_name}")
            try:
                payload = getattr(self, f"_tool_{tool_name}")(tool_args or {})
            except ValueError as exc:
                return _rpc_err(req_id, -32602, f"Invalid params: {exc}")
            return _rpc_ok(req_id, {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}], "structuredContent": payload, "isError": False})
        return _rpc_err(req_id, -32601, f"Method not found: {method}")


def _write_framed(outstream: BinaryIO, payload: Any, *, content_length_framing: bool) -> None:
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    outstream.write((f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii") + raw) if content_length_framing else (raw + b"\n"))
    outstream.flush()


def _drain_headers(inp: BinaryIO) -> None:
    while (hdr := inp.readline()) and hdr not in (b"\r\n", b"\n"):
        pass


def serve_mcp_stream(server: RadarMcpServer, instream: BinaryIO | None = None, outstream: BinaryIO | None = None) -> int:
    inp, out = (instream if instream is not None else sys.stdin.buffer), (outstream if outstream is not None else sys.stdout.buffer)
    while line := inp.readline():
        if not (stripped := line.strip()):
            continue
        framed = stripped.lower().startswith(b"content-length:")
        if framed:
            try:
                if not (0 <= (clen := int(stripped.split(b":", 1)[1].strip().decode("ascii"))) <= MAX_FRAME_BYTES):
                    raise ValueError
            except (ValueError, UnicodeDecodeError):
                _drain_headers(inp)
                _write_framed(out, _rpc_err(None, -32700, "Parse error: invalid Content-Length"), content_length_framing=True)
                continue
            _drain_headers(inp)
            chunks, rem = [], clen
            while rem > 0 and (chunk := inp.read(rem)):
                chunks.append(chunk)
                rem -= len(chunk)
            raw_payload = b"".join(chunks)
        else:
            raw_payload = stripped
        try:
            msg = json.loads(raw_payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            _write_framed(out, _rpc_err(None, -32700, "Parse error"), content_length_framing=framed)
            continue
        if (resp := server.handle_message(msg)) is not None:
            _write_framed(out, resp, content_length_framing=framed)
    return 0


def run_stdio_mcp_server(data_dir: str | Path | None = None, *, library_dir: str | Path | None = None) -> int:
    stdin_buf = sys.stdin.buffer if hasattr(sys.stdin.buffer, "readline") else io.BufferedReader(sys.stdin.buffer)
    return serve_mcp_stream(RadarMcpServer(data_dir=data_dir, library_dir=library_dir), stdin_buf, sys.stdout.buffer)

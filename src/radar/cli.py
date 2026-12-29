"""Rich stdlib-only terminal CLI and local HTTP server for Embodied AI & Standard Radar."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import http.server
import json
import os
from pathlib import Path
import re
import secrets
import sys
import threading
import time
from typing import Any, Callable, Sequence
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

from .auditor import format_audit_markdown, run_self_audit
from .digest import DEFAULT_LIBRARY_DIR, build_digest, build_special_digest, list_digests
from .exporter import (
    DEFAULT_EDGE_ADMIN_ENDPOINT, DEFAULT_EDGE_SYNC_ENDPOINT, _build_standards_analytics,
    _collect_open_deadlines, _read_json_optional, _redact_items_for_public_artifacts,
    _sanitize_digest_for_public_artifact, build_atom_feed_xml, build_llms_full_txt_content,
    build_llms_txt_content, build_openapi_spec, enrich_item_presentation, export_all,
    export_public_site, publish_public_to_edge, register_pro_access_key,
)
from .feedback import DEFAULT_FEEDBACK_PATH, FeedbackEngine
from .framework import VALID_CHAIN_IDS, build_framework_payload, format_framework_markdown, query_framework_matrix, query_market_ledgers
from .mcp_server import filter_theses, load_theses_from_dir, run_stdio_mcp_server
from .models import TRACKS, UpdateReport, now_iso
from .pipeline import DEFAULT_CONFIG_PATH, DEFAULT_OUTPUT_DIR, PROJECT_ROOT, run_update
from .research import extract_arxiv_pdf_sections, fetch_youtube_transcript, load_theses
from .storage import RadarStorage, resolve_db_path
from .taxonomy import (
    COMPLIANCE_MARKETS, COMPLIANCE_MORPHOLOGIES, COMPLIANCE_SUBSYSTEMS,
    build_taxonomy_payload, evaluate_compliance, generate_pro_key, hash_pro_key,
)
from .x_sync import DEFAULT_X_ACCOUNTS_PATH, sync_x_wire

DEFAULT_SITE_DIR = PROJECT_ROOT / "site"
TRACK_LABELS: dict[str, str] = {"committee": "标委会", "standard": "标准", "policy": "政策", "industry": "产业资本", "tech": "前沿技术"}
STATUS_LABELS: dict[str, str] = {"ok": "正常", "degraded": "降级", "error": "异常", "pending": "待检"}
_DYNAMIC_DATA_FILES = ("theses.json", "taxonomy.json", "framework.json", "standards.json")
_LEDGER_SECTION_ALIASES: dict[str, str] = {
    "": "all", "all": "all", "pillars": "pillars", "chains": "pillars",
    "cross_verification": "cross_matrix", "cross": "cross_matrix", "cross_matrix": "cross_matrix",
    "agi_spillover": "agi_spillover", "agi": "agi_spillover", "shipments_ledger": "shipments", "shipments": "shipments",
    "funding_ledger": "funding", "funding": "funding", "policy_signals": "policy_via_standards",
    "policy": "policy_via_standards", "policy_via_standards": "policy_via_standards",
}


def _tier(tid: str, name: str, cny: int, usd: int, period: str, label: str, seats: int, features: list[str]) -> dict[str, Any]:
    return {"id": tid, "name": name, "price_cny": cny, "price_usd": usd, "billing_period": period, "price_label": label, "seats": seats, "features": features}


_BILLING_TIERS: list[dict[str, Any]] = [
    _tier("free", "免费开放版", 0, 0, "forever", "¥0 / 永久", 1, [
        "全站实时动态、每小时增量简报、我的盯防与截止日历提醒 (.ics)",
        "行业判断、整机出货核实台账与一二级市场投融资记录",
        "政策与标准全库免费开放（全部起草单位、历次节点、50子门类与合规自检）",
        "封面公开专题、最新一期周报与开放数据接口（JSON / Atom / OpenAPI）",
    ]),
    _tier("pro_annual", "深度研报个人订阅", 299, 45, "year", "¥299 / 年", 1, [
        "解锁全部月度深度复盘与付费专题研报完整正文",
        "解锁全部往期历史周报归档与长周期对比表格",
        "全站动态、出货融资台账与政策标准全库均已免费开放，本订阅仅针对深度研报专栏",
        "个人订阅码支持多端浏览器同时激活阅读",
    ]),
    _tier("team_enterprise", "深度研报团队版", 2999, 429, "year", "¥2,999 / 年", 10, [
        "包含深度研报个人订阅全部月度复盘、付费专题与历史周报全文",
        "10 个团队共享阅读席位与企业增值税发票支持",
        "Bearer API / 本地 10-Tool MCP Server 团队调用授权（含 /api/v1/pro/digests）",
        "每周重点汇总与重点标准征求意见截止提醒",
    ]),
]


def _char_width(ch: str) -> int:
    return 0 if unicodedata.combining(ch) else (2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1)


def display_width(text: str) -> int:
    return sum(_char_width(ch) for ch in text)


def truncate_display(text: str, max_width: int) -> str:
    if max_width <= 0 or display_width(text) <= max_width:
        return "" if max_width <= 0 else text
    if max_width == 1:
        return "…"
    out, curr = [], 0
    for ch in text:
        if curr + (w := _char_width(ch)) > max_width - 1:
            break
        out.append(ch)
        curr += w
    return "".join(out) + "…"


def pad_display(text: str, width: int, align: str = "left") -> str:
    trimmed = truncate_display(text, width)
    pad = max(0, width - display_width(trimmed))
    if align == "right":
        return (" " * pad) + trimmed
    return ((" " * (pad // 2)) + trimmed + (" " * (pad - pad // 2))) if align == "center" else (trimmed + (" " * pad))


def format_table(headers: Sequence[str], rows: Sequence[Sequence[Any]], *, max_widths: Sequence[int | None] | None = None, alignments: Sequence[str] | None = None) -> str:
    num_cols = len(headers)
    str_rows = [[str(cell if cell is not None else "-") for cell in row] for row in rows]
    col_widths = [
        max(min(w, max_widths[i]) if (max_widths and i < len(max_widths) and max_widths[i] is not None) else w, 2)
        for i in range(num_cols)
        for w in [max([display_width(headers[i]), *(display_width(r[i] if i < len(r) else "") for r in str_rows)])]
    ]
    aligns = list(alignments) if alignments else ["left"] * num_cols
    def border(l_c: str, m_c: str, r_c: str) -> str:
        return l_c + m_c.join("─" * (w + 2) for w in col_widths) + r_c

    def row_s(cells: Sequence[str]) -> str:
        return "│" + "│".join(f" {pad_display(cells[i] if i < len(cells) else '', col_widths[i], aligns[i])} " for i in range(num_cols)) + "│"

    body = [row_s(r) for r in str_rows] if str_rows else [row_s(["(无记录)", *[""] * (num_cols - 1)])]
    return "\n".join([border("┌", "┬", "┐"), row_s(list(headers)), border("├", "┼", "┤"), *body, border("└", "┴", "┘")])


def _format_short_time(iso_str: str | None) -> str:
    return "-" if not iso_str else (s[:16].replace("T", " ") if len(s := str(iso_str)) >= 16 and "T" in s else s[:16])


def _render_projects_table(items: list[dict[str, Any]]) -> str:
    rows = [
        [
            it.get("published_at") or str(it.get("first_seen") or "")[:10] or "-",
            f"{tr}/{lv}" if (lv := str(it.get("level") or "").strip()) else tr,
            it.get("std_code") or it.get("plan_code") or "-", it.get("status") or "-",
            f"{'[NEW] ' if it.get('is_new') else ''}{'★ ' if it.get('relevance') == 'core' else ''}{it.get('title') or ''}",
            it.get("source_name") or "-",
        ]
        for it in items
        for tr in [TRACK_LABELS.get(str(it.get("track") or ""), str(it.get("track") or "-"))]
    ]
    return format_table(["日期", "分类/层级", "编号", "状态", "标题", "来源"], rows, max_widths=[10, 14, 20, 10, 48, 22])


def _render_sources_table(sources: list[dict[str, Any]]) -> str:
    rows = [[
        f"{s.get('name')} ({s.get('id')})", TRACK_LABELS.get(str(s.get("track") or ""), str(s.get("track") or "-")),
        STATUS_LABELS.get(str(s.get("status") or ""), str(s.get("status") or "-")),
        str(s["http_status"]) if s.get("http_status") is not None else "-", f"{s.get('latency_ms', 0)}ms",
        f"{s.get('fetched_count', 0)}/{s.get('kept_count', 0)}", str(s.get("consecutive_failures", 0)),
        _format_short_time(s.get("last_success")), s.get("error") or "-",
    ] for s in sources]
    return format_table(["信源", "赛道", "状态", "HTTP", "耗时", "抓取/保留", "连败", "最近成功", "错误"], rows, max_widths=[30, 8, 6, 5, 8, 9, 4, 16, 28], alignments=["left", "left", "center", "right", "right", "right", "right", "left", "left"])


def _render_update_report(report: UpdateReport, new_items: list[dict[str, Any]]) -> str:
    lines = [
        f"具身智能与标准动态雷达 · 巡检完成 (Run #{report.run_id} | {report.generated_at})",
        f"信源状态: 正常 {report.healthy_sources} · 降级 {report.degraded_sources} · 异常 {report.error_sources}  |  项目总量: {report.total_projects} (证据条目 {report.total_items})  |  新增: {report.new_items_count}  |  状态变更: {report.status_changes_count}",
    ]
    if report.output_dir:
        lines.append(f"静态数据已导出至: {report.output_dir}")
    rows = [[f"{r.source_name} ({r.source_id})", TRACK_LABELS.get(r.track, r.track), STATUS_LABELS.get(r.status, r.status), str(r.http_status) if r.http_status is not None else "-", f"{r.latency_ms}ms", f"{r.fetched_count}/{r.kept_count}/{r.new_count}", str(r.consecutive_failures), r.error or "OK"] for r in report.source_reports]
    lines.extend(["", format_table(["信源", "赛道", "状态", "HTTP", "耗时", "抓/留/新", "连败", "诊断"], rows, max_widths=[32, 8, 6, 5, 8, 11, 4, 30], alignments=["left", "left", "center", "right", "right", "right", "right", "left"])])
    if report.status_changes:
        sc_rows = [[sc.project_key, f"{sc.old_status} → {sc.new_status}", sc.title] for sc in report.status_changes[:15]]
        lines.extend(["", f"状态变更 ({len(report.status_changes)}):", format_table(["项目键", "状态变化", "标题"], sc_rows, max_widths=[22, 22, 52])])
    if new_items:
        lines.extend(["", f"本次新增项目 (显示前 {min(15, len(new_items))}/{len(new_items)} 条):", _render_projects_table(new_items[:15])])
    return "\n".join(lines)


def _qparam(qp: dict[str, list[str]], *names: str, default: str = "") -> str:
    for name in names:
        if vals := qp.get(name):
            return vals[0].strip()
    return default


def _fetch_cached_asset(cache_file: Path, urls: Sequence[str], *, timeout: int, mem_cache: dict[str, bytes] | None = None, cache_key: str = "") -> bytes | None:
    if mem_cache is not None and cache_key in mem_cache:
        return mem_cache[cache_key]
    if cache_file.is_file():
        try:
            if (raw := cache_file.read_bytes()) and mem_cache is not None and len(mem_cache) < 256:
                mem_cache[cache_key] = raw
            return raw
        except OSError:
            pass
    for target_url in urls:
        try:
            with urllib.request.urlopen(urllib.request.Request(target_url, headers={"User-Agent": "Mozilla/5.0"}), timeout=timeout) as resp:
                if resp.status == 200 and (raw := resp.read()):
                    if mem_cache is not None:
                        if len(mem_cache) >= 256:
                            mem_cache.clear()
                        mem_cache[cache_key] = raw
                    try:
                        cache_file.parent.mkdir(parents=True, exist_ok=True)
                        tmp_f = cache_file.with_suffix(".tmp")
                        tmp_f.write_bytes(raw)
                        tmp_f.replace(cache_file)
                    except OSError:
                        pass
                    return raw
        except (urllib.error.URLError, OSError, TimeoutError):
            continue
    return None


def _is_local_pro_authorized(auth_header: str) -> bool:
    if not auth_header.startswith("Bearer ") or not (provided := auth_header[7:].strip()) or not (allowed_env := os.environ.get("RADAR_LOCAL_PRO_KEYS", "").strip()):
        return False
    provided_hash = hash_pro_key(provided)
    return any(c == provided or c.lower() == provided_hash for c in (x.strip() for x in allowed_env.split(",") if x.strip()))


def _standards_payload(an: dict[str, Any], ts: str, items: list[dict[str, Any]] | None = None, *, ok: bool = False, include_dl_count: bool = True) -> dict[str, Any]:
    out: dict[str, Any] = {"ok": True} if ok else {}
    out.update({"generated_at": ts, "total": len(an["standards"])})
    if items is not None:
        out["count"] = len(items)
    out["stage_counts"] = an["stage_counts"]
    if include_dl_count:
        out["open_deadlines_count"] = len(an["deadlines"])
    out.update({"level_breakdown": an["level_breakdown"], "deadlines": an["deadlines"], "top_orgs": an["top_orgs"], "top_committees": an["top_committees"], "items": an["standards"] if items is None else items})
    return out


def _resolve_taxonomy(data_dir: Path, *, pub_items: list[dict[str, Any]] | None = None, ts: str = "", db_path: str | Path | None = None) -> dict[str, Any]:
    loaded = _read_json_optional(data_dir / "taxonomy.json")
    if loaded.get("pillars") and loaded.get("compliance_profiles"):
        return loaded
    if pub_items is None:
        radar_doc = _read_json_optional(data_dir / "radar.json")
        pub_items = [it for it in (radar_doc.get("items") or []) if isinstance(it, dict)]
        if not pub_items and db_path and (db_p := resolve_db_path(db_path)).is_file():
            with RadarStorage(db_p) as storage:
                pub_items = [enrich_item_presentation(it) for it in storage.list_projects()]
        ts = ts or str(radar_doc.get("generated_at") or now_iso())
    return build_taxonomy_payload(pub_items, ts or now_iso(), public_safe=True)


def _resolve_framework(data_dir: Path, *, pub_items: list[dict[str, Any]] | None = None, ts: str = "", library_dir: str | Path | None = None) -> dict[str, Any]:
    loaded = _read_json_optional(data_dir / "framework.json")
    if loaded.get("chains") and loaded.get("market_ledgers"):
        return loaded
    if pub_items is None:
        radar_doc = _read_json_optional(data_dir / "radar.json")
        pub_items = _redact_items_for_public_artifacts([it for it in (radar_doc.get("items") or []) if isinstance(it, dict)])
        ts = ts or str(radar_doc.get("generated_at") or now_iso())
    return build_framework_payload(pub_items, library_dir=library_dir, generated_at=ts or now_iso())


def _enrich_vote_meta(db_path: Path, project_key: str, title: str = "", source_id: str = "", track: str = "", tags: list[str] | None = None) -> tuple[str, str, str, list[str] | None]:
    if db_path.is_file() and (not title or not source_id):
        with RadarStorage(db_path) as storage:
            if proj := storage.get_project(project_key):
                title, source_id, track = title or str(proj.get("title") or ""), source_id or str(proj.get("source_id") or ""), track or str(proj.get("track") or "")
                tags = list(proj.get("tags") or []) if tags is None else tags
    return title, source_id, track, tags


def _maybe_reexport(db_path: str | Path | None, output_dir: str | Path | None, *, feedback_path: str | Path | None = None, library_dir: str | Path | None = None) -> None:
    if output_dir and (db_p := resolve_db_path(db_path)).is_file():
        with RadarStorage(db_p) as storage:
            export_all(storage, output_dir, feedback_path=feedback_path, library_dir=library_dir)


def create_server(
    *, host: str = "127.0.0.1", port: int = 8765, site_dir: str | Path = DEFAULT_SITE_DIR,
    db_path: str | Path | None = None, config_path: str | Path | None = None,
    feedback_path: str | Path | None = None, library_dir: str | Path | None = None,
) -> http.server.ThreadingHTTPServer:
    site_root = Path(site_dir).resolve()
    output_dir, resolved_db = site_root / "data", resolve_db_path(db_path)
    cfg_path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    fb_path = Path(feedback_path) if feedback_path else DEFAULT_FEEDBACK_PATH
    lib_dir = Path(library_dir) if library_dir else DEFAULT_LIBRARY_DIR
    refresh_lock, feedback_lock = threading.Lock(), threading.Lock()
    font_cache_dir, thumb_cache_dir = resolved_db.parent / "font-cache", resolved_db.parent / "thumb-cache"
    font_re = re.compile(r"^/fonts/s/(notoserifsc|inter|newsreader|ibmplexmono)/(v[0-9]+)/([A-Za-z0-9._-]+\.woff2)$")
    thumb_re = re.compile(r"^/thumb/([A-Za-z0-9_-]{11})\.jpg$")
    thumb_mem_cache: dict[str, bytes] = {}

    def _load_local_bundle() -> dict[str, Any]:
        meta_doc, radar_doc = _read_json_optional(output_dir / "meta.json"), _read_json_optional(output_dir / "radar.json")
        dig_doc, boot_doc = _read_json_optional(output_dir / "digests.json"), _read_json_optional(output_dir / "bootstrap.json")
        raw_items = [it for it in (radar_doc.get("items") or []) if isinstance(it, dict)]
        if not raw_items and resolved_db.is_file():
            with RadarStorage(resolved_db) as storage:
                raw_items = [enrich_item_presentation(it) for it in storage.list_projects()]
        ts = str(meta_doc.get("generated_at") or radar_doc.get("generated_at") or now_iso())
        pub_items = _redact_items_for_public_artifacts(raw_items)
        updated_at, raw_theses = load_theses_from_dir(output_dir, lib_dir, default_updated=ts[:10])
        src_dig = dig_doc or list_digests(library_dir=lib_dir)
        raw_sp, raw_wk, raw_mo = ([e for e in (src_dig.get(k) or []) if isinstance(e, dict)] for k in ("special", "weekly", "monthly"))
        any_sp_free = any(bool(e.get("free_full")) for e in raw_sp)
        return {
            "ts": ts, "raw_items": raw_items, "pub_items": pub_items, "theses": raw_theses, "theses_updated_at": updated_at,
            "taxonomy": _resolve_taxonomy(output_dir, pub_items=pub_items, ts=ts),
            "framework": _resolve_framework(output_dir, pub_items=pub_items, ts=ts, library_dir=lib_dir),
            "boot": boot_doc, "raw_special": raw_sp, "raw_weekly": raw_wk, "raw_monthly": raw_mo,
            "pub_special": [_sanitize_digest_for_public_artifact(e, full_text=(bool(e.get("free_full")) if any_sp_free else i == 0)) for i, e in enumerate(raw_sp)],
            "pub_weekly": [_sanitize_digest_for_public_artifact(e, full_text=(i == 0)) for i, e in enumerate(raw_wk)],
            "pub_monthly": [_sanitize_digest_for_public_artifact(e, full_text=False) for e in raw_mo],
        }

    root_text_routes: dict[str, tuple[str, str, Callable[[dict[str, Any]], str]]] = {
        "/llms.txt": ("llms.txt", "text/plain; charset=utf-8", lambda b: build_llms_txt_content(generated_at=b["ts"], public_items=b["pub_items"], taxonomy=b["taxonomy"], theses=b["theses"], public_special=b["pub_special"], public_weekly=b["pub_weekly"], framework=b["framework"])),
        "/llms-full.txt": ("llms-full.txt", "text/plain; charset=utf-8", lambda b: build_llms_full_txt_content(generated_at=b["ts"], public_items=b["pub_items"], taxonomy=b["taxonomy"], theses=b["theses"], public_special=b["pub_special"], public_weekly=b["pub_weekly"], framework=b["framework"])),
        "/feed.xml": ("feed.xml", "application/atom+xml; charset=utf-8", lambda b: build_atom_feed_xml(generated_at=b["ts"], public_items=b["pub_items"], public_special=b["pub_special"], public_weekly=b["pub_weekly"])),
    }

    class RadarRequestHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, directory=str(site_root), **kwargs)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            if os.environ.get("RADAR_HTTP_LOG") == "1":
                super().log_message(format, *args)

        def end_headers(self) -> None:
            p = urllib.parse.urlsplit(self.path).path
            if p.startswith("/data/") or p.startswith("/api/"):
                self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def _send_bytes(self, code: int, encoded: bytes, content_type: str, *, cors: bool = True, cache_control: str = "") -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(encoded)))
            if cache_control:
                self.send_header("Cache-Control", cache_control)
            if cors:
                self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(encoded)

        def _send_json(self, code: int, payload: dict[str, Any], *, cors: bool = True) -> None:
            self._send_bytes(code, (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"), "application/json; charset=utf-8", cors=cors)

        def _send_404(self, *, cache_control: str = "") -> None:
            self.send_response(404)
            if cache_control:
                self.send_header("Cache-Control", cache_control)
            self.end_headers()

        def _parse_body_or_400(self, *, max_bytes: int = 200_000, prefix: str = "Invalid JSON") -> dict[str, Any] | None:
            try:
                clen = int(self.headers.get("Content-Length") or 0)
                if clen <= 0:
                    return {}
                if clen > max_bytes:
                    raise ValueError("Request body too large")
                data = json.loads(self.rfile.read(clen).decode("utf-8"))
                if not isinstance(data, dict):
                    raise ValueError("JSON body must be an object")
                return data
            except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._send_json(400, {"ok": False, "error": f"{prefix}: {exc}"})
                return None

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            for k, v in (("Access-Control-Allow-Origin", "*"), ("Access-Control-Allow-Methods", "GET, HEAD, POST, OPTIONS"), ("Access-Control-Allow-Headers", "Authorization, Content-Type"), ("Access-Control-Max-Age", "86400")):
                self.send_header(k, v)
            self.end_headers()

        def do_HEAD(self) -> None:
            p = urllib.parse.urlsplit(self.path).path
            if p.startswith("/api/") or p.startswith("/thumb/") or p in (*root_text_routes, "/openapi.json") or any(p == f"/data/{fn}" and not (output_dir / fn).is_file() for fn in _DYNAMIC_DATA_FILES):
                return self.do_GET()
            super().do_HEAD()

        def do_GET(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            path, qp = parsed.path, urllib.parse.parse_qs(parsed.query, keep_blank_values=False)

            if thumb_m := thumb_re.match(path):
                vid, want_max = thumb_m.group(1), _qparam(qp, "q") == "max"
                ckey = f"{vid}_{'max' if want_max else 'mq'}.jpg"
                urls = [f"https://robotics.elizen.me/thumb/{vid}.jpg{'?q=max' if want_max else ''}", f"https://i.ytimg.com/vi/{vid}/{'maxresdefault' if want_max else 'mqdefault'}.jpg", f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"]
                raw = _fetch_cached_asset(thumb_cache_dir / ckey, urls, timeout=4, mem_cache=thumb_mem_cache, cache_key=ckey)
                return self._send_bytes(200, raw, "image/jpeg", cache_control="public, max-age=2592000, immutable") if raw else self._send_404(cache_control="public, max-age=300")
            if path.startswith("/thumb/"):
                return self._send_404()

            if font_m := font_re.match(path):
                family, ver, fname = font_m.groups()
                raw = _fetch_cached_asset(font_cache_dir / f"{family}_{ver}_{fname}", [f"https://fonts.gstatic.com{path[len('/fonts'):]}"], timeout=8)
                return self._send_bytes(200, raw, "font/woff2", cors=False, cache_control="public, max-age=31536000, immutable") if raw is not None else self._send_404(cache_control="public, max-age=300")
            if path.startswith("/fonts/"):
                return self._send_404()

            if path in root_text_routes:
                fname, ctype, builder = root_text_routes[path]
                fp = site_root / fname
                return self._send_bytes(200, fp.read_bytes() if fp.is_file() else builder(_load_local_bundle()).encode("utf-8"), ctype)
            if path == "/openapi.json":
                fp = site_root / "openapi.json"
                return self._send_bytes(200, fp.read_bytes(), "application/json; charset=utf-8") if fp.is_file() else self._send_json(200, build_openapi_spec())

            if path in {f"/data/{fn}" for fn in _DYNAMIC_DATA_FILES} and not (output_dir / path.removeprefix("/data/")).is_file():
                b = _load_local_bundle()
                if path == "/data/theses.json":
                    return self._send_json(200, {"version": 1, "generated_at": b["ts"], "updated_at": b["theses_updated_at"], "count": len(b["theses"]), "theses": b["theses"]})
                if path == "/data/taxonomy.json":
                    return self._send_json(200, b["taxonomy"])
                if path == "/data/framework.json":
                    return self._send_json(200, b["framework"])
                return self._send_json(200, _standards_payload(_build_standards_analytics(b["pub_items"], b["ts"]), b["ts"]))

            if path == "/api/v1/standards":
                b = _load_local_bundle()
                an = _build_standards_analytics(b["pub_items"], b["ts"])
                st_q, org_q, kw_q = _qparam(qp, "stage", "status"), _qparam(qp, "org").lower(), _qparam(qp, "q", "query").lower()
                filtered = [
                    it for it in an["standards"]
                    if (not st_q or st_q.lower() == "all" or st_q == "全部" or st_q in str(it.get("status") or ""))
                    and (not org_q or org_q in f"{it.get('org') or ''} {' '.join(str(x) for x in (it.get('drafting_orgs') or []))}".lower())
                    and (not kw_q or kw_q in f"{it.get('title') or ''} {it.get('std_code') or ''} {it.get('plan_code') or ''} {it.get('org') or ''} {it.get('summary') or ''}".lower())
                ]
                return self._send_json(200, _standards_payload(an, b["ts"], filtered, ok=True))

            if path in ("/api/v1/framework", "/api/v1/market"):
                fw = _load_local_bundle()["framework"]
                try:
                    res = query_framework_matrix(fw, diagnosis=_qparam(qp, "diagnosis"), chain=_qparam(qp, "chain"), q=_qparam(qp, "q", "query")) if path == "/api/v1/framework" else query_market_ledgers(fw, section=_qparam(qp, "section", default="all").lower(), q=_qparam(qp, "q", "query"))
                    return self._send_json(200, res)
                except ValueError as exc:
                    return self._send_json(400, {"ok": False, "error": str(exc)})

            if path == "/api/v1/ledgers":
                if (norm_sec := _LEDGER_SECTION_ALIASES.get(_qparam(qp, "section").lower())) is None:
                    return self._send_json(400, {"ok": False, "error": "Invalid section parameter (expected all, pillars, cross_matrix, agi_spillover, shipments, funding, or policy_via_standards)"})
                raw_q = _qparam(qp, "q", "query")
                tokens = [tok for tok in raw_q.lower().split() if tok]
                b = _load_local_bundle()
                fw = b["framework"] or {}
                ledgers = fw.get("market_ledgers") if isinstance(fw.get("market_ledgers"), dict) else {}
                raw_funding = ledgers.get("funding") if isinstance(ledgers.get("funding"), dict) else {}
                def pick(sec: str, seq: Any) -> list[dict[str, Any]]:
                    return [x for x in (seq or []) if isinstance(x, dict) and (not tokens or all(t in json.dumps(x, ensure_ascii=False).lower() for t in tokens))] if norm_sec in ("all", sec) else []

                chains, cross_matrix = pick("pillars", fw.get("chains")), pick("cross_matrix", fw.get("cross_matrix"))
                shipments, agi_spillover = pick("shipments", ledgers.get("shipments")), pick("agi_spillover", ledgers.get("agi_spillover"))
                rot_sum, deals = pick("funding", raw_funding.get("rotation_summary")), pick("funding", raw_funding.get("deals"))
                pol_stds = pick("policy_via_standards", fw.get("policy_via_standards"))
                return self._send_json(200, {
                    "ok": True, "canonical_source": "framework.json", "version": int(fw.get("version") or 1),
                    "generated_at": str(fw.get("generated_at") or b["ts"]), "updated_at": str(fw.get("updated_at") or fw.get("generated_at") or b["ts"]),
                    "thesis_statement": str(fw.get("thesis_statement") or ""), "section": norm_sec, "query": {"section": norm_sec, "q": raw_q},
                    "counts": {"chains": len(chains), "cross_matrix": len(cross_matrix), "shipments": len(shipments), "funding_deals": len(deals), "agi_spillover": len(agi_spillover), "policy_via_standards": len(pol_stds)},
                    "chains": chains, "cross_matrix": cross_matrix, "shipments": shipments, "funding": {"rotation_summary": rot_sum, "deals": deals}, "agi_spillover": agi_spillover, "policy_via_standards": pol_stds,
                })

            if path == "/api/v1/pulse":
                b = _load_local_bundle()
                pub_items, boot = b["pub_items"], b["boot"]
                doc_all = [it for it in pub_items if it.get("media_type") != "video"]
                doc_core = [it for it in doc_all if it.get("relevance") == "core"]
                deadlines = _collect_open_deadlines(pub_items, b["ts"])
                counts = boot.get("counts") or {"core_docs": len(doc_core), "all_docs": len(doc_all), "videos": len(pub_items) - len(doc_all)}
                tax_sum = (b["taxonomy"] or {}).get("summary") or {}
                std_summary = boot.get("standards_summary") or {"total": tax_sum.get("mapped_standards_count", 0), "open_deadlines_count": len(deadlines), "mandatory_count": tax_sum.get("mandatory_count", 0)}
                cover = (boot.get("frontpage") or {}).get("cover")
                if cover is None and b["pub_special"]:
                    sp0 = b["pub_special"][0]
                    cover = {"period": "special", "key": sp0.get("key") or "", "headline": sp0.get("headline") or sp0.get("title") or "", "deck": sp0.get("deck") or sp0.get("summary") or "", "free_full": not bool(sp0.get("locked"))}
                hp = boot.get("hourly_pulse") or _read_json_optional(output_dir / "meta.json").get("hourly_pulse")
                if not hp and resolved_db.is_file():
                    with RadarStorage(resolved_db) as st_db:
                        hp = st_db.build_hourly_pulse(projects=pub_items, ref_ts=b["ts"], open_deadlines_count=len(deadlines))
                return self._send_json(200, {"ok": True, "generated_at": b["ts"], "counts": counts, "hourly_pulse": hp, "tab_rollups": (b["framework"] or {}).get("tab_rollups") or {}, "standards_summary": std_summary, "cover": cover, "open_deadlines": deadlines[:5], "top_signals": doc_core[:10]})

            if path == "/api/v1/deadlines":
                b = _load_local_bundle()
                deadlines = _collect_open_deadlines(b["pub_items"], b["ts"])
                if raw_max := _qparam(qp, "max_days"):
                    try:
                        if (max_d := int(raw_max)) < 0:
                            raise ValueError
                    except ValueError:
                        return self._send_json(400, {"ok": False, "error": "max_days must be a non-negative integer"})
                    deadlines = [d for d in deadlines if int(d.get("days_left") or 0) <= max_d]
                return self._send_json(200, {"ok": True, "generated_at": b["ts"], "count": len(deadlines), "deadlines": deadlines})

            if path == "/api/v1/theses":
                b = _load_local_bundle()
                filtered_th = filter_theses(b["theses"], lens=_qparam(qp, "lens"), category=_qparam(qp, "category"), query=_qparam(qp, "q", "query"))
                return self._send_json(200, {"ok": True, "updated_at": b["theses_updated_at"], "count": len(filtered_th), "theses": filtered_th})

            if path == "/api/v1/taxonomy":
                tax, pillar_q = _load_local_bundle()["taxonomy"], _qparam(qp, "pillar").upper()
                if pillar_q and pillar_q not in ("A", "B", "C", "D", "E", "F"):
                    return self._send_json(400, {"ok": False, "error": "pillar must be one of A..F"})
                return self._send_json(200, {"ok": True, "guideline_ref": tax.get("guideline_ref"), "generated_at": tax.get("generated_at"), "summary": tax.get("summary"), "pillars": [p for p in (tax.get("pillars") or []) if not pillar_q or p.get("code") == pillar_q]})

            if path == "/api/v1/compliance":
                subs_q = ",".join(qp.get("subsystems") or [])
                return self._send_json(200, evaluate_compliance(_load_local_bundle()["taxonomy"], morphology=_qparam(qp, "morphology", default="biped_humanoid"), market=_qparam(qp, "market", default="cn").lower(), subsystems=subs_q or None))

            if path in ("/api/v1/pro/standards", "/api/v1/pro/digests"):
                if not _is_local_pro_authorized(self.headers.get("Authorization") or ""):
                    return self._send_json(401, {"ok": False, "error": "Pro authentication required", "upgrade_url": "https://robotics.elizen.me/?subscribe=1"}, cors=False)
                b = _load_local_bundle()
                if path == "/api/v1/pro/standards":
                    return self._send_json(200, _standards_payload(_build_standards_analytics(b["raw_items"], b["ts"]), b["ts"], ok=True, include_dl_count=False), cors=False)
                return self._send_json(200, {
                    "ok": True, "generated_at": b["ts"], "theses": b["theses"],
                    "special": [_sanitize_digest_for_public_artifact(e, full_text=True) for e in b["raw_special"]],
                    "weekly": [_sanitize_digest_for_public_artifact(e, full_text=True) for e in b["raw_weekly"]],
                    "monthly": [_sanitize_digest_for_public_artifact(e, full_text=True) for e in b["raw_monthly"]],
                }, cors=False)

            if path == "/api/billing/plans":
                return self._send_json(200, {"ok": True, "checkout_mode": "concierge", "tiers": _BILLING_TIERS})
            if path == "/api/auth/session":
                return self._send_json(200, {"pro": False}, cors=False)
            if path == "/api/health":
                return self._send_json(200, {"ok": True, "mode": "local", "db_path": str(resolved_db), "has_data": (output_dir / "radar.json").is_file()})
            if path == "/api/feedback":
                with feedback_lock:
                    engine = FeedbackEngine(feedback_path=fb_path)
                    return self._send_json(200, {"ok": True, "votes": dict(engine.votes), "profile": engine.compute_profile()})
            super().do_GET()

        def do_POST(self) -> None:
            path = urllib.parse.urlsplit(self.path).path
            if path == "/api/feedback":
                if (req_data := self._parse_body_or_400()) is None:
                    return
                pk, vote = str(req_data.get("project_key") or "").strip(), str(req_data.get("vote") or "").strip().lower()
                if not pk or vote not in ("up", "down", "clear"):
                    return self._send_json(400, {"ok": False, "error": "project_key and vote ('up'|'down'|'clear') are required"})
                with feedback_lock:
                    try:
                        raw_tags = req_data.get("tags") if isinstance(req_data.get("tags"), list) else None
                        title, sid, trk, tags = _enrich_vote_meta(resolved_db, pk, str(req_data.get("title") or ""), str(req_data.get("source_id") or ""), str(req_data.get("track") or ""), raw_tags)
                        votes, profile = FeedbackEngine(feedback_path=fb_path).record_vote(pk, vote, reason=str(req_data.get("reason") or ""), title=title, source_id=sid, track=trk, tags=tags)
                        _maybe_reexport(resolved_db, output_dir, feedback_path=fb_path, library_dir=lib_dir)
                        return self._send_json(200, {"ok": True, "votes": votes, "profile": profile})
                    except ValueError as exc:
                        return self._send_json(400, {"ok": False, "error": str(exc)})
                    except Exception as exc:
                        return self._send_json(500, {"ok": False, "error": str(exc)})

            if path == "/api/leads/subscribe":
                if (req_data := self._parse_body_or_400(max_bytes=16_000, prefix="请求格式无效")) is None:
                    return
                try:
                    with RadarStorage(resolved_db) as storage:
                        rec = storage.add_subscriber(str(req_data.get("email") or "").strip(), source=str(req_data.get("source") or "web").strip() or "web")
                except ValueError as exc:
                    return self._send_json(400, {"ok": False, "error": str(exc)})
                msg = "该邮箱已在订阅列表中，每周日将继续为您发送重点动态汇总。" if rec["already_subscribed"] else "订阅登记成功，每周日将为您免费发送重点动态汇总。"
                return self._send_json(200, {"ok": True, "email": rec["email"], "already_subscribed": rec["already_subscribed"], "message": msg})

            if path == "/api/billing/checkout":
                if (req_data := self._parse_body_or_400()) is None:
                    return
                plan = str(req_data.get("plan") or "").strip()
                if plan not in ("pro_annual", "team_enterprise"):
                    return self._send_json(400, {"ok": False, "error": "plan must be 'pro_annual' or 'team_enterprise'"})
                return self._send_json(200, {"ok": True, "mode": "concierge", "order_ref": f"ord_{int(time.time())}_{secrets.token_hex(4)}", "plan": plan, "message": "订单意向已登记，可复制采购编号联系开通或直接输入订阅码激活。"})

            if path == "/api/billing/claim":
                return self._send_json(404, {"ok": False, "error": "Claim session not found"}, cors=False)
            if path != "/api/refresh":
                return self._send_json(404, {"ok": False, "error": "Not found"})
            if not refresh_lock.acquire(blocking=False):
                return self._send_json(409, {"ok": False, "error": "Refresh already in progress"})
            try:
                clen = int(self.headers.get("Content-Length") or 0)
                enrich = False
                if 0 < clen <= 10_000:
                    try:
                        body = json.loads(self.rfile.read(clen).decode("utf-8"))
                        enrich = bool(body.get("enrich_details", False)) if isinstance(body, dict) else False
                    except (ValueError, UnicodeDecodeError):
                        pass
                rep = run_update(config_path=cfg_path, db_path=resolved_db, output_dir=output_dir, enrich_details=enrich, feedback_path=fb_path, library_dir=lib_dir)
                self._send_json(200, {"ok": True, "run_id": rep.run_id, "generated_at": rep.generated_at, "total_projects": rep.total_projects, "new_items_count": rep.new_items_count, "status_changes_count": rep.status_changes_count, "healthy_sources": rep.healthy_sources, "degraded_sources": rep.degraded_sources, "error_sources": rep.error_sources})
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
            finally:
                refresh_lock.release()

    return http.server.ThreadingHTTPServer((host, port), RadarRequestHandler)


def _write_or_print(text: str, output_path: str | Path | None = None) -> None:
    if output_path:
        out_p = Path(output_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(text + "\n", encoding="utf-8")
    print(text)


def _cmd_update(args: argparse.Namespace) -> int:
    source_ids = [x.strip() for val in (args.source or []) for x in val.split(",") if x.strip()] or None
    rep = run_update(config_path=args.config, db_path=args.db, output_dir=args.output_dir, source_ids=source_ids, enrich_details=args.enrich_details, max_workers=args.max_workers, feedback_path=getattr(args, "feedback_path", None), library_dir=getattr(args, "library_dir", None))
    with RadarStorage(args.db) as storage:
        print(_render_update_report(rep, storage.list_projects(only_new_run_id=rep.run_id)))
    total = len(rep.source_reports)
    return 1 if ((total > 0 and rep.error_sources == total) or (args.strict and rep.error_sources > 0)) else 0


def _cmd_status(args: argparse.Namespace) -> int:
    with RadarStorage(args.db) as storage:
        sources, latest_run, stats = storage.list_sources(enabled_only=False), storage.get_latest_run(), storage.get_stats()
    run_lbl = f"最近巡检: Run #{latest_run['id']} ({_format_short_time(latest_run.get('finished_at') or latest_run.get('started_at'))})" if latest_run else "尚未执行巡检"
    print(f"信源健康状态 · {run_lbl} | 正常 {stats['healthy_sources']} · 降级 {stats['degraded_sources']} · 异常 {stats['error_sources']}\n" + _render_sources_table(sources))
    return 0


def _cmd_list(args: argparse.Namespace) -> int:
    flt = {"track": args.track, "relevance": args.relevance, "status": args.status, "source_id": args.source}
    with RadarStorage(args.db) as storage:
        total, items = storage.count_projects(**flt), storage.list_projects(**flt, limit=args.limit)
    print((f"收录动态 (共 {total} 条，展示前 {len(items)} 条):\n" if len(items) < total else f"收录动态 (共 {total} 条):\n") + _render_projects_table(items))
    return 0


def _cmd_new(args: argparse.Namespace) -> int:
    with RadarStorage(args.db) as storage:
        if (rid := storage.get_latest_run_id()) is None:
            print("数据库暂无运行记录，请先执行 `python3 tracker.py update`。")
            return 0
        t_new, t_chg = storage.count_projects(only_new_run_id=rid), storage.count_status_changes(run_id=rid)
        new_items, chgs = storage.list_projects(only_new_run_id=rid, limit=args.limit), storage.get_status_changes(run_id=rid, limit=args.limit)
    n_lbl = f"新增 {t_new} 条（展示前 {len(new_items)} 条）" if len(new_items) < t_new else f"新增 {t_new} 条"
    c_lbl = f"状态变更 {t_chg} 条（展示前 {len(chgs)} 条）" if len(chgs) < t_chg else f"状态变更 {t_chg} 条"
    print(f"最新一轮变动 (Run #{rid}) · {n_lbl} · {c_lbl}")
    if chgs:
        print("\n状态变更:\n" + format_table(["变更时间", "项目键", "状态迁移", "标题"], [[_format_short_time(s["changed_at"]), s["project_key"], f"{s['old_status']} → {s['new_status']}", s["title"]] for s in chgs], max_widths=[16, 20, 20, 48]))
    print("\n新增项目:\n" + _render_projects_table(new_items))
    return 0


def _cmd_search(args: argparse.Namespace) -> int:
    kw = " ".join(args.keyword).strip()
    with RadarStorage(args.db) as storage:
        total, items = storage.count_search_projects(kw), storage.search_projects(kw, limit=args.limit)
    print((f"检索「{kw}」命中 {total} 条（展示前 {len(items)} 条）:\n" if len(items) < total else f"检索「{kw}」命中 {total} 条:\n") + _render_projects_table(items))
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    with RadarStorage(args.db) as storage:
        paths = export_all(storage, args.output_dir, feedback_path=getattr(args, "feedback_path", None), library_dir=getattr(args, "library_dir", None))
        stats = storage.get_stats()
    print(f"已导出 {stats['total_projects']} 个项目 ({stats['total_items']} 条证据) 至 {Path(args.output_dir)}")
    for k, p in paths.items():
        print(f"  - {k}: {p}")
    return 0


def _cmd_export_public(args: argparse.Namespace) -> int:
    paths = export_public_site(args.site_dir, args.out_dir, pro_dir=args.pro_dir)
    print(f"已构建脱敏公网静态站点（前厅公开层，不含后厨与未鉴权 Pro 全量数据）至 {Path(args.out_dir)}")
    for k, p in paths.items():
        print(f"  - {k}: {p}")
    return 0


def _cmd_publish_kv(args: argparse.Namespace) -> int:
    data_dir = args.data_dir
    if args.site_dir:
        export_public_site(args.site_dir, args.out_dir, pro_dir=args.pro_dir)
        data_dir = str(Path(args.out_dir) / "data")
    results = publish_public_to_edge(data_dir, pro_dir=args.pro_dir, include_wire=bool(args.include_wire), endpoint=args.endpoint, token=args.token, timeout=args.timeout)
    print(f"已同步数据至 Cloudflare KV ({args.endpoint})，无需重建静态网页:")
    for r in results:
        print(f"  - {r['file']}: {r['bytes']} bytes (HTTP {r['status']}, updated_at={r['updated_at']})")
    return 0


def _cmd_keygen(args: argparse.Namespace) -> int:
    res = register_pro_access_key(days=args.days, note=args.note or "", endpoint=args.endpoint, token=args.token, timeout=args.timeout)
    print(f"已生成并注册新的 Pro 订阅码（仅显示一次，请妥善保存后发送给订阅者）:\n  订阅码:   {res['key']}\n  有效期至: {res['expires_at']}")
    if res["note"]:
        print(f"  备注:     {res['note']}")
    print(f"  Hash前8位:{res['hash'][:8]}")
    return 0


def _cmd_sync_x(args: argparse.Namespace) -> int:
    res = sync_x_wire(args.output, config_path=args.accounts, per_account_limit=args.per_account, max_total=args.max_total)
    print(f"X 快讯同步完成 (模式={res['mode']}) · 账号 {res['accounts_fetched']}/{res['accounts_configured']} · 收录 {res['items_count']} 条 -> {res['output_path']}")
    if res["errors"]:
        print(f"  部分账号跳过 ({len(res['errors'])}): " + "; ".join(res["errors"][:3]))
    if args.publish_kv and res["items_count"] > 0:
        publish_public_to_edge(Path(args.output).parent, include_wire=True, endpoint=args.endpoint, token=args.token)
        print(f"  已同步 wire.json 至 Cloudflare KV ({args.endpoint})")
    return 0


def _cmd_feedback(args: argparse.Namespace) -> int:
    fb_path = Path(args.feedback_path) if args.feedback_path else DEFAULT_FEEDBACK_PATH
    engine = FeedbackEngine(feedback_path=fb_path)
    action = getattr(args, "fb_action", None)
    if action == "summary" or not action:
        profile = engine.compute_profile()
        for line in profile.get("summary_lines") or []:
            print(line)
        if sw := (profile.get("source_weights") or {}):
            rows = [[sid, str(i["up"]), str(i["down"]), f"{i['down_rate'] * 100:.0f}%", f"{i['weight_delta']:+d}", i["status"]] for sid, i in sorted(sw.items(), key=lambda kv: kv[1]["weight_delta"])]
            print("\n信源反馈统计:\n" + format_table(["信源 ID", "赞", "踩", "差评率", "权重调整", "状态"], rows))
        if pats := (profile.get("downweighted_patterns") or []):
            p_rows = [[p["pattern"], str(p["count"]), f"{p['weight_delta']:+d}", "、".join(p.get("reasons") or []) or "-"] for p in pats[:15]]
            print("\n已提炼负向关键词模式:\n" + format_table(["模式", "命中次数", "权重调整", "原因"], p_rows))
        return 0
    if action == "vote":
        vote_val = "up" if args.up else "down"
        title, sid, trk, tags = _enrich_vote_meta(resolve_db_path(args.db), args.project_key)
        _, profile = engine.record_vote(args.project_key, vote_val, reason=args.reason or "", title=title, source_id=sid, track=trk, tags=tags)
        msg = f"已记录 {'👍' if vote_val == 'up' else '👎'} 反馈: {args.project_key}" + (f" ({args.reason})" if args.reason else "")
    elif action == "clear":
        _, profile = engine.record_vote(args.project_key, "clear")
        msg = f"已清除反馈记录: {args.project_key}"
    elif action == "import":
        if not (src_path := Path(args.json_path)).is_file():
            raise FileNotFoundError(f"Feedback JSON file not found: {src_path}")
        merged, _, profile = engine.import_votes(src_path)
        msg = f"已从 {src_path} 合并 {merged} 条反馈至 {fb_path}"
    else:
        return 0
    _maybe_reexport(args.db, args.output_dir, feedback_path=fb_path, library_dir=args.library_dir)
    print(msg)
    for line in profile.get("summary_lines") or []:
        print(f"  {line}")
    return 0


def _cmd_digest(args: argparse.Namespace) -> int:
    action = getattr(args, "digest_action", None)
    lib_dir = Path(args.library_dir) if args.library_dir else DEFAULT_LIBRARY_DIR
    if action == "list" or not action:
        grouped = list_digests(library_dir=lib_dir)
        lbl = {"weekly": "周报", "monthly": "月报", "special": "专题"}
        rows = [[lbl[p], d["key"], d["date_range"] or "-", str(d["item_count"]), str(d["archived_count"]), d["title"]] for p in ("special", "weekly", "monthly") for d in (grouped.get(p) or [])]
        print(f"本地研报库 ({lib_dir}) · 专题 {len(grouped.get('special') or [])} 篇 · 周报 {len(grouped['weekly'])} 期 · 月报 {len(grouped['monthly'])} 期\n" + format_table(["类型", "期号", "统计周期", "条目", "已归档", "标题"], rows, max_widths=[6, 26, 25, 6, 8, 44]))
        return 0
    if action == "build":
        if args.period == "special":
            sp_key = args.key or "special-draft"
            res = build_special_digest(key=sp_key, title=args.title or f"深度专题 · {sp_key}", force_report=args.force_report, library_dir=lib_dir)
            _maybe_reexport(args.db, args.output_dir, feedback_path=args.feedback_path, library_dir=lib_dir)
            print(f"已创建专题框架: {res['manifest']['title']} ({res['report_path']})")
            return 0
        with RadarStorage(args.db) as storage:
            res = build_digest(storage, period=args.period, key=args.key, limit=args.limit, archive=args.archive, force=args.force, force_report=args.force_report, library_dir=lib_dir, feedback_path=args.feedback_path)
            if args.output_dir:
                export_all(storage, args.output_dir, feedback_path=args.feedback_path, library_dir=lib_dir)
        m = res["manifest"]
        print(f"已生成 {m['title']} ({m['date_range']}) · 收录 {m['item_count']} 条 · 已归档 {m['archived_count']} 条\n  - manifest: {res['manifest_path']}\n  - report:   {res['report_path']} ({'已写入基线' if res['report_written'] else '保留已有精编版'})")
        if ars := res["archive_results"]:
            via = Counter(ar.fetched_via for ar in ars)
            print(f"  - sources:  {', '.join(f'{k}={v}' for k, v in sorted(via.items()))} | 本地 PDF 附件 {sum(len(ar.local_attachments) for ar in ars)} 份")
    return 0


def _cmd_research(args: argparse.Namespace) -> int:
    action = getattr(args, "research_action", None)
    if action == "transcript":
        if args.url:
            urls = [(args.url, "", "")]
        elif args.latest:
            with RadarStorage(args.db) as storage:
                projs = storage.list_projects()
            vids = sorted((p for p in projs if ("youtube.com/watch" in str(p.get("url") or "") or "youtu.be/" in str(p.get("url") or "")) and str(p.get("status") or "") in ("大佬访谈", "真机与系统", "前沿圆桌")), key=lambda x: str(x.get("published_at") or x.get("first_seen") or ""), reverse=True)
            urls = [(str(v["url"]), str(v.get("title") or ""), str(v.get("published_at") or "")) for v in vids[: max(1, int(args.latest))]]
        else:
            raise ValueError("请提供 --url <youtube_url> 或 --latest <N>")
        ok = 0
        for u, ttl, pub in urls:
            res = fetch_youtube_transcript(u, output_dir=args.output_dir, title=ttl, published_at=pub)
            ok += int(bool(res["ok"]))
            print(f"[OK] {res['video_id']} | {res['fetched_via']} ({res['language']}) | {res['chars']} chars -> {res['output_path']}" if res["ok"] else f"[SKIP] {res['video_id']} | {res['error']}")
        return 0 if ok > 0 else 1
    if action == "paper":
        res = extract_arxiv_pdf_sections(args.arxiv, output_dir=args.output_dir)
        print(f"[OK] arXiv:{res['arxiv_id']} | {res['title']} | {res['total_chars']} chars | sections={res['sections']} -> {res['output_path']}" if res["ok"] else f"[SKIP] arXiv:{res['arxiv_id']} | {res['error']}")
        return 0 if res["ok"] else 1
    theses = load_theses(library_dir=getattr(args, "library_dir", None)).get("theses") or []
    if (getattr(args, "dossier_action", None) or "list") == "show":
        target = str(getattr(args, "thesis_id", "") or "").strip()
        if not (found := next((t for t in theses if t["id"] == target or t["slug"] == target), None)):
            raise FileNotFoundError(f"未找到议题: {target}")
        print(json.dumps(found, ensure_ascii=False, indent=2))
        return 0
    rows = [[t["id"], t["category"], t["confidence"], str(len(t["pro_evidence"])), str(len(t["counter_evidence"])), t["title"]] for t in theses]
    print(f"长期路线分歧台账 · 共 {len(theses)} 项核心命题\n" + format_table(["ID", "类别", "置信度", "正方", "反方", "命题"], rows, max_widths=[18, 12, 8, 4, 4, 52]))
    return 0


def _cmd_audit(args: argparse.Namespace) -> int:
    rep = run_self_audit(config_path=args.config, db_path=args.db, feedback_path=args.feedback_path)
    _write_or_print(json.dumps(rep.to_dict(), ensure_ascii=False, indent=2) if args.json else format_audit_markdown(rep), args.output)
    return 1 if (args.strict and rep.count_by_severity("high") > 0) else 0


def _cmd_mcp(args: argparse.Namespace) -> int:
    return run_stdio_mcp_server(data_dir=args.data_dir, library_dir=getattr(args, "library_dir", None))


def _cmd_framework(args: argparse.Namespace) -> int:
    fw = _resolve_framework(Path(args.data_dir), library_dir=args.library_dir)
    sec, diag, chain, q = str(args.section or "overview").strip().lower(), str(args.diagnosis or "").strip(), str(args.chain or "").strip(), str(args.query or "").strip()
    if args.format == "json":
        obj = query_market_ledgers(fw, section=sec, q=q) if sec in ("shipments", "funding", "agi") else query_framework_matrix(fw, diagnosis=diag, chain=chain, q=q)
        text = json.dumps(obj, ensure_ascii=False, indent=2)
    else:
        text = format_framework_markdown(fw, section=sec, diagnosis=diag, chain=chain, q=q).rstrip("\n")
    _write_or_print(text, args.output)
    return 0


def _cmd_compliance(args: argparse.Namespace) -> int:
    tax = _resolve_taxonomy(Path(args.data_dir), db_path=args.db)
    subs = list(dict.fromkeys(p.strip() for raw in (args.subsystems or []) for p in str(raw).split(",") if p.strip()))
    res = evaluate_compliance(tax, morphology=args.morphology, market=args.market, subsystems=subs or None)
    _write_or_print(json.dumps(res, ensure_ascii=False, indent=2) if args.format == "json" else res["markdown"].rstrip("\n"), args.output)
    return 0


def _cmd_pro_key(args: argparse.Namespace) -> int:
    action = getattr(args, "pro_key_action", None)
    if action == "issue":
        raw_key, key_hash = generate_pro_key(prefix=args.prefix)
        now = datetime.now(timezone.utc)
        exp_raw = str(args.expires or "").strip()
        expires_at = (f"{exp_raw}T23:59:59+00:00" if re.match(r"^\d{4}-\d{2}-\d{2}$", exp_raw) else exp_raw) if exp_raw else (now + timedelta(days=max(1, int(args.days)))).isoformat(timespec="seconds")
        payload = {"key": raw_key, "hash": key_hash, "label": (args.label or "").strip(), "active": True, "created_at": now.isoformat(timespec="seconds"), "expires_at": expires_at}
        if getattr(args, "json", False):
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(f"已签发新的本地/边缘 Pro 访问凭证（明文仅显示一次）:\n  订阅码:     {raw_key}\n  SHA-256:    {key_hash}" + (f"\n  标签备注:   {payload['label']}" if payload["label"] else "") + f"\n  有效期至:   {expires_at}")
        return 0
    if action == "hash":
        if not (target_key := (getattr(args, "key", "") or getattr(args, "key_opt", "") or "").strip()):
            raise ValueError("请提供待计算 SHA-256 的订阅码（如: tracker.py pro-key hash rbt_live_...）")
        digest = hash_pro_key(target_key)
        print(json.dumps({"hash": digest}, ensure_ascii=False, indent=2) if getattr(args, "json", False) else digest)
        return 0
    raise ValueError("请指定子命令: `tracker.py pro-key issue` 或 `tracker.py pro-key hash <key>`")


def _cmd_serve(args: argparse.Namespace) -> int:
    server = create_server(host=args.host, port=args.port, site_dir=args.site_dir, db_path=args.db, config_path=args.config, feedback_path=args.feedback_path, library_dir=args.library_dir)
    print(f"具身智能与标准动态雷达已启动: http://{args.host}:{server.server_address[1]}/\n静态目录: {Path(args.site_dir).resolve()}  |  数据库: {resolve_db_path(args.db)}\n按 Ctrl+C 停止服务。")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已安全停止。")
    finally:
        server.server_close()
    return 0


def _add_common(p: argparse.ArgumentParser, *flags: str, suppress_fb: bool = False, suppress_lib: bool = False) -> None:
    specs: dict[str, tuple[str, dict[str, Any]]] = {
        "config": ("--config", {"default": str(DEFAULT_CONFIG_PATH), "help": "信源配置文件路径"}),
        "db": ("--db", {"default": None, "help": "SQLite 数据库路径"}),
        "output_dir": ("--output-dir", {"default": str(DEFAULT_OUTPUT_DIR), "help": "静态 JSON 导出目录"}),
        "data_dir": ("--data-dir", {"default": str(DEFAULT_OUTPUT_DIR), "help": "数据目录（默认 site/data）"}),
        "feedback": ("--feedback-path", {"default": argparse.SUPPRESS if suppress_fb else None, "help": "反馈文件路径"}),
        "library": ("--library-dir", {"default": argparse.SUPPRESS if suppress_lib else None, "help": "研报库根目录"}),
        "limit": ("--limit", {"type": int, "default": 30, "help": "最多显示条数（默认 30）"}),
        "json": ("--json", {"action": "store_true", "help": "以 JSON 格式输出结果"}),
        "strict": ("--strict", {"action": "store_true", "help": "严格模式"}),
        "token": ("--token", {"default": None, "help": "同步令牌"}),
    }
    for f in flags:
        if f == "format_out":
            p.add_argument("--format", choices=["markdown", "json"], default="markdown", help="输出格式（默认 markdown）")
            p.add_argument("--output", default=None, help="可选写入目标文件路径")
        else:
            opt, kw = specs[f]
            p.add_argument(opt, **kw)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tracker.py", description="具身智能与标准动态雷达 CLI (Embodied AI & Standard Radar)")
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    def _sub(parent: Any, name: str, func: Any, help_text: str, *common: str, **kw: bool) -> argparse.ArgumentParser:
        p = parent.add_parser(name, help=help_text)
        if common:
            _add_common(p, *common, **kw)
        p.set_defaults(func=func)
        return p

    p_upd = _sub(sub, "update", _cmd_update, "抓取信源、归并入库并导出静态 JSON", "config", "db", "output_dir", "feedback", "library", "strict")
    p_upd.add_argument("--source", action="append", help="仅抓取指定 source id（可多次传入或逗号分隔）")
    p_upd.add_argument("--enrich-details", action="store_true", help="抓取国标详情页补充起草单位与附件下载链接")
    p_upd.add_argument("--max-workers", type=int, default=4, help="并发抓取线程数（默认 4）")

    _sub(sub, "status", _cmd_status, "查看各信源健康状态与最近巡检结果", "db")
    p_ls = _sub(sub, "list", _cmd_list, "列出已收录项目与动态", "db", "limit")
    p_ls.add_argument("--track", choices=list(TRACKS), default=None, help="按赛道筛选")
    p_ls.add_argument("--relevance", choices=["core", "related"], default=None, help="按相关度筛选")
    p_ls.add_argument("--status", default=None, help="按生命周期阶段筛选")
    p_ls.add_argument("--source", default=None, help="按信源 ID 筛选")

    _sub(sub, "new", _cmd_new, "查看最新一轮新增项目与状态变更", "db", "limit")
    p_srch = _sub(sub, "search", _cmd_search, "按关键词检索标题、编号、归口单位、摘要和标签", "db", "limit")
    p_srch.add_argument("keyword", nargs="+", help="检索关键词")
    _sub(sub, "export", _cmd_export, "从 SQLite 重新导出 site/data/*.json（不发网络请求）", "db", "output_dir", "feedback", "library")

    p_pub = _sub(sub, "export-public", _cmd_export_public, "生成不含后厨信源监控与未鉴权 Pro 全量数据的公网发布目录")
    p_pub.add_argument("--site-dir", default=str(DEFAULT_SITE_DIR), help="源前端目录（默认 site/）")
    p_pub.add_argument("--out-dir", default=str(PROJECT_ROOT / "dist-public"), help="公网发布输出目录（默认 dist-public/）")
    p_pub.add_argument("--pro-dir", default=None, help="可选：独立导出 Pro 鉴权数据目录")

    p_kv = _sub(sub, "publish-kv", _cmd_publish_kv, "将脱敏公网 JSON 与可选 Pro 鉴权数据推送至 Cloudflare KV（免 Pages 重建）", "token")
    p_kv.add_argument("--data-dir", default=str(PROJECT_ROOT / "dist-public" / "data"), help="脱敏公网数据目录")
    p_kv.add_argument("--pro-dir", default=None, help="可选：同步推送 Pro 鉴权快照目录")
    p_kv.add_argument("--include-wire", action="store_true", help="若存在非空 wire.json，一并推送至 KV")
    p_kv.add_argument("--site-dir", default=None, help="可选：先从指定 site/ 重新执行 export-public 再推送")
    p_kv.add_argument("--out-dir", default=str(PROJECT_ROOT / "dist-public"), help="与 --site-dir 配合使用的输出目录")
    p_kv.add_argument("--endpoint", default=DEFAULT_EDGE_SYNC_ENDPOINT, help="边缘写入端点")
    p_kv.add_argument("--timeout", type=int, default=30, help="单文件上传超时秒数（默认 30）")

    p_kg = _sub(sub, "keygen", _cmd_keygen, "生成并向 Cloudflare KV 注册一枚新的 Pro 订阅码 (rbt_live_...)", "token")
    p_kg.add_argument("--days", type=int, default=365, help="有效天数（默认 365）")
    p_kg.add_argument("--note", default="", help="订阅者备注")
    p_kg.add_argument("--endpoint", default=DEFAULT_EDGE_ADMIN_ENDPOINT, help="管理员密钥注册端点")
    p_kg.add_argument("--timeout", type=int, default=20, help="超时秒数（默认 20）")

    p_sx = _sub(sub, "sync-x", _cmd_sync_x, "通过 X_BEARER_TOKEN 或本机 opencli 抓取精选 X 账号快讯至 site/data/wire.json", "token")
    p_sx.add_argument("--accounts", default=str(DEFAULT_X_ACCOUNTS_PATH), help="X 精选账号配置文件")
    p_sx.add_argument("--output", default=str(DEFAULT_OUTPUT_DIR / "wire.json"), help="输出 wire.json 路径")
    p_sx.add_argument("--per-account", type=int, default=4, help="每个账号抓取上限（默认 4）")
    p_sx.add_argument("--max-total", type=int, default=36, help="总快讯条数上限（默认 36）")
    p_sx.add_argument("--publish-kv", action="store_true", help="抓取成功后同步推送 wire.json 至 Cloudflare KV")
    p_sx.add_argument("--endpoint", default=DEFAULT_EDGE_SYNC_ENDPOINT, help="KV 写入端点")

    p_fb = _sub(sub, "feedback", _cmd_feedback, "管理用户 👍/👎 反馈与自适应降权规则", "feedback")
    fb_sub = p_fb.add_subparsers(dest="fb_action", metavar="<action>")
    _sub(fb_sub, "summary", _cmd_feedback, "查看反馈统计、降权信源与提炼的负向模式", "feedback", suppress_fb=True)
    p_fb_vote = _sub(fb_sub, "vote", _cmd_feedback, "对指定 project_key 记录赞/踩反馈", "db", "output_dir", "feedback", "library", suppress_fb=True)
    p_fb_vote.add_argument("project_key", help="项目唯一键")
    vote_grp = p_fb_vote.add_mutually_exclusive_group(required=True)
    vote_grp.add_argument("--up", action="store_true", help="标记为关注（👍）")
    vote_grp.add_argument("--down", action="store_true", help="标记为不相关/降权（👎）")
    p_fb_vote.add_argument("--reason", default="", help="差评原因")
    _sub(fb_sub, "import", _cmd_feedback, "合并从静态页面导出的 feedback.json 并重新导出数据", "db", "output_dir", "feedback", "library", suppress_fb=True).add_argument("json_path", help="待导入的 feedback.json 文件路径")
    _sub(fb_sub, "clear", _cmd_feedback, "清除指定 project_key 的反馈记录", "db", "output_dir", "feedback", "library", suppress_fb=True).add_argument("project_key", help="项目唯一键")

    p_dig = _sub(sub, "digest", _cmd_digest, "构建与管理周报/月报精选清单及 AI 全文归档库", "library")
    dig_sub = p_dig.add_subparsers(dest="digest_action", metavar="<action>")
    p_dig_b = _sub(dig_sub, "build", _cmd_digest, "筛选本期精选条目、生成 manifest 与基线 REPORT.md", "db", "output_dir", "feedback", "library", suppress_lib=True)
    p_dig_b.add_argument("--period", choices=["weekly", "monthly", "special"], required=True, help="周期类型")
    p_dig_b.add_argument("--key", default=None, help="期号")
    p_dig_b.add_argument("--title", default=None, help="专题标题")
    p_dig_b.add_argument("--limit", type=int, default=None, help="精选条目数量上限")
    p_dig_b.add_argument("--archive", action="store_true", help="拉取每条原文全文至 sources/")
    p_dig_b.add_argument("--force", action="store_true", help="强制重新抓取已归档的原文文件")
    p_dig_b.add_argument("--force-report", action="store_true", help="强制覆盖已有 REPORT.md")
    _sub(dig_sub, "list", _cmd_digest, "列出 library/ 中所有已生成的专题、周报与月报", "library", suppress_lib=True)

    p_res = _sub(sub, "research", _cmd_research, "深度研究原料抓取与长期路线分歧台账管理")
    res_sub = p_res.add_subparsers(dest="research_action", metavar="<action>")
    p_res_tr = _sub(res_sub, "transcript", _cmd_research, "提取 YouTube 访谈字幕", "db")
    p_res_tr.add_argument("--url", default=None, help="单个 YouTube 视频 URL 或 11 位 ID")
    p_res_tr.add_argument("--latest", type=int, default=None, help="从数据库自动提取最近 N 条精选访谈/视频")
    p_res_tr.add_argument("--output-dir", default=None, help="自定义字幕输出目录")
    p_res_pp = _sub(res_sub, "paper", _cmd_research, "下载并解析 arXiv PDF 关键章节")
    p_res_pp.add_argument("--arxiv", required=True, help="arXiv URL 或编号")
    p_res_pp.add_argument("--output-dir", default=None, help="自定义论文解析输出目录")
    p_res_dos = _sub(res_sub, "dossier", _cmd_research, "查看长期路线分歧台账", "library")
    p_res_dos.add_argument("dossier_action", nargs="?", choices=["list", "show"], default="list")
    p_res_dos.add_argument("thesis_id", nargs="?", default="")

    p_aud = _sub(sub, "audit", _cmd_audit, "执行自进化健康审计", "config", "db", "feedback", "json", "strict")
    p_aud.add_argument("--output", default=None, help="将审计报告写入指定文件路径")

    _sub(sub, "mcp", _cmd_mcp, "启动纯标准库 stdio MCP Server", "data_dir", "library")

    p_fw = _sub(sub, "framework", _cmd_framework, "行业判断、细分方向评估表与整机出货/投融资核实台账查询", "data_dir", "library", "format_out")
    p_fw.add_argument("--section", choices=["overview", "matrix", "chains", "cases", "shipments", "funding", "agi", "policy"], default="overview", help="查看分区")
    p_fw.add_argument("--diagnosis", default="", help="按状态筛选")
    p_fw.add_argument("--chain", choices=["", *VALID_CHAIN_IDS], default="", help="按分析维度筛选")
    p_fw.add_argument("--query", "-q", default="", help="关键词筛选")

    p_cmp = _sub(sub, "compliance", _cmd_compliance, "按本体构型、目标市场与子系统生成具身智能产品合规对标底稿", "data_dir", "db", "format_out")
    p_cmp.add_argument("--morphology", choices=[m["id"] for m in COMPLIANCE_MORPHOLOGIES], default="biped_humanoid", help="机器人本体构型")
    p_cmp.add_argument("--market", choices=[m["id"] for m in COMPLIANCE_MARKETS], default="cn", help="目标市场")
    p_cmp.add_argument("--subsystems", action="append", default=None, help="核查子系统 ID：" + ",".join(s["id"] for s in COMPLIANCE_SUBSYSTEMS))

    p_pk = _sub(sub, "pro-key", _cmd_pro_key, "离线签发或计算 Pro 订阅访问凭证 SHA-256 摘要")
    pk_sub = p_pk.add_subparsers(dest="pro_key_action", metavar="<issue|hash>")
    p_pk_is = _sub(pk_sub, "issue", _cmd_pro_key, "签发新的 rbt_live_ 订阅码及对应 KV SHA-256 记录", "json")
    p_pk_is.add_argument("--label", default="", help="订阅席位或客户备注标签")
    p_pk_is.add_argument("--expires", default=None, help="指定到期时间")
    p_pk_is.add_argument("--days", type=int, default=365, help="有效天数（默认 365）")
    p_pk_is.add_argument("--prefix", default="rbt_live_", help="密钥前缀")
    p_pk_ha = _sub(pk_sub, "hash", _cmd_pro_key, "计算指定订阅码的 SHA-256 十六进制摘要", "json")
    p_pk_ha.add_argument("key", nargs="?", default="", help="待哈希的明文订阅码")
    p_pk_ha.add_argument("--key", dest="key_opt", default="", help="待哈希的明文订阅码")

    p_srv = _sub(sub, "serve", _cmd_serve, "启动本地 Web 服务与 /api/v1/*, /api/billing/*, /llms.txt, /feed.xml 接口", "db", "config", "feedback", "library")
    p_srv.add_argument("--host", default="127.0.0.1", help="监听地址")
    p_srv.add_argument("--port", type=int, default=8765, help="监听端口")
    p_srv.add_argument("--site-dir", default=str(DEFAULT_SITE_DIR), help="前端静态目录")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    if not getattr(args, "command", None):
        parser.print_help()
        return 0
    try:
        return int(args.func(args))
    except FileNotFoundError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"参数错误: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

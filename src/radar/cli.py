"""Rich stdlib-only terminal CLI and local HTTP server for Embodied AI & Standard Radar."""

from __future__ import annotations

import argparse
import http.server
import json
import os
import re
import secrets
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Sequence

from .auditor import format_audit_markdown, run_self_audit
from .digest import DEFAULT_LIBRARY_DIR, build_digest, build_special_digest, list_digests
from .exporter import (
    DEFAULT_EDGE_ADMIN_ENDPOINT,
    DEFAULT_EDGE_SYNC_ENDPOINT,
    _build_standards_analytics,
    _collect_open_deadlines,
    _read_json_optional,
    _redact_items_for_public_artifacts,
    _sanitize_digest_for_public_artifact,
    build_atom_feed_xml,
    build_llms_full_txt_content,
    build_llms_txt_content,
    build_openapi_spec,
    enrich_item_presentation,
    export_all,
    export_public_site,
    publish_public_to_edge,
    register_pro_access_key,
)
from .feedback import DEFAULT_FEEDBACK_PATH, FeedbackEngine
from .framework import (
    VALID_CHAIN_IDS,
    build_framework_payload,
    format_framework_markdown,
    query_framework_matrix,
    query_market_ledgers,
)
from .mcp_server import run_stdio_mcp_server
from .models import TRACKS, UpdateReport, now_iso
from .pipeline import DEFAULT_CONFIG_PATH, DEFAULT_OUTPUT_DIR, PROJECT_ROOT, run_update
from .research import (
    extract_arxiv_pdf_sections,
    fetch_youtube_transcript,
    load_theses,
)
from .storage import RadarStorage, resolve_db_path
from .taxonomy import (
    COMPLIANCE_MARKETS,
    COMPLIANCE_MORPHOLOGIES,
    COMPLIANCE_SUBSYSTEMS,
    build_taxonomy_payload,
    evaluate_compliance,
    generate_pro_key,
    hash_pro_key,
)
from .x_sync import DEFAULT_X_ACCOUNTS_PATH, sync_x_wire

DEFAULT_SITE_DIR = PROJECT_ROOT / "site"

TRACK_LABELS: dict[str, str] = {
    "committee": "标委会",
    "standard": "标准",
    "policy": "政策",
    "industry": "产业资本",
    "tech": "前沿技术",
}

STATUS_LABELS: dict[str, str] = {
    "ok": "正常",
    "degraded": "降级",
    "error": "异常",
    "pending": "待检",
}


# ---------------------------------------------------------------------------
# Terminal table formatting with accurate CJK display-width calculation
# ---------------------------------------------------------------------------


def display_width(text: str) -> int:
    width = 0
    for ch in text:
        if unicodedata.combining(ch):
            continue
        eaw = unicodedata.east_asian_width(ch)
        width += 2 if eaw in ("W", "F") else 1
    return width


def truncate_display(text: str, max_width: int) -> str:
    if max_width <= 0:
        return ""
    if display_width(text) <= max_width:
        return text
    if max_width == 1:
        return "…"
    out: list[str] = []
    curr = 0
    limit = max_width - 1
    for ch in text:
        w = 0 if unicodedata.combining(ch) else (2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1)
        if curr + w > limit:
            break
        out.append(ch)
        curr += w
    return "".join(out) + "…"


def pad_display(text: str, width: int, align: str = "left") -> str:
    trimmed = truncate_display(text, width)
    pad = max(0, width - display_width(trimmed))
    if align == "right":
        return (" " * pad) + trimmed
    if align == "center":
        left = pad // 2
        return (" " * left) + trimmed + (" " * (pad - left))
    return trimmed + (" " * pad)


def format_table(
    headers: Sequence[str],
    rows: Sequence[Sequence[Any]],
    *,
    max_widths: Sequence[int | None] | None = None,
    alignments: Sequence[str] | None = None,
) -> str:
    """Render a clean Unicode hairline box-drawing table."""
    num_cols = len(headers)
    str_rows = [[str(cell if cell is not None else "-") for cell in row] for row in rows]
    col_widths: list[int] = []
    for idx in range(num_cols):
        w = display_width(headers[idx])
        for row in str_rows:
            cell = row[idx] if idx < len(row) else ""
            w = max(w, display_width(cell))
        cap = max_widths[idx] if max_widths and idx < len(max_widths) else None
        if cap is not None:
            w = min(w, cap)
        col_widths.append(max(w, 2))

    aligns = list(alignments) if alignments else ["left"] * num_cols

    def border(left: str, mid: str, right: str) -> str:
        return left + mid.join("─" * (w + 2) for w in col_widths) + right

    def render_row(cells: Sequence[str]) -> str:
        parts = [
            " " + pad_display(cells[i] if i < len(cells) else "", col_widths[i], aligns[i]) + " "
            for i in range(num_cols)
        ]
        return "│" + "│".join(parts) + "│"

    lines = [
        border("┌", "┬", "┐"),
        render_row(list(headers)),
        border("├", "┼", "┤"),
    ]
    if str_rows:
        for row in str_rows:
            lines.append(render_row(row))
    else:
        empty_row = ["(无记录)"] + [""] * (num_cols - 1)
        lines.append(render_row(empty_row))
    lines.append(border("└", "┴", "┘"))
    return "\n".join(lines)


def _format_short_time(iso_str: str | None) -> str:
    if not iso_str:
        return "-"
    s = str(iso_str)
    if len(s) >= 16 and "T" in s:
        return s[:16].replace("T", " ")
    return s[:16]


def _render_projects_table(items: list[dict[str, Any]]) -> str:
    headers = ["日期", "分类/层级", "编号", "状态", "标题", "来源"]
    rows = []
    for it in items:
        date_str = it.get("published_at") or str(it.get("first_seen") or "")[:10] or "-"
        track_lbl = TRACK_LABELS.get(str(it.get("track") or ""), str(it.get("track") or "-"))
        level_lbl = str(it.get("level") or "").strip()
        cat = f"{track_lbl}/{level_lbl}" if level_lbl else track_lbl
        code = it.get("std_code") or it.get("plan_code") or "-"
        status = it.get("status") or "-"
        prefix = "[NEW] " if it.get("is_new") else ""
        rel_mark = "★ " if it.get("relevance") == "core" else ""
        title = f"{prefix}{rel_mark}{it.get('title') or ''}"
        rows.append([date_str, cat, code, status, title, it.get("source_name") or "-"])
    return format_table(
        headers,
        rows,
        max_widths=[10, 14, 20, 10, 48, 22],
        alignments=["left", "left", "left", "left", "left", "left"],
    )


def _render_sources_table(sources: list[dict[str, Any]]) -> str:
    headers = ["信源", "赛道", "状态", "HTTP", "耗时", "抓取/保留", "连败", "最近成功", "错误"]
    rows = []
    for s in sources:
        st = STATUS_LABELS.get(str(s.get("status") or ""), str(s.get("status") or "-"))
        http_code = str(s["http_status"]) if s.get("http_status") is not None else "-"
        latency = f"{s.get('latency_ms', 0)}ms"
        counts = f"{s.get('fetched_count', 0)}/{s.get('kept_count', 0)}"
        fails = str(s.get("consecutive_failures", 0))
        last_ok = _format_short_time(s.get("last_success"))
        err = s.get("error") or "-"
        rows.append(
            [
                f"{s.get('name')} ({s.get('id')})",
                TRACK_LABELS.get(str(s.get("track") or ""), str(s.get("track") or "-")),
                st,
                http_code,
                latency,
                counts,
                fails,
                last_ok,
                err,
            ]
        )
    return format_table(
        headers,
        rows,
        max_widths=[30, 8, 6, 5, 8, 9, 4, 16, 28],
        alignments=["left", "left", "center", "right", "right", "right", "right", "left", "left"],
    )


def _render_update_report(report: UpdateReport, new_items: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    lines.append(
        f"具身智能与标准动态雷达 · 巡检完成 (Run #{report.run_id} | {report.generated_at})"
    )
    lines.append(
        f"信源状态: 正常 {report.healthy_sources} · 降级 {report.degraded_sources} · 异常 {report.error_sources}  |  "
        f"项目总量: {report.total_projects} (证据条目 {report.total_items})  |  "
        f"新增: {report.new_items_count}  |  状态变更: {report.status_changes_count}"
    )
    if report.output_dir:
        lines.append(f"静态数据已导出至: {report.output_dir}")
    lines.append("")

    headers = ["信源", "赛道", "状态", "HTTP", "耗时", "抓/留/新", "连败", "诊断"]
    rows = []
    for r in report.source_reports:
        st = STATUS_LABELS.get(r.status, r.status)
        http_code = str(r.http_status) if r.http_status is not None else "-"
        rows.append(
            [
                f"{r.source_name} ({r.source_id})",
                TRACK_LABELS.get(r.track, r.track),
                st,
                http_code,
                f"{r.latency_ms}ms",
                f"{r.fetched_count}/{r.kept_count}/{r.new_count}",
                str(r.consecutive_failures),
                r.error or "OK",
            ]
        )
    lines.append(
        format_table(
            headers,
            rows,
            max_widths=[32, 8, 6, 5, 8, 11, 4, 30],
            alignments=["left", "left", "center", "right", "right", "right", "right", "left"],
        )
    )

    if report.status_changes:
        lines.append("")
        lines.append(f"状态变更 ({len(report.status_changes)}):")
        sc_rows = [
            [sc.project_key, f"{sc.old_status} → {sc.new_status}", sc.title]
            for sc in report.status_changes[:15]
        ]
        lines.append(format_table(["项目键", "状态变化", "标题"], sc_rows, max_widths=[22, 22, 52]))

    if new_items:
        lines.append("")
        shown = new_items[:15]
        lines.append(f"本次新增项目 (显示前 {len(shown)}/{len(new_items)} 条):")
        lines.append(_render_projects_table(shown))

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Local HTTP Server (/api/health, POST /api/refresh, static site/)
# ---------------------------------------------------------------------------


def create_server(
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    site_dir: str | Path = DEFAULT_SITE_DIR,
    db_path: str | Path | None = None,
    config_path: str | Path | None = None,
    feedback_path: str | Path | None = None,
    library_dir: str | Path | None = None,
) -> http.server.ThreadingHTTPServer:
    site_root = Path(site_dir).resolve()
    output_dir = site_root / "data"
    resolved_db = resolve_db_path(db_path)
    cfg_path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    fb_path = Path(feedback_path) if feedback_path else DEFAULT_FEEDBACK_PATH
    lib_dir = Path(library_dir) if library_dir else DEFAULT_LIBRARY_DIR
    refresh_lock = threading.Lock()
    feedback_lock = threading.Lock()
    font_cache_dir = resolved_db.parent / "font-cache"
    font_re = re.compile(r"^/fonts/s/(notoserifsc|inter|newsreader|ibmplexmono)/(v[0-9]+)/([A-Za-z0-9._-]+\.woff2)$")
    thumb_cache_dir = resolved_db.parent / "thumb-cache"
    thumb_re = re.compile(r"^/thumb/([A-Za-z0-9_-]{11})\.jpg$")
    thumb_mem_cache: dict[str, bytes] = {}

    billing_tiers: list[dict[str, Any]] = [
        {
            "id": "free",
            "name": "免费开放版",
            "price_cny": 0,
            "price_usd": 0,
            "billing_period": "forever",
            "price_label": "¥0 / 永久",
            "seats": 1,
            "features": [
                "全站实时动态、每小时增量简报、我的盯防与截止日历提醒 (.ics)",
                "行业判断、整机出货核实台账与一二级市场投融资记录",
                "政策与标准全库免费开放（全部起草单位、历次节点、50子门类与合规自检）",
                "封面公开专题、最新一期周报与开放数据接口（JSON / Atom / OpenAPI）",
            ],
        },
        {
            "id": "pro_annual",
            "name": "深度研报个人订阅",
            "price_cny": 299,
            "price_usd": 45,
            "billing_period": "year",
            "price_label": "¥299 / 年",
            "seats": 1,
            "features": [
                "解锁全部月度深度复盘与付费专题研报完整正文",
                "解锁全部往期历史周报归档与长周期对比表格",
                "全站动态、出货融资台账与政策标准全库均已免费开放，本订阅仅针对深度研报专栏",
                "个人订阅码支持多端浏览器同时激活阅读",
            ],
        },
        {
            "id": "team_enterprise",
            "name": "深度研报团队版",
            "price_cny": 2999,
            "price_usd": 429,
            "billing_period": "year",
            "price_label": "¥2,999 / 年",
            "seats": 10,
            "features": [
                "包含深度研报个人订阅全部月度复盘、付费专题与历史周报全文",
                "10 个团队共享阅读席位与企业增值税发票支持",
                "Bearer API / 本地 10-Tool MCP Server 团队调用授权（含 /api/v1/pro/digests）",
                "每周重点汇总与重点标准征求意见截止提醒",
            ],
        },
    ]

    def _load_local_bundle() -> dict[str, Any]:
        meta_doc = _read_json_optional(output_dir / "meta.json")
        radar_doc = _read_json_optional(output_dir / "radar.json")
        dig_doc = _read_json_optional(output_dir / "digests.json")
        boot_doc = _read_json_optional(output_dir / "bootstrap.json")
        theses_doc = _read_json_optional(output_dir / "theses.json")
        tax_doc = _read_json_optional(output_dir / "taxonomy.json")
        fw_doc = _read_json_optional(output_dir / "framework.json")

        raw_items = [it for it in (radar_doc.get("items") or []) if isinstance(it, dict)]
        if not raw_items and resolved_db.is_file():
            with RadarStorage(resolved_db) as storage:
                raw_items = [enrich_item_presentation(it) for it in storage.list_projects()]

        ts = str(meta_doc.get("generated_at") or radar_doc.get("generated_at") or now_iso())
        pub_items = _redact_items_for_public_artifacts(raw_items)

        raw_theses: list[dict[str, Any]] = []
        updated_at = ts[:10]
        if isinstance(theses_doc.get("theses"), list) and theses_doc["theses"]:
            raw_theses = [t for t in theses_doc["theses"] if isinstance(t, dict)]
            updated_at = str(theses_doc.get("updated_at") or updated_at)
        elif isinstance(dig_doc.get("theses"), list) and dig_doc["theses"]:
            raw_theses = [t for t in dig_doc["theses"] if isinstance(t, dict)]
        else:
            lib_theses = load_theses(library_dir=lib_dir)
            raw_theses = [t for t in (lib_theses.get("theses") or []) if isinstance(t, dict)]
            updated_at = str(lib_theses.get("updated_at") or updated_at)

        if tax_doc.get("pillars") and tax_doc.get("compliance_profiles"):
            taxonomy = tax_doc
        else:
            taxonomy = build_taxonomy_payload(pub_items, ts, public_safe=True)

        if fw_doc.get("chains") and fw_doc.get("market_ledgers"):
            framework = fw_doc
        else:
            framework = build_framework_payload(pub_items, library_dir=lib_dir, generated_at=ts)

        if dig_doc:
            raw_sp = [e for e in (dig_doc.get("special") or []) if isinstance(e, dict)]
            raw_wk = [e for e in (dig_doc.get("weekly") or []) if isinstance(e, dict)]
            raw_mo = [e for e in (dig_doc.get("monthly") or []) if isinstance(e, dict)]
        else:
            grouped = list_digests(library_dir=lib_dir)
            raw_sp = [e for e in (grouped.get("special") or []) if isinstance(e, dict)]
            raw_wk = [e for e in (grouped.get("weekly") or []) if isinstance(e, dict)]
            raw_mo = [e for e in (grouped.get("monthly") or []) if isinstance(e, dict)]

        any_sp_free = any(bool(e.get("free_full")) for e in raw_sp)
        pub_sp = [
            _sanitize_digest_for_public_artifact(
                e, full_text=(bool(e.get("free_full")) if any_sp_free else idx == 0)
            )
            for idx, e in enumerate(raw_sp)
        ]
        pub_wk = [
            _sanitize_digest_for_public_artifact(e, full_text=(idx == 0))
            for idx, e in enumerate(raw_wk)
        ]
        pub_mo = [_sanitize_digest_for_public_artifact(e, full_text=False) for e in raw_mo]

        return {
            "ts": ts,
            "raw_items": raw_items,
            "pub_items": pub_items,
            "theses": raw_theses,
            "theses_updated_at": updated_at,
            "taxonomy": taxonomy,
            "framework": framework,
            "boot": boot_doc,
            "pub_special": pub_sp,
            "pub_weekly": pub_wk,
            "pub_monthly": pub_mo,
            "raw_special": raw_sp,
            "raw_weekly": raw_wk,
            "raw_monthly": raw_mo,
        }

    def _is_local_pro_authorized(auth_header: str) -> bool:
        if not auth_header or not auth_header.startswith("Bearer "):
            return False
        provided = auth_header[7:].strip()
        if not provided:
            return False
        allowed_env = os.environ.get("RADAR_LOCAL_PRO_KEYS", "").strip()
        if not allowed_env:
            return False
        provided_hash = hash_pro_key(provided)
        for cand in (x.strip() for x in allowed_env.split(",") if x.strip()):
            if cand == provided or cand.lower() == provided_hash:
                return True
        return False

    class RadarRequestHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, directory=str(site_root), **kwargs)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            # Keep terminal output quiet unless RADAR_HTTP_LOG=1
            if os.environ.get("RADAR_HTTP_LOG") == "1":
                super().log_message(format, *args)

        def end_headers(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            if parsed.path.startswith("/data/") or parsed.path.startswith("/api/"):
                self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def _send_bytes(
            self,
            status_code: int,
            encoded: bytes,
            content_type: str,
            *,
            cors: bool = True,
        ) -> None:
            self.send_response(status_code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(encoded)))
            if cors:
                self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(encoded)

        def _send_json(self, status_code: int, payload: dict[str, Any], *, cors: bool = True) -> None:
            encoded = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
            self._send_bytes(status_code, encoded, "application/json; charset=utf-8", cors=cors)

        def _read_json_body(self, max_bytes: int = 200_000) -> dict[str, Any]:
            content_len = int(self.headers.get("Content-Length") or 0)
            if content_len <= 0:
                return {}
            if content_len > max_bytes:
                raise ValueError("Request body too large")
            raw_body = self.rfile.read(content_len)
            data = json.loads(raw_body.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("JSON body must be an object")
            return data

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, HEAD, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Max-Age", "86400")
            self.end_headers()

        def do_HEAD(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            if (
                parsed.path.startswith("/api/")
                or parsed.path.startswith("/thumb/")
                or parsed.path in ("/llms.txt", "/llms-full.txt", "/feed.xml", "/openapi.json")
                or (parsed.path == "/data/theses.json" and not (output_dir / "theses.json").is_file())
                or (parsed.path == "/data/taxonomy.json" and not (output_dir / "taxonomy.json").is_file())
                or (parsed.path == "/data/framework.json" and not (output_dir / "framework.json").is_file())
                or (parsed.path == "/data/standards.json" and not (output_dir / "standards.json").is_file())
            ):
                self.do_GET()
                return
            super().do_HEAD()

        def do_GET(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            query_params = urllib.parse.parse_qs(parsed.query, keep_blank_values=False)
            thumb_match = thumb_re.match(parsed.path)
            if thumb_match:
                vid = thumb_match.group(1)
                want_max = (query_params.get("q") or [""])[0] == "max"
                cache_key = f"{vid}_{'max' if want_max else 'mq'}.jpg"
                cache_file = thumb_cache_dir / cache_key
                img_bytes: bytes | None = thumb_mem_cache.get(cache_key)
                if img_bytes is None and cache_file.is_file():
                    try:
                        img_bytes = cache_file.read_bytes()
                        if img_bytes and len(thumb_mem_cache) < 256:
                            thumb_mem_cache[cache_key] = img_bytes
                    except OSError:
                        img_bytes = None
                if img_bytes is None:
                    candidates = (
                        [
                            f"https://robotics.elizen.me/thumb/{vid}.jpg?q=max",
                            f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg",
                            f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                        ]
                        if want_max
                        else [
                            f"https://robotics.elizen.me/thumb/{vid}.jpg",
                            f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
                            f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                        ]
                    )
                    for target_url in candidates:
                        req = urllib.request.Request(target_url, headers={"User-Agent": "Mozilla/5.0"})
                        try:
                            with urllib.request.urlopen(req, timeout=4) as resp:
                                if resp.status == 200:
                                    raw = resp.read()
                                    if raw:
                                        img_bytes = raw
                                        if len(thumb_mem_cache) >= 256:
                                            thumb_mem_cache.clear()
                                        thumb_mem_cache[cache_key] = raw
                                        try:
                                            thumb_cache_dir.mkdir(parents=True, exist_ok=True)
                                            tmp_f = cache_file.with_suffix(".tmp")
                                            tmp_f.write_bytes(raw)
                                            tmp_f.replace(cache_file)
                                        except OSError:
                                            pass
                                        break
                        except (urllib.error.URLError, OSError, TimeoutError):
                            continue
                if not img_bytes:
                    self.send_response(404)
                    self.send_header("Cache-Control", "public, max-age=300")
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(img_bytes)))
                self.send_header("Cache-Control", "public, max-age=2592000, immutable")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(img_bytes)
                return
            if parsed.path.startswith("/thumb/"):
                self.send_response(404)
                self.end_headers()
                return

            font_match = font_re.match(parsed.path)
            if font_match:
                family, ver, fname = font_match.groups()
                cache_file = font_cache_dir / f"{family}_{ver}_{fname}"
                data: bytes | None = None
                if cache_file.is_file():
                    data = cache_file.read_bytes()
                else:
                    upstream_url = f"https://fonts.gstatic.com{parsed.path[len('/fonts'):]}"
                    req = urllib.request.Request(upstream_url, headers={"User-Agent": "Mozilla/5.0"})
                    try:
                        with urllib.request.urlopen(req, timeout=8) as resp:
                            if resp.status == 200:
                                raw = resp.read()
                                if raw:
                                    font_cache_dir.mkdir(parents=True, exist_ok=True)
                                    tmp_file = cache_file.with_suffix(".tmp")
                                    tmp_file.write_bytes(raw)
                                    tmp_file.replace(cache_file)
                                    data = raw
                    except (urllib.error.URLError, OSError, TimeoutError):
                        data = None
                if data is None:
                    self.send_response(404)
                    self.send_header("Cache-Control", "public, max-age=300")
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "font/woff2")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "public, max-age=31536000, immutable")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(data)
                return
            if parsed.path.startswith("/fonts/"):
                self.send_response(404)
                self.end_headers()
                return

            # AI-Native & Syndication root files (serve static file if pre-built, else generate live)
            if parsed.path == "/llms.txt":
                f_path = site_root / "llms.txt"
                if f_path.is_file():
                    raw = f_path.read_bytes()
                else:
                    b = _load_local_bundle()
                    raw = build_llms_txt_content(
                        generated_at=b["ts"],
                        public_items=b["pub_items"],
                        taxonomy=b["taxonomy"],
                        theses=b["theses"],
                        public_special=b["pub_special"],
                        public_weekly=b["pub_weekly"],
                        framework=b["framework"],
                    ).encode("utf-8")
                self._send_bytes(200, raw, "text/plain; charset=utf-8")
                return

            if parsed.path == "/llms-full.txt":
                f_path = site_root / "llms-full.txt"
                if f_path.is_file():
                    raw = f_path.read_bytes()
                else:
                    b = _load_local_bundle()
                    raw = build_llms_full_txt_content(
                        generated_at=b["ts"],
                        public_items=b["pub_items"],
                        taxonomy=b["taxonomy"],
                        theses=b["theses"],
                        public_special=b["pub_special"],
                        public_weekly=b["pub_weekly"],
                        framework=b["framework"],
                    ).encode("utf-8")
                self._send_bytes(200, raw, "text/plain; charset=utf-8")
                return

            if parsed.path == "/feed.xml":
                f_path = site_root / "feed.xml"
                if f_path.is_file():
                    raw = f_path.read_bytes()
                else:
                    b = _load_local_bundle()
                    raw = build_atom_feed_xml(
                        generated_at=b["ts"],
                        public_items=b["pub_items"],
                        public_special=b["pub_special"],
                        public_weekly=b["pub_weekly"],
                    ).encode("utf-8")
                self._send_bytes(200, raw, "application/atom+xml; charset=utf-8")
                return

            if parsed.path == "/openapi.json":
                f_path = site_root / "openapi.json"
                if f_path.is_file():
                    raw = f_path.read_bytes()
                    self._send_bytes(200, raw, "application/json; charset=utf-8")
                else:
                    self._send_json(200, build_openapi_spec())
                return

            # Dynamic fallback for /data/theses.json and /data/taxonomy.json if not yet exported
            if parsed.path == "/data/theses.json" and not (output_dir / "theses.json").is_file():
                b = _load_local_bundle()
                self._send_json(
                    200,
                    {
                        "version": 1,
                        "generated_at": b["ts"],
                        "updated_at": b["theses_updated_at"],
                        "count": len(b["theses"]),
                        "theses": b["theses"],
                    },
                )
                return

            if parsed.path == "/data/taxonomy.json" and not (output_dir / "taxonomy.json").is_file():
                b = _load_local_bundle()
                self._send_json(200, b["taxonomy"])
                return

            if parsed.path == "/data/framework.json" and not (output_dir / "framework.json").is_file():
                b = _load_local_bundle()
                self._send_json(200, b["framework"])
                return

            if parsed.path == "/data/standards.json" and not (output_dir / "standards.json").is_file():
                b = _load_local_bundle()
                analytics = _build_standards_analytics(b["pub_items"], b["ts"])
                self._send_json(
                    200,
                    {
                        "generated_at": b["ts"],
                        "total": len(analytics["standards"]),
                        "stage_counts": analytics["stage_counts"],
                        "open_deadlines_count": len(analytics["deadlines"]),
                        "level_breakdown": analytics["level_breakdown"],
                        "deadlines": analytics["deadlines"],
                        "top_orgs": analytics["top_orgs"],
                        "top_committees": analytics["top_committees"],
                        "items": analytics["standards"],
                    },
                )
                return

            if parsed.path == "/api/v1/standards":
                b = _load_local_bundle()
                analytics = _build_standards_analytics(b["pub_items"], b["ts"])
                stage_q = (query_params.get("stage") or query_params.get("status") or [""])[0].strip()
                org_q = (query_params.get("org") or [""])[0].strip().lower()
                kw_q = (query_params.get("q") or query_params.get("query") or [""])[0].strip().lower()
                filtered_stds = []
                for it in analytics["standards"]:
                    if stage_q and stage_q.lower() != "all" and stage_q != "全部":
                        if stage_q not in str(it.get("status") or ""):
                            continue
                    if org_q:
                        org_hay = f"{it.get('org') or ''} {' '.join(str(x) for x in (it.get('drafting_orgs') or []))}".lower()
                        if org_q not in org_hay:
                            continue
                    if kw_q:
                        kw_hay = (
                            f"{it.get('title') or ''} {it.get('std_code') or ''} "
                            f"{it.get('plan_code') or ''} {it.get('org') or ''} {it.get('summary') or ''}"
                        ).lower()
                        if kw_q not in kw_hay:
                            continue
                    filtered_stds.append(it)
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "generated_at": b["ts"],
                        "total": len(analytics["standards"]),
                        "count": len(filtered_stds),
                        "stage_counts": analytics["stage_counts"],
                        "open_deadlines_count": len(analytics["deadlines"]),
                        "level_breakdown": analytics["level_breakdown"],
                        "deadlines": analytics["deadlines"],
                        "top_orgs": analytics["top_orgs"],
                        "top_committees": analytics["top_committees"],
                        "items": filtered_stds,
                    },
                )
                return

            # Live REST API v1 (parity with Cloudflare Worker edge routes)
            if parsed.path == "/api/v1/framework":
                b = _load_local_bundle()
                diag_q = (query_params.get("diagnosis") or [""])[0].strip()
                chain_q = (query_params.get("chain") or [""])[0].strip()
                kw_q = (query_params.get("q") or query_params.get("query") or [""])[0].strip()
                try:
                    res = query_framework_matrix(b["framework"], diagnosis=diag_q, chain=chain_q, q=kw_q)
                except ValueError as exc:
                    self._send_json(400, {"ok": False, "error": str(exc)})
                    return
                self._send_json(200, res)
                return

            if parsed.path == "/api/v1/market":
                b = _load_local_bundle()
                sec_q = (query_params.get("section") or ["all"])[0].strip().lower()
                kw_q = (query_params.get("q") or query_params.get("query") or [""])[0].strip()
                try:
                    res = query_market_ledgers(b["framework"], section=sec_q, q=kw_q)
                except ValueError as exc:
                    self._send_json(400, {"ok": False, "error": str(exc)})
                    return
                self._send_json(200, res)
                return

            if parsed.path == "/api/v1/ledgers":
                alias_map = {
                    "": "all",
                    "all": "all",
                    "pillars": "pillars",
                    "chains": "pillars",
                    "cross_verification": "cross_matrix",
                    "cross": "cross_matrix",
                    "cross_matrix": "cross_matrix",
                    "agi_spillover": "agi_spillover",
                    "agi": "agi_spillover",
                    "shipments_ledger": "shipments",
                    "shipments": "shipments",
                    "funding_ledger": "funding",
                    "funding": "funding",
                    "policy_signals": "policy_via_standards",
                    "policy": "policy_via_standards",
                    "policy_via_standards": "policy_via_standards",
                }
                raw_sec = (query_params.get("section") or [""])[0].strip().lower()
                norm_sec = alias_map.get(raw_sec)
                if norm_sec is None:
                    self._send_json(
                        400,
                        {
                            "ok": False,
                            "error": "Invalid section parameter (expected all, pillars, cross_matrix, agi_spillover, shipments, funding, or policy_via_standards)",
                        },
                    )
                    return
                raw_q = (query_params.get("q") or query_params.get("query") or [""])[0].strip()
                tokens = [tok for tok in raw_q.lower().split() if tok]

                def _match_obj(obj: Any) -> bool:
                    if not isinstance(obj, dict):
                        return False
                    if not tokens:
                        return True
                    hay = json.dumps(obj, ensure_ascii=False).lower()
                    return all(tok in hay for tok in tokens)

                b = _load_local_bundle()
                fw = b["framework"] or {}
                ledgers = fw.get("market_ledgers") if isinstance(fw.get("market_ledgers"), dict) else {}
                raw_funding = ledgers.get("funding") if isinstance(ledgers.get("funding"), dict) else {}

                def _want(sec: str) -> bool:
                    return norm_sec in ("all", sec)

                chains = [x for x in (fw.get("chains") or []) if _match_obj(x)] if _want("pillars") else []
                cross_matrix = [x for x in (fw.get("cross_matrix") or []) if _match_obj(x)] if _want("cross_matrix") else []
                shipments = [x for x in (ledgers.get("shipments") or []) if _match_obj(x)] if _want("shipments") else []
                rotation_summary = [x for x in (raw_funding.get("rotation_summary") or []) if _match_obj(x)] if _want("funding") else []
                deals = [x for x in (raw_funding.get("deals") or []) if _match_obj(x)] if _want("funding") else []
                agi_spillover = [x for x in (ledgers.get("agi_spillover") or []) if _match_obj(x)] if _want("agi_spillover") else []
                policy_via_standards = [x for x in (fw.get("policy_via_standards") or []) if _match_obj(x)] if _want("policy_via_standards") else []

                self._send_json(
                    200,
                    {
                        "ok": True,
                        "canonical_source": "framework.json",
                        "version": int(fw.get("version") or 1),
                        "generated_at": str(fw.get("generated_at") or b["ts"]),
                        "updated_at": str(fw.get("updated_at") or fw.get("generated_at") or b["ts"]),
                        "thesis_statement": str(fw.get("thesis_statement") or ""),
                        "section": norm_sec,
                        "query": {"section": norm_sec, "q": raw_q},
                        "counts": {
                            "chains": len(chains),
                            "cross_matrix": len(cross_matrix),
                            "shipments": len(shipments),
                            "funding_deals": len(deals),
                            "agi_spillover": len(agi_spillover),
                            "policy_via_standards": len(policy_via_standards),
                        },
                        "chains": chains,
                        "cross_matrix": cross_matrix,
                        "shipments": shipments,
                        "funding": {"rotation_summary": rotation_summary, "deals": deals},
                        "agi_spillover": agi_spillover,
                        "policy_via_standards": policy_via_standards,
                    },
                )
                return
            if parsed.path == "/api/v1/pulse":
                b = _load_local_bundle()
                pub_items = b["pub_items"]
                doc_core = [it for it in pub_items if it.get("media_type") != "video" and it.get("relevance") == "core"]
                doc_all = [it for it in pub_items if it.get("media_type") != "video"]
                deadlines = _collect_open_deadlines(pub_items, b["ts"])
                boot = b["boot"]
                counts = boot.get("counts") or {
                    "core_docs": len(doc_core),
                    "all_docs": len(doc_all),
                    "videos": sum(1 for it in pub_items if it.get("media_type") == "video"),
                }
                tax_sum = (b["taxonomy"] or {}).get("summary") or {}
                std_summary = boot.get("standards_summary") or {
                    "total": tax_sum.get("mapped_standards_count", 0),
                    "open_deadlines_count": len(deadlines),
                    "mandatory_count": tax_sum.get("mandatory_count", 0),
                }
                cover = (boot.get("frontpage") or {}).get("cover")
                if cover is None and b["pub_special"]:
                    sp0 = b["pub_special"][0]
                    cover = {
                        "period": "special",
                        "key": sp0.get("key") or "",
                        "headline": sp0.get("headline") or sp0.get("title") or "",
                        "deck": sp0.get("deck") or sp0.get("summary") or "",
                        "free_full": not bool(sp0.get("locked")),
                    }
                meta_local = _read_json_optional(output_dir / "meta.json")
                hp = (
                    boot.get("hourly_pulse")
                    or meta_local.get("hourly_pulse")
                    or (
                        RadarStorage(resolved_db).build_hourly_pulse(
                            projects=pub_items,
                            ref_ts=b["ts"],
                            open_deadlines_count=len(deadlines),
                        )
                        if resolved_db.is_file()
                        else None
                    )
                )
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "generated_at": b["ts"],
                        "counts": counts,
                        "hourly_pulse": hp,
                        "tab_rollups": (b["framework"] or {}).get("tab_rollups") or {},
                        "standards_summary": std_summary,
                        "cover": cover,
                        "open_deadlines": deadlines[:5],
                        "top_signals": doc_core[:10],
                    },
                )
                return

            if parsed.path == "/api/v1/deadlines":
                b = _load_local_bundle()
                deadlines = _collect_open_deadlines(b["pub_items"], b["ts"])
                raw_max = (query_params.get("max_days") or [""])[0].strip()
                if raw_max:
                    try:
                        max_d = int(raw_max)
                        if max_d < 0:
                            raise ValueError
                    except ValueError:
                        self._send_json(400, {"ok": False, "error": "max_days must be a non-negative integer"})
                        return
                    deadlines = [d for d in deadlines if int(d.get("days_left") or 0) <= max_d]
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "generated_at": b["ts"],
                        "count": len(deadlines),
                        "deadlines": deadlines,
                    },
                )
                return

            if parsed.path == "/api/v1/theses":
                b = _load_local_bundle()
                lens_q = (query_params.get("lens") or [""])[0].strip().lower()
                cat_q = (query_params.get("category") or [""])[0].strip().lower()
                kw_q = (query_params.get("q") or query_params.get("query") or [""])[0].strip().lower()
                filtered_th = []
                for t in b["theses"]:
                    if lens_q and lens_q not in ("all", "全部"):
                        tl = str(t.get("lens") or "").strip().lower()
                        tc = str(t.get("chain_id") or "").strip().lower()
                        tlbl = str(t.get("lens_label") or "").strip().lower()
                        if lens_q != tl and lens_q != tc and not (tlbl and lens_q in tlbl):
                            continue
                    if cat_q and cat_q not in ("all", "全部") and cat_q not in str(t.get("category") or "").lower():
                        continue
                    if kw_q and kw_q not in json.dumps(t, ensure_ascii=False).lower():
                        continue
                    filtered_th.append(t)
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "updated_at": b["theses_updated_at"],
                        "count": len(filtered_th),
                        "theses": filtered_th,
                    },
                )
                return

            if parsed.path == "/api/v1/taxonomy":
                b = _load_local_bundle()
                tax = b["taxonomy"]
                pillar_q = (query_params.get("pillar") or [""])[0].strip().upper()
                if pillar_q and pillar_q not in ("A", "B", "C", "D", "E", "F"):
                    self._send_json(400, {"ok": False, "error": "pillar must be one of A..F"})
                    return
                pillars = [
                    p
                    for p in (tax.get("pillars") or [])
                    if not pillar_q or p.get("code") == pillar_q
                ]
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "guideline_ref": tax.get("guideline_ref"),
                        "generated_at": tax.get("generated_at"),
                        "summary": tax.get("summary"),
                        "pillars": pillars,
                    },
                )
                return

            if parsed.path == "/api/v1/compliance":
                b = _load_local_bundle()
                morph_q = (query_params.get("morphology") or ["biped_humanoid"])[0].strip()
                market_q = (query_params.get("market") or ["cn"])[0].strip().lower()
                subs_q = ",".join(query_params.get("subsystems") or [])
                res = evaluate_compliance(
                    b["taxonomy"],
                    morphology=morph_q,
                    market=market_q,
                    subsystems=subs_q if subs_q else None,
                )
                self._send_json(200, res)
                return

            if parsed.path in ("/api/v1/pro/standards", "/api/v1/pro/digests"):
                if not _is_local_pro_authorized(self.headers.get("Authorization") or ""):
                    self._send_json(
                        401,
                        {
                            "ok": False,
                            "error": "Pro authentication required",
                            "upgrade_url": "https://robotics.elizen.me/?subscribe=1",
                        },
                        cors=False,
                    )
                    return
                b = _load_local_bundle()
                if parsed.path == "/api/v1/pro/standards":
                    analytics = _build_standards_analytics(b["raw_items"], b["ts"])
                    self._send_json(
                        200,
                        {
                            "ok": True,
                            "generated_at": b["ts"],
                            "total": len(analytics["standards"]),
                            "stage_counts": analytics["stage_counts"],
                            "level_breakdown": analytics["level_breakdown"],
                            "deadlines": analytics["deadlines"],
                            "top_orgs": analytics["top_orgs"],
                            "top_committees": analytics["top_committees"],
                            "items": analytics["standards"],
                        },
                        cors=False,
                    )
                else:
                    self._send_json(
                        200,
                        {
                            "ok": True,
                            "generated_at": b["ts"],
                            "special": [
                                _sanitize_digest_for_public_artifact(e, full_text=True)
                                for e in b["raw_special"]
                            ],
                            "weekly": [
                                _sanitize_digest_for_public_artifact(e, full_text=True)
                                for e in b["raw_weekly"]
                            ],
                            "monthly": [
                                _sanitize_digest_for_public_artifact(e, full_text=True)
                                for e in b["raw_monthly"]
                            ],
                            "theses": b["theses"],
                        },
                        cors=False,
                    )
                return

            if parsed.path == "/api/billing/plans":
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "checkout_mode": "concierge",
                        "tiers": billing_tiers,
                    },
                )
                return

            if parsed.path == "/api/auth/session":
                self._send_json(200, {"pro": False}, cors=False)
                return

            if parsed.path == "/api/health":
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "mode": "local",
                        "db_path": str(resolved_db),
                        "has_data": (output_dir / "radar.json").is_file(),
                    },
                )
                return
            if parsed.path == "/api/feedback":
                with feedback_lock:
                    engine = FeedbackEngine(feedback_path=fb_path)
                    profile = engine.compute_profile()
                    self._send_json(
                        200,
                        {
                            "ok": True,
                            "votes": dict(engine.votes),
                            "profile": profile,
                        },
                    )
                return
            super().do_GET()

        def do_POST(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            if parsed.path == "/api/feedback":
                try:
                    req_data = self._read_json_body()
                except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                    self._send_json(400, {"ok": False, "error": f"Invalid JSON: {exc}"})
                    return

                project_key = str(req_data.get("project_key") or "").strip()
                vote = str(req_data.get("vote") or "").strip().lower()
                if not project_key or vote not in ("up", "down", "clear"):
                    self._send_json(
                        400,
                        {"ok": False, "error": "project_key and vote ('up'|'down'|'clear') are required"},
                    )
                    return

                with feedback_lock:
                    try:
                        title = str(req_data.get("title") or "")
                        source_id = str(req_data.get("source_id") or "")
                        track = str(req_data.get("track") or "")
                        tags = req_data.get("tags") if isinstance(req_data.get("tags"), list) else None
                        reason = str(req_data.get("reason") or "")

                        if resolved_db.is_file() and (not title or not source_id):
                            with RadarStorage(resolved_db) as storage:
                                proj = storage.get_project(project_key)
                                if proj:
                                    title = title or str(proj.get("title") or "")
                                    source_id = source_id or str(proj.get("source_id") or "")
                                    track = track or str(proj.get("track") or "")
                                    if tags is None:
                                        tags = list(proj.get("tags") or [])

                        engine = FeedbackEngine(feedback_path=fb_path)
                        votes, profile = engine.record_vote(
                            project_key,
                            vote,
                            reason=reason,
                            title=title,
                            source_id=source_id,
                            track=track,
                            tags=tags,
                        )
                        if resolved_db.is_file():
                            with RadarStorage(resolved_db) as storage:
                                export_all(
                                    storage,
                                    output_dir,
                                    feedback_path=fb_path,
                                    library_dir=lib_dir,
                                )
                        self._send_json(
                            200,
                            {
                                "ok": True,
                                "votes": votes,
                                "profile": profile,
                            },
                        )
                    except ValueError as exc:
                        self._send_json(400, {"ok": False, "error": str(exc)})
                    except Exception as exc:
                        self._send_json(500, {"ok": False, "error": str(exc)})
                return

            if parsed.path == "/api/leads/subscribe":
                try:
                    req_data = self._read_json_body(max_bytes=16_000)
                except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                    self._send_json(400, {"ok": False, "error": f"请求格式无效: {exc}"})
                    return
                raw_email = str(req_data.get("email") or "").strip()
                raw_source = str(req_data.get("source") or "web").strip() or "web"
                try:
                    with RadarStorage(resolved_db) as storage:
                        rec = storage.add_subscriber(raw_email, source=raw_source)
                except ValueError as exc:
                    self._send_json(400, {"ok": False, "error": str(exc)})
                    return
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "email": rec["email"],
                        "already_subscribed": rec["already_subscribed"],
                        "message": (
                            "该邮箱已在订阅列表中，每周日将继续为您发送重点动态汇总。"
                            if rec["already_subscribed"]
                            else "订阅登记成功，每周日将为您免费发送重点动态汇总。"
                        ),
                    },
                )
                return

            if parsed.path == "/api/billing/checkout":
                try:
                    req_data = self._read_json_body()
                except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                    self._send_json(400, {"ok": False, "error": f"Invalid JSON: {exc}"})
                    return
                plan = str(req_data.get("plan") or "").strip()
                if plan not in ("pro_annual", "team_enterprise"):
                    self._send_json(
                        400,
                        {"ok": False, "error": "plan must be 'pro_annual' or 'team_enterprise'"},
                    )
                    return
                order_ref = f"ord_{int(time.time())}_{secrets.token_hex(4)}"
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "mode": "concierge",
                        "order_ref": order_ref,
                        "plan": plan,
                        "message": "订单意向已登记，可复制采购编号联系开通或直接输入订阅码激活。",
                    },
                )
                return

            if parsed.path == "/api/billing/claim":
                self._send_json(404, {"ok": False, "error": "Claim session not found"}, cors=False)
                return

            if parsed.path != "/api/refresh":
                self._send_json(404, {"ok": False, "error": "Not found"})
                return

            if not refresh_lock.acquire(blocking=False):
                self._send_json(409, {"ok": False, "error": "Refresh already in progress"})
                return

            try:
                content_len = int(self.headers.get("Content-Length") or 0)
                enrich = False
                if 0 < content_len <= 10_000:
                    raw_body = self.rfile.read(content_len)
                    try:
                        req_data = json.loads(raw_body.decode("utf-8"))
                        if isinstance(req_data, dict):
                            enrich = bool(req_data.get("enrich_details", False))
                    except (ValueError, UnicodeDecodeError):
                        pass

                report = run_update(
                    config_path=cfg_path,
                    db_path=resolved_db,
                    output_dir=output_dir,
                    enrich_details=enrich,
                    feedback_path=fb_path,
                    library_dir=lib_dir,
                )
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "run_id": report.run_id,
                        "generated_at": report.generated_at,
                        "total_projects": report.total_projects,
                        "new_items_count": report.new_items_count,
                        "status_changes_count": report.status_changes_count,
                        "healthy_sources": report.healthy_sources,
                        "degraded_sources": report.degraded_sources,
                        "error_sources": report.error_sources,
                    },
                )
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
            finally:
                refresh_lock.release()

    return http.server.ThreadingHTTPServer((host, port), RadarRequestHandler)


# ---------------------------------------------------------------------------
# Subcommand handlers
# ---------------------------------------------------------------------------


def _cmd_update(args: argparse.Namespace) -> int:
    source_ids: list[str] | None = None
    if args.source:
        parsed_ids: list[str] = []
        for val in args.source:
            parsed_ids.extend([x.strip() for x in val.split(",") if x.strip()])
        source_ids = parsed_ids or None

    report = run_update(
        config_path=args.config,
        db_path=args.db,
        output_dir=args.output_dir,
        source_ids=source_ids,
        enrich_details=args.enrich_details,
        max_workers=args.max_workers,
        feedback_path=getattr(args, "feedback_path", None),
        library_dir=getattr(args, "library_dir", None),
    )

    with RadarStorage(args.db) as storage:
        new_items = storage.list_projects(only_new_run_id=report.run_id)

    print(_render_update_report(report, new_items))

    total_attempted = len(report.source_reports)
    if total_attempted > 0 and report.error_sources == total_attempted:
        return 1
    if args.strict and report.error_sources > 0:
        return 1
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    with RadarStorage(args.db) as storage:
        sources = storage.list_sources(enabled_only=False)
        latest_run = storage.get_latest_run()
        stats = storage.get_stats()

    header_run = (
        f"最近巡检: Run #{latest_run['id']} ({_format_short_time(latest_run.get('finished_at') or latest_run.get('started_at'))})"
        if latest_run
        else "尚未执行巡检"
    )
    print(
        f"信源健康状态 · {header_run} | "
        f"正常 {stats['healthy_sources']} · 降级 {stats['degraded_sources']} · 异常 {stats['error_sources']}"
    )
    print(_render_sources_table(sources))
    return 0


def _cmd_list(args: argparse.Namespace) -> int:
    with RadarStorage(args.db) as storage:
        total = storage.count_projects(
            track=args.track,
            relevance=args.relevance,
            status=args.status,
            source_id=args.source,
        )
        items = storage.list_projects(
            track=args.track,
            relevance=args.relevance,
            status=args.status,
            source_id=args.source,
            limit=args.limit,
        )
    if len(items) < total:
        print(f"收录动态 (共 {total} 条，展示前 {len(items)} 条):")
    else:
        print(f"收录动态 (共 {total} 条):")
    print(_render_projects_table(items))
    return 0


def _cmd_new(args: argparse.Namespace) -> int:
    with RadarStorage(args.db) as storage:
        latest_run_id = storage.get_latest_run_id()
        if latest_run_id is None:
            print("数据库暂无运行记录，请先执行 `python3 tracker.py update`。")
            return 0
        total_new = storage.count_projects(only_new_run_id=latest_run_id)
        total_changes = storage.count_status_changes(run_id=latest_run_id)
        new_items = storage.list_projects(only_new_run_id=latest_run_id, limit=args.limit)
        status_changes = storage.get_status_changes(run_id=latest_run_id, limit=args.limit)

    new_desc = (
        f"新增 {total_new} 条（展示前 {len(new_items)} 条）"
        if len(new_items) < total_new
        else f"新增 {total_new} 条"
    )
    sc_desc = (
        f"状态变更 {total_changes} 条（展示前 {len(status_changes)} 条）"
        if len(status_changes) < total_changes
        else f"状态变更 {total_changes} 条"
    )
    print(f"最新一轮变动 (Run #{latest_run_id}) · {new_desc} · {sc_desc}")
    if status_changes:
        print("\n状态变更:")
        sc_rows = [
            [
                _format_short_time(sc["changed_at"]),
                sc["project_key"],
                f"{sc['old_status']} → {sc['new_status']}",
                sc["title"],
            ]
            for sc in status_changes
        ]
        print(format_table(["变更时间", "项目键", "状态迁移", "标题"], sc_rows, max_widths=[16, 20, 20, 48]))

    print("\n新增项目:")
    print(_render_projects_table(new_items))
    return 0


def _cmd_search(args: argparse.Namespace) -> int:
    keyword = " ".join(args.keyword).strip()
    with RadarStorage(args.db) as storage:
        total = storage.count_search_projects(keyword)
        items = storage.search_projects(keyword, limit=args.limit)
    if len(items) < total:
        print(f"检索「{keyword}」命中 {total} 条（展示前 {len(items)} 条）:")
    else:
        print(f"检索「{keyword}」命中 {total} 条:")
    print(_render_projects_table(items))
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    with RadarStorage(args.db) as storage:
        paths = export_all(
            storage,
            args.output_dir,
            feedback_path=getattr(args, "feedback_path", None),
            library_dir=getattr(args, "library_dir", None),
        )
        stats = storage.get_stats()
    print(
        f"已导出 {stats['total_projects']} 个项目 ({stats['total_items']} 条证据) 至 {Path(args.output_dir)}"
    )
    for key, p in paths.items():
        print(f"  - {key}: {p}")
    return 0


def _cmd_export_public(args: argparse.Namespace) -> int:
    paths = export_public_site(args.site_dir, args.out_dir, pro_dir=args.pro_dir)
    print(f"已构建脱敏公网静态站点（前厅公开层，不含后厨与未鉴权 Pro 全量数据）至 {Path(args.out_dir)}")
    for key, p in paths.items():
        print(f"  - {key}: {p}")
    return 0


def _cmd_publish_kv(args: argparse.Namespace) -> int:
    data_dir = args.data_dir
    pro_dir = args.pro_dir
    if args.site_dir:
        export_public_site(args.site_dir, args.out_dir, pro_dir=pro_dir)
        data_dir = str(Path(args.out_dir) / "data")
    results = publish_public_to_edge(
        data_dir,
        pro_dir=pro_dir,
        include_wire=bool(args.include_wire),
        endpoint=args.endpoint,
        token=args.token,
        timeout=args.timeout,
    )
    print(f"已同步数据至 Cloudflare KV ({args.endpoint})，无需重建静态网页:")
    for r in results:
        print(f"  - {r['file']}: {r['bytes']} bytes (HTTP {r['status']}, updated_at={r['updated_at']})")
    return 0


def _cmd_keygen(args: argparse.Namespace) -> int:
    res = register_pro_access_key(
        days=args.days,
        note=args.note or "",
        endpoint=args.endpoint,
        token=args.token,
        timeout=args.timeout,
    )
    print("已生成并注册新的 Pro 订阅码（仅显示一次，请妥善保存后发送给订阅者）:")
    print(f"  订阅码:   {res['key']}")
    print(f"  有效期至: {res['expires_at']}")
    if res["note"]:
        print(f"  备注:     {res['note']}")
    print(f"  Hash前8位:{res['hash'][:8]}")
    return 0


def _cmd_sync_x(args: argparse.Namespace) -> int:
    res = sync_x_wire(
        args.output,
        config_path=args.accounts,
        per_account_limit=args.per_account,
        max_total=args.max_total,
    )
    print(
        f"X 快讯同步完成 (模式={res['mode']}) · 账号 {res['accounts_fetched']}/{res['accounts_configured']} · 收录 {res['items_count']} 条 -> {res['output_path']}"
    )
    if res["errors"]:
        print(f"  部分账号跳过 ({len(res['errors'])}): " + "; ".join(res["errors"][:3]))
    if args.publish_kv and res["items_count"] > 0:
        out_path = Path(args.output)
        publish_public_to_edge(
            out_path.parent,
            include_wire=True,
            endpoint=args.endpoint,
            token=args.token,
        )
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
        sw = profile.get("source_weights") or {}
        if sw:
            print("\n信源反馈统计:")
            rows = [
                [
                    sid,
                    str(info["up"]),
                    str(info["down"]),
                    f"{info['down_rate'] * 100:.0f}%",
                    f"{info['weight_delta']:+d}",
                    info["status"],
                ]
                for sid, info in sorted(sw.items(), key=lambda kv: kv[1]["weight_delta"])
            ]
            print(format_table(["信源 ID", "赞", "踩", "差评率", "权重调整", "状态"], rows))
        pats = profile.get("downweighted_patterns") or []
        if pats:
            print("\n已提炼负向关键词模式:")
            p_rows = [
                [
                    p["pattern"],
                    str(p["count"]),
                    f"{p['weight_delta']:+d}",
                    "、".join(p.get("reasons") or []) or "-",
                ]
                for p in pats[:15]
            ]
            print(format_table(["模式", "命中次数", "权重调整", "原因"], p_rows))
        return 0

    if action == "vote":
        vote_val = "up" if args.up else "down"
        title = ""
        source_id = ""
        track = ""
        tags: list[str] | None = None
        db_p = resolve_db_path(args.db)
        if db_p.is_file():
            with RadarStorage(db_p) as storage:
                proj = storage.get_project(args.project_key)
                if proj:
                    title = str(proj.get("title") or "")
                    source_id = str(proj.get("source_id") or "")
                    track = str(proj.get("track") or "")
                    tags = list(proj.get("tags") or [])
        _, profile = engine.record_vote(
            args.project_key,
            vote_val,
            reason=args.reason or "",
            title=title,
            source_id=source_id,
            track=track,
            tags=tags,
        )
        if db_p.is_file() and args.output_dir:
            with RadarStorage(db_p) as storage:
                export_all(
                    storage,
                    args.output_dir,
                    feedback_path=fb_path,
                    library_dir=args.library_dir,
                )
        icon = "👍" if vote_val == "up" else "👎"
        print(f"已记录 {icon} 反馈: {args.project_key}" + (f" ({args.reason})" if args.reason else ""))
        for line in profile.get("summary_lines") or []:
            print(f"  {line}")
        return 0

    if action == "clear":
        _, profile = engine.record_vote(args.project_key, "clear")
        db_p = resolve_db_path(args.db)
        if db_p.is_file() and args.output_dir:
            with RadarStorage(db_p) as storage:
                export_all(
                    storage,
                    args.output_dir,
                    feedback_path=fb_path,
                    library_dir=args.library_dir,
                )
        print(f"已清除反馈记录: {args.project_key}")
        for line in profile.get("summary_lines") or []:
            print(f"  {line}")
        return 0

    if action == "import":
        src_path = Path(args.json_path)
        if not src_path.is_file():
            raise FileNotFoundError(f"Feedback JSON file not found: {src_path}")
        merged, _, profile = engine.import_votes(src_path)
        db_p = resolve_db_path(args.db)
        if db_p.is_file() and args.output_dir:
            with RadarStorage(db_p) as storage:
                export_all(
                    storage,
                    args.output_dir,
                    feedback_path=fb_path,
                    library_dir=args.library_dir,
                )
        print(f"已从 {src_path} 合并 {merged} 条反馈至 {fb_path}")
        for line in profile.get("summary_lines") or []:
            print(f"  {line}")
        return 0

    return 0


def _cmd_digest(args: argparse.Namespace) -> int:
    action = getattr(args, "digest_action", None)
    lib_dir = Path(args.library_dir) if args.library_dir else DEFAULT_LIBRARY_DIR

    if action == "list" or not action:
        grouped = list_digests(library_dir=lib_dir)
        rows = []
        label_map = {"weekly": "周报", "monthly": "月报", "special": "专题"}
        for period in ("special", "weekly", "monthly"):
            for d in grouped.get(period) or []:
                rows.append(
                    [
                        label_map[period],
                        d["key"],
                        d["date_range"] or "-",
                        str(d["item_count"]),
                        str(d["archived_count"]),
                        d["title"],
                    ]
                )
        print(
            f"本地研报库 ({lib_dir}) · 专题 {len(grouped.get('special') or [])} 篇 · "
            f"周报 {len(grouped['weekly'])} 期 · 月报 {len(grouped['monthly'])} 期"
        )
        print(format_table(["类型", "期号", "统计周期", "条目", "已归档", "标题"], rows, max_widths=[6, 26, 25, 6, 8, 44]))
        return 0

    if action == "build":
        if args.period == "special":
            sp_key = args.key or "special-draft"
            res = build_special_digest(
                key=sp_key,
                title=args.title or f"深度专题 · {sp_key}",
                force_report=args.force_report,
                library_dir=lib_dir,
            )
            if args.output_dir:
                db_p = resolve_db_path(args.db)
                if db_p.is_file():
                    with RadarStorage(db_p) as storage:
                        export_all(
                            storage,
                            args.output_dir,
                            feedback_path=args.feedback_path,
                            library_dir=lib_dir,
                        )
            m = res["manifest"]
            print(f"已创建专题框架: {m['title']} ({res['report_path']})")
            return 0
        with RadarStorage(args.db) as storage:
            res = build_digest(
                storage,
                period=args.period,
                key=args.key,
                limit=args.limit,
                archive=args.archive,
                force=args.force,
                force_report=args.force_report,
                library_dir=lib_dir,
                feedback_path=args.feedback_path,
            )
            if args.output_dir:
                export_all(
                    storage,
                    args.output_dir,
                    feedback_path=args.feedback_path,
                    library_dir=lib_dir,
                )
        m = res["manifest"]
        print(
            f"已生成 {m['title']} ({m['date_range']}) · 收录 {m['item_count']} 条 · 已归档 {m['archived_count']} 条"
        )
        print(f"  - manifest: {res['manifest_path']}")
        print(f"  - report:   {res['report_path']} ({'已写入基线' if res['report_written'] else '保留已有精编版'})")
        if res["archive_results"]:
            via_counts: dict[str, int] = {}
            pdf_count = 0
            for ar in res["archive_results"]:
                via_counts[ar.fetched_via] = via_counts.get(ar.fetched_via, 0) + 1
                pdf_count += len(ar.local_attachments)
            via_str = ", ".join(f"{k}={v}" for k, v in sorted(via_counts.items()))
            print(f"  - sources:  {via_str} | 本地 PDF 附件 {pdf_count} 份")
        return 0

    return 0


def _cmd_research(args: argparse.Namespace) -> int:
    action = getattr(args, "research_action", None)
    if action == "transcript":
        urls: list[tuple[str, str, str]] = []
        if args.url:
            urls.append((args.url, "", ""))
        elif args.latest:
            with RadarStorage(args.db) as storage:
                projs = storage.list_projects()
            vids = [
                p for p in projs
                if ("youtube.com/watch" in str(p.get("url") or "") or "youtu.be/" in str(p.get("url") or ""))
                and str(p.get("status") or "") in ("大佬访谈", "真机与系统", "前沿圆桌")
            ]
            vids.sort(key=lambda x: str(x.get("published_at") or x.get("first_seen") or ""), reverse=True)
            for v in vids[: max(1, int(args.latest))]:
                urls.append((str(v["url"]), str(v.get("title") or ""), str(v.get("published_at") or "")))
        else:
            raise ValueError("请提供 --url <youtube_url> 或 --latest <N>")

        ok_count = 0
        for u, ttl, pub in urls:
            res = fetch_youtube_transcript(u, output_dir=args.output_dir, title=ttl, published_at=pub)
            if res["ok"]:
                ok_count += 1
                print(
                    f"[OK] {res['video_id']} | {res['fetched_via']} ({res['language']}) | "
                    f"{res['chars']} chars -> {res['output_path']}"
                )
            else:
                print(f"[SKIP] {res['video_id']} | {res['error']}")
        return 0 if ok_count > 0 else 1

    if action == "paper":
        res = extract_arxiv_pdf_sections(args.arxiv, output_dir=args.output_dir)
        if res["ok"]:
            print(
                f"[OK] arXiv:{res['arxiv_id']} | {res['title']} | {res['total_chars']} chars | "
                f"sections={res['sections']} -> {res['output_path']}"
            )
            return 0
        print(f"[SKIP] arXiv:{res['arxiv_id']} | {res['error']}")
        return 1

    if action == "dossier" or not action:
        sub_act = getattr(args, "dossier_action", None) or "list"
        data = load_theses(library_dir=getattr(args, "library_dir", None))
        theses = data.get("theses") or []
        if sub_act == "show":
            target = str(getattr(args, "thesis_id", "") or "").strip()
            found = next((t for t in theses if t["id"] == target or t["slug"] == target), None)
            if not found:
                raise FileNotFoundError(f"未找到议题: {target}")
            print(json.dumps(found, ensure_ascii=False, indent=2))
            return 0
        rows = [
            [t["id"], t["category"], t["confidence"], str(len(t["pro_evidence"])), str(len(t["counter_evidence"])), t["title"]]
            for t in theses
        ]
        print(f"长期路线分歧台账 · 共 {len(theses)} 项核心命题")
        print(format_table(["ID", "类别", "置信度", "正方", "反方", "命题"], rows, max_widths=[18, 12, 8, 4, 4, 52]))
        return 0

    return 0


def _cmd_audit(args: argparse.Namespace) -> int:
    report = run_self_audit(
        config_path=args.config,
        db_path=args.db,
        feedback_path=args.feedback_path,
    )
    if args.json:
        text = json.dumps(report.to_dict(), ensure_ascii=False, indent=2)
    else:
        text = format_audit_markdown(report)
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text + "\n", encoding="utf-8")
    print(text)
    if args.strict and report.count_by_severity("high") > 0:
        return 1
    return 0


def _cmd_mcp(args: argparse.Namespace) -> int:
    return run_stdio_mcp_server(
        data_dir=args.data_dir,
        library_dir=getattr(args, "library_dir", None),
    )


def _cmd_framework(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir)
    fw_path = data_dir / "framework.json"
    framework: dict[str, Any] = {}
    if fw_path.is_file():
        loaded = _read_json_optional(fw_path)
        if loaded.get("chains") and loaded.get("market_ledgers"):
            framework = loaded
    if not framework:
        radar_doc = _read_json_optional(data_dir / "radar.json")
        raw_items = [it for it in (radar_doc.get("items") or []) if isinstance(it, dict)]
        pub_items = _redact_items_for_public_artifacts(raw_items)
        ts = str(radar_doc.get("generated_at") or now_iso())
        framework = build_framework_payload(
            pub_items,
            library_dir=args.library_dir,
            generated_at=ts,
        )

    sec = str(args.section or "overview").strip().lower()
    diag = str(args.diagnosis or "").strip()
    chain = str(args.chain or "").strip()
    q = str(args.query or "").strip()

    if args.format == "json":
        if sec in ("shipments", "funding", "agi"):
            out_obj = query_market_ledgers(framework, section=sec, q=q)
        else:
            out_obj = query_framework_matrix(framework, diagnosis=diag, chain=chain, q=q)
        text = json.dumps(out_obj, ensure_ascii=False, indent=2)
    else:
        text = format_framework_markdown(
            framework,
            section=sec,
            diagnosis=diag,
            chain=chain,
            q=q,
        ).rstrip("\n")

    if args.output:
        out_p = Path(args.output)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


def _cmd_compliance(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir)
    tax_path = data_dir / "taxonomy.json"
    taxonomy: dict[str, Any] = {}
    if tax_path.is_file():
        loaded = _read_json_optional(tax_path)
        if loaded.get("pillars") and loaded.get("compliance_profiles"):
            taxonomy = loaded
    if not taxonomy:
        radar_doc = _read_json_optional(data_dir / "radar.json")
        items = [it for it in (radar_doc.get("items") or []) if isinstance(it, dict)]
        if not items and args.db:
            db_p = resolve_db_path(args.db)
            if db_p.is_file():
                with RadarStorage(db_p) as storage:
                    items = [enrich_item_presentation(it) for it in storage.list_projects()]
        ts = str(radar_doc.get("generated_at") or now_iso())
        taxonomy = build_taxonomy_payload(items, ts, public_safe=True)

    subs_list: list[str] = []
    for raw_sub in args.subsystems or []:
        for part in str(raw_sub).split(","):
            p = part.strip()
            if p and p not in subs_list:
                subs_list.append(p)

    res = evaluate_compliance(
        taxonomy,
        morphology=args.morphology,
        market=args.market,
        subsystems=subs_list or None,
    )
    if args.format == "json":
        text = json.dumps(res, ensure_ascii=False, indent=2)
    else:
        text = res["markdown"].rstrip("\n")
    if args.output:
        out_p = Path(args.output)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


def _cmd_pro_key(args: argparse.Namespace) -> int:
    action = getattr(args, "pro_key_action", None)
    if action == "issue":
        raw_key, key_hash = generate_pro_key(prefix=args.prefix)
        now = datetime.now(timezone.utc)
        if args.expires:
            exp_raw = str(args.expires).strip()
            if re.match(r"^\d{4}-\d{2}-\d{2}$", exp_raw):
                expires_at = f"{exp_raw}T23:59:59+00:00"
            else:
                expires_at = exp_raw
        else:
            expires_at = (now + timedelta(days=max(1, int(args.days)))).isoformat(timespec="seconds")

        payload = {
            "key": raw_key,
            "hash": key_hash,
            "label": (args.label or "").strip(),
            "active": True,
            "created_at": now.isoformat(timespec="seconds"),
            "expires_at": expires_at,
        }
        if getattr(args, "json", False):
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print("已签发新的本地/边缘 Pro 访问凭证（明文仅显示一次）:")
            print(f"  订阅码:     {raw_key}")
            print(f"  SHA-256:    {key_hash}")
            if payload["label"]:
                print(f"  标签备注:   {payload['label']}")
            print(f"  有效期至:   {expires_at}")
        return 0

    if action == "hash":
        target_key = (getattr(args, "key", "") or getattr(args, "key_opt", "") or "").strip()
        if not target_key:
            raise ValueError("请提供待计算 SHA-256 的订阅码（如: tracker.py pro-key hash rbt_live_...）")
        digest = hash_pro_key(target_key)
        if getattr(args, "json", False):
            print(json.dumps({"hash": digest}, ensure_ascii=False, indent=2))
        else:
            print(digest)
        return 0

    raise ValueError("请指定子命令: `tracker.py pro-key issue` 或 `tracker.py pro-key hash <key>`")


def _cmd_serve(args: argparse.Namespace) -> int:
    server = create_server(
        host=args.host,
        port=args.port,
        site_dir=args.site_dir,
        db_path=args.db,
        config_path=args.config,
        feedback_path=args.feedback_path,
        library_dir=args.library_dir,
    )
    actual_port = server.server_address[1]
    print(f"具身智能与标准动态雷达已启动: http://{args.host}:{actual_port}/")
    print(f"静态目录: {Path(args.site_dir).resolve()}  |  数据库: {resolve_db_path(args.db)}")
    print("按 Ctrl+C 停止服务。")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已安全停止。")
    finally:
        server.server_close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tracker.py",
        description="具身智能与标准动态雷达 CLI (Embodied AI & Standard Radar)",
    )
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    # update
    p_upd = sub.add_parser("update", help="抓取信源、归并入库并导出静态 JSON")
    p_upd.add_argument("--config", default=str(DEFAULT_CONFIG_PATH), help="信源配置文件路径")
    p_upd.add_argument("--db", default=None, help="SQLite 数据库路径（默认 ~/.local/share/standard-tracker/standards.db）")
    p_upd.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="静态 JSON 导出目录")
    p_upd.add_argument("--source", action="append", help="仅抓取指定 source id（可多次传入或逗号分隔）")
    p_upd.add_argument("--enrich-details", action="store_true", help="抓取国标详情页补充起草单位与附件下载链接")
    p_upd.add_argument("--strict", action="store_true", help="严格模式：任一启用信源失败即返回非零退出码")
    p_upd.add_argument("--max-workers", type=int, default=4, help="并发抓取线程数（默认 4）")
    p_upd.add_argument("--feedback-path", default=None, help="反馈文件路径（默认 config/feedback.json）")
    p_upd.add_argument("--library-dir", default=None, help="周/月报资料库目录（默认 library/）")
    p_upd.set_defaults(func=_cmd_update)

    # status
    p_st = sub.add_parser("status", help="查看各信源健康状态与最近巡检结果")
    p_st.add_argument("--db", default=None, help="SQLite 数据库路径")
    p_st.set_defaults(func=_cmd_status)

    # list
    p_ls = sub.add_parser("list", help="列出已收录项目与动态")
    p_ls.add_argument("--db", default=None, help="SQLite 数据库路径")
    p_ls.add_argument("--track", choices=list(TRACKS), default=None, help="按赛道筛选")
    p_ls.add_argument("--relevance", choices=["core", "related"], default=None, help="按相关度筛选")
    p_ls.add_argument("--status", default=None, help="按生命周期阶段筛选")
    p_ls.add_argument("--source", default=None, help="按信源 ID 筛选")
    p_ls.add_argument("--limit", type=int, default=30, help="最多显示条数（默认 30）")
    p_ls.set_defaults(func=_cmd_list)

    # new
    p_new = sub.add_parser("new", help="查看最新一轮新增项目与状态变更")
    p_new.add_argument("--db", default=None, help="SQLite 数据库路径")
    p_new.add_argument("--limit", type=int, default=30, help="最多显示条数（默认 30）")
    p_new.set_defaults(func=_cmd_new)

    # search
    p_srch = sub.add_parser("search", help="按关键词检索标题、编号、归口单位、摘要和标签")
    p_srch.add_argument("keyword", nargs="+", help="检索关键词")
    p_srch.add_argument("--db", default=None, help="SQLite 数据库路径")
    p_srch.add_argument("--limit", type=int, default=30, help="最多显示条数（默认 30）")
    p_srch.set_defaults(func=_cmd_search)

    # export
    p_exp = sub.add_parser("export", help="从 SQLite 重新导出 site/data/*.json（不发网络请求）")
    p_exp.add_argument("--db", default=None, help="SQLite 数据库路径")
    p_exp.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="静态 JSON 导出目录")
    p_exp.add_argument("--feedback-path", default=None, help="用户反馈文件路径（默认 config/feedback.json）")
    p_exp.add_argument("--library-dir", default=None, help="周/月报资料库目录（默认 library/）")
    p_exp.set_defaults(func=_cmd_export)

    # export-public
    p_pub = sub.add_parser("export-public", help="生成不含后厨信源监控与未鉴权 Pro 全量数据的公网发布目录")
    p_pub.add_argument("--site-dir", default=str(DEFAULT_SITE_DIR), help="源前端目录（默认 site/）")
    p_pub.add_argument("--out-dir", default=str(PROJECT_ROOT / "dist-public"), help="公网发布输出目录（默认 dist-public/）")
    p_pub.add_argument("--pro-dir", default=None, help="可选：独立导出 Pro 鉴权数据目录（如 dist-pro/，绝不放入静态站目录）")
    p_pub.set_defaults(func=_cmd_export_public)

    # publish-kv
    p_kv = sub.add_parser("publish-kv", help="将脱敏公网 JSON 与可选 Pro 鉴权数据推送至 Cloudflare KV（免 Pages 重建）")
    p_kv.add_argument("--data-dir", default=str(PROJECT_ROOT / "dist-public" / "data"), help="脱敏公网数据目录（默认 dist-public/data）")
    p_kv.add_argument("--pro-dir", default=None, help="可选：同步推送 Pro 鉴权快照目录（pro-standards.json / pro-digests.json）")
    p_kv.add_argument("--include-wire", action="store_true", help="若存在非空 wire.json，一并推送至 KV")
    p_kv.add_argument("--site-dir", default=None, help="可选：先从指定 site/ 重新执行 export-public 再推送")
    p_kv.add_argument("--out-dir", default=str(PROJECT_ROOT / "dist-public"), help="与 --site-dir 配合使用的输出目录")
    p_kv.add_argument("--endpoint", default=DEFAULT_EDGE_SYNC_ENDPOINT, help=f"边缘写入端点（默认 {DEFAULT_EDGE_SYNC_ENDPOINT}）")
    p_kv.add_argument("--token", default=None, help="写入令牌（默认读 RADAR_SYNC_TOKEN 或本地 sync-token）")
    p_kv.add_argument("--timeout", type=int, default=30, help="单文件上传超时秒数（默认 30）")
    p_kv.set_defaults(func=_cmd_publish_kv)

    # keygen
    p_kg = sub.add_parser("keygen", help="生成并向 Cloudflare KV 注册一枚新的 Pro 订阅码 (rbt_live_...)")
    p_kg.add_argument("--days", type=int, default=365, help="有效天数（默认 365）")
    p_kg.add_argument("--note", default="", help="订阅者备注（不会暴露到前端）")
    p_kg.add_argument("--endpoint", default=DEFAULT_EDGE_ADMIN_ENDPOINT, help=f"管理员密钥注册端点（默认 {DEFAULT_EDGE_ADMIN_ENDPOINT}）")
    p_kg.add_argument("--token", default=None, help="管理员同步令牌（默认读 RADAR_SYNC_TOKEN 或本地 sync-token）")
    p_kg.add_argument("--timeout", type=int, default=20, help="超时秒数（默认 20）")
    p_kg.set_defaults(func=_cmd_keygen)

    # sync-x
    p_sx = sub.add_parser("sync-x", help="通过 X_BEARER_TOKEN 或本机 opencli 抓取精选 X 账号快讯至 site/data/wire.json")
    p_sx.add_argument("--accounts", default=str(DEFAULT_X_ACCOUNTS_PATH), help="X 精选账号配置文件（默认 config/x_accounts.json）")
    p_sx.add_argument("--output", default=str(DEFAULT_OUTPUT_DIR / "wire.json"), help="输出 wire.json 路径")
    p_sx.add_argument("--per-account", type=int, default=4, help="每个账号抓取上限（默认 4）")
    p_sx.add_argument("--max-total", type=int, default=36, help="总快讯条数上限（默认 36）")
    p_sx.add_argument("--publish-kv", action="store_true", help="抓取成功后同步推送 wire.json 至 Cloudflare KV")
    p_sx.add_argument("--endpoint", default=DEFAULT_EDGE_SYNC_ENDPOINT, help="KV 写入端点")
    p_sx.add_argument("--token", default=None, help="同步令牌")
    p_sx.set_defaults(func=_cmd_sync_x)

    # feedback
    p_fb = sub.add_parser("feedback", help="管理用户 👍/👎 反馈与自适应降权规则")
    p_fb.add_argument("--feedback-path", default=None, help="反馈文件路径（默认 config/feedback.json）")
    fb_sub = p_fb.add_subparsers(dest="fb_action", metavar="<action>")

    p_fb_sum = fb_sub.add_parser("summary", help="查看反馈统计、降权信源与提炼的负向模式")
    p_fb_sum.add_argument("--feedback-path", default=argparse.SUPPRESS, help="反馈文件路径")
    p_fb_sum.set_defaults(func=_cmd_feedback)

    p_fb_vote = fb_sub.add_parser("vote", help="对指定 project_key 记录赞/踩反馈")
    p_fb_vote.add_argument("project_key", help="项目唯一键（如 std:GB/T 48316-2026 或 title:...）")
    vote_grp = p_fb_vote.add_mutually_exclusive_group(required=True)
    vote_grp.add_argument("--up", action="store_true", help="标记为关注（👍）")
    vote_grp.add_argument("--down", action="store_true", help="标记为不相关/降权（👎）")
    p_fb_vote.add_argument("--reason", default="", help="差评原因（如 偏花边水文 / 非关注领域 / 不相关）")
    p_fb_vote.add_argument("--db", default=None, help="SQLite 数据库路径")
    p_fb_vote.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="静态 JSON 导出目录")
    p_fb_vote.add_argument("--feedback-path", default=argparse.SUPPRESS, help="反馈文件路径")
    p_fb_vote.add_argument("--library-dir", default=None, help="周/月报资料库目录")
    p_fb_vote.set_defaults(func=_cmd_feedback)

    p_fb_imp = fb_sub.add_parser("import", help="合并从静态页面导出的 feedback.json 并重新导出数据")
    p_fb_imp.add_argument("json_path", help="待导入的 feedback.json 文件路径")
    p_fb_imp.add_argument("--db", default=None, help="SQLite 数据库路径")
    p_fb_imp.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="静态 JSON 导出目录")
    p_fb_imp.add_argument("--feedback-path", default=argparse.SUPPRESS, help="反馈文件路径")
    p_fb_imp.add_argument("--library-dir", default=None, help="周/月报资料库目录")
    p_fb_imp.set_defaults(func=_cmd_feedback)

    p_fb_clr = fb_sub.add_parser("clear", help="清除指定 project_key 的反馈记录")
    p_fb_clr.add_argument("project_key", help="项目唯一键")
    p_fb_clr.add_argument("--db", default=None, help="SQLite 数据库路径")
    p_fb_clr.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="静态 JSON 导出目录")
    p_fb_clr.add_argument("--feedback-path", default=argparse.SUPPRESS, help="反馈文件路径")
    p_fb_clr.add_argument("--library-dir", default=None, help="周/月报资料库目录")
    p_fb_clr.set_defaults(func=_cmd_feedback)
    p_fb.set_defaults(func=_cmd_feedback)

    # digest
    p_dig = sub.add_parser("digest", help="构建与管理周报/月报精选清单及 AI 全文归档库")
    p_dig.add_argument("--library-dir", default=None, help="研报库根目录（默认 library/）")
    dig_sub = p_dig.add_subparsers(dest="digest_action", metavar="<action>")

    p_dig_build = dig_sub.add_parser("build", help="筛选本期精选条目、生成 manifest 与基线 REPORT.md")
    p_dig_build.add_argument("--period", choices=["weekly", "monthly", "special"], required=True, help="周期类型")
    p_dig_build.add_argument("--key", default=None, help="期号（如 2026-W52、2026-12 或专题 slug）")
    p_dig_build.add_argument("--title", default=None, help="专题标题（仅 --period special 使用）")
    p_dig_build.add_argument("--limit", type=int, default=None, help="精选条目数量上限")
    p_dig_build.add_argument("--archive", action="store_true", help="拉取每条原文全文（Jina/defuddle/直抓+PDF）至 sources/")
    p_dig_build.add_argument("--force", action="store_true", help="强制重新抓取已归档的原文文件")
    p_dig_build.add_argument("--force-report", action="store_true", help="强制覆盖已有 REPORT.md（默认保护精编版）")
    p_dig_build.add_argument("--db", default=None, help="SQLite 数据库路径")
    p_dig_build.add_argument("--library-dir", default=argparse.SUPPRESS, help="研报库根目录（默认 library/）")
    p_dig_build.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="同步刷新 site/data/*.json 的目录")
    p_dig_build.add_argument("--feedback-path", default=None, help="反馈文件路径")
    p_dig_build.set_defaults(func=_cmd_digest)

    p_dig_list = dig_sub.add_parser("list", help="列出 library/ 中所有已生成的专题、周报与月报")
    p_dig_list.add_argument("--library-dir", default=argparse.SUPPRESS, help="研报库根目录（默认 library/）")
    p_dig_list.set_defaults(func=_cmd_digest)
    p_dig.set_defaults(func=_cmd_digest)

    # research
    p_res = sub.add_parser("research", help="深度研究原料抓取与长期路线分歧台账管理")
    res_sub = p_res.add_subparsers(dest="research_action", metavar="<action>")

    p_res_tr = res_sub.add_parser("transcript", help="提取 YouTube 访谈字幕至 library/research/sources/transcripts/")
    p_res_tr.add_argument("--url", default=None, help="单个 YouTube 视频 URL 或 11 位 ID")
    p_res_tr.add_argument("--latest", type=int, default=None, help="从数据库自动提取最近 N 条精选访谈/视频")
    p_res_tr.add_argument("--db", default=None, help="SQLite 数据库路径")
    p_res_tr.add_argument("--output-dir", default=None, help="自定义字幕输出目录")
    p_res_tr.set_defaults(func=_cmd_research)

    p_res_pp = res_sub.add_parser("paper", help="下载并解析 arXiv PDF 关键章节（方法/消融/局限性）")
    p_res_pp.add_argument("--arxiv", required=True, help="arXiv URL 或编号（如 2612.41454）")
    p_res_pp.add_argument("--output-dir", default=None, help="自定义论文解析输出目录")
    p_res_pp.set_defaults(func=_cmd_research)

    p_res_dos = res_sub.add_parser("dossier", help="查看长期路线分歧台账 (library/dossiers/theses.json)")
    p_res_dos.add_argument("dossier_action", nargs="?", choices=["list", "show"], default="list")
    p_res_dos.add_argument("thesis_id", nargs="?", default="")
    p_res_dos.add_argument("--library-dir", default=None, help="研报库根目录")
    p_res_dos.set_defaults(func=_cmd_research)
    p_res.set_defaults(func=_cmd_research)

    # audit
    p_aud = sub.add_parser("audit", help="执行自进化健康审计（信源衰减、打包公告盲区、归并质量与反馈漂移）")
    p_aud.add_argument("--config", default=str(DEFAULT_CONFIG_PATH), help="信源配置文件路径")
    p_aud.add_argument("--db", default=None, help="SQLite 数据库路径")
    p_aud.add_argument("--feedback-path", default=None, help="反馈文件路径（默认 config/feedback.json）")
    p_aud.add_argument("--json", action="store_true", help="以 JSON 格式输出审计结果")
    p_aud.add_argument("--output", default=None, help="将审计报告写入指定文件路径")
    p_aud.add_argument("--strict", action="store_true", help="严格模式：存在 HIGH 级别告警时返回非零退出码")
    p_aud.set_defaults(func=_cmd_audit)

    # mcp
    p_mcp = sub.add_parser("mcp", help="启动纯标准库 stdio MCP Server（10项工具 + 4项资源，兼容换行与 Content-Length 帧）")
    p_mcp.add_argument("--data-dir", default=str(DEFAULT_OUTPUT_DIR), help="静态 JSON 数据目录（默认 site/data）")
    p_mcp.add_argument("--library-dir", default=None, help="研报库根目录（默认 library/）")
    p_mcp.set_defaults(func=_cmd_mcp)

    # framework
    p_fw = sub.add_parser("framework", help="行业判断、细分方向评估表与整机出货/投融资核实台账查询")
    p_fw.add_argument(
        "--section",
        choices=["overview", "matrix", "chains", "cases", "shipments", "funding", "agi", "policy"],
        default="overview",
        help="查看分区（默认 overview 全景）",
    )
    p_fw.add_argument(
        "--diagnosis",
        default="",
        help="按状态筛选（inflection / engineering_gap / stack_shift / hype_risk 或中文标签）",
    )
    p_fw.add_argument(
        "--chain",
        choices=["", *VALID_CHAIN_IDS],
        default="",
        help="按分析维度筛选",
    )
    p_fw.add_argument("--query", "-q", default="", help="关键词筛选（企业、赛道、投资方或标准代号）")
    p_fw.add_argument("--data-dir", default=str(DEFAULT_OUTPUT_DIR), help="数据目录（默认 site/data）")
    p_fw.add_argument("--library-dir", default=None, help="研报库目录（默认 library/）")
    p_fw.add_argument("--format", choices=["markdown", "json"], default="markdown", help="输出格式（默认 markdown）")
    p_fw.add_argument("--output", default=None, help="可选写入目标文件路径")
    p_fw.set_defaults(func=_cmd_framework)

    # compliance
    p_cmp = sub.add_parser("compliance", help="按本体构型、目标市场与子系统生成具身智能产品合规对标底稿")
    p_cmp.add_argument(
        "--morphology",
        choices=[m["id"] for m in COMPLIANCE_MORPHOLOGIES],
        default="biped_humanoid",
        help="机器人本体构型（默认 biped_humanoid）",
    )
    p_cmp.add_argument(
        "--market",
        choices=[m["id"] for m in COMPLIANCE_MARKETS],
        default="cn",
        help="目标市场（cn / eu / global，默认 cn）",
    )
    p_cmp.add_argument(
        "--subsystems",
        action="append",
        default=None,
        help="核查子系统 ID（逗号分隔或多次传入：" + ",".join(s["id"] for s in COMPLIANCE_SUBSYSTEMS) + "）",
    )
    p_cmp.add_argument("--data-dir", default=str(DEFAULT_OUTPUT_DIR), help="数据目录（默认 site/data）")
    p_cmp.add_argument("--db", default=None, help="可选回退 SQLite 数据库路径")
    p_cmp.add_argument("--format", choices=["markdown", "json"], default="markdown", help="输出格式（默认 markdown）")
    p_cmp.add_argument("--output", default=None, help="可选写入目标文件路径")
    p_cmp.set_defaults(func=_cmd_compliance)

    # pro-key
    p_pk = sub.add_parser("pro-key", help="离线签发或计算 Pro 订阅访问凭证 SHA-256 摘要")
    pk_sub = p_pk.add_subparsers(dest="pro_key_action", metavar="<issue|hash>")

    p_pk_issue = pk_sub.add_parser("issue", help="签发新的 rbt_live_ 订阅码及对应 KV SHA-256 记录")
    p_pk_issue.add_argument("--label", default="", help="订阅席位或客户备注标签")
    p_pk_issue.add_argument("--expires", default=None, help="指定到期时间（如 2027-12-31 或 ISO 8601 时间戳）")
    p_pk_issue.add_argument("--days", type=int, default=365, help="未指定 --expires 时的有效天数（默认 365）")
    p_pk_issue.add_argument("--prefix", default="rbt_live_", help="密钥前缀（默认 rbt_live_）")
    p_pk_issue.add_argument("--json", action="store_true", help="以 JSON 格式输出签发结果")
    p_pk_issue.set_defaults(func=_cmd_pro_key)

    p_pk_hash = pk_sub.add_parser("hash", help="计算指定订阅码的 SHA-256 十六进制摘要")
    p_pk_hash.add_argument("key", nargs="?", default="", help="待哈希的明文订阅码")
    p_pk_hash.add_argument("--key", dest="key_opt", default="", help="待哈希的明文订阅码（可选参数形式）")
    p_pk_hash.add_argument("--json", action="store_true", help="以 JSON 格式输出哈希值")
    p_pk_hash.set_defaults(func=_cmd_pro_key)
    p_pk.set_defaults(func=_cmd_pro_key)

    # serve
    p_srv = sub.add_parser("serve", help="启动本地 Web 服务与 /api/v1/*, /api/billing/*, /llms.txt, /feed.xml 接口")
    p_srv.add_argument("--host", default="127.0.0.1", help="监听地址（默认 127.0.0.1）")
    p_srv.add_argument("--port", type=int, default=8765, help="监听端口（默认 8765）")
    p_srv.add_argument("--site-dir", default=str(DEFAULT_SITE_DIR), help="前端静态目录（默认 site/）")
    p_srv.add_argument("--db", default=None, help="SQLite 数据库路径")
    p_srv.add_argument("--config", default=str(DEFAULT_CONFIG_PATH), help="信源配置文件路径")
    p_srv.add_argument("--feedback-path", default=None, help="反馈文件路径")
    p_srv.add_argument("--library-dir", default=None, help="研报库根目录")
    p_srv.set_defaults(func=_cmd_serve)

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

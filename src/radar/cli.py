"""Rich stdlib-only terminal CLI and local HTTP server for Embodied AI & Standard Radar."""

from __future__ import annotations

import argparse
import http.server
import json
import os
import re
import sys
import threading
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Sequence

from .auditor import format_audit_markdown, run_self_audit
from .digest import DEFAULT_LIBRARY_DIR, build_digest, build_special_digest, list_digests
from .exporter import (
    DEFAULT_EDGE_ADMIN_ENDPOINT,
    DEFAULT_EDGE_SYNC_ENDPOINT,
    export_all,
    export_public_site,
    publish_public_to_edge,
    register_pro_access_key,
)
from .feedback import DEFAULT_FEEDBACK_PATH, FeedbackEngine
from .models import TRACKS, UpdateReport
from .pipeline import DEFAULT_CONFIG_PATH, DEFAULT_OUTPUT_DIR, PROJECT_ROOT, run_update
from .research import (
    extract_arxiv_pdf_sections,
    fetch_youtube_transcript,
    load_theses,
)
from .storage import RadarStorage, resolve_db_path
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

        def _send_json(self, status_code: int, payload: dict[str, Any]) -> None:
            encoded = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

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

        def do_GET(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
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
                self.wfile.write(data)
                return
            if parsed.path.startswith("/fonts/"):
                self.send_response(404)
                self.end_headers()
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

    # serve
    p_srv = sub.add_parser("serve", help="启动本地 Web 服务与 /api/health, /api/refresh, /api/feedback 接口")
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

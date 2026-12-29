"""Static JSON exporter & two-tier Public/Pro edge sync for Embodied AI & Standard Radar."""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import shutil
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from .digest import list_digests
from .feedback import FeedbackEngine, apply_feedback_to_items
from .framework import VALID_CHAIN_IDS, VALID_DIAGNOSIS_CODES, build_framework_payload
from .models import now_iso, safe_url
from .research import load_theses
from .storage import RadarStorage, build_hourly_pulse_from_items
from .taxonomy import (
    COMPLIANCE_MARKETS,
    COMPLIANCE_MORPHOLOGIES,
    COMPLIANCE_SUBSYSTEMS,
    GUIDELINE_REF,
    build_taxonomy_payload,
    extract_deadline_info,
    generate_pro_key,
    is_tracked_standard,
    parse_ref_datetime,
)


def _write_text_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp_path.write_text(content, encoding="utf-8")
    os.replace(tmp_path, path)


def _write_json_atomic(path: Path, payload: dict[str, Any], *, compact: bool = False) -> None:
    if compact:
        content = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    else:
        content = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    _write_text_atomic(path, content)


_CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)


def _minify_css(css_text: str) -> str:
    """Pure-stdlib safe CSS minifier (strips comments & excess whitespace while keeping quoted strings intact)."""
    out: list[str] = []
    i = 0
    n = len(css_text)
    in_str = ""
    while i < n:
        ch = css_text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                i += 1
                out.append(css_text[i])
            elif ch == in_str:
                in_str = ""
            i += 1
            continue
        if ch in ('"', "'"):
            in_str = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and css_text[i + 1] == "*":
            end = css_text.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        if ch.isspace():
            if out and not out[-1].isspace() and out[-1] not in "{}:;,>+~(":
                out.append(" ")
            i += 1
            continue
        if ch in "{}:;,>+~)" and out and out[-1] == " ":
            out.pop()
        out.append(ch)
        i += 1
    return "".join(out).strip()


def _minify_html(html: str) -> str:
    """Conservative HTML minifier preserving <script> and <style> contents verbatim."""
    protected: list[str] = []

    def _stash(match: re.Match[str]) -> str:
        protected.append(match.group(0))
        return f"\x00RADAR_KEEP_{len(protected) - 1}\x00"

    work = re.sub(r"<(script|style)\b[^>]*>[\s\S]*?</\1>", _stash, html, flags=re.I)
    work = re.sub(r"<!--[\s\S]*?-->", "", work)
    work = "\n".join(line.strip() for line in work.splitlines() if line.strip())
    work = re.sub(r">\s+<", "><", work)
    for idx, orig in enumerate(protected):
        work = work.replace(f"\x00RADAR_KEEP_{idx}\x00", orig)
    return work


def _minify_js(js_text: str) -> str:
    """Conservative pure-stdlib JS minifier.

    Strips block comments, inline/full-line `//` comments, and excess horizontal
    whitespace outside strings/templates/regexes while preserving newlines so
    automatic semicolon insertion (ASI) and regex literals remain 100% safe.
    """
    out: list[str] = []
    i = 0
    n = len(js_text)
    in_str = ""
    in_regex = False
    in_regex_class = False
    prev_sig = ""
    while i < n:
        ch = js_text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                i += 1
                out.append(js_text[i])
            elif ch == in_str:
                in_str = ""
            i += 1
            continue
        if in_regex:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                i += 1
                out.append(js_text[i])
            elif ch == "[":
                in_regex_class = True
            elif ch == "]":
                in_regex_class = False
            elif ch == "/" and not in_regex_class:
                in_regex = False
                prev_sig = "/"
            i += 1
            continue
        if ch in ('"', "'", "`"):
            in_str = ch
            out.append(ch)
            prev_sig = ch
            i += 1
            continue
        if ch == "/" and i + 1 < n and js_text[i + 1] == "*":
            end = js_text.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        if ch == "/" and i + 1 < n and js_text[i + 1] == "/":
            end = js_text.find("\n", i + 2)
            i = n if end == -1 else end
            continue
        if ch == "/" and prev_sig in ("", "(", "[", "{", ",", ";", "=", ":", "?", "!", "&", "|", "\n", "return", "case", "throw"):
            in_regex = True
            out.append(ch)
            i += 1
            continue
        if ch in (" ", "\t"):
            if out and out[-1] not in (" ", "\n"):
                out.append(" ")
            i += 1
            continue
        out.append(ch)
        if not ch.isspace():
            if ch.isalnum() or ch == "_":
                word_start = i
                while word_start > 0 and (js_text[word_start - 1].isalnum() or js_text[word_start - 1] == "_"):
                    word_start -= 1
                prev_sig = js_text[word_start : i + 1] if js_text[word_start : i + 1] in ("return", "case", "throw") else ch
            else:
                prev_sig = ch
        elif ch == "\n":
            prev_sig = "\n"
        i += 1

    lines: list[str] = []
    for raw_line in "".join(out).splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("//"):
            continue
        lines.append(stripped)
    return "\n".join(lines) + ("\n" if lines else "")


_REDUNDANT_PUBLIC_KEYS = ("thumbnail_url", "last_seen")
_FLASH_NEWS_RE = re.compile(r"早报|Daily|快讯|短讯|速递", re.I)


def _cap_text(val: Any, max_len: int) -> Any:
    if not isinstance(val, str):
        return val
    if len(val) <= max_len:
        return val
    return val[: max_len - 1].rstrip() + "…"


def _slim_public_item(item: dict[str, Any]) -> dict[str, Any]:
    """Drop redundant/empty fields from public JSON items to cut wire size and JSON.parse cost."""
    slim: dict[str, Any] = {}
    is_std = item.get("track") == "standard"
    item_id = item.get("id")
    for k, v in item.items():
        if k in _REDUNDANT_PUBLIC_KEYS:
            continue
        if k == "project_key" and item_id and v == item_id:
            continue
        if k == "events" and not is_std and isinstance(v, list) and len(v) <= 1:
            continue
        if v is None or v == "" or v == []:
            continue
        if k == "events_count" and v == 0:
            continue
        if k == "drafting_orgs_count" and v == 0:
            continue
        if k == "summary":
            v = _cap_text(v, 320)
        slim[k] = v
    return slim


def _is_flash_news(item: dict[str, Any]) -> bool:
    hay = f"{item.get('source_name') or ''} {item.get('title') or ''}"
    tr = str(item.get("track") or "")
    return bool(_FLASH_NEWS_RE.search(hay)) and tr not in ("standard", "policy")


def _sort_date_key(item: dict[str, Any]) -> str:
    raw = str(item.get("published_at") or item.get("first_seen") or "")
    m = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})", raw.strip())
    if m:
        return f"{m.group(1)}-{m.group(2).zfill(2)}-{m.group(3).zfill(2)}"
    return raw[:10]


# ---------------------------------------------------------------------------
# Multi-track & Media Enrichment (used by both local & public exports)
# ---------------------------------------------------------------------------

_YT_ID_RE = re.compile(r"(?:youtube\.com/watch\?v=|youtu\.be/)([A-Za-z0-9_-]{11})")
_DEADLINE_RE = re.compile(r"截止\s*(\d{4}-\d{2}-\d{2})")

_TRACK_INFER_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("standard", re.compile(r"标准体系|国标|行标|立项|报批|征求意见|GB/|YD/|SJ/|\b(?:ISO|IEC)\b")),
    ("committee", re.compile(r"标委会|\bTC\d+\b|\bWG\d+\b|工作组|IEEE\s+RAS")),
    ("policy", re.compile(r"部委|工信部|市场监管|市监|发改委|行动方案|指导意见|政策|九部门|办公厅|通知", re.I)),
    ("industry", re.compile(r"量产|融资|出货|产线|整机|本体|优必选|宇树|智元|Figure|1X|Tesla|Agility|Boston\s+Dynamics|Apptronik|Sanctuary|企业|产业|商业化", re.I)),
    ("tech", re.compile(r"世界模型|VLA|灵巧手|触觉|强化学习|论文|arXiv|Hugging\s+Face|World\s+Model|Manipulation|Humanoid|Physical\s+Intelligence|DeepMind|Dwarkesh|Robot\s+Brains", re.I)),
)

_VIDEO_CAT_BY_STATUS = {
    "大佬访谈": "interview",
    "真机与系统": "demo",
    "前沿圆桌": "talk",
}


def compute_item_tracks(item: dict[str, Any]) -> list[str]:
    """Derive 1-3 ordered domain tracks so cross-domain items appear across matching tracks."""
    valid = {"committee", "standard", "policy", "industry", "tech"}
    out: list[str] = []
    primary = str(item.get("track") or "").strip().lower()
    if primary in valid:
        out.append(primary)
    hay = " ".join(
        str(x or "")
        for x in (
            item.get("title"),
            item.get("summary"),
            item.get("org"),
            " ".join(str(t) for t in (item.get("tags") or [])),
        )
    )
    for tr, pat in _TRACK_INFER_PATTERNS:
        if tr not in out and pat.search(hay):
            out.append(tr)
        if len(out) >= 3:
            break
    return out or (["standard"] if primary not in valid else [primary])


def enrich_item_presentation(item: dict[str, Any]) -> dict[str, Any]:
    """Attach non-destructive tracks and media metadata (video_id/thumbnail/media_type)."""
    enriched = dict(item)
    enriched["tracks"] = compute_item_tracks(enriched)

    url = str(enriched.get("url") or "")
    level = str(enriched.get("level") or "")
    yt_m = _YT_ID_RE.search(url)
    if yt_m or level == "视频":
        vid = yt_m.group(1) if yt_m else ""
        enriched["media_type"] = "video"
        if vid:
            enriched["video_id"] = vid
            enriched["thumbnail_url"] = f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg"
        st = str(enriched.get("status") or "")
        enriched["video_category"] = _VIDEO_CAT_BY_STATUS.get(st, "interview")
    elif "mp.weixin.qq.com" in url:
        enriched["media_type"] = "wechat"
    elif "x.com/" in url or "twitter.com/" in url or "weibo.com/" in url:
        enriched["media_type"] = "signal"
    else:
        enriched["media_type"] = "doc"
    return enriched


def export_digests(
    output_dir: str | Path,
    *,
    library_dir: str | Path | None = None,
    generated_at: str | None = None,
) -> tuple[Path, dict[str, Any]]:
    """Scan library/{weekly,monthly,specials} and dossiers/theses.json and write site/data/digests.json."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    ts = generated_at or now_iso()
    grouped = list_digests(library_dir=library_dir)
    theses_doc = load_theses(library_dir=library_dir)
    payload: dict[str, Any] = {
        "generated_at": ts,
        "weekly": grouped["weekly"],
        "monthly": grouped["monthly"],
        "special": grouped.get("special") or [],
        "theses": theses_doc.get("theses") or [],
    }
    target = out / "digests.json"
    _write_json_atomic(target, payload)
    return target, payload


def export_all(
    storage: RadarStorage,
    output_dir: str | Path,
    *,
    generated_at: str | None = None,
    run_id: int | None = None,
    feedback_path: str | Path | None = None,
    library_dir: str | Path | None = None,
) -> dict[str, Path]:
    """Export meta, radar, sources, changes, feedback_profile, and digests JSON files."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    ts = generated_at or now_iso()
    latest_run_id = run_id if run_id is not None else storage.get_latest_run_id()

    fb_engine = FeedbackEngine(feedback_path=feedback_path)
    fb_profile = fb_engine.compute_profile(generated_at=ts)
    fb_summary = fb_engine.summarize_for_meta(fb_profile)

    raw_projects = storage.list_projects()
    projects = [enrich_item_presentation(it) for it in apply_feedback_to_items(raw_projects, fb_profile, fb_engine.votes)]

    sources = storage.list_sources(enabled_only=True)
    if not sources:
        sources = storage.list_sources(enabled_only=False)

    raw_new_items = (
        storage.list_projects(only_new_run_id=latest_run_id)
        if latest_run_id is not None
        else []
    )
    new_items = [enrich_item_presentation(it) for it in apply_feedback_to_items(raw_new_items, fb_profile, fb_engine.votes)]
    status_changes = storage.get_status_changes(run_id=latest_run_id)
    stats = storage.get_stats()

    digests_grouped = list_digests(library_dir=library_dir)
    theses_doc = load_theses(library_dir=library_dir)
    digests_payload: dict[str, Any] = {
        "generated_at": ts,
        "weekly": digests_grouped["weekly"],
        "monthly": digests_grouped["monthly"],
        "special": digests_grouped.get("special") or [],
        "theses": theses_doc.get("theses") or [],
    }

    meta_payload: dict[str, Any] = {
        "generated_at": ts,
        "run_id": latest_run_id,
        "total_items": stats["total_items"],
        "total_projects": stats["total_projects"],
        "new_items_count": len(new_items),
        "status_changes_count": len(status_changes),
        "healthy_sources": stats["healthy_sources"],
        "degraded_sources": stats["degraded_sources"],
        "error_sources": stats["error_sources"],
        "tracks": stats["tracks"],
        "feedback_summary": fb_summary,
        "digests_count": {
            "weekly": len(digests_grouped["weekly"]),
            "monthly": len(digests_grouped["monthly"]),
            "special": len(digests_grouped.get("special") or []),
        },
    }

    radar_payload: dict[str, Any] = {
        "generated_at": ts,
        "items": projects,
    }

    sources_payload: dict[str, Any] = {
        "generated_at": ts,
        "sources": [
            {
                "id": s["id"],
                "name": s["name"],
                "track": s["track"],
                "adapter": s["adapter"],
                "url": s["url"],
                "homepage": s["homepage"],
                "status": s["status"],
                "http_status": s["http_status"],
                "latency_ms": s["latency_ms"],
                "fetched_count": s["fetched_count"],
                "kept_count": s["kept_count"],
                "new_count": s["new_count"],
                "consecutive_failures": s["consecutive_failures"],
                "last_checked": s["last_checked"],
                "last_success": s["last_success"],
                "error": s["error"],
            }
            for s in sources
        ],
    }

    changes_payload: dict[str, Any] = {
        "generated_at": ts,
        "new_items": new_items,
        "status_changes": status_changes,
    }

    theses_list = list(theses_doc.get("theses") or [])
    theses_payload: dict[str, Any] = {
        "version": int(theses_doc.get("version") or 1),
        "generated_at": ts,
        "updated_at": str(theses_doc.get("updated_at") or ts[:10]),
        "count": len(theses_list),
        "theses": theses_list,
    }
    taxonomy_payload = build_taxonomy_payload(projects, ts, public_safe=True)
    pub_safe_items = _redact_items_for_public_artifacts(projects)
    analytics_local = _build_standards_analytics(pub_safe_items, ts)
    standards_payload: dict[str, Any] = {
        "generated_at": ts,
        "total": len(analytics_local["standards"]),
        "stage_counts": analytics_local["stage_counts"],
        "open_deadlines_count": len(analytics_local["deadlines"]),
        "level_breakdown": analytics_local["level_breakdown"],
        "deadlines": analytics_local["deadlines"],
        "top_orgs": analytics_local["top_orgs"],
        "top_committees": analytics_local["top_committees"],
        "items": analytics_local["standards"],
    }
    hourly_pulse = storage.build_hourly_pulse(
        projects=projects,
        ref_ts=ts,
        open_deadlines_count=len(analytics_local["deadlines"]),
    )
    meta_payload["hourly_pulse"] = hourly_pulse

    framework_payload = build_framework_payload(
        pub_safe_items,
        library_dir=library_dir,
        generated_at=ts,
    )

    paths = {
        "meta": out / "meta.json",
        "radar": out / "radar.json",
        "standards": out / "standards.json",
        "sources": out / "sources.json",
        "changes": out / "changes.json",
        "feedback_profile": out / "feedback_profile.json",
        "digests": out / "digests.json",
        "theses": out / "theses.json",
        "taxonomy": out / "taxonomy.json",
        "framework": out / "framework.json",
    }
    _write_json_atomic(paths["meta"], meta_payload)
    _write_json_atomic(paths["radar"], radar_payload)
    _write_json_atomic(paths["standards"], standards_payload)
    _write_json_atomic(paths["sources"], sources_payload)
    _write_json_atomic(paths["changes"], changes_payload)
    _write_json_atomic(paths["feedback_profile"], fb_profile)
    _write_json_atomic(paths["digests"], digests_payload)
    _write_json_atomic(paths["theses"], theses_payload)
    _write_json_atomic(paths["taxonomy"], taxonomy_payload)
    _write_json_atomic(paths["framework"], framework_payload)
    # Mirror public-safe editorial curation config for localhost dev server
    ed_cfg = _load_editorial_config(site_dir=out.parent)
    if ed_cfg:
        ed_out = out / "editorial.json"
        _write_json_atomic(ed_out, ed_cfg)
        paths["editorial"] = ed_out

    # When exporting into site/data where site/index.html exists, also write public-safe AI-native root feeds
    if out.name == "data" and (out.parent / "index.html").is_file():
        raw_sp = [e for e in (digests_grouped.get("special") or []) if isinstance(e, dict)]
        any_sp_free = any(bool(e.get("free_full")) for e in raw_sp)
        pub_sp = [
            _sanitize_digest_for_public_artifact(
                e, full_text=(bool(e.get("free_full")) if any_sp_free else idx == 0)
            )
            for idx, e in enumerate(raw_sp)
        ]
        pub_wk = [
            _sanitize_digest_for_public_artifact(e, full_text=(idx == 0))
            for idx, e in enumerate(digests_grouped["weekly"])
            if isinstance(e, dict)
        ]
        root_paths = write_ai_native_artifacts(
            out.parent,
            generated_at=ts,
            public_items=pub_safe_items,
            taxonomy=taxonomy_payload,
            theses=theses_list,
            public_special=pub_sp,
            public_weekly=pub_wk,
            framework=framework_payload,
        )
        paths.update(root_paths)
    return paths


# ---------------------------------------------------------------------------
# Front-of-house Public vs. Private Pro Data Sanitization
# ---------------------------------------------------------------------------

_PUBLIC_INTERNAL_ITEM_KEYS = (
    "feedback",
    "weight_delta",
    "downweight_reasons",
    "score",
    "is_new",
)
_PUBLIC_INTERNAL_DIGEST_ITEM_KEYS = (
    "local_file",
    "archive_file",
    "archived_file",
    "fetched_via",
    "archive_badge",
    "local_attachments",
    "score",
)
_ARCHIVE_MD_PATTERNS = (
    re.compile(r"\s*[|｜]\s*归档文件\s*[:：]\s*`?sources/[^`\n|｜]+`?"),
    re.compile(r"\s*[|｜]\s*归档\s*[:：]\s*`?sources/[^`\n|｜]+`?"),
    re.compile(r"[，,]\s*归档(?:文件)?\s*[:：]\s*`?sources/[^`\n，,。)]+`?"),
    re.compile(r"\s*[|｜]\s*全文归档\s*[:：]\s*\d+\s*条(?:\s*（[^）\n]*）|\s*\([^)\n]*\))?"),
)
_KITCHEN_LINE_RE = re.compile(
    r"^\s*(?:-\s*)?(?:\*\*)?(?:统计周期|全文归档|赛道分布|元数据|归档文件|数据口径|覆盖信源)(?:\*\*)?\s*[:：]"
)


def sanitize_public_markdown(markdown: str) -> str:
    """Strip local archive file hints from public digest markdown."""
    text = str(markdown or "")
    for pat in _ARCHIVE_MD_PATTERNS:
        text = pat.sub("", text)
    return text


def sanitize_editorial_markdown(markdown: str) -> str:
    """Strip both local archive hints and backstage statistical metadata lines for public readers."""
    base = sanitize_public_markdown(markdown)
    kept_lines: list[str] = []
    for line in base.splitlines():
        if _KITCHEN_LINE_RE.match(line):
            continue
        cleaned = re.sub(r"（深度逐篇解读）|（含同期追溯补录[^）]*）", "", line)
        cleaned = re.sub(r"（[^）]*防遗漏[^）]*）", "", cleaned)
        cleaned = cleaned.replace("二、防遗漏高信号盲区（Under-the-Radar Picks）", "二、易被忽略的重要动态")
        cleaned = cleaned.replace("防遗漏高信号盲区", "易被忽略的重要动态")
        cleaned = cleaned.replace("防遗漏盲区", "补充动态")
        cleaned = cleaned.replace("高信号情报", "重点动态")
        cleaned = cleaned.replace("高信号动态", "重点动态")
        cleaned = re.sub(r"；\*注：[^*]*`metadata_fallback`[^*]*\*", "", cleaned)
        cleaned = re.sub(r"\*归档范围(?:如实)?说明\*[:：][^\n]+", "", cleaned)
        cleaned = re.sub(r"\s*`?归档[:：]\s*sources/[^`\n]+`?", "", cleaned)
        cleaned = cleaned.replace("本雷达库", "公开数据")
        cleaned = cleaned.replace("雷达库", "公开数据")
        cleaned = cleaned.replace("实时快照", "公开汇总")
        cleaned = cleaned.replace("每小时增量", "最新动态")
        # Strip inline backstage labels like （`metadata_fallback`）
        cleaned = re.sub(r"`?metadata_fallback`?", "", cleaned)
        # Skip lines that become empty after stripping archive explanation notes
        if line.strip() and not cleaned.strip():
            continue
        kept_lines.append(cleaned)
    return "\n".join(kept_lines).strip()


def _extract_preview_markdown(
    markdown: str,
    max_paragraphs: int | None = None,
    *,
    max_chars: int = 1150,
) -> str:
    """Return a real ~30% opening preview (~1,100 chars, including opening analysis & first table) for locked digests."""
    cleaned = sanitize_editorial_markdown(markdown)
    if not cleaned:
        return ""

    # Group contiguous lines (such as a Markdown table or bullet list) into coherent blocks
    logical_blocks: list[str] = []
    cur_lines: list[str] = []
    for raw_line in cleaned.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            if cur_lines:
                logical_blocks.append("\n".join(cur_lines))
                cur_lines = []
            continue
        if not logical_blocks and not cur_lines and stripped.startswith("# "):
            continue
        if re.match(r"^---+$", stripped):
            if cur_lines:
                logical_blocks.append("\n".join(cur_lines))
                cur_lines = []
            continue
        cur_lines.append(stripped)
    if cur_lines:
        logical_blocks.append("\n".join(cur_lines))

    if not logical_blocks:
        return ""

    if max_paragraphs is not None:
        return "\n\n".join(logical_blocks[: max(1, max_paragraphs)])

    # For short synthetic test texts (< 400 chars), cap at 2 blocks (and never expose the final block)
    total_len = len(cleaned)
    if total_len < 400:
        cap_blocks = min(2, max(1, len(logical_blocks) - 1)) if len(logical_blocks) >= 2 else 1
        return "\n\n".join(logical_blocks[:cap_blocks])

    char_budget = min(max_chars, max(360, int(total_len * 0.35)))
    max_allowed_blocks = max(1, len(logical_blocks) - 1) if len(logical_blocks) >= 2 else 1
    chosen: list[str] = []
    used_chars = 0
    for idx, blk in enumerate(logical_blocks):
        if idx >= max_allowed_blocks:
            break
        if chosen and used_chars + len(blk) > char_budget:
            # If the current block is a Markdown table and we still have room for its header + top rows, include top rows
            blk_lines = blk.splitlines()
            if len(blk_lines) >= 3 and blk_lines[0].startswith("|") and "---" in blk_lines[1]:
                kept_tbl = blk_lines[:2]
                cur_tbl_len = len(blk_lines[0]) + len(blk_lines[1]) + 2
                for row_ln in blk_lines[2:]:
                    if used_chars + cur_tbl_len + len(row_ln) > char_budget + 140 and len(kept_tbl) >= 4:
                        break
                    kept_tbl.append(row_ln)
                    cur_tbl_len += len(row_ln) + 1
                if len(kept_tbl) >= 3:
                    chosen.append("\n".join(kept_tbl))
            break
        chosen.append(blk)
        used_chars += len(blk) + 2
        if used_chars >= char_budget:
            break
    return "\n\n".join(chosen)


def _read_json_optional(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _build_standards_analytics(full_items: list[dict[str, Any]], ref_date: str) -> dict[str, Any]:
    """Compute complete Pro standards atlas & safe lightweight public summary."""
    stds = [
        it for it in full_items
        if it.get("track") == "standard" and it.get("relevance") == "core"
    ]
    stage_order = ("拟立项", "立项", "正在审批", "已发布", "即将实施", "现行")
    stage_counts = {k: 0 for k in stage_order}
    org_counts: dict[str, int] = {}
    comm_counts: dict[str, int] = {}
    level_counts: dict[str, int] = {}
    deadlines: list[dict[str, Any]] = []

    ref_dt = datetime.strptime(ref_date[:10], "%Y-%m-%d").replace(tzinfo=timezone(timedelta(hours=8))) if re.match(r"^\d{4}-\d{2}-\d{2}", ref_date) else datetime.now(timezone(timedelta(hours=8)))

    for it in stds:
        st = str(it.get("status") or "")
        if st in stage_counts:
            stage_counts[st] += 1
        lv = str(it.get("level") or "")
        if lv:
            level_counts[lv] = level_counts.get(lv, 0) + 1
        org = str(it.get("org") or "")
        if org:
            comm_counts[org] = comm_counts.get(org, 0) + 1
        for do in it.get("drafting_orgs") or []:
            if isinstance(do, str) and do.strip():
                org_counts[do.strip()] = org_counts.get(do.strip(), 0) + 1
        dm = _DEADLINE_RE.search(str(it.get("summary") or ""))
        if dm:
            dl_str = dm.group(1)
            try:
                dl_dt = datetime.strptime(dl_str, "%Y-%m-%d").replace(tzinfo=timezone(timedelta(hours=8)))
                days_left = max(0, round((dl_dt - ref_dt).total_seconds() / 86400))
            except ValueError:
                days_left = 0
            deadlines.append(
                {
                    "id": it.get("id") or it.get("project_key"),
                    "title": it.get("title") or "",
                    "code": it.get("plan_code") or it.get("std_code") or lv or "标准",
                    "status": st,
                    "org": org,
                    "deadline": dl_str,
                    "days_left": days_left,
                    "drafting_orgs_count": len(it.get("drafting_orgs") or []),
                    "url": it.get("url") or "",
                }
            )

    deadlines.sort(key=lambda x: (x["days_left"], x["deadline"]))
    top_orgs = [
        {"name": k, "count": v}
        for k, v in sorted(org_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:20]
    ]
    top_committees = [
        {"name": k, "count": v}
        for k, v in sorted(comm_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:15]
    ]
    level_breakdown = [
        {"level": k, "count": v}
        for k, v in sorted(level_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    return {
        "standards": stds,
        "stage_counts": stage_counts,
        "deadlines": deadlines,
        "top_orgs": top_orgs,
        "top_committees": top_committees,
        "level_breakdown": level_breakdown,
    }


def _load_editorial_config(editorial_path: str | Path | None = None, site_dir: Path | None = None) -> dict[str, Any]:
    """Load public-safe editorial curation config (cover override, featured video, editor notes)."""
    candidates: list[Path] = []
    if editorial_path is not None:
        candidates.append(Path(editorial_path))
    elif site_dir is not None:
        candidates.append(site_dir.parent / "config" / "editorial.json")
    for cand in candidates:
        if cand.is_file():
            try:
                data = json.loads(cand.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except (OSError, json.JSONDecodeError):
                return {}
    return {}


def _card_from_digest(entry: dict[str, Any], period: str, *, fallback_kicker: str = "") -> dict[str, Any]:
    return {
        "period": period,
        "key": str(entry.get("key") or ""),
        "kicker": str(entry.get("kicker") or fallback_kicker),
        "headline": _cap_text(str(entry.get("headline") or entry.get("title") or ""), 64),
        "deck": _cap_text(str(entry.get("deck") or entry.get("summary") or ""), 150),
        "date_range": str(entry.get("date_range") or ""),
        "reading_time_min": int(entry.get("reading_time_min") or 0),
        "anchors": [str(a) for a in (entry.get("anchors") or [])[:5]],
        "free_full": not bool(entry.get("locked", False)),
    }


def _build_frontpage_payload(
    *,
    editorial: dict[str, Any],
    public_special: list[dict[str, Any]],
    public_weekly: list[dict[str, Any]],
    public_monthly: list[dict[str, Any]],
    theses: list[dict[str, Any]],
    standards_summary: dict[str, Any],
    deadlines: list[dict[str, Any]],
    video_items: list[dict[str, Any]],
    public_items: list[dict[str, Any]],
    framework: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build lightweight magazine Front Page payload for bootstrap.json (zero full bodies)."""
    cover_key = str(editorial.get("cover_key") or "").strip()
    cover_entry: dict[str, Any] | None = None
    cover_period = "special"
    if cover_key:
        for pool, p_name in ((public_special, "special"), (public_weekly, "weekly"), (public_monthly, "monthly")):
            found = next((e for e in pool if e.get("key") == cover_key), None)
            if found:
                cover_entry = found
                cover_period = p_name
                break
    if cover_entry is None:
        featured_sp = next((e for e in public_special if e.get("featured")), None)
        if featured_sp:
            cover_entry, cover_period = featured_sp, "special"
        elif public_special:
            cover_entry, cover_period = public_special[0], "special"
        elif public_weekly:
            cover_entry, cover_period = public_weekly[0], "weekly"

    cover = (
        _card_from_digest(
            cover_entry,
            cover_period,
            fallback_kicker="深度专题 · 免费全文" if cover_period == "special" else "周期周报 · 本期免费试读",
        )
        if cover_entry
        else None
    )

    fw_sum = (framework or {}).get("summary") if isinstance(framework, dict) else {}
    if not isinstance(fw_sum, dict):
        fw_sum = {}
    matrix_cnt = int(fw_sum.get("matrix_tracks_count") or len((framework or {}).get("cross_matrix") or []) or 9)
    shipments_cnt = int(fw_sum.get("shipments_count") or 0)
    deals_cnt = int(fw_sum.get("funding_deals_count") or 0)
    agi_cnt = int(fw_sum.get("agi_milestones_count") or 0)
    policy_cnt = int(fw_sum.get("policy_decodings_count") or 0)

    std_total = int((standards_summary or {}).get("total") or 0)
    pillars: list[dict[str, Any]] = [
        {
            "id": "agi",
            "chain_id": "agi_to_ceiling",
            "code": "01",
            "name": "AI 与大模型",
            "support_formula": "通用模型进展 → 真实能力边界",
            "essence": "看清通用大模型与世界模型能直接解决什么、在高频物理接触与毫秒级反应上还差在哪。",
            "headline_metric": f"{agi_cnt} 项模型进展与边界" if agi_cnt > 0 else "AI 与大模型进展",
            "target_view": "market",
            "target_sub": "agi",
        },
        {
            "id": "tech_industry",
            "chain_id": "tech_to_industry",
            "code": "02",
            "name": "技术与量产",
            "support_formula": "延迟功耗与寿命 → 进厂可行性",
            "essence": "抛开纸面算力与花哨动作，按端侧控制延迟、整机功耗、零部件寿命和物料成本算清量产账。",
            "headline_metric": f"{matrix_cnt} 个细分方向工程评估",
            "target_view": "framework",
            "target_sub": "matrix",
        },
        {
            "id": "market",
            "chain_id": "market_to_reality",
            "code": "03",
            "name": "出货与融资",
            "support_formula": "实际交付与复购 → 商业兑现",
            "essence": "对比企业宣传订单与已核实交付量，跟踪老客户有没有二次复购、回本周期多长、资金投向哪里。",
            "headline_metric": (
                f"{shipments_cnt} 家出货核实 · {deals_cnt} 笔融资"
                if (shipments_cnt > 0 and deals_cnt > 0)
                else (f"{shipments_cnt} 家厂商出货核实" if shipments_cnt > 0 else "出货与融资核实台账")
            ),
            "target_view": "market",
            "target_sub": "shipments",
        },
        {
            "id": "standard_policy",
            "chain_id": "standard_to_policy",
            "code": "04",
            "name": "政策与标准",
            "support_formula": "起草单位与强标 → 准入门槛",
            "essence": "看谁在牵头制定规则、9 项强制性安全标准卡在哪里、国家训练场与采购政策重点支持什么。",
            "headline_metric": (
                f"{std_total} 项标准全库免费开放"
                if std_total > 0
                else (f"{policy_cnt} 项政策解读 · 50 子门类" if policy_cnt > 0 else "政策与标准全库免费")
            ),
            "target_view": "standards",
            "target_sub": "policy-lens",
        },
    ]

    dossiers: list[dict[str, Any]] = [
        {
            "kind": "view",
            "target_view": "framework",
            "target_tab": "matrix",
            "key": "",
            "kicker": "行业判断 · 细分方向对比",
            "title": f"{matrix_cnt} 个重点方向落地进度与工程卡点评估",
            "desc": "从大模型进展、工程可靠性、实际交付复购与政策准入四个角度逐项核对。",
        },
        {
            "kind": "view",
            "target_view": "market",
            "target_tab": "shipments",
            "key": "",
            "kicker": "出货与融资 · 逐家核实台账",
            "title": "整机厂商宣传口径 vs 实际交付量 · 一二级投融资流向",
            "desc": "区分框架意向书与真实进厂交付，跟踪单机回本周期与上下游重点融资记录。",
        },
        {
            "kind": "view",
            "target_view": "standards",
            "target_tab": "policy-lens",
            "key": "",
            "kicker": "政策与标准 · 全库免费开放",
            "title": "起草单位查询、征求意见倒计时与 50 子门类合规自检",
            "desc": "免费开放全部标准起草单位名单、历次进度节点、2026 标准体系分布与产品准入自检清单。",
        },
    ]

    # Featured interview video (honors editorial override, else latest interview)
    wanted_vid = str(editorial.get("featured_video_id") or "").strip()
    fv_raw: dict[str, Any] | None = None
    if wanted_vid:
        fv_raw = next((v for v in video_items if v.get("video_id") == wanted_vid), None)
    if fv_raw is None:
        fv_raw = next((v for v in video_items if v.get("video_category") == "interview"), None)
    if fv_raw is None and video_items:
        fv_raw = video_items[0]

    fv_takeaway = _cap_text(str(editorial.get("featured_video_takeaway") or ""), 120)
    featured_video = None
    if fv_raw:
        featured_video = {
            "id": fv_raw.get("id") or fv_raw.get("video_id"),
            "video_id": fv_raw.get("video_id"),
            "title": _cap_text(str(fv_raw.get("title") or ""), 96),
            "org": str(fv_raw.get("org") or fv_raw.get("source_name") or ""),
            "status": str(fv_raw.get("status") or "大佬访谈"),
            "effective_date": _sort_date_key(fv_raw),
            "summary": _cap_text(str(fv_raw.get("summary") or ""), 140),
            "takeaway": fv_takeaway,
            "url": str(fv_raw.get("url") or ""),
            "tracks": list(fv_raw.get("tracks") or ["tech"]),
        }

    # Filter editor notes to public keys only (never leaks internal IDs/hidden items)
    raw_notes = editorial.get("editor_notes") if isinstance(editorial.get("editor_notes"), dict) else {}
    known_keys: set[str] = set()
    for it in public_items:
        for k in (it.get("project_key"), it.get("id")):
            if k:
                known_keys.add(str(k))
    editor_notes: dict[str, str] = {}
    for k, v in raw_notes.items():
        ks, vs = str(k).strip(), str(v or "").strip()
        if ks and vs and (not known_keys or ks in known_keys):
            editor_notes[ks] = _cap_text(vs, 110)

    return {
        "cover": cover,
        "pillars": pillars,
        "dossiers": dossiers[:3],
        "deadlines": deadlines[:3],
        "featured_video": featured_video,
        "editor_notes": editor_notes,
    }


# ---------------------------------------------------------------------------
# AI-Native & Syndication Artifacts (llms.txt, llms-full.txt, feed.xml, openapi.json)
# ---------------------------------------------------------------------------


def _redact_items_for_public_artifacts(raw_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Produce sorted public items (full public standard details retained; zero downvoted/internal fields)."""
    out: list[dict[str, Any]] = []
    for raw in raw_items or []:
        if not isinstance(raw, dict):
            continue
        fb = raw.get("feedback")
        if isinstance(fb, dict) and fb.get("vote") == "down":
            continue
        cleaned = enrich_item_presentation(
            {k: v for k, v in raw.items() if k not in _PUBLIC_INTERNAL_ITEM_KEYS}
        )
        d_orgs = [str(x) for x in (cleaned.get("drafting_orgs") or []) if str(x).strip()]
        if d_orgs:
            cleaned["drafting_orgs"] = d_orgs
            cleaned["drafting_orgs_count"] = len(d_orgs)
            cleaned["drafting_orgs_preview"] = d_orgs[:3]
        evs = list(cleaned.get("events") or [])
        if evs:
            cleaned["events_count"] = len(evs)
        out.append(_slim_public_item(cleaned))
    out.sort(key=_sort_date_key, reverse=True)
    return out


def _sanitize_digest_for_public_artifact(entry: dict[str, Any], *, full_text: bool) -> dict[str, Any]:
    d_copy = {k: v for k, v in entry.items() if k != "archived_count"}
    raw_md = str(d_copy.get("markdown") or "")
    if full_text:
        d_copy["markdown"] = sanitize_editorial_markdown(raw_md)
        d_copy["locked"] = False
    else:
        d_copy["markdown"] = ""
        d_copy["preview_markdown"] = _extract_preview_markdown(raw_md)
        d_copy["locked"] = True
    d_copy["items"] = [
        {k: v for k, v in d_it.items() if k not in _PUBLIC_INTERNAL_DIGEST_ITEM_KEYS}
        for d_it in (d_copy.get("items") or [])
        if isinstance(d_it, dict)
    ][: (50 if full_text else 5)]
    return d_copy


def _to_rfc3339(raw_ts: str | None, fallback_ts: str) -> str:
    s = str(raw_ts or "").strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})$", s):
        return s
    m = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})", s)
    if m:
        return f"{m.group(1)}-{m.group(2).zfill(2)}-{m.group(3).zfill(2)}T08:00:00+08:00"
    if re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})$", fallback_ts):
        return fallback_ts
    return now_iso()


def _collect_open_deadlines(public_items: list[dict[str, Any]], ref_ts: str) -> list[dict[str, Any]]:
    ref_dt = parse_ref_datetime(ref_ts)
    deadlines: list[dict[str, Any]] = []
    for it in public_items:
        dl_str, days_left = extract_deadline_info(it, ref_dt)
        if days_left is None:
            continue
        deadlines.append(
            {
                "id": str(it.get("id") or it.get("project_key") or ""),
                "code": str(it.get("std_code") or it.get("plan_code") or it.get("level") or "标准"),
                "title": str(it.get("title") or ""),
                "status": str(it.get("status") or ""),
                "org": str(it.get("org") or ""),
                "deadline": dl_str,
                "days_left": days_left,
                "drafting_orgs_count": int(it.get("drafting_orgs_count") or 0),
                "url": str(it.get("url") or ""),
            }
        )
    deadlines.sort(key=lambda x: (x["days_left"], x["deadline"], x["title"]))
    return deadlines


def build_llms_txt_content(
    *,
    generated_at: str,
    public_items: list[dict[str, Any]],
    taxonomy: dict[str, Any],
    theses: list[dict[str, Any]],
    public_special: list[dict[str, Any]],
    public_weekly: list[dict[str, Any]],
    framework: dict[str, Any] | None = None,
    base_url: str = "https://robotics.elizen.me",
) -> str:
    """Build concise Markdown index conforming to llmstxt.org specification."""
    base = base_url.rstrip("/")
    fw = framework if (isinstance(framework, dict) and framework.get("chains")) else build_framework_payload(public_items, generated_at=generated_at)
    fw_sum = fw.get("summary") or {}
    tax_sum = (taxonomy or {}).get("summary") or {}
    deadlines = _collect_open_deadlines(public_items, generated_at)

    lines: list[str] = [
        "# 具身智能与标准动态雷达 (Embodied AI & Standard Radar)",
        "",
        f"> 面向具身智能与人形机器人领域的实时监测与行业判断平台（{base}/）。围绕四条主线——**AI 与大模型**（通用模型能解决什么、还差在哪）、**技术与量产**（延迟功耗、零部件寿命与物料成本能不能进厂）、**出货与融资**（核实后的实际交付量、客户复购与资金流向）、**政策与标准**（全库免费开放全部起草单位、征求意见倒计时、50 子门类与产品合规自检）——每小时自动巡检更新。",
        "",
        f"快照时间：{generated_at} | 公开动态：{len(public_items)} 条 | 细分方向评估：{fw_sum.get('matrix_tracks_count', 0)} 项 | 出货核实台账：{fw_sum.get('shipments_count', 0)} 家 | 重点融资样本：{fw_sum.get('funding_deals_count', 0)} 笔 | 核心分歧问题：{len(theses)} 项 | 2026标准体系映射：{tax_sum.get('mapped_standards_count', 0)} 项（正在公示 {len(deadlines)} 项）",
        "",
        "## 开放数据文件与接口 (Machine-Readable Endpoints)",
        "",
        f"- [行业判断与出货融资核实台账 (framework.json)]({base}/data/framework.json): 四个判断维度、细分方向落地进度评估、整机出货核实台账、投融资记录、大模型边界与政策标准解读。",
        f"- [政策与标准全库数据 (standards.json)]({base}/data/standards.json): 免费开放全部核心标准、完整起草单位名单、历次状态变更时间线、主要参与单位 Top 20 与公示倒计时。",
        f"- [公开全量知识库 (llms-full.txt)]({base}/llms-full.txt): 包含行业判断评估表、头部整机核实交付与投融资台账、政策与标准全库（含 50 子门类与公示窗口）、路线分歧实证及免费研报摘要。",
        f"- [OpenAPI 3.1 接口规范 (openapi.json)]({base}/openapi.json): `/api/v1/*` 全部开放接口契约（实时增量、行业判断、出货融资、标准全库、路线分歧、公示倒计时、50子门类、合规自检与深度研报订阅接口）。",
        f"- [Atom 1.0 聚合订阅 (feed.xml)]({base}/feed.xml): 核心动态与免费研报订阅流。",
        f"- [行业判断 API (/api/v1/framework)]({base}/api/v1/framework): 支持 `?diagnosis=inflection|engineering_gap|stack_shift|hype_risk` 与 `?chain=` 查询。",
        f"- [出货与融资台账 API (/api/v1/market)]({base}/api/v1/market): 支持 `?section=shipments|funding|agi` 与 `?q=` 检索宣传订单 vs 核实交付及资金流向。",
        f"- [政策与标准全库 API (/api/v1/standards)]({base}/api/v1/standards): 支持 `?stage=&org=&q=` 检索全部标准与完整起草单位。",
        f"- [长期技术与商业路线分歧台账 (theses.json)]({base}/data/theses.json): 正反一手实证、关联标准与观察指标。",
        f"- [2026 国家标准体系 50 子门类与合规规则 (taxonomy.json)]({base}/data/taxonomy.json): 6 大板块 50 子门类覆盖度与多构型产品合规自检数据。",
        "",
        "## 四个行业判断维度 (Four Analytical Lines)",
        "",
    ]

    for ch in fw.get("chains") or []:
        cid = str(ch.get("id") or "")
        lines.append(
            f"- [{ch.get('kicker')}: {ch.get('title')}]({base}/?view=framework&tab=chains): {_cap_text(str(ch.get('essence_rule') or ''), 140)}（`{cid}`）"
        )

    lines.extend(["", "## 免费公开深度研报 (Open Reports)", ""])
    free_reports: list[tuple[str, dict[str, Any]]] = []
    for sp in public_special:
        if not sp.get("locked"):
            free_reports.append(("special", sp))
    for wk in public_weekly:
        if not wk.get("locked"):
            free_reports.append(("weekly", wk))

    if free_reports:
        for period, rep in free_reports:
            key = str(rep.get("key") or "")
            title = str(rep.get("headline") or rep.get("title") or key)
            deck = _cap_text(str(rep.get("deck") or rep.get("summary") or ""), 140)
            lines.append(f"- [{title}]({base}/?view=reports&tab={period}&key={key}): {deck}")
    else:
        lines.append(f"- [深度研报频道]({base}/?view=reports): 最新一期周报与封面深度专题开放免费阅读。")

    lines.extend(["", "## 长期关键分歧与正反实证 (Core Route Questions)", ""])
    for t in theses[:12]:
        tid = str(t.get("id") or t.get("slug") or "")
        cat = str(t.get("category") or "")
        ttl = str(t.get("title") or "")
        verdict = _cap_text(str(t.get("verdict") or ""), 130)
        lines.append(f"- [{ttl}]({base}/?view=reports&tab=theses&thesis={tid}): [{cat}] {verdict}")

    lines.extend(["", "## 政策与标准解读及近期公示窗口 (Policy & Open Deadlines)", ""])
    for pol in (fw.get("policy_via_standards") or [])[:4]:
        lines.append(
            f"- [政策解读 · {pol.get('policy_intent_title')}]({base}/?view=standards&sub=policy-lens): {_cap_text(str(pol.get('underlying_policy_goal') or ''), 130)}"
        )
    for d in deadlines[:8]:
        link = safe_url(d.get("url")) or f"{base}/?view=standards&sub=deadlines"
        lines.append(
            f"- [{d['title']}]({link}): 截止 {d['deadline']}（剩 {d['days_left']} 天） · `{d['code']}` · {d['status']} · {d['org']}"
        )

    lines.extend(
        [
            "",
            "## 本地 MCP Server 接入 (Model Context Protocol)",
            "",
            "- 启动命令：`python3 tracker.py mcp`（纯 Python 3 标准库 stdio JSON-RPC 2.0，零第三方依赖）",
            "- 内置 10 项工具：`radar_framework_diagnose`、`radar_market_ledger`、`radar_search`、`radar_theses`、`radar_latest_digest`、`radar_deadlines`、`radar_standard_detail`、`radar_compliance_check`、`radar_taxonomy_matrix`、`radar_coalition_org`",
            "- 内置 4 项资源：`radar://framework/4d-essence`、`radar://llms/overview`、`radar://theses/all`、`radar://taxonomy/2026-guidelines`",
            "",
        ]
    )
    return "\n".join(lines)


def build_llms_full_txt_content(
    *,
    generated_at: str,
    public_items: list[dict[str, Any]],
    taxonomy: dict[str, Any],
    theses: list[dict[str, Any]],
    public_special: list[dict[str, Any]],
    public_weekly: list[dict[str, Any]],
    framework: dict[str, Any] | None = None,
    base_url: str = "https://robotics.elizen.me",
) -> str:
    """Build full public Markdown knowledge base (strictly zero Pro-locked content or backstage source configs)."""
    base = base_url.rstrip("/")
    fw = framework if (isinstance(framework, dict) and framework.get("chains")) else build_framework_payload(public_items, generated_at=generated_at)
    ledgers = fw.get("market_ledgers") or {}
    shipments = ledgers.get("shipments") or []
    funding = ledgers.get("funding") if isinstance(ledgers.get("funding"), dict) else {}
    agi_list = ledgers.get("agi_spillover") or []
    tax_sum = (taxonomy or {}).get("summary") or {}
    deadlines = _collect_open_deadlines(public_items, generated_at)

    lines: list[str] = [
        "# 具身智能与标准动态雷达 · 公开全量知识库 (llms-full.txt)",
        "",
        f"- **站点地址**：{base}/",
        f"- **数据快照**：{generated_at}",
        f"- **核心判断**：{fw.get('thesis_statement') or ''}",
        "- **公开数据边界说明**：全站实时动态、行业判断、整机出货与投融资核实台账、政策与标准全库（含完整起草单位与状态节点）、封面专题与最新周报均免费公开；不含内部采集源配置、偏好权重或深度研报订阅专栏的付费往期全文。",
        "",
        "## 一、行业判断：四个核心判断维度与细分方向评估表",
        "",
    ]

    for ch in fw.get("chains") or []:
        lines.extend(
            [
                f"### 1.{ch.get('order', 1)} {ch.get('kicker')} — {ch.get('title')}（`{ch.get('id')}`）",
                f"- **常见现象**：{ch.get('phenomenon')}",
                f"- **关键变量**：{'；'.join(str(x) for x in (ch.get('support_variables') or []))}",
                f"- **判断标准**：**{ch.get('essence_rule')}**",
                f"- **核验问题**：{' / '.join(str(x) for x in (ch.get('falsification_questions') or []))}",
                "",
            ]
        )

    if fw.get("cross_matrix"):
        lines.extend(
            [
                "### 细分方向落地进度评估表（开始落地 / 卡在工程关 / 路线在变 / 宣传过热）",
                "",
                "| 细分方向 | 当前状态 | AI 与大模型 | 技术与量产 | 出货与融资 | 政策与标准 | 结论与行动建议 |",
                "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for row in fw.get("cross_matrix") or []:
            agi_c = f"{row['agi_signal'].get('level', '')}：{row['agi_signal'].get('detail', '')}".replace("|", "｜")
            tech_c = f"{row['tech_industry_signal'].get('level', '')}：{row['tech_industry_signal'].get('detail', '')}".replace("|", "｜")
            mkt_c = f"{row['market_signal'].get('level', '')}：{row['market_signal'].get('detail', '')}".replace("|", "｜")
            pol_c = f"{row['policy_standard_signal'].get('level', '')}：{row['policy_standard_signal'].get('detail', '')}".replace("|", "｜")
            verdict_c = f"{row.get('essence_verdict', '')}（建议：{row.get('action_implication', '')}）".replace("|", "｜")
            lines.append(
                f"| **{row.get('track_name')}** | **{row.get('diagnosis')}** | {agi_c} | {tech_c} | {mkt_c} | {pol_c} | {verdict_c} |"
            )
        lines.append("")

    if fw.get("case_decodings"):
        lines.extend(["### 典型现象与产业原因拆解", ""])
        for c in fw.get("case_decodings") or []:
            lines.extend(
                [
                    f"- **{c.get('title')}**（主维度：`{c.get('primary_chain')}`，{c.get('date', '')}）",
                    f"  - 现象：{c.get('surface_phenomenon')}",
                    f"  - 原因拆解：{c.get('structural_breakdown')}",
                    f"  - 多方印证：{c.get('cross_check')}",
                    f"  - 结论：**{c.get('essence_takeaway')}**",
                ]
            )
        lines.append("")

    lines.extend(["## 二、出货与融资台账：整机厂商核实交付、一二级资金流向与大模型能力边界", ""])
    if shipments:
        lines.extend(
            [
                "### 2.1 企业公开宣传口径 vs 已核实交付台账",
                "",
                "| 企业 | 区域 | 代表产品/构型 | 企业公开宣传口径 | 已核实交付与在岗规模 | 商业阶段与回本周期 | 证据等级 |",
                "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for s in shipments:
            lines.append(
                f"| **{str(s.get('company') or '').replace('|', '｜')}** | {s.get('region')} | "
                f"{str(s.get('flagship_product') or '').replace('|', '｜')}（{str(s.get('morphology') or '').replace('|', '｜')}） | "
                f"{str(s.get('claimed_narrative') or '').replace('|', '｜')} | "
                f"**{str(s.get('verified_delivery') or '').replace('|', '｜')}** | "
                f"{str(s.get('commercial_stage') or '').replace('|', '｜')}｜{str(s.get('unit_economics') or '').replace('|', '｜')} | "
                f"{str(s.get('evidence_tier') or '').replace('|', '｜')} |"
            )
        lines.append("")

    if funding.get("rotation_summary") or funding.get("deals"):
        lines.extend(["### 2.2 一二级市场资金流向与重点融资记录", ""])
        for r in funding.get("rotation_summary") or []:
            lines.append(f"- **{r.get('layer')}**（{r.get('trend')} · {r.get('share_hint')}）：{r.get('essence')}")
        if funding.get("deals"):
            lines.extend(
                [
                    "",
                    "| 企业 | 区域 | 环节 | 轮次与金额 | 估值/规模 | 主要投资方 | 时间 | 备注 |",
                    "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
                ]
            )
            for d in funding.get("deals") or []:
                lines.append(
                    f"| **{str(d.get('entity') or '').replace('|', '｜')}** | {d.get('region')} | {d.get('layer')} | "
                    f"{str(d.get('round_and_amount') or '').replace('|', '｜')} | "
                    f"{str(d.get('valuation_or_scale') or '').replace('|', '｜')} | "
                    f"{str(d.get('key_backers') or '').replace('|', '｜')} | {d.get('date')} | "
                    f"{str(d.get('essence_note') or '').replace('|', '｜')} |"
                )
        lines.append("")

    if agi_list:
        lines.extend(
            [
                "### 2.3 AI 与大模型关键进展及物理能力边界",
                "",
                "| 重要进展 | 机构 | 日期 | 解决的问题 | 可替代的旧方案 | 仍需真机攻关的硬门槛 |",
                "| :--- | :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for a in agi_list:
            lines.append(
                f"| **{str(a.get('milestone') or '').replace('|', '｜')}** | {a.get('org')} | {a.get('date')} | "
                f"{str(a.get('capability_leap') or '').replace('|', '｜')} | "
                f"{str(a.get('absorbed_stack') or '').replace('|', '｜')} | "
                f"**{str(a.get('remaining_moat') or '').replace('|', '｜')}** |"
            )
        lines.append("")

    lines.extend(["## 三、政策与标准：政策支持方向解读、50 子门类矩阵与近期公示窗口", ""])
    if fw.get("policy_via_standards"):
        lines.extend(["### 3.1 从标准推进与起草结构看国家产业政策支持重点", ""])
        for pol in fw.get("policy_via_standards") or []:
            codes_str = "、".join(f"`{c}`" for c in (pol.get("linked_standard_codes") or []))
            lines.extend(
                [
                    f"- **{pol.get('policy_intent_title')}**（关联标准：{codes_str or '—'}）",
                    f"  - 表面标准动作：{pol.get('surface_standard_signal')}",
                    f"  - 底层政策意图：{pol.get('underlying_policy_goal')}",
                    f"  - 受益方与壁垒：{pol.get('beneficiaries_and_barriers')}",
                ]
            )
        lines.append("")

    lines.extend(
        [
            f"### 3.2 国家人形机器人产业标准体系（2026版）6 大板块与 50 子门类全景矩阵（{(taxonomy or {}).get('guideline_ref') or GUIDELINE_REF}）",
            "",
            f"总计 6 大板块、50 个二级子门类；当前已映射标准 **{tax_sum.get('mapped_standards_count', 0)}** 项，已覆盖 **{tax_sum.get('covered_subcategories', 0)}** 个子门类，标准空白区（立项机会）**{tax_sum.get('whitespace_subcategories', 0)}** 个，强制性标准红线 **{tax_sum.get('mandatory_count', 0)}** 项。",
            "",
            "| 子门类代码 | 一级板块 | 子门类名称 | 收录数 | 强标数 | 状态标识 | 代表标准示例 |",
            "| :--- | :--- | :--- | :---: | :---: | :--- | :--- |",
        ]
    )

    for p in (taxonomy or {}).get("pillars") or []:
        p_label = f"{p.get('code')} {p.get('name')}"
        for sub in p.get("subcategories") or []:
            samples = sub.get("sample_standards") or []
            sample_txt = (
                f"{samples[0].get('code') or ''} {samples[0].get('title') or ''}".strip()
                if samples
                else "—"
            ).replace("|", "｜")
            flag = "**空白区（立项机会）**" if sub.get("is_whitespace") else (
                "**含强标红线**" if int(sub.get("mandatory_count") or 0) > 0 else "已覆盖"
            )
            lines.append(
                f"| `{sub.get('code')}` | {p_label} | **{sub.get('name')}** | {sub.get('count', 0)} | {sub.get('mandatory_count', 0)} | {flag} | {sample_txt} |"
            )

    lines.extend(["", "## 二、正在公示与报批截止倒计时清单", ""])
    if deadlines:
        lines.extend(
            [
                "| 截止日期 | 剩余天数 | 编号/层级 | 当前阶段 | 标准名称 | 归口机构 |",
                "| :--- | :---: | :--- | :--- | :--- | :--- |",
            ]
        )
        for d in deadlines:
            u = safe_url(d.get("url"))
            ttl = f"[{d['title']}]({u})" if u else d["title"]
            lines.append(
                f"| **{d['deadline']}** | 剩 {d['days_left']} 天 | `{d['code']}` | {d['status']} | {ttl.replace('|', '｜')} | {str(d.get('org') or '—').replace('|', '｜')} |"
            )
    else:
        lines.append("当前暂无处于未截止公示期的标准条目。")

    lines.extend(["", "## 三、长期技术路线与商业化核心辩题（正反实证台账）", ""])
    for idx, t in enumerate(theses, start=1):
        lines.extend(
            [
                f"### 3.{idx} [{t.get('category', '路线分歧')}] {t.get('title', '')}",
                "",
                f"- **辩题 ID**：`{t.get('id') or t.get('slug')}` | **置信度**：{t.get('confidence', '中等')} | **更新日期**：{t.get('updated_at', '')}",
                f"- **核心真问题**：{t.get('core_question', '')}",
                f"- **阶段性判断**：{t.get('verdict', '')}",
            ]
        )
        pro_ev = t.get("pro_evidence") or []
        if pro_ev:
            lines.append("- **支持实证**：")
            for ev in pro_ev:
                src = ev.get("source") or "一手来源"
                u = safe_url(ev.get("url"))
                src_md = f"[{src}]({u})" if u else src
                lines.append(f"  - {ev.get('claim', '')}（{src_md}，{ev.get('date', '')}）")
        cnt_ev = t.get("counter_evidence") or []
        if cnt_ev:
            lines.append("- **反方与边界实证**：")
            for ev in cnt_ev:
                src = ev.get("source") or "一手来源"
                u = safe_url(ev.get("url"))
                src_md = f"[{src}]({u})" if u else src
                lines.append(f"  - {ev.get('claim', '')}（{src_md}，{ev.get('date', '')}）")
        rel_stds = t.get("related_standards") or []
        if rel_stds:
            lines.append(f"- **关联标准**：{'；'.join(str(x) for x in rel_stds)}")
        watch = t.get("watch_metrics") or []
        if watch:
            lines.append(f"- **2027 观察指标**：{'；'.join(str(x) for x in watch)}")
        lines.append("")

    lines.extend(
        [
            "## 四、代表性核心标准台账（公开全库）",
            "",
            "| 日期 | 编号/计划号 | 阶段 | 标准名称 | 归口机构 | 主要起草单位 |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
    )
    core_stds = [
        it for it in public_items
        if is_tracked_standard(it) and it.get("relevance") == "core"
    ][:40]
    for it in core_stds:
        dt = _sort_date_key(it) or "—"
        code = str(it.get("std_code") or it.get("plan_code") or it.get("level") or "标准").replace("|", "｜")
        st = str(it.get("status") or "—").replace("|", "｜")
        u = safe_url(it.get("url"))
        ttl = str(it.get("title") or "").replace("|", "｜")
        ttl_cell = f"[{ttl}]({u})" if u else ttl
        org = str(it.get("org") or "—").replace("|", "｜")
        full_orgs = [str(x) for x in (it.get("drafting_orgs") or it.get("drafting_orgs_preview") or []) if str(x).strip()]
        cnt = int(it.get("drafting_orgs_count") or len(full_orgs))
        if full_orgs:
            shown = full_orgs[:6]
            suffix = f" 等共 {cnt} 家" if cnt > len(shown) else f"（共 {cnt} 家）"
            preview_cell = ("、".join(shown) + suffix).replace("|", "｜")
        else:
            preview_cell = f"共 {cnt} 家" if cnt > 0 else "—"
        lines.append(f"| {dt} | `{code}` | {st} | {ttl_cell} | {org} | {preview_cell} |")

    lines.extend(["", "## 五、免费公开深度专题与本周试读周报摘要", ""])
    unlocked_reports: list[tuple[str, dict[str, Any]]] = []
    featured_free_sp = [sp for sp in public_special if not sp.get("locked") and sp.get("featured")]
    chosen_free_sp = featured_free_sp[:1] if featured_free_sp else [sp for sp in public_special if not sp.get("locked")][:1]
    for sp in chosen_free_sp:
        unlocked_reports.append(("special", sp))
    for wk in public_weekly[:1]:
        if not wk.get("locked"):
            unlocked_reports.append(("weekly", wk))

    for period, rep in unlocked_reports:
        key = str(rep.get("key") or "")
        headline = str(rep.get("headline") or rep.get("title") or key)
        deck = str(rep.get("deck") or rep.get("summary") or "")
        md_body = sanitize_editorial_markdown(str(rep.get("markdown") or ""))
        excerpt = _cap_text(md_body, 4800) if md_body else ""
        lines.extend(
            [
                f"### [{period.upper()}] {headline}（`{key}`）",
                "",
                f"- **永久阅读链接**：{base}/?view=reports&tab={period}&key={key}",
            ]
        )
        if rep.get("date_range"):
            lines.append(f"- **覆盖周期**：{rep.get('date_range')}")
        if deck:
            lines.append(f"- **核心导读**：{deck}")
        if excerpt:
            lines.extend(["", excerpt])
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def build_atom_feed_xml(
    *,
    generated_at: str,
    public_items: list[dict[str, Any]],
    public_special: list[dict[str, Any]],
    public_weekly: list[dict[str, Any]],
    base_url: str = "https://robotics.elizen.me",
) -> str:
    """Build valid Atom 1.0 XML feed of unlocked free reports & latest public core signals."""
    base = base_url.rstrip("/")
    feed_updated = _to_rfc3339(generated_at, now_iso())

    feed = ET.Element("feed", {"xmlns": "http://www.w3.org/2005/Atom", "xml:lang": "zh-CN"})
    ET.SubElement(feed, "title").text = "具身智能与标准动态雷达 · Embodied AI & Standard Radar"
    ET.SubElement(feed, "subtitle").text = (
        "标委会 · 国家与国际标准 · 部委政策 · 头部本体企业 · 前沿具身研究与深度专题"
    )
    ET.SubElement(feed, "id").text = f"{base}/"
    ET.SubElement(feed, "link", {"href": f"{base}/", "rel": "alternate", "type": "text/html"})
    ET.SubElement(
        feed, "link", {"href": f"{base}/feed.xml", "rel": "self", "type": "application/atom+xml"}
    )
    ET.SubElement(feed, "updated").text = feed_updated
    author = ET.SubElement(feed, "author")
    ET.SubElement(author, "name").text = "具身智能与标准动态雷达"
    ET.SubElement(author, "uri").text = f"{base}/"

    # 1. Unlocked free special reports & latest unlocked weekly report
    for period, pool in (("special", public_special), ("weekly", public_weekly)):
        for rep in pool:
            if rep.get("locked"):
                continue
            key = str(rep.get("key") or "").strip()
            if not key:
                continue
            rep_url = f"{base}/?view=reports&tab={period}&key={key}"
            entry = ET.SubElement(feed, "entry")
            ET.SubElement(entry, "id").text = f"urn:robotics-elizen-me:report:{period}:{key}"
            ET.SubElement(entry, "title").text = str(rep.get("headline") or rep.get("title") or key)
            ET.SubElement(entry, "link", {"href": rep_url, "rel": "alternate", "type": "text/html"})
            dr = str(rep.get("date_range") or "")
            date_tail = dr.split("~")[-1].strip() if "~" in dr else dr
            ET.SubElement(entry, "updated").text = _to_rfc3339(date_tail, feed_updated)
            ET.SubElement(entry, "category", {"term": f"report:{period}"})
            summary_txt = str(
                rep.get("deck")
                or rep.get("summary")
                or _extract_preview_markdown(str(rep.get("markdown") or ""), max_paragraphs=1)
                or ""
            )
            ET.SubElement(entry, "summary", {"type": "text"}).text = _cap_text(summary_txt, 360)

    # 2. Latest public core signals
    core_signals = [it for it in public_items if it.get("relevance") == "core"][:25]
    for it in core_signals:
        iid = str(it.get("id") or it.get("project_key") or "").strip()
        ext_url = safe_url(it.get("url")) or f"{base}/?item={iid}"
        code = str(it.get("std_code") or it.get("plan_code") or "").strip()
        raw_title = str(it.get("title") or "").strip()
        if not raw_title:
            continue
        display_title = f"[{code}] {raw_title}" if code and code not in raw_title else raw_title

        entry = ET.SubElement(feed, "entry")
        ET.SubElement(entry, "id").text = f"urn:robotics-elizen-me:item:{iid or hashlib.sha1(ext_url.encode('utf-8')).hexdigest()[:16]}"
        ET.SubElement(entry, "title").text = display_title
        ET.SubElement(entry, "link", {"href": ext_url, "rel": "alternate"})
        ET.SubElement(entry, "updated").text = _to_rfc3339(
            str(it.get("published_at") or _sort_date_key(it) or ""), feed_updated
        )
        tr = str(it.get("track") or "standard")
        ET.SubElement(entry, "category", {"term": tr})
        meta_prefix = " · ".join(
            x for x in (str(it.get("org") or it.get("source_name") or ""), str(it.get("status") or "")) if x
        )
        body_sum = str(it.get("summary") or "")
        full_sum = f"{meta_prefix} — {body_sum}" if (meta_prefix and body_sum) else (body_sum or meta_prefix)
        ET.SubElement(entry, "summary", {"type": "text"}).text = _cap_text(full_sum, 320)

    ET.indent(feed, space="  ")
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(feed, encoding="unicode") + "\n"


def build_openapi_spec(*, base_url: str = "https://robotics.elizen.me") -> dict[str, Any]:
    """Build OpenAPI 3.1.0 specification for Radar Edge & Local REST API v1."""
    base = base_url.rstrip("/")
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "具身智能与标准动态雷达 API (Embodied AI & Standard Radar)",
            "version": "1.1.0",
            "summary": "最新动态简报、行业判断、出货与融资台账、公开标准全库、50子门类矩阵与产品合规自检接口",
            "description": (
                "免费开放全站最新动态简报、四个维度行业判断、整机出货与投融资核实台账、完整标准库（含全部起草单位与状态节点）、"
                "国家人形机器人产业标准体系 50 子门类矩阵与产品合规自检接口；深度研报历史专栏全文通过订阅凭证鉴权访问。"
            ),
        },
        "servers": [
            {"url": base, "description": "Cloudflare Edge Production API"},
            {"url": "http://127.0.0.1:8765", "description": "Local Stdlib Radar Server"},
        ],
        "components": {
            "securitySchemes": {
                "ProBearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "rbt_live_<hex>",
                    "description": "Pro / Team 订阅访问令牌（Authorization: Bearer rbt_live_...）",
                }
            }
        },
        "paths": {
            "/api/v1/pulse": {
                "get": {
                    "operationId": "getRadarPulse",
                    "summary": "获取雷达实时脉搏、五赛道计数、封面专题与紧急公示倒计时",
                    "responses": {
                        "200": {
                            "description": "实时脉搏快照 JSON",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        }
                    },
                }
            },
            "/api/v1/deadlines": {
                "get": {
                    "operationId": "listOpenDeadlines",
                    "summary": "查询当前处于立项公示、征求意见或报批公示期的标准倒计时",
                    "parameters": [
                        {
                            "name": "max_days",
                            "in": "query",
                            "required": False,
                            "schema": {"type": "integer", "minimum": 0, "default": 90},
                            "description": "最大剩余天数过滤",
                        }
                    ],
                    "responses": {
                        "200": {
                            "description": "按剩余天数升序排列的公示清单",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        }
                    },
                }
            },
            "/api/v1/theses": {
                "get": {
                    "operationId": "listDebateTheses",
                    "summary": "查询长期技术与商业路线分歧及正反实证台账",
                    "parameters": [
                        {
                            "name": "lens",
                            "in": "query",
                            "required": False,
                            "schema": {
                                "type": "string",
                                "enum": ["agi", "tech_industry", "market", "standard_policy"],
                            },
                            "description": "按四个分析维度筛选（agi / tech_industry / market / standard_policy）",
                        },
                        {
                            "name": "category",
                            "in": "query",
                            "required": False,
                            "schema": {"type": "string"},
                            "description": "按类别筛选（如 模型路线、世界模型、硬件形态、端侧算力）",
                        },
                        {
                            "name": "q",
                            "in": "query",
                            "required": False,
                            "schema": {"type": "string"},
                            "description": "关键词模糊检索",
                        },
                    ],
                    "responses": {
                        "200": {
                            "description": "核心路线分歧数组",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        }
                    },
                }
            },
            "/api/v1/framework": {
                "get": {
                    "operationId": "getIndustryJudgmentFramework",
                    "summary": "查询四个分析维度、细分方向落地进度评估、现象拆解案例与政策标准解读",
                    "parameters": [
                        {
                            "name": "diagnosis",
                            "in": "query",
                            "required": False,
                            "schema": {"type": "string", "enum": list(VALID_DIAGNOSIS_CODES)},
                            "description": "按状态筛选（inflection / engineering_gap / stack_shift / hype_risk 或 开始落地 / 卡在工程关 / 路线在变 / 宣传过热）",
                        },
                        {
                            "name": "chain",
                            "in": "query",
                            "required": False,
                            "schema": {"type": "string", "enum": list(VALID_CHAIN_IDS)},
                            "description": "按分析维度筛选（agi_to_ceiling / tech_to_industry / market_to_reality / standard_to_policy）",
                        },
                        {
                            "name": "q",
                            "in": "query",
                            "required": False,
                            "schema": {"type": "string"},
                            "description": "关键词检索",
                        },
                    ],
                    "responses": {
                        "200": {
                            "description": "行业判断与细分方向评估结果",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        }
                    },
                }
            },
            "/api/v1/market": {
                "get": {
                    "operationId": "getMarketRealityLedgers",
                    "summary": "查询整机厂商出货核实台账、一二级市场资金流向与大模型能力边界",
                    "parameters": [
                        {
                            "name": "section",
                            "in": "query",
                            "required": False,
                            "schema": {
                                "type": "string",
                                "enum": ["all", "shipments", "funding", "agi"],
                                "default": "all",
                            },
                            "description": "台账分区筛选",
                        },
                        {
                            "name": "q",
                            "in": "query",
                            "required": False,
                            "schema": {"type": "string"},
                            "description": "按企业、产品、投资方或模型关键词检索",
                        },
                    ],
                    "responses": {
                        "200": {
                            "description": "出货核实台账、投融资记录与大模型进展数据",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        }
                    },
                }
            },
            "/api/v1/standards": {
                "get": {
                    "operationId": "getPublicStandardsLibrary",
                    "summary": "免费查询完整公开标准库、全部起草单位名单、历次状态变更节点与参与单位排行",
                    "parameters": [
                        {
                            "name": "stage",
                            "in": "query",
                            "required": False,
                            "schema": {"type": "string"},
                            "description": "按生命周期阶段筛选（如 拟立项 / 正在审批 / 现行）",
                        },
                        {
                            "name": "org",
                            "in": "query",
                            "required": False,
                            "schema": {"type": "string"},
                            "description": "按起草单位或归口标委会名称反查",
                        },
                        {
                            "name": "q",
                            "in": "query",
                            "required": False,
                            "schema": {"type": "string"},
                            "description": "按标准号、计划号或标题关键词检索",
                        },
                    ],
                    "responses": {
                        "200": {
                            "description": "完整公开标准库与参与单位统计",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        }
                    },
                }
            },
            "/api/leads/subscribe": {
                "post": {
                    "operationId": "subscribeWeeklyBriefing",
                    "summary": "免费登记邮箱订阅每周重点动态汇总",
                    "responses": {
                        "200": {
                            "description": "订阅登记成功",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        },
                        "400": {"description": "邮箱格式无效"},
                    },
                }
            },
            "/api/v1/taxonomy": {
                "get": {
                    "operationId": "getStandardTaxonomy",
                    "summary": "查询《国家人形机器人产业标准体系建设指南（2026版）》6大板块与50子门类矩阵",
                    "parameters": [
                        {
                            "name": "pillar",
                            "in": "query",
                            "required": False,
                            "schema": {"type": "string", "enum": ["A", "B", "C", "D", "E", "F"]},
                            "description": "可选过滤单个一级板块（A..F）",
                        }
                    ],
                    "responses": {
                        "200": {
                            "description": "50子门类标准覆盖与空白立项机会分布",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        }
                    },
                }
            },
            "/api/v1/compliance": {
                "get": {
                    "operationId": "evaluateProductCompliance",
                    "summary": "按本体构型、目标市场与关键子系统生成产品合规清单与 Markdown 底稿",
                    "parameters": [
                        {
                            "name": "morphology",
                            "in": "query",
                            "required": False,
                            "schema": {
                                "type": "string",
                                "enum": [m["id"] for m in COMPLIANCE_MORPHOLOGIES],
                                "default": "biped_humanoid",
                            },
                        },
                        {
                            "name": "market",
                            "in": "query",
                            "required": False,
                            "schema": {
                                "type": "string",
                                "enum": [m["id"] for m in COMPLIANCE_MARKETS],
                                "default": "cn",
                            },
                        },
                        {
                            "name": "subsystems",
                            "in": "query",
                            "required": False,
                            "schema": {"type": "string"},
                            "description": "逗号分隔的子系统 ID（"
                            + ", ".join(s["id"] for s in COMPLIANCE_SUBSYSTEMS)
                            + "）",
                        },
                    ],
                    "responses": {
                        "200": {
                            "description": "匹配合规条款、强标红线计数、紧急公示窗口与 Markdown 审计底稿",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        }
                    },
                }
            },
            "/api/v1/pro/standards": {
                "get": {
                    "operationId": "getProStandardsAtlas",
                    "summary": "获取完整起草单位阵营与多节点生命周期时间线（需 Pro 鉴权）",
                    "security": [{"ProBearerAuth": []}],
                    "responses": {
                        "200": {
                            "description": "完整 Pro 标准图谱数据",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        },
                        "401": {"description": "未提供有效 Pro 订阅凭证"},
                    },
                }
            },
            "/api/v1/pro/digests": {
                "get": {
                    "operationId": "getProDigestsArchive",
                    "summary": "获取全量月度深度复盘、专题与往期周报全文（需 Pro 鉴权）",
                    "security": [{"ProBearerAuth": []}],
                    "responses": {
                        "200": {
                            "description": "完整 Pro 研报档案数据",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        },
                        "401": {"description": "未提供有效 Pro 订阅凭证"},
                    },
                }
            },
        },
    }


def write_ai_native_artifacts(
    root_dir: str | Path,
    *,
    generated_at: str,
    public_items: list[dict[str, Any]],
    taxonomy: dict[str, Any],
    theses: list[dict[str, Any]],
    public_special: list[dict[str, Any]],
    public_weekly: list[dict[str, Any]],
    framework: dict[str, Any] | None = None,
    base_url: str = "https://robotics.elizen.me",
) -> dict[str, Path]:
    """Write root-level `llms.txt`, `llms-full.txt`, `feed.xml`, and `openapi.json` atomically."""
    root = Path(root_dir)
    root.mkdir(parents=True, exist_ok=True)

    llms_path = root / "llms.txt"
    llms_full_path = root / "llms-full.txt"
    feed_path = root / "feed.xml"
    openapi_path = root / "openapi.json"

    _write_text_atomic(
        llms_path,
        build_llms_txt_content(
            generated_at=generated_at,
            public_items=public_items,
            taxonomy=taxonomy,
            theses=theses,
            public_special=public_special,
            public_weekly=public_weekly,
            framework=framework,
            base_url=base_url,
        ),
    )
    _write_text_atomic(
        llms_full_path,
        build_llms_full_txt_content(
            generated_at=generated_at,
            public_items=public_items,
            taxonomy=taxonomy,
            theses=theses,
            public_special=public_special,
            public_weekly=public_weekly,
            framework=framework,
            base_url=base_url,
        ),
    )
    _write_text_atomic(
        feed_path,
        build_atom_feed_xml(
            generated_at=generated_at,
            public_items=public_items,
            public_special=public_special,
            public_weekly=public_weekly,
            base_url=base_url,
        ),
    )
    _write_json_atomic(openapi_path, build_openapi_spec(base_url=base_url), compact=False)

    return {
        "llms_txt": llms_path,
        "llms_full_txt": llms_full_path,
        "feed_xml": feed_path,
        "openapi_json": openapi_path,
    }


def export_public_site(
    site_dir: str | Path,
    out_dir: str | Path,
    *,
    pro_dir: str | Path | None = None,
    editorial_path: str | Path | None = None,
) -> dict[str, Path]:
    """Build sanitized public site (dist-public/) AND optional private Pro KV bundle (dist-pro/).

    Security boundary:
    - Public `dist-public/data/radar.json` strips full `drafting_orgs` arrays and full multi-node `events`
      from standard records (exposing only count + top 3 preview names) so non-subscribers cannot scrape
      Pro data from public endpoints.
    - Public `dist-public/data/digests.json` exposes full cleaned text ONLY for the latest weekly report
      (free trial); monthly and older weekly reports expose title + 2-paragraph preview only.
    - Full Pro standards & full digests are written ONLY to `pro_dir` (never inside `dist-public/`)
      so Cloudflare Pages never serves them as static assets; only the authenticated Worker serves them.
    """
    src_site = Path(site_dir)
    dst_site = Path(out_dir)
    src_data = src_site / "data"

    if not (src_site / "index.html").is_file():
        raise FileNotFoundError(f"未找到前端入口文件: {src_site / 'index.html'}")

    if dst_site.exists():
        shutil.rmtree(dst_site)
    dst_site.mkdir(parents=True, exist_ok=True)
    if (src_site / "assets").is_dir():
        shutil.copytree(src_site / "assets", dst_site / "assets")

    index_html = (src_site / "index.html").read_text(encoding="utf-8")
    js_hash = ""
    css_hash = ""
    fonts_css_hash = ""
    app_js_file = dst_site / "assets/app.js"
    if app_js_file.is_file():
        js_min = _minify_js(app_js_file.read_text(encoding="utf-8"))
        app_js_file.write_text(js_min, encoding="utf-8")
        js_hash = hashlib.sha256(js_min.encode("utf-8")).hexdigest()[:10]
        index_html = index_html.replace("./assets/app.js", f"./assets/app.js?v={js_hash}")
    app_css_file = dst_site / "assets/app.css"
    if app_css_file.is_file():
        css_raw = app_css_file.read_text(encoding="utf-8")
        css_min = _minify_css(css_raw)
        css_hash = hashlib.sha256(css_min.encode("utf-8")).hexdigest()[:10]
        # Write minified CSS for backward compatibility & direct fetches, AND inline into index.html
        app_css_file.write_text(css_min, encoding="utf-8")
        link_tag = '<link rel="stylesheet" href="./assets/app.css" />'
        inline_tag = f'<style id="radar-inline-css">{css_min}</style>'
        if link_tag in index_html:
            index_html = index_html.replace(link_tag, inline_tag)
        else:
            index_html = index_html.replace("./assets/app.css", f"./assets/app.css?v={css_hash}")
    fonts_css_file = dst_site / "assets/fonts.css"
    if fonts_css_file.is_file():
        fonts_css_hash = hashlib.sha256(fonts_css_file.read_bytes()).hexdigest()[:10]
        index_html = index_html.replace("./assets/fonts.css", f"./assets/fonts.css?v={fonts_css_hash}")
    # Inject modulepreload hint if not already present
    if js_hash and "rel=\"modulepreload\"" not in index_html:
        index_html = index_html.replace(
            "</head>",
            f'  <link rel="modulepreload" href="./assets/app.js?v={js_hash}" />\n</head>',
        )
    (dst_site / "index.html").write_text(_minify_html(index_html), encoding="utf-8")

    sw_src = src_site / "sw.js"
    if sw_src.is_file():
        precache_urls: list[str] = ["/"]
        if js_hash:
            precache_urls.append(f"/assets/app.js?v={js_hash}")
        fonts_dir = dst_site / "assets/fonts"
        if fonts_dir.is_dir():
            for fp in sorted(fonts_dir.glob("*.woff2")):
                precache_urls.append(f"/assets/fonts/{fp.name}")
        sw_ver = hashlib.sha256(
            f"{js_hash}:{css_hash}:{fonts_css_hash}:{len(precache_urls)}".encode("utf-8")
        ).hexdigest()[:10]
        sw_text = (
            sw_src.read_text(encoding="utf-8")
            .replace("__SW_VERSION__", sw_ver)
            .replace("/*__SW_PRECACHE__*/[]", json.dumps(precache_urls, ensure_ascii=False))
        )
        (dst_site / "sw.js").write_text(sw_text, encoding="utf-8")

    (dst_site / ".nojekyll").write_text("", encoding="utf-8")
    (dst_site / "404.html").write_text(
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>404 Not Found</title></head>'
        '<body><h1>404 Not Found</h1><p><a href="/">返回首页</a></p></body></html>\n',
        encoding="utf-8",
    )
    (dst_site / "_redirects").write_text(
        "/data/sources.json /404.html 404\n"
        "/data/feedback_profile.json /404.html 404\n"
        "/data/feedback.json /404.html 404\n"
        "/data/pro-standards.json /404.html 404\n"
        "/data/pro-digests.json /404.html 404\n",
        encoding="utf-8",
    )
    (dst_site / "_headers").write_text(
        "/assets/*\n  Cache-Control: public, max-age=31536000, immutable\n\n"
        "/sw.js\n  Cache-Control: public, max-age=0, must-revalidate\n\n"
        "/data/*\n  Cache-Control: public, max-age=120, stale-while-revalidate=600\n\n"
        "/llms.txt\n  Content-Type: text/plain; charset=utf-8\n  Access-Control-Allow-Origin: *\n\n"
        "/llms-full.txt\n  Content-Type: text/plain; charset=utf-8\n  Access-Control-Allow-Origin: *\n\n"
        "/feed.xml\n  Content-Type: application/atom+xml; charset=utf-8\n  Access-Control-Allow-Origin: *\n\n"
        "/openapi.json\n  Content-Type: application/json; charset=utf-8\n  Access-Control-Allow-Origin: *\n",
        encoding="utf-8",
    )

    dst_data = dst_site / "data"
    dst_data.mkdir(parents=True, exist_ok=True)

    meta_raw = _read_json_optional(src_data / "meta.json")
    radar_raw = _read_json_optional(src_data / "radar.json")
    changes_raw = _read_json_optional(src_data / "changes.json")
    digests_raw = _read_json_optional(src_data / "digests.json")
    wire_raw = _read_json_optional(src_data / "wire.json")

    ts = str(meta_raw.get("generated_at") or radar_raw.get("generated_at") or now_iso())

    full_sanitized_items: list[dict[str, Any]] = []
    public_items: list[dict[str, Any]] = []
    public_items_raw_order: list[dict[str, Any]] = []
    track_counts = {"committee": 0, "standard": 0, "policy": 0, "industry": 0, "tech": 0}

    for raw_item in radar_raw.get("items") or []:
        if not isinstance(raw_item, dict):
            continue
        fb = raw_item.get("feedback")
        if isinstance(fb, dict) and fb.get("vote") == "down":
            continue
        cleaned_full = enrich_item_presentation(
            {k: v for k, v in raw_item.items() if k not in _PUBLIC_INTERNAL_ITEM_KEYS}
        )
        full_sanitized_items.append(cleaned_full)

        # Public item: Policy & Standards are 100% free & unlocked (full drafting_orgs & events retained)
        pub_item = dict(cleaned_full)
        d_orgs = [str(x) for x in (pub_item.get("drafting_orgs") or []) if str(x).strip()]
        pub_item["drafting_orgs"] = d_orgs
        pub_item["drafting_orgs_count"] = len(d_orgs)
        if d_orgs:
            pub_item["drafting_orgs_preview"] = d_orgs[:3]
        evs = list(pub_item.get("events") or [])
        pub_item["events_count"] = len(evs)
        public_items_raw_order.append(pub_item)
        public_items.append(_slim_public_item(pub_item))

        tr = str(pub_item.get("track") or "")
        if tr in track_counts:
            track_counts[tr] += 1

    # Sort public items once (newest first) so bootstrap/videos/archive share deterministic order
    sorted_pub = sorted(public_items, key=_sort_date_key, reverse=True)
    doc_core = [it for it in sorted_pub if it.get("media_type") != "video" and it.get("relevance") == "core"]
    doc_all = [it for it in sorted_pub if it.get("media_type") != "video"]
    video_items = [it for it in sorted_pub if it.get("media_type") == "video" and it.get("video_id")]

    boot_counts = {
        "core_docs": len(doc_core),
        "all_docs": len(doc_all),
        "core_tracks": {
            k: sum(1 for it in doc_core if k in (it.get("tracks") or [it.get("track")]))
            for k in ("committee", "standard", "policy", "industry", "tech")
        },
        "all_tracks": {
            k: sum(1 for it in doc_all if k in (it.get("tracks") or [it.get("track")]))
            for k in ("committee", "standard", "policy", "industry", "tech")
        },
        "videos": len(video_items),
        "video_cats": {
            "all": len(video_items),
            "interview": sum(1 for v in video_items if (v.get("video_category") or "interview") == "interview"),
            "demo": sum(1 for v in video_items if v.get("video_category") == "demo"),
            "talk": sum(1 for v in video_items if v.get("video_category") == "talk"),
        },
    }

    # Build compact IW10-friendly bootstrap payload: 16 non-flash core docs + 5 flash picks + up to 8 wire items
    def _slim_boot_item(item: dict[str, Any]) -> dict[str, Any]:
        bi = {k: v for k, v in item.items() if k not in ("tags", "source_id", "level")}
        if "summary" in bi:
            bi["summary"] = _cap_text(bi["summary"], 160)
        if isinstance(bi.get("drafting_orgs"), list) and len(bi["drafting_orgs"]) > 5:
            bi["drafting_orgs"] = bi["drafting_orgs"][:5]
        evs = bi.get("events")
        if isinstance(evs, list) and len(evs) <= 1:
            bi.pop("events", None)
        return bi

    flash_picks = [it for it in sorted_pub if it.get("media_type") != "video" and _is_flash_news(it)][:5]
    flash_id_set = {
        str(it.get("id") or it.get("project_key") or it.get("url") or "")
        for it in flash_picks
    }

    boot_items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for it in doc_core:
        iid = str(it.get("id") or it.get("project_key") or it.get("url") or "")
        if iid in flash_id_set or iid in seen_ids:
            continue
        seen_ids.add(iid)
        boot_items.append(_slim_boot_item(it))
        if len(boot_items) >= 16:
            break
    for it in flash_picks:
        iid = str(it.get("id") or it.get("project_key") or it.get("url") or "")
        if iid not in seen_ids:
            seen_ids.add(iid)
            boot_items.append(_slim_boot_item(it))

    wire_list = list(wire_raw.get("items") or [])[:8] if isinstance(wire_raw.get("items"), list) else []

    analytics = _build_standards_analytics(full_sanitized_items, ts)
    public_standards_summary = {
        "total": len(analytics["standards"]),
        "stage_counts": analytics["stage_counts"],
        "open_deadlines_count": len(analytics["deadlines"]),
        "level_breakdown": analytics["level_breakdown"],
        "deadlines": analytics["deadlines"],
        "top_orgs": analytics["top_orgs"],
        "top_committees": analytics["top_committees"],
        "top_orgs_preview": analytics["top_orgs"][:3],
        "top_committees_preview": analytics["top_committees"][:3],
        "sample_deadlines": analytics["deadlines"][:3],
        "sample_standards": [
            {
                "id": it.get("id") or it.get("project_key"),
                "title": it.get("title") or "",
                "std_code": it.get("std_code") or "",
                "plan_code": it.get("plan_code") or "",
                "status": it.get("status") or "",
                "org": it.get("org") or "",
                "summary": it.get("summary") or "",
                "published_at": it.get("published_at") or it.get("first_seen") or "",
                "drafting_orgs": list(it.get("drafting_orgs") or []),
                "drafting_orgs_count": len(it.get("drafting_orgs") or []),
                "url": it.get("url") or "",
            }
            for it in analytics["standards"][:3]
        ],
    }
    standards_summary = public_standards_summary
    public_standards_full = {
        "generated_at": ts,
        "total": len(analytics["standards"]),
        "stage_counts": analytics["stage_counts"],
        "open_deadlines_count": len(analytics["deadlines"]),
        "level_breakdown": analytics["level_breakdown"],
        "deadlines": analytics["deadlines"],
        "top_orgs": analytics["top_orgs"],
        "top_committees": analytics["top_committees"],
        "items": [_slim_public_item(dict(it)) for it in analytics["standards"]],
    }

    def _clean_digest_entry(entry: dict[str, Any], *, full_text: bool) -> dict[str, Any]:
        d_copy = {k: v for k, v in entry.items() if k != "archived_count"}
        raw_md = str(d_copy.get("markdown") or "")
        if full_text:
            d_copy["markdown"] = sanitize_editorial_markdown(raw_md)
            d_copy["locked"] = False
        else:
            d_copy["markdown"] = ""
            d_copy["preview_markdown"] = _extract_preview_markdown(raw_md)
            d_copy["locked"] = True
        cleaned_items = []
        for d_it in d_copy.get("items") or []:
            if not isinstance(d_it, dict):
                continue
            cleaned_items.append(
                {k: v for k, v in d_it.items() if k not in _PUBLIC_INTERNAL_DIGEST_ITEM_KEYS}
            )
        d_copy["items"] = cleaned_items if full_text else cleaned_items[:5]
        return d_copy

    raw_weekly = [e for e in (digests_raw.get("weekly") or []) if isinstance(e, dict)]
    raw_monthly = [e for e in (digests_raw.get("monthly") or []) if isinstance(e, dict)]
    raw_special = [e for e in (digests_raw.get("special") or []) if isinstance(e, dict)]
    theses_src_doc = _read_json_optional(src_data / "theses.json")
    raw_theses = [
        t
        for t in (
            theses_src_doc.get("theses")
            if isinstance(theses_src_doc.get("theses"), list) and theses_src_doc.get("theses")
            else (digests_raw.get("theses") or [])
        )
        if isinstance(t, dict)
    ]

    # Public digests: latest 1 weekly is 100% free full trial; older weekly & all monthly are preview-only;
    # special dossiers marked free_full=True (or index 0 if none flagged) are full-text free.
    any_sp_free = any(bool(e.get("free_full")) for e in raw_special)
    public_weekly = [
        _clean_digest_entry(e, full_text=(idx == 0)) for idx, e in enumerate(raw_weekly)
    ]
    public_monthly = [_clean_digest_entry(e, full_text=False) for e in raw_monthly]
    public_special = [
        _clean_digest_entry(
            e,
            full_text=(bool(e.get("free_full")) if any_sp_free else idx == 0),
        )
        for idx, e in enumerate(raw_special)
    ]

    # Full Pro digests (strictly written to pro_dir, NEVER inside dist-public/)
    pro_weekly = [_clean_digest_entry(e, full_text=True) for e in raw_weekly]
    pro_monthly = [_clean_digest_entry(e, full_text=True) for e in raw_monthly]
    pro_special = [_clean_digest_entry(e, full_text=True) for e in raw_special]

    public_taxonomy = build_taxonomy_payload(public_items_raw_order, ts, public_safe=True)
    fw_src_doc = _read_json_optional(src_data / "framework.json")
    public_framework = build_framework_payload(
        sorted_pub,
        library_dir=src_site.parent / "library",
        generated_at=ts,
        base_dossier=fw_src_doc if fw_src_doc.get("chains") else None,
    )

    editorial_cfg = _load_editorial_config(editorial_path=editorial_path, site_dir=src_site)
    frontpage = _build_frontpage_payload(
        editorial=editorial_cfg,
        public_special=public_special,
        public_weekly=public_weekly,
        public_monthly=public_monthly,
        theses=raw_theses,
        standards_summary=standards_summary,
        deadlines=analytics["deadlines"],
        video_items=video_items,
        public_items=public_items_raw_order,
        framework=public_framework,
    )

    status_changes_list = list(changes_raw.get("status_changes") or [])
    raw_hp = meta_raw.get("hourly_pulse")
    if isinstance(raw_hp, dict) and raw_hp.get("window_24h") and raw_hp.get("recent_increments") is not None:
        hourly_pulse = dict(raw_hp)
        hourly_pulse["total_projects"] = len(public_items)
        if isinstance(hourly_pulse.get("window_7d"), dict):
            hourly_pulse["window_7d"] = dict(hourly_pulse["window_7d"])
            hourly_pulse["window_7d"]["open_deadlines_count"] = len(analytics["deadlines"])
    else:
        hourly_pulse = build_hourly_pulse_from_items(
            public_items_raw_order,
            ref_ts=ts,
            total_sources=int(
                (meta_raw.get("healthy_sources") or 0)
                + (meta_raw.get("degraded_sources") or 0)
                + (meta_raw.get("error_sources") or 0)
            ),
            healthy_sources=int(meta_raw.get("healthy_sources") or 0),
            status_changes=status_changes_list,
            open_deadlines_count=len(analytics["deadlines"]),
        )

    tab_rollups = public_framework.get("tab_rollups") or {}

    public_meta: dict[str, Any] = {
        "generated_at": ts,
        "total_items": len(public_items),
        "total_projects": len(public_items),
        "tracks": track_counts,
        "digests_count": {
            "weekly": len(public_weekly),
            "monthly": len(public_monthly),
            "special": len(public_special),
        },
        "hourly_pulse": hourly_pulse,
    }
    public_radar: dict[str, Any] = {
        "generated_at": ts,
        "items": public_items,
        "standards_summary": standards_summary,
        "public_standards": public_standards_full,
    }
    public_bootstrap: dict[str, Any] = {
        "generated_at": ts,
        "counts": boot_counts,
        "hourly_pulse": hourly_pulse,
        "tab_rollups": tab_rollups,
        "items": boot_items,
        "wire": wire_list,
        "has_weekly_digest": len(public_weekly) > 0,
        "frontpage": frontpage,
        "standards_summary": {
            "total": standards_summary["total"],
            "open_deadlines_count": standards_summary["open_deadlines_count"],
            "stage_counts": standards_summary["stage_counts"],
        },
        "public_standards": {
            "total": standards_summary["total"],
            "open_deadlines_count": standards_summary["open_deadlines_count"],
            "stage_counts": standards_summary["stage_counts"],
            "level_breakdown": standards_summary["level_breakdown"],
            "deadlines": analytics["deadlines"],
            "top_orgs": analytics["top_orgs"],
            "top_committees": analytics["top_committees"],
        },
    }
    public_videos: dict[str, Any] = {
        "generated_at": ts,
        "items": video_items,
    }
    public_changes: dict[str, Any] = {
        "generated_at": ts,
        "new_items": [],
        "status_changes": status_changes_list,
    }
    public_digests: dict[str, Any] = {
        "generated_at": ts,
        "weekly": public_weekly,
        "monthly": public_monthly,
        "special": public_special,
        "theses": raw_theses,
    }
    public_theses: dict[str, Any] = {
        "version": int(theses_src_doc.get("version") or 1),
        "generated_at": ts,
        "updated_at": str(theses_src_doc.get("updated_at") or ts[:10]),
        "count": len(raw_theses),
        "theses": raw_theses,
    }

    out_paths: dict[str, Path] = {
        "meta": dst_data / "meta.json",
        "bootstrap": dst_data / "bootstrap.json",
        "videos": dst_data / "videos.json",
        "radar": dst_data / "radar.json",
        "standards": dst_data / "standards.json",
        "changes": dst_data / "changes.json",
        "digests": dst_data / "digests.json",
        "theses": dst_data / "theses.json",
        "taxonomy": dst_data / "taxonomy.json",
        "framework": dst_data / "framework.json",
    }
    _write_json_atomic(out_paths["meta"], public_meta, compact=True)
    _write_json_atomic(out_paths["bootstrap"], public_bootstrap, compact=True)
    _write_json_atomic(out_paths["videos"], public_videos, compact=True)
    _write_json_atomic(out_paths["radar"], public_radar, compact=True)
    _write_json_atomic(out_paths["standards"], public_standards_full, compact=True)
    _write_json_atomic(out_paths["changes"], public_changes, compact=True)
    _write_json_atomic(out_paths["digests"], public_digests, compact=True)
    _write_json_atomic(out_paths["theses"], public_theses, compact=True)
    _write_json_atomic(out_paths["taxonomy"], public_taxonomy, compact=True)
    _write_json_atomic(out_paths["framework"], public_framework, compact=True)

    ai_root_paths = write_ai_native_artifacts(
        dst_site,
        generated_at=ts,
        public_items=sorted_pub,
        taxonomy=public_taxonomy,
        theses=raw_theses,
        public_special=public_special,
        public_weekly=public_weekly,
        framework=public_framework,
    )
    out_paths.update(ai_root_paths)

    if wire_raw and isinstance(wire_raw.get("items"), list):
        wire_out = dst_data / "wire.json"
        _write_json_atomic(
            wire_out,
            {
                "generated_at": str(wire_raw.get("generated_at") or ts),
                "items": wire_raw["items"],
            },
            compact=True,
        )
        out_paths["wire"] = wire_out

    if pro_dir is not None:
        p_out = Path(pro_dir)
        p_out.mkdir(parents=True, exist_ok=True)
        pro_std_path = p_out / "pro-standards.json"
        pro_dig_path = p_out / "pro-digests.json"
        _write_json_atomic(
            pro_std_path,
            {
                "generated_at": ts,
                "total": len(analytics["standards"]),
                "stage_counts": analytics["stage_counts"],
                "level_breakdown": analytics["level_breakdown"],
                "deadlines": analytics["deadlines"],
                "top_orgs": analytics["top_orgs"],
                "top_committees": analytics["top_committees"],
                "items": analytics["standards"],
            },
            compact=True,
        )
        _write_json_atomic(
            pro_dig_path,
            {
                "generated_at": ts,
                "weekly": pro_weekly,
                "monthly": pro_monthly,
                "special": pro_special,
                "theses": raw_theses,
            },
            compact=True,
        )
        out_paths["pro_standards"] = pro_std_path
        out_paths["pro_digests"] = pro_dig_path

    return out_paths


# ---------------------------------------------------------------------------
# Cloudflare KV Edge Publishing & Pro Key Management
# ---------------------------------------------------------------------------

DEFAULT_EDGE_SYNC_ENDPOINT = "https://robotics.elizen.me/data/_sync"
DEFAULT_EDGE_ADMIN_ENDPOINT = "https://robotics.elizen.me/api/_admin/keys"
DEFAULT_SYNC_TOKEN_PATH = Path.home() / ".local" / "share" / "standard-tracker" / "sync-token"
_EDGE_OPTIONAL_ORDER = ("videos.json", "standards.json", "bootstrap.json", "framework.json", "theses.json", "taxonomy.json")
_EDGE_ROOT_ARTIFACTS = ("llms.txt", "llms-full.txt", "feed.xml", "openapi.json")
_EDGE_CONTENT_TYPES: dict[str, str] = {
    "llms.txt": "text/plain; charset=utf-8",
    "llms-full.txt": "text/plain; charset=utf-8",
    "feed.xml": "application/atom+xml; charset=utf-8",
}
_EDGE_PUBLISH_ORDER = ("radar.json", "changes.json", "digests.json", "meta.json")
_PRO_PUBLISH_FILES = ("pro-standards.json", "pro-digests.json")


def resolve_sync_token(token: str | None = None) -> str:
    """Resolve edge ingest token: explicit flag > RADAR_SYNC_TOKEN env > ~/.local/share/.../sync-token."""
    if token and token.strip():
        return token.strip()
    env_tok = os.environ.get("RADAR_SYNC_TOKEN", "").strip()
    if env_tok:
        return env_tok
    if DEFAULT_SYNC_TOKEN_PATH.is_file():
        file_tok = DEFAULT_SYNC_TOKEN_PATH.read_text(encoding="utf-8").strip()
        if file_tok:
            return file_tok
    return ""


def publish_public_to_edge(
    data_dir: str | Path,
    *,
    pro_dir: str | Path | None = None,
    include_wire: bool = False,
    endpoint: str = DEFAULT_EDGE_SYNC_ENDPOINT,
    token: str | None = None,
    timeout: int = 30,
    retries: int = 2,
    uploader: Callable[[str, bytes, dict[str, str], int], tuple[int, str]] | None = None,
) -> list[dict[str, Any]]:
    """Push sanitized public JSONs (and optional Pro KV snapshots) to Cloudflare KV via Worker."""
    resolved_token = resolve_sync_token(token)
    if not resolved_token:
        raise ValueError(
            "未找到同步令牌：请通过 --token、环境变量 RADAR_SYNC_TOKEN 或 ~/.local/share/standard-tracker/sync-token 提供。"
        )

    src_dir = Path(data_dir)
    if (src_dir / "data").is_dir() and not (src_dir / "meta.json").is_file():
        src_dir = src_dir / "data"

    payloads: list[tuple[str, bytes]] = []
    # Optional Pro KV payloads pushed first (never visible via /data/* public routes)
    if pro_dir is not None:
        p_dir = Path(pro_dir)
        for p_file in _PRO_PUBLISH_FILES:
            fp = p_dir / p_file
            if fp.is_file():
                raw_bytes = fp.read_bytes()
                parsed = json.loads(raw_bytes.decode("utf-8"))
                if not isinstance(parsed, dict):
                    raise ValueError(f"Pro 数据文件不是 JSON 对象: {fp}")
                payloads.append((p_file, raw_bytes))

    if include_wire:
        wire_fp = src_dir / "wire.json"
        if wire_fp.is_file():
            raw_bytes = wire_fp.read_bytes()
            parsed = json.loads(raw_bytes.decode("utf-8"))
            if isinstance(parsed, dict) and parsed.get("items"):
                payloads.append(("wire.json", raw_bytes))

    if src_dir.name == "data":
        root_dir = src_dir.parent
        for root_file in _EDGE_ROOT_ARTIFACTS:
            rfp = root_dir / root_file
            if rfp.is_file():
                raw_bytes = rfp.read_bytes()
                if not raw_bytes:
                    continue
                if root_file.endswith(".json"):
                    parsed = json.loads(raw_bytes.decode("utf-8"))
                    if not isinstance(parsed, dict):
                        raise ValueError(f"公网规范文件不是 JSON 对象: {rfp}")
                payloads.append((root_file, raw_bytes))

    for opt_file in _EDGE_OPTIONAL_ORDER:
        opt_fp = src_dir / opt_file
        if opt_fp.is_file():
            raw_bytes = opt_fp.read_bytes()
            parsed = json.loads(raw_bytes.decode("utf-8"))
            if not isinstance(parsed, dict):
                raise ValueError(f"公网数据文件不是 JSON 对象: {opt_fp}")
            payloads.append((opt_file, raw_bytes))

    for filename in _EDGE_PUBLISH_ORDER:
        fp = src_dir / filename
        if not fp.is_file():
            raise FileNotFoundError(f"缺少公网数据文件: {fp}")
        raw_bytes = fp.read_bytes()
        parsed = json.loads(raw_bytes.decode("utf-8"))
        if not isinstance(parsed, dict):
            raise ValueError(f"公网数据文件不是 JSON 对象: {fp}")
        payloads.append((filename, raw_bytes))

    base_ep = endpoint.rstrip("/")

    def _default_upload(url: str, body: bytes, headers: dict[str, str], to: int) -> tuple[int, str]:
        req = urllib.request.Request(url, data=body, headers=headers, method="PUT")
        with urllib.request.urlopen(req, timeout=to) as resp:
            return int(getattr(resp, "status", resp.getcode())), resp.read().decode("utf-8", errors="replace")

    do_upload = uploader or _default_upload
    results: list[dict[str, Any]] = []

    for filename, raw_bytes in payloads:
        target_url = f"{base_ep}/{filename}"
        headers = {
            "Authorization": f"Bearer {resolved_token}",
            "Content-Type": _EDGE_CONTENT_TYPES.get(filename, "application/json; charset=utf-8"),
            "User-Agent": "embodied-standard-radar-sync/2.0",
        }
        last_err: Exception | None = None
        for attempt in range(retries + 1):
            try:
                status, resp_text = do_upload(target_url, raw_bytes, headers, timeout)
                if 200 <= status < 300:
                    resp_obj = {}
                    try:
                        resp_obj = json.loads(resp_text)
                    except json.JSONDecodeError:
                        pass
                    results.append(
                        {
                            "file": filename,
                            "bytes": len(raw_bytes),
                            "status": status,
                            "updated_at": resp_obj.get("updated_at") or "",
                        }
                    )
                    last_err = None
                    break
                last_err = RuntimeError(f"HTTP {status}: {resp_text[:200]}")
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as exc:
                last_err = exc
            if attempt < retries:
                time.sleep(1.0 * (attempt + 1))
        if last_err is not None:
            raise RuntimeError(f"上传 {filename} 至 {target_url} 失败: {last_err}") from last_err

    return results


def register_pro_access_key(
    *,
    days: int = 365,
    note: str = "",
    endpoint: str = DEFAULT_EDGE_ADMIN_ENDPOINT,
    token: str | None = None,
    timeout: int = 20,
) -> dict[str, Any]:
    """Generate a new Pro Access Key (`rbt_live_...`) and register its SHA-256 hash in Cloudflare KV."""
    resolved_token = resolve_sync_token(token)
    if not resolved_token:
        raise ValueError("未找到管理员同步令牌（RADAR_SYNC_TOKEN 或本地 sync-token）。")

    plain_key, key_hash = generate_pro_key()
    now = datetime.now(timezone.utc)
    expires_at = (now + timedelta(days=max(1, int(days)))).isoformat(timespec="seconds")

    body = json.dumps(
        {
            "hash": key_hash,
            "active": True,
            "note": note.strip(),
            "created_at": now.isoformat(timespec="seconds"),
            "expires_at": expires_at,
        },
        ensure_ascii=False,
    ).encode("utf-8")

    req = urllib.request.Request(
        endpoint.rstrip("/"),
        data=body,
        headers={
            "Authorization": f"Bearer {resolved_token}",
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "embodied-standard-radar-keygen/2.0",
        },
        method="PUT",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        resp_body = json.loads(resp.read().decode("utf-8"))

    return {
        "key": plain_key,
        "hash": key_hash,
        "note": note.strip(),
        "expires_at": expires_at,
        "edge_response": resp_body,
    }

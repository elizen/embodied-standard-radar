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
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from .digest import list_digests
from .feedback import FeedbackEngine, apply_feedback_to_items
from .models import now_iso
from .research import load_theses
from .storage import RadarStorage


def _write_json_atomic(path: Path, payload: dict[str, Any], *, compact: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    if compact:
        content = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    else:
        content = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    tmp_path.write_text(content, encoding="utf-8")
    os.replace(tmp_path, path)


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


_REDUNDANT_PUBLIC_KEYS = ("thumbnail_url", "first_seen", "last_seen")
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

    paths = {
        "meta": out / "meta.json",
        "radar": out / "radar.json",
        "sources": out / "sources.json",
        "changes": out / "changes.json",
        "feedback_profile": out / "feedback_profile.json",
        "digests": out / "digests.json",
    }
    _write_json_atomic(paths["meta"], meta_payload)
    _write_json_atomic(paths["radar"], radar_payload)
    _write_json_atomic(paths["sources"], sources_payload)
    _write_json_atomic(paths["changes"], changes_payload)
    _write_json_atomic(paths["feedback_profile"], fb_profile)
    _write_json_atomic(paths["digests"], digests_payload)
    # Mirror public-safe editorial curation config for localhost dev server
    ed_cfg = _load_editorial_config(site_dir=out.parent)
    if ed_cfg:
        ed_out = out / "editorial.json"
        _write_json_atomic(ed_out, ed_cfg)
        paths["editorial"] = ed_out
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
        kept_lines.append(cleaned)
    return "\n".join(kept_lines).strip()


def _extract_preview_markdown(markdown: str, max_paragraphs: int = 2) -> str:
    """Return only the leading editorial overview for Pro-gated digests (no full-body leakage)."""
    cleaned = sanitize_editorial_markdown(markdown)
    blocks: list[str] = []
    for line in cleaned.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("# ") or re.match(r"^---+$", stripped):
            continue
        blocks.append(stripped)
        if len(blocks) >= max_paragraphs:
            break
    return "\n\n".join(blocks)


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

    dossiers: list[dict[str, Any]] = []
    if public_weekly and not (cover_period == "weekly" and cover_entry and cover_entry.get("key") == public_weekly[0].get("key")):
        w0 = public_weekly[0]
        dossiers.append({
            "kind": "report",
            "target_tab": "weekly",
            "key": str(w0.get("key") or ""),
            "kicker": "周期周报 · 免费全文试读" if not w0.get("locked") else "周期周报",
            "title": _cap_text(str(w0.get("headline") or w0.get("title") or ""), 44),
            "desc": _cap_text(str(w0.get("deck") or w0.get("summary") or ""), 84),
        })
    if public_monthly:
        m0 = public_monthly[0]
        dossiers.append({
            "kind": "report",
            "target_tab": "monthly",
            "key": str(m0.get("key") or ""),
            "kicker": "月度深度复盘 · Pro" if m0.get("locked") else "月度深度复盘",
            "title": _cap_text(str(m0.get("headline") or m0.get("title") or ""), 44),
            "desc": _cap_text(str(m0.get("deck") or m0.get("summary") or ""), 84),
        })
    if theses:
        dossiers.append({
            "kind": "report",
            "target_tab": "theses",
            "key": "",
            "kicker": f"长期路线分歧台账 · {len(theses)} 项核心命题",
            "title": "正反证据对照：跨期追踪具身行业真问题",
            "desc": _cap_text(
                " / ".join(str(t.get("category") or t.get("title") or "") for t in theses[:3]),
                84,
            ),
        })
    elif standards_summary.get("total"):
        dossiers.append({
            "kind": "standards",
            "target_tab": "coalitions",
            "key": "",
            "kicker": f"标准图谱 · {standards_summary.get('total')} 项核心标准",
            "title": "起草单位与归口标委会全景分布",
            "desc": "追踪国标、行标与国际标准六阶段生命周期及公示倒计时。",
        })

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
        "dossiers": dossiers[:3],
        "deadlines": deadlines[:3],
        "featured_video": featured_video,
        "editor_notes": editor_notes,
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
        "/data/pro-standards.json /404.html 404\n"
        "/data/pro-digests.json /404.html 404\n",
        encoding="utf-8",
    )
    (dst_site / "_headers").write_text(
        "/assets/*\n  Cache-Control: public, max-age=31536000, immutable\n\n"
        "/sw.js\n  Cache-Control: public, max-age=0, must-revalidate\n\n"
        "/data/*\n  Cache-Control: public, max-age=120, stale-while-revalidate=600\n",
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

        # Public free item: strip full drafting_orgs array & multi-node events on standards
        pub_item = dict(cleaned_full)
        d_orgs = list(pub_item.get("drafting_orgs") or [])
        pub_item["drafting_orgs_count"] = len(d_orgs)
        if pub_item.get("track") == "standard" and d_orgs:
            pub_item["drafting_orgs_preview"] = d_orgs[:3]
            pub_item["drafting_orgs"] = []
        evs = list(pub_item.get("events") or [])
        pub_item["events_count"] = len(evs)
        if pub_item.get("track") == "standard" and len(evs) > 1:
            pub_item["events"] = evs[:1]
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

    # Build tiny IW10-friendly bootstrap payload: 16 non-flash core docs + 5 flash picks + up to 8 wire items
    def _slim_boot_item(item: dict[str, Any]) -> dict[str, Any]:
        bi = {k: v for k, v in item.items() if k not in ("tags", "source_id", "level")}
        if "summary" in bi:
            bi["summary"] = _cap_text(bi["summary"], 160)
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
    standards_summary = {
        "total": len(analytics["standards"]),
        "stage_counts": analytics["stage_counts"],
        "open_deadlines_count": len(analytics["deadlines"]),
        "level_breakdown": analytics["level_breakdown"],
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
                "drafting_orgs_count": len(it.get("drafting_orgs") or []),
                "url": it.get("url") or "",
            }
            for it in analytics["standards"][:3]
        ],
    }

    def _clean_digest_entry(entry: dict[str, Any], *, full_text: bool) -> dict[str, Any]:
        d_copy = {k: v for k, v in entry.items() if k != "archived_count"}
        raw_md = str(d_copy.get("markdown") or "")
        if full_text:
            d_copy["markdown"] = sanitize_editorial_markdown(raw_md)
            d_copy["locked"] = False
        else:
            d_copy["markdown"] = ""
            d_copy["preview_markdown"] = _extract_preview_markdown(raw_md, max_paragraphs=2)
            d_copy["locked"] = True
        cleaned_items = []
        for d_it in d_copy.get("items") or []:
            if not isinstance(d_it, dict):
                continue
            cleaned_items.append(
                {k: v for k, v in d_it.items() if k not in _PUBLIC_INTERNAL_DIGEST_ITEM_KEYS}
            )
        d_copy["items"] = cleaned_items if full_text else cleaned_items[:3]
        return d_copy

    raw_weekly = [e for e in (digests_raw.get("weekly") or []) if isinstance(e, dict)]
    raw_monthly = [e for e in (digests_raw.get("monthly") or []) if isinstance(e, dict)]
    raw_special = [e for e in (digests_raw.get("special") or []) if isinstance(e, dict)]
    raw_theses = [t for t in (digests_raw.get("theses") or []) if isinstance(t, dict)]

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
    )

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
    }
    public_radar: dict[str, Any] = {
        "generated_at": ts,
        "items": public_items,
        "standards_summary": standards_summary,
    }
    public_bootstrap: dict[str, Any] = {
        "generated_at": ts,
        "counts": boot_counts,
        "items": boot_items,
        "wire": wire_list,
        "has_weekly_digest": len(public_weekly) > 0,
        "frontpage": frontpage,
        "standards_summary": {
            "total": standards_summary["total"],
            "open_deadlines_count": standards_summary["open_deadlines_count"],
            "stage_counts": standards_summary["stage_counts"],
        },
    }
    public_videos: dict[str, Any] = {
        "generated_at": ts,
        "items": video_items,
    }
    public_changes: dict[str, Any] = {
        "generated_at": ts,
        "new_items": [],
        "status_changes": list(changes_raw.get("status_changes") or []),
    }
    public_digests: dict[str, Any] = {
        "generated_at": ts,
        "weekly": public_weekly,
        "monthly": public_monthly,
        "special": public_special,
        "theses": raw_theses,
    }

    out_paths: dict[str, Path] = {
        "meta": dst_data / "meta.json",
        "bootstrap": dst_data / "bootstrap.json",
        "videos": dst_data / "videos.json",
        "radar": dst_data / "radar.json",
        "changes": dst_data / "changes.json",
        "digests": dst_data / "digests.json",
    }
    _write_json_atomic(out_paths["meta"], public_meta, compact=True)
    _write_json_atomic(out_paths["bootstrap"], public_bootstrap, compact=True)
    _write_json_atomic(out_paths["videos"], public_videos, compact=True)
    _write_json_atomic(out_paths["radar"], public_radar, compact=True)
    _write_json_atomic(out_paths["changes"], public_changes, compact=True)
    _write_json_atomic(out_paths["digests"], public_digests, compact=True)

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
_EDGE_OPTIONAL_ORDER = ("videos.json", "bootstrap.json")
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
            "Content-Type": "application/json; charset=utf-8",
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

    plain_key = f"rbt_live_{secrets.token_hex(16)}"
    key_hash = hashlib.sha256(plain_key.encode("utf-8")).hexdigest()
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

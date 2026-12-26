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
from .storage import RadarStorage


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    content = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    tmp_path.write_text(content, encoding="utf-8")
    os.replace(tmp_path, path)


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
    """Scan library/weekly and library/monthly and write site/data/digests.json."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    ts = generated_at or now_iso()
    grouped = list_digests(library_dir=library_dir)
    payload: dict[str, Any] = {
        "generated_at": ts,
        "weekly": grouped["weekly"],
        "monthly": grouped["monthly"],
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
    digests_payload: dict[str, Any] = {
        "generated_at": ts,
        "weekly": digests_grouped["weekly"],
        "monthly": digests_grouped["monthly"],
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


def export_public_site(
    site_dir: str | Path,
    out_dir: str | Path,
    *,
    pro_dir: str | Path | None = None,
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
    for rel_asset in ("assets/app.css", "assets/app.js"):
        asset_file = dst_site / rel_asset
        if asset_file.is_file():
            digest = hashlib.sha256(asset_file.read_bytes()).hexdigest()[:10]
            index_html = index_html.replace(f"./{rel_asset}", f"./{rel_asset}?v={digest}")
    (dst_site / "index.html").write_text(index_html, encoding="utf-8")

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
        "/data/*\n  Cache-Control: public, max-age=0, must-revalidate\n",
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
        public_items.append(pub_item)

        tr = str(pub_item.get("track") or "")
        if tr in track_counts:
            track_counts[tr] += 1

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

    # Public digests: latest 1 weekly is 100% free full trial; older weekly & all monthly are preview-only
    public_weekly = [
        _clean_digest_entry(e, full_text=(idx == 0)) for idx, e in enumerate(raw_weekly)
    ]
    public_monthly = [_clean_digest_entry(e, full_text=False) for e in raw_monthly]

    # Full Pro digests (strictly written to pro_dir, NEVER inside dist-public/)
    pro_weekly = [_clean_digest_entry(e, full_text=True) for e in raw_weekly]
    pro_monthly = [_clean_digest_entry(e, full_text=True) for e in raw_monthly]

    public_meta: dict[str, Any] = {
        "generated_at": ts,
        "total_items": len(public_items),
        "total_projects": len(public_items),
        "tracks": track_counts,
        "digests_count": {
            "weekly": len(public_weekly),
            "monthly": len(public_monthly),
        },
    }
    public_radar: dict[str, Any] = {
        "generated_at": ts,
        "items": public_items,
        "standards_summary": standards_summary,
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
    }

    out_paths: dict[str, Path] = {
        "meta": dst_data / "meta.json",
        "radar": dst_data / "radar.json",
        "changes": dst_data / "changes.json",
        "digests": dst_data / "digests.json",
    }
    _write_json_atomic(out_paths["meta"], public_meta)
    _write_json_atomic(out_paths["radar"], public_radar)
    _write_json_atomic(out_paths["changes"], public_changes)
    _write_json_atomic(out_paths["digests"], public_digests)

    if wire_raw and isinstance(wire_raw.get("items"), list):
        wire_out = dst_data / "wire.json"
        _write_json_atomic(
            wire_out,
            {
                "generated_at": str(wire_raw.get("generated_at") or ts),
                "items": wire_raw["items"],
            },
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
        )
        _write_json_atomic(
            pro_dig_path,
            {
                "generated_at": ts,
                "weekly": pro_weekly,
                "monthly": pro_monthly,
            },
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

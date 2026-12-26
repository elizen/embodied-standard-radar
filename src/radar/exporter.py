"""Static JSON exporter for Embodied AI & Standard Radar (site/data/*.json)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import time
import urllib.error
import urllib.request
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
    projects = apply_feedback_to_items(raw_projects, fb_profile, fb_engine.votes)

    sources = storage.list_sources(enabled_only=True)
    if not sources:
        # Fallback to all sources if none marked enabled
        sources = storage.list_sources(enabled_only=False)

    raw_new_items = (
        storage.list_projects(only_new_run_id=latest_run_id)
        if latest_run_id is not None
        else []
    )
    new_items = apply_feedback_to_items(raw_new_items, fb_profile, fb_engine.votes)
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


def sanitize_public_markdown(markdown: str) -> str:
    """Strip local archive file hints from public digest markdown."""
    text = str(markdown or "")
    for pat in _ARCHIVE_MD_PATTERNS:
        text = pat.sub("", text)
    return text


def _read_json_optional(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def export_public_site(
    site_dir: str | Path,
    out_dir: str | Path,
) -> dict[str, Path]:
    """Build a sanitized front-of-house public site directory without backstage data.

    - Copies index.html and assets/ verbatim, adds .nojekyll.
    - Omits sources.json and feedback_profile.json completely.
    - Filters out downvoted items and strips internal scoring/voting/crawl-run/archive metadata.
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

    # Cache-bust static CSS/JS in public index.html using content hashes so browsers
    # never reuse stale 4-hour CDN/browser-cached assets after a deployment.
    index_html = (src_site / "index.html").read_text(encoding="utf-8")
    for rel_asset in ("assets/app.css", "assets/app.js"):
        asset_file = dst_site / rel_asset
        if asset_file.is_file():
            digest = hashlib.sha256(asset_file.read_bytes()).hexdigest()[:10]
            index_html = index_html.replace(f"./{rel_asset}", f"./{rel_asset}?v={digest}")
    (dst_site / "index.html").write_text(index_html, encoding="utf-8")

    (dst_site / ".nojekyll").write_text("", encoding="utf-8")
    (dst_site / "404.html").write_text(
        "<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\"><title>404 Not Found</title></head>"
        "<body><h1>404 Not Found</h1><p><a href=\"/\">返回首页</a></p></body></html>\n",
        encoding="utf-8",
    )
    (dst_site / "_redirects").write_text(
        "/data/sources.json /404.html 404\n/data/feedback_profile.json /404.html 404\n",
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

    ts = str(meta_raw.get("generated_at") or radar_raw.get("generated_at") or now_iso())

    public_items: list[dict[str, Any]] = []
    track_counts = {"committee": 0, "standard": 0, "policy": 0, "industry": 0, "tech": 0}
    for raw_item in radar_raw.get("items") or []:
        if not isinstance(raw_item, dict):
            continue
        fb = raw_item.get("feedback")
        if isinstance(fb, dict) and fb.get("vote") == "down":
            continue
        cleaned = {k: v for k, v in raw_item.items() if k not in _PUBLIC_INTERNAL_ITEM_KEYS}
        public_items.append(cleaned)
        tr = str(cleaned.get("track") or "")
        if tr in track_counts:
            track_counts[tr] += 1

    def _clean_digest_list(entries: Any) -> list[dict[str, Any]]:
        cleaned_list: list[dict[str, Any]] = []
        for entry in entries or []:
            if not isinstance(entry, dict):
                continue
            d_copy = {k: v for k, v in entry.items() if k != "archived_count"}
            if "markdown" in d_copy:
                d_copy["markdown"] = sanitize_public_markdown(str(d_copy.get("markdown") or ""))
            cleaned_items = []
            for d_it in d_copy.get("items") or []:
                if not isinstance(d_it, dict):
                    continue
                cleaned_items.append(
                    {k: v for k, v in d_it.items() if k not in _PUBLIC_INTERNAL_DIGEST_ITEM_KEYS}
                )
            d_copy["items"] = cleaned_items
            cleaned_list.append(d_copy)
        return cleaned_list

    public_weekly = _clean_digest_list(digests_raw.get("weekly"))
    public_monthly = _clean_digest_list(digests_raw.get("monthly"))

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

    out_paths = {
        "meta": dst_data / "meta.json",
        "radar": dst_data / "radar.json",
        "changes": dst_data / "changes.json",
        "digests": dst_data / "digests.json",
    }
    _write_json_atomic(out_paths["meta"], public_meta)
    _write_json_atomic(out_paths["radar"], public_radar)
    _write_json_atomic(out_paths["changes"], public_changes)
    _write_json_atomic(out_paths["digests"], public_digests)
    return out_paths


DEFAULT_EDGE_SYNC_ENDPOINT = "https://robotics.elizen.me/data/_sync"
DEFAULT_SYNC_TOKEN_PATH = Path.home() / ".local" / "share" / "standard-tracker" / "sync-token"
# Publish data payloads before meta.json so readers never observe a newer meta timestamp ahead of radar.json
_EDGE_PUBLISH_ORDER = ("radar.json", "changes.json", "digests.json", "meta.json")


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
    endpoint: str = DEFAULT_EDGE_SYNC_ENDPOINT,
    token: str | None = None,
    timeout: int = 30,
    retries: int = 2,
    uploader: Callable[[str, bytes, dict[str, str], int], tuple[int, str]] | None = None,
) -> list[dict[str, Any]]:
    """Push sanitized public JSON snapshots directly to Cloudflare KV via Worker ingest route.

    Only uploads the 4 whitelisted front-of-house JSON files; never uploads backstage files.
    """
    resolved_token = resolve_sync_token(token)
    if not resolved_token:
        raise ValueError(
            "未找到同步令牌：请通过 --token、环境变量 RADAR_SYNC_TOKEN 或 ~/.local/share/standard-tracker/sync-token 提供。"
        )

    src_dir = Path(data_dir)
    if (src_dir / "data").is_dir() and not (src_dir / "meta.json").is_file():
        src_dir = src_dir / "data"

    # Validate all 4 files exist and contain valid JSON objects before pushing any of them
    payloads: list[tuple[str, bytes]] = []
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

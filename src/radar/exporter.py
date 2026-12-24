"""Static JSON exporter for Embodied AI & Standard Radar (site/data/*.json)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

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

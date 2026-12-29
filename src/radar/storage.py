"""Normalized SQLite storage for Embodied AI & Standard Radar."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Any

from .models import (
    TRACKS,
    NormalizedItem,
    SourceConfig,
    SourceRunReport,
    StatusChange,
    dedupe_attachments,
    dedupe_str_list,
    now_iso,
    stage_rank,
)

DEFAULT_DB_PATH = Path.home() / ".local" / "share" / "standard-tracker" / "standards.db"

# Authoritative adapters whose metadata & status take precedence when merging projects
AUTHORITATIVE_ADAPTERS = {"samr_gb_api"}

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sources (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    track TEXT NOT NULL,
    level TEXT NOT NULL DEFAULT '',
    adapter TEXT NOT NULL,
    url TEXT NOT NULL,
    homepage TEXT NOT NULL DEFAULT '',
    enabled INTEGER NOT NULL DEFAULT 1,
    cadence TEXT NOT NULL DEFAULT 'daily',
    notes TEXT NOT NULL DEFAULT '',
    last_checked TEXT,
    last_success TEXT,
    last_status TEXT,
    last_http_status INTEGER,
    last_latency_ms INTEGER NOT NULL DEFAULT 0,
    last_fetched_count INTEGER NOT NULL DEFAULT 0,
    last_kept_count INTEGER NOT NULL DEFAULT 0,
    last_new_count INTEGER NOT NULL DEFAULT 0,
    consecutive_failures INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    has_ever_succeeded_with_items INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS fetch_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL DEFAULT 'running',
    total_sources INTEGER NOT NULL DEFAULT 0,
    healthy_sources INTEGER NOT NULL DEFAULT 0,
    degraded_sources INTEGER NOT NULL DEFAULT 0,
    error_sources INTEGER NOT NULL DEFAULT 0,
    new_items_count INTEGER NOT NULL DEFAULT 0,
    status_changes_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS source_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES fetch_runs(id) ON DELETE CASCADE,
    source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    checked_at TEXT NOT NULL,
    status TEXT NOT NULL,
    http_status INTEGER,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    fetched_count INTEGER NOT NULL DEFAULT 0,
    kept_count INTEGER NOT NULL DEFAULT 0,
    new_count INTEGER NOT NULL DEFAULT 0,
    consecutive_failures INTEGER NOT NULL DEFAULT 0,
    last_success TEXT,
    error TEXT
);

CREATE TABLE IF NOT EXISTS projects (
    project_key TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    title_norm TEXT NOT NULL,
    track TEXT NOT NULL,
    relevance TEXT NOT NULL DEFAULT 'related',
    level TEXT NOT NULL DEFAULT '',
    std_code TEXT NOT NULL DEFAULT '',
    plan_code TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    org TEXT NOT NULL DEFAULT '',
    drafting_orgs_json TEXT NOT NULL DEFAULT '[]',
    published_at TEXT,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    primary_source_id TEXT NOT NULL,
    primary_source_name TEXT NOT NULL,
    primary_url TEXT NOT NULL,
    attachments_json TEXT NOT NULL DEFAULT '[]',
    tags_json TEXT NOT NULL DEFAULT '[]',
    discovered_run_id INTEGER,
    last_run_id INTEGER
);

CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_key TEXT NOT NULL REFERENCES projects(project_key) ON UPDATE CASCADE ON DELETE CASCADE,
    source_id TEXT NOT NULL REFERENCES sources(id),
    source_name TEXT NOT NULL,
    track TEXT NOT NULL,
    relevance TEXT NOT NULL,
    level TEXT NOT NULL DEFAULT '',
    std_code TEXT NOT NULL DEFAULT '',
    plan_code TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    org TEXT NOT NULL DEFAULT '',
    drafting_orgs_json TEXT NOT NULL DEFAULT '[]',
    published_at TEXT,
    url TEXT NOT NULL UNIQUE,
    attachments_json TEXT NOT NULL DEFAULT '[]',
    tags_json TEXT NOT NULL DEFAULT '[]',
    raw_payload_json TEXT NOT NULL DEFAULT '{}',
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    discovered_run_id INTEGER,
    last_run_id INTEGER
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_key TEXT NOT NULL REFERENCES projects(project_key) ON UPDATE CASCADE ON DELETE CASCADE,
    event_date TEXT NOT NULL,
    event_type TEXT NOT NULL,
    source_id TEXT NOT NULL,
    source_name TEXT NOT NULL,
    url TEXT NOT NULL,
    old_status TEXT,
    new_status TEXT,
    run_id INTEGER,
    created_at TEXT NOT NULL,
    UNIQUE(project_key, event_type, event_date, url)
);

CREATE INDEX IF NOT EXISTS idx_projects_std_code ON projects(std_code);
CREATE INDEX IF NOT EXISTS idx_projects_plan_code ON projects(plan_code);
CREATE INDEX IF NOT EXISTS idx_projects_title_norm ON projects(title_norm);
CREATE INDEX IF NOT EXISTS idx_projects_track ON projects(track);
CREATE INDEX IF NOT EXISTS idx_projects_relevance ON projects(relevance);
CREATE INDEX IF NOT EXISTS idx_projects_status ON projects(status);
CREATE INDEX IF NOT EXISTS idx_projects_discovered_run ON projects(discovered_run_id);
CREATE INDEX IF NOT EXISTS idx_items_project_key ON items(project_key);
CREATE INDEX IF NOT EXISTS idx_items_source_id ON items(source_id);
CREATE INDEX IF NOT EXISTS idx_events_project_key ON events(project_key);
CREATE INDEX IF NOT EXISTS idx_events_run_id ON events(run_id);
CREATE INDEX IF NOT EXISTS idx_source_runs_run_id ON source_runs(run_id);
CREATE INDEX IF NOT EXISTS idx_source_runs_source_id ON source_runs(source_id);

CREATE TABLE IF NOT EXISTS subscribers (
    email TEXT PRIMARY KEY,
    source TEXT NOT NULL DEFAULT 'web',
    created_at TEXT NOT NULL
);
"""

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")


def validate_subscriber_email(raw_email: str) -> str:
    """Normalize and validate subscriber email address."""
    email = str(raw_email or "").strip().lower()
    if not email or len(email) > 254 or not _EMAIL_RE.match(email):
        raise ValueError("请输入有效的邮箱地址")
    return email


def parse_iso_utc(raw_ts: str | None) -> datetime | None:
    """Parse ISO-8601 timestamp or YYYY-MM-DD date into timezone-aware UTC datetime."""
    s = str(raw_ts or "").strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone(timedelta(hours=8)))
        return dt.astimezone(timezone.utc)
    except ValueError:
        m = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})", s)
        if m:
            try:
                return datetime(
                    int(m.group(1)),
                    int(m.group(2)),
                    int(m.group(3)),
                    0,
                    0,
                    0,
                    tzinfo=timezone(timedelta(hours=8)),
                ).astimezone(timezone.utc)
            except ValueError:
                return None
    return None


def classify_item_tab_bucket(item: dict[str, Any]) -> str:
    """Map a radar project/item into one of the 4 top-level incremental rollup buckets."""
    url = str(item.get("url") or item.get("primary_url") or "")
    if (
        item.get("media_type") == "video"
        or item.get("level") == "视频"
        or bool(item.get("video_id"))
        or "youtube.com/watch" in url
        or "youtu.be/" in url
    ):
        return "video"
    tr = str(item.get("track") or "").strip().lower()
    if tr in ("standard", "policy", "committee"):
        return "policy_standard"
    if tr == "industry":
        return "market"
    return "agi_tech"


def build_hourly_pulse_from_items(
    items: list[dict[str, Any]],
    *,
    ref_ts: str | None = None,
    total_sources: int = 0,
    healthy_sources: int = 0,
    last_run: dict[str, Any] | None = None,
    status_changes: list[dict[str, Any]] | None = None,
    open_deadlines_count: int = 0,
) -> dict[str, Any]:
    """Compute `hourly_pulse` incremental rollup from normalized items & status changes."""
    synced_at = str(ref_ts or now_iso())
    ref_dt = parse_iso_utc(synced_at) or datetime.now(timezone.utc)
    cutoff_24h = ref_dt - timedelta(hours=24)
    cutoff_7d = ref_dt - timedelta(days=7)

    clean_items: list[dict[str, Any]] = []
    by_key: dict[str, dict[str, Any]] = {}
    for it in items or []:
        if not isinstance(it, dict):
            continue
        fb = it.get("feedback")
        if isinstance(fb, dict) and fb.get("vote") == "down":
            continue
        clean_items.append(it)
        pk = str(it.get("project_key") or it.get("id") or "")
        if pk:
            by_key[pk] = it

    by_tab_24 = {"agi_tech": 0, "market": 0, "policy_standard": 0, "video": 0}
    by_tab_7d = {"agi_tech": 0, "market": 0, "policy_standard": 0, "video": 0}

    new_candidates: list[tuple[datetime, dict[str, Any]]] = []
    for it in clean_items:
        ing_raw = str(it.get("first_seen") or it.get("published_at") or "")
        ing_dt = parse_iso_utc(ing_raw)
        bucket = classify_item_tab_bucket(it)
        if ing_dt is not None:
            if ing_dt >= cutoff_24h:
                by_tab_24[bucket] += 1
            if ing_dt >= cutoff_7d:
                by_tab_7d[bucket] += 1
            new_candidates.append((ing_dt, it))
        else:
            new_candidates.append(( datetime(1970, 1, 1, tzinfo=timezone.utc), it))

    w24_new = sum(by_tab_24.values())
    w7_new = sum(by_tab_7d.values())

    sc_list = list(status_changes or [])
    w24_sc = 0
    w7_sc = 0
    increment_rows: list[tuple[datetime, dict[str, Any]]] = []
    seen_inc: set[tuple[str, str]] = set()

    for sc in sc_list:
        if not isinstance(sc, dict):
            continue
        pk = str(sc.get("project_key") or "")
        if pk and pk not in by_key and by_key:
            # Skip downvoted or missing projects when full project map is available
            pass
        proj = by_key.get(pk, {})
        changed_raw = str(sc.get("changed_at") or sc.get("created_at") or synced_at)
        ch_dt = parse_iso_utc(changed_raw) or ref_dt
        if ch_dt >= cutoff_24h:
            w24_sc += 1
        if ch_dt >= cutoff_7d:
            w7_sc += 1
        old_st = str(sc.get("old_status") or "").strip()
        new_st = str(sc.get("new_status") or proj.get("status") or "").strip()
        if not old_st or not new_st or old_st == new_st:
            continue
        dedupe_k = (pk or str(sc.get("title") or ""), "status_change")
        if dedupe_k in seen_inc:
            continue
        seen_inc.add(dedupe_k)
        merged_src = proj if proj else {"track": "standard", "url": sc.get("url") or ""}
        pub_str = str(proj.get("published_at") or proj.get("effective_date") or changed_raw[:10])[:10]
        increment_rows.append(
            (
                ch_dt,
                {
                    "id": str(proj.get("id") or pk or sc.get("url") or ""),
                    "project_key": pk,
                    "title": str(sc.get("title") or proj.get("title") or ""),
                    "delta_kind": "status_change",
                    "delta_label": f"状态更新：{old_st}→{new_st}",
                    "tab_bucket": classify_item_tab_bucket(merged_src),
                    "track": str(proj.get("track") or "standard"),
                    "org": str(proj.get("org") or proj.get("source_name") or ""),
                    "ingested_at": changed_raw,
                    "published_at": pub_str,
                    "std_code": str(proj.get("std_code") or proj.get("plan_code") or ""),
                    "status": new_st,
                    "url": str(sc.get("url") or proj.get("url") or ""),
                },
            )
        )

    new_candidates.sort(
        key=lambda pair: (
            pair[0],
            str(pair[1].get("published_at") or "")[:10],
            1 if pair[1].get("relevance") == "core" else 0,
        ),
        reverse=True,
    )
    for ing_dt, it in new_candidates[:24]:
        pk = str(it.get("project_key") or it.get("id") or "")
        dedupe_k = (pk or str(it.get("title") or ""), "new")
        if dedupe_k in seen_inc:
            continue
        seen_inc.add(dedupe_k)
        ing_str = str(it.get("first_seen") or it.get("published_at") or synced_at)
        pub_str = str(it.get("published_at") or it.get("effective_date") or ing_str[:10])[:10]
        increment_rows.append(
            (
                ing_dt,
                {
                    "id": str(it.get("id") or pk or ""),
                    "project_key": pk,
                    "title": str(it.get("title") or ""),
                    "delta_kind": "new",
                    "delta_label": "新入库",
                    "tab_bucket": classify_item_tab_bucket(it),
                    "track": str(it.get("track") or "standard"),
                    "org": str(it.get("org") or it.get("source_name") or ""),
                    "ingested_at": ing_str,
                    "published_at": pub_str,
                    "std_code": str(it.get("std_code") or it.get("plan_code") or ""),
                    "status": str(it.get("status") or ""),
                    "url": str(it.get("url") or it.get("primary_url") or ""),
                },
            )
        )

    increment_rows.sort(key=lambda pair: pair[0], reverse=True)
    recent_increments = [row for _, row in increment_rows[:16]]

    if w24_new > 0 or w24_sc > 0:
        window_label = "最近 24 小时"
        parts = (
            f"AI与技术 {by_tab_24['agi_tech']} · 出货与融资 {by_tab_24['market']} · "
            f"政策与标准 {by_tab_24['policy_standard']} · 访谈视频 {by_tab_24['video']}"
        )
        sc_tail = f"，{w24_sc} 项标准进度更新。" if w24_sc > 0 else "。"
        headline_summary = f"最近 24 小时新收录 {w24_new} 条动态（{parts}）{sc_tail}"
    elif w7_new > 0:
        window_label = "最近一批入库动态"
        parts7 = (
            f"AI与技术 {by_tab_7d['agi_tech']} · 出货与融资 {by_tab_7d['market']} · "
            f"政策与标准 {by_tab_7d['policy_standard']} · 访谈视频 {by_tab_7d['video']}"
        )
        headline_summary = f"最近 24 小时暂无新增；近 7 天累计收录 {w7_new} 条动态（{parts7}）。"
    else:
        window_label = "最近一批入库动态"
        src_part = f"每小时自动巡检 {total_sources} 个公开信源，" if total_sources > 0 else ""
        headline_summary = f"{src_part}当前累计收录 {len(clean_items)} 条动态，以下为最近一批入库记录。"

    lr = last_run or {
        "new_count": w24_new,
        "status_changes_count": w24_sc,
        "started_at": synced_at,
    }

    return {
        "synced_at": synced_at,
        "total_sources": int(total_sources),
        "healthy_sources": int(healthy_sources),
        "total_projects": len(clean_items),
        "window_label": window_label,
        "last_run": {
            "new_count": int(lr.get("new_count") or 0),
            "status_changes_count": int(lr.get("status_changes_count") or 0),
            "started_at": str(lr.get("started_at") or synced_at),
        },
        "window_24h": {
            "new_count": w24_new,
            "status_changes_count": w24_sc,
            "by_tab": by_tab_24,
            "headline_summary": headline_summary,
        },
        "window_7d": {
            "new_count": w7_new,
            "status_changes_count": w7_sc,
            "by_tab": by_tab_7d,
            "open_deadlines_count": int(open_deadlines_count),
        },
        "recent_increments": recent_increments,
    }


def resolve_db_path(cli_db: str | Path | None = None) -> Path:
    """Resolve SQLite path: CLI flag > STANDARD_TRACKER_DB env > ~/.local/share/..."""
    if cli_db is not None and str(cli_db).strip():
        path = Path(str(cli_db).strip()).expanduser()
    elif os.environ.get("STANDARD_TRACKER_DB", "").strip():
        path = Path(os.environ["STANDARD_TRACKER_DB"].strip()).expanduser()
    else:
        path = DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _source_authority(adapter: str, track: str, has_code: bool) -> int:
    """Rank source authority so official standard registries outrank news/committee notices."""
    if adapter in ("samr_gb_api", "std_miit_api"):
        return 4 if track == "standard" else 3
    if track == "standard":
        return 3 if has_code else 2
    return 1


class RadarStorage:
    """SQLite persistence layer for sources, projects, items, events, and run history."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = resolve_db_path(db_path)
        self.conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        try:
            self.conn.execute("PRAGMA journal_mode = WAL")
        except sqlite3.DatabaseError:
            pass
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.executescript(SCHEMA_SQL)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> RadarStorage:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if exc_type is None:
            self.conn.commit()
        else:
            self.conn.rollback()
        self.close()

    # ------------------------------------------------------------------
    # Source registry & run tracking
    # ------------------------------------------------------------------

    def sync_sources(self, sources: list[SourceConfig]) -> None:
        """Upsert configured sources while preserving historical health fields."""
        for src in sources:
            self.conn.execute(
                """
                INSERT INTO sources (
                    id, name, track, level, adapter, url, homepage, enabled, cadence, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    track = excluded.track,
                    level = excluded.level,
                    adapter = excluded.adapter,
                    url = excluded.url,
                    homepage = excluded.homepage,
                    enabled = excluded.enabled,
                    cadence = excluded.cadence,
                    notes = excluded.notes
                """,
                (
                    src.id,
                    src.name,
                    src.track,
                    src.level,
                    src.adapter,
                    src.url,
                    src.homepage,
                    1 if src.enabled else 0,
                    src.cadence,
                    src.notes,
                ),
            )
        self.conn.commit()

    def start_run(self, total_sources: int, started_at: str | None = None) -> int:
        ts = started_at or now_iso()
        cur = self.conn.execute(
            "INSERT INTO fetch_runs (started_at, status, total_sources) VALUES (?, 'running', ?)",
            (ts, total_sources),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def finish_run(
        self,
        run_id: int,
        *,
        healthy_sources: int,
        degraded_sources: int,
        error_sources: int,
        new_items_count: int,
        status_changes_count: int,
        finished_at: str | None = None,
    ) -> None:
        ts = finished_at or now_iso()
        total = healthy_sources + degraded_sources + error_sources
        if total > 0 and error_sources == total:
            run_status = "error"
        elif error_sources > 0 or degraded_sources > 0:
            run_status = "partial"
        else:
            run_status = "ok"
        self.conn.execute(
            """
            UPDATE fetch_runs
            SET finished_at = ?, status = ?,
                healthy_sources = ?, degraded_sources = ?, error_sources = ?,
                new_items_count = ?, status_changes_count = ?
            WHERE id = ?
            """,
            (
                ts,
                run_status,
                healthy_sources,
                degraded_sources,
                error_sources,
                new_items_count,
                status_changes_count,
                run_id,
            ),
        )
        self.conn.commit()

    def record_source_run(
        self,
        run_id: int,
        source: SourceConfig,
        *,
        http_status: int | None,
        latency_ms: int,
        fetched_count: int,
        kept_count: int,
        new_count: int,
        error: str | None,
        checked_at: str | None = None,
    ) -> SourceRunReport:
        """Compute ok/degraded/error status, update rolling failures, and persist."""
        ts = checked_at or now_iso()
        prev = self.conn.execute(
            """
            SELECT consecutive_failures, last_success, has_ever_succeeded_with_items
            FROM sources WHERE id = ?
            """,
            (source.id,),
        ).fetchone()
        prev_failures = int(prev["consecutive_failures"]) if prev else 0
        prev_last_success = prev["last_success"] if prev else None
        had_items_before = bool(prev["has_ever_succeeded_with_items"]) if prev else False

        effective_error = error
        if error:
            status = "error"
            consecutive_failures = prev_failures + 1
            last_success = prev_last_success
            has_items_flag = 1 if had_items_before else 0
        elif (
            http_status is not None
            and 200 <= http_status < 300
            and fetched_count == 0
            and had_items_before
        ):
            status = "degraded"
            effective_error = "HTTP 200 returned 0 items (previously returned items)"
            consecutive_failures = prev_failures + 1
            last_success = prev_last_success
            has_items_flag = 1
        else:
            status = "ok"
            consecutive_failures = 0
            last_success = ts
            has_items_flag = 1 if (had_items_before or fetched_count > 0) else 0

        self.conn.execute(
            """
            INSERT INTO source_runs (
                run_id, source_id, checked_at, status, http_status, latency_ms,
                fetched_count, kept_count, new_count, consecutive_failures, last_success, error
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                source.id,
                ts,
                status,
                http_status,
                latency_ms,
                fetched_count,
                kept_count,
                new_count,
                consecutive_failures,
                last_success,
                effective_error,
            ),
        )
        self.conn.execute(
            """
            UPDATE sources
            SET last_checked = ?,
                last_success = ?,
                last_status = ?,
                last_http_status = ?,
                last_latency_ms = ?,
                last_fetched_count = ?,
                last_kept_count = ?,
                last_new_count = ?,
                consecutive_failures = ?,
                last_error = ?,
                has_ever_succeeded_with_items = ?
            WHERE id = ?
            """,
            (
                ts,
                last_success,
                status,
                http_status,
                latency_ms,
                fetched_count,
                kept_count,
                new_count,
                consecutive_failures,
                effective_error,
                has_items_flag,
                source.id,
            ),
        )
        self.conn.commit()
        return SourceRunReport(
            source_id=source.id,
            source_name=source.name,
            track=source.track,
            adapter=source.adapter,
            url=source.url,
            homepage=source.homepage,
            status=status,
            http_status=http_status,
            latency_ms=latency_ms,
            fetched_count=fetched_count,
            kept_count=kept_count,
            new_count=new_count,
            consecutive_failures=consecutive_failures,
            checked_at=ts,
            last_success=last_success,
            error=effective_error,
        )

    # ------------------------------------------------------------------
    # Project merging, item upsert, and event timeline persistence
    # ------------------------------------------------------------------

    def _find_matching_project(self, item: NormalizedItem) -> sqlite3.Row | None:
        # 1. Exact std_code match
        if item.std_code:
            row = self.conn.execute(
                "SELECT * FROM projects WHERE std_code = ? LIMIT 1", (item.std_code,)
            ).fetchone()
            if row:
                return row

        # 2. Exact plan_code match
        if item.plan_code:
            row = self.conn.execute(
                "SELECT * FROM projects WHERE plan_code = ? LIMIT 1", (item.plan_code,)
            ).fetchone()
            if row:
                return row

        # 3. Direct project_key match
        row = self.conn.execute(
            "SELECT * FROM projects WHERE project_key = ? LIMIT 1", (item.project_key,)
        ).fetchone()
        if row:
            return row

        # 4. Exact normalized title fallback (only if non-trivial and no conflicting codes)
        if item.title_norm and len(item.title_norm) >= 8:
            candidates = self.conn.execute(
                "SELECT * FROM projects WHERE title_norm = ?", (item.title_norm,)
            ).fetchall()
            for cand in candidates:
                if item.std_code and cand["std_code"] and item.std_code != cand["std_code"]:
                    continue
                if item.plan_code and cand["plan_code"] and item.plan_code != cand["plan_code"]:
                    continue
                return cand

        return None

    def _get_source_adapter(self, source_id: str) -> str:
        row = self.conn.execute("SELECT adapter FROM sources WHERE id = ?", (source_id,)).fetchone()
        return str(row["adapter"]) if row else ""

    def upsert_item(
        self,
        item: NormalizedItem,
        *,
        run_id: int,
        seen_at: str | None = None,
        source_adapter: str = "",
    ) -> tuple[str, bool, StatusChange | None]:
        """Upsert a normalized item into projects, items, and events.

        Returns:
            (resolved_project_key, is_new_project, status_change_or_none)
        """
        ts = seen_at or now_iso()
        event_date = item.published_at or ts[:10]
        event_type = item.status or "收录"
        existing = self._find_matching_project(item)

        if existing is None:
            project_key = item.project_key
            self.conn.execute(
                """
                INSERT INTO projects (
                    project_key, title, title_norm, track, relevance, level,
                    std_code, plan_code, status, summary, org, drafting_orgs_json,
                    published_at, first_seen, last_seen,
                    primary_source_id, primary_source_name, primary_url,
                    attachments_json, tags_json, discovered_run_id, last_run_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    project_key,
                    item.title,
                    item.title_norm,
                    item.track,
                    item.relevance,
                    item.level,
                    item.std_code,
                    item.plan_code,
                    item.status,
                    item.summary,
                    item.org,
                    json.dumps(item.drafting_orgs, ensure_ascii=False),
                    item.published_at,
                    ts,
                    ts,
                    item.source_id,
                    item.source_name,
                    item.url,
                    json.dumps(item.attachments, ensure_ascii=False),
                    json.dumps(item.tags, ensure_ascii=False),
                    run_id,
                    run_id,
                ),
            )
            self._upsert_evidence_item(item, project_key, ts, run_id)
            self._insert_event(
                project_key=project_key,
                event_date=event_date,
                event_type=event_type,
                source_id=item.source_id,
                source_name=item.source_name,
                url=item.url,
                old_status=None,
                new_status=item.status or None,
                run_id=run_id,
                created_at=ts,
            )
            return project_key, True, None

        # Merge into existing project
        project_key = str(existing["project_key"])
        # Upgrade project_key if existing was title/plan keyed and incoming provides std_code
        desired_key = item.project_key
        if desired_key != project_key and (
            (desired_key.startswith("std:") and not project_key.startswith("std:"))
            or (desired_key.startswith("plan:") and project_key.startswith("title:"))
        ):
            collision = self.conn.execute(
                "SELECT 1 FROM projects WHERE project_key = ?", (desired_key,)
            ).fetchone()
            if collision is None:
                self.conn.execute(
                    "UPDATE projects SET project_key = ? WHERE project_key = ?",
                    (desired_key, project_key),
                )
                project_key = desired_key

        existing_adapter = self._get_source_adapter(str(existing["primary_source_id"]))
        existing_has_code = bool(existing["std_code"] or existing["plan_code"])
        incoming_has_code = bool(item.std_code or item.plan_code)
        existing_auth = _source_authority(existing_adapter, str(existing["track"]), existing_has_code)
        incoming_auth = _source_authority(source_adapter, item.track, incoming_has_code)
        incoming_more_auth = incoming_auth > existing_auth

        # Merge fields conservatively (never lose existing information)
        merged_relevance = (
            "core" if (existing["relevance"] == "core" or item.relevance == "core") else "related"
        )
        merged_std_code = existing["std_code"] or item.std_code
        if item.std_code and incoming_more_auth:
            merged_std_code = item.std_code
        merged_plan_code = existing["plan_code"] or item.plan_code
        if item.plan_code and incoming_more_auth:
            merged_plan_code = item.plan_code

        merged_level = existing["level"] or item.level
        if item.level and incoming_more_auth:
            merged_level = item.level

        merged_title = existing["title"]
        if (incoming_more_auth and item.title) or (
            len(item.title) > len(existing["title"]) and existing["primary_source_id"] == item.source_id
        ):
            merged_title = item.title

        old_status = str(existing["status"] or "")
        old_rank = stage_rank(old_status)
        new_rank = stage_rank(item.status) if item.status else old_rank
        stage_advances = bool(item.status) and new_rank > old_rank
        stage_regresses = bool(item.status) and new_rank < old_rank

        merged_summary = existing["summary"]
        if item.summary:
            if not existing["summary"]:
                merged_summary = item.summary
            elif stage_advances and incoming_auth >= existing_auth:
                merged_summary = item.summary
            elif not stage_regresses and (
                incoming_more_auth
                or existing["primary_source_id"] == item.source_id
                or len(item.summary) > len(existing["summary"]) + 20
            ):
                merged_summary = item.summary

        merged_org = existing["org"] or item.org
        if item.org and incoming_more_auth:
            merged_org = item.org

        existing_drafting = json.loads(existing["drafting_orgs_json"] or "[]")
        merged_drafting = dedupe_str_list(existing_drafting + item.drafting_orgs)

        existing_attachments = json.loads(existing["attachments_json"] or "[]")
        merged_attachments = dedupe_attachments(existing_attachments + item.attachments)

        existing_tags = json.loads(existing["tags_json"] or "[]")
        merged_tags = dedupe_str_list(existing_tags + item.tags)

        # Published date: keep newest valid official date
        existing_pub = existing["published_at"]
        merged_pub = existing_pub
        if item.published_at and (not existing_pub or item.published_at > existing_pub):
            merged_pub = item.published_at

        # Primary URL/source & track: upgrade when incoming source has higher authority
        primary_source_id = existing["primary_source_id"]
        primary_source_name = existing["primary_source_name"]
        primary_url = existing["primary_url"]
        merged_track = existing["track"]
        if incoming_more_auth:
            merged_track = item.track
            primary_source_id = item.source_id
            primary_source_name = item.source_name
            primary_url = item.url

        # Status change detection:
        # - Never allow a lower lifecycle stage_rank to regress an already-advanced project.
        # - Upgrade primary_source_* when an equally or more authoritative source advances the stage.
        # - Record StatusChange only for genuine between-run transitions.
        old_status = str(existing["status"] or "")
        new_status = old_status
        status_change: StatusChange | None = None
        if item.status and item.status != old_status:
            old_rank = stage_rank(old_status)
            new_rank = stage_rank(item.status)
            if not old_status or old_status.isdigit():
                new_status = item.status
            elif new_rank > old_rank:
                new_status = item.status
                if incoming_auth >= existing_auth:
                    primary_source_id = item.source_id
                    primary_source_name = item.source_name
                    primary_url = item.url
                    if item.track == "standard":
                        merged_track = item.track
                if existing["discovered_run_id"] != run_id:
                    status_change = StatusChange(
                        project_key=project_key,
                        title=merged_title,
                        old_status=old_status,
                        new_status=new_status,
                        changed_at=ts,
                        url=item.url or primary_url,
                    )
            elif new_rank == old_rank and (incoming_more_auth or existing["primary_source_id"] == item.source_id):
                new_status = item.status
                if existing["discovered_run_id"] != run_id and new_rank > 1:
                    status_change = StatusChange(
                        project_key=project_key,
                        title=merged_title,
                        old_status=old_status,
                        new_status=new_status,
                        changed_at=ts,
                        url=item.url or primary_url,
                    )

        self.conn.execute(
            """
            UPDATE projects
            SET title = ?,
                track = ?,
                relevance = ?,
                level = ?,
                std_code = ?,
                plan_code = ?,
                status = ?,
                summary = ?,
                org = ?,
                drafting_orgs_json = ?,
                published_at = ?,
                last_seen = ?,
                primary_source_id = ?,
                primary_source_name = ?,
                primary_url = ?,
                attachments_json = ?,
                tags_json = ?,
                last_run_id = ?
            WHERE project_key = ?
            """,
            (
                merged_title,
                merged_track,
                merged_relevance,
                merged_level,
                merged_std_code,
                merged_plan_code,
                new_status,
                merged_summary,
                merged_org,
                json.dumps(merged_drafting, ensure_ascii=False),
                merged_pub,
                ts,
                primary_source_id,
                primary_source_name,
                primary_url,
                json.dumps(merged_attachments, ensure_ascii=False),
                json.dumps(merged_tags, ensure_ascii=False),
                run_id,
                project_key,
            ),
        )

        self._upsert_evidence_item(item, project_key, ts, run_id)
        inserted_event = self._insert_event(
            project_key=project_key,
            event_date=event_date,
            event_type=event_type,
            source_id=item.source_id,
            source_name=item.source_name,
            url=item.url,
            old_status=status_change.old_status if status_change else None,
            new_status=status_change.new_status if status_change else (item.status or None),
            run_id=run_id,
            created_at=ts,
        )
        if status_change is not None and not inserted_event:
            status_change = None
        return project_key, False, status_change

    def _upsert_evidence_item(
        self, item: NormalizedItem, project_key: str, ts: str, run_id: int
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO items (
                project_key, source_id, source_name, track, relevance, level,
                std_code, plan_code, status, title, summary, org, drafting_orgs_json,
                published_at, url, attachments_json, tags_json, raw_payload_json,
                first_seen, last_seen, discovered_run_id, last_run_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(url) DO UPDATE SET
                project_key = excluded.project_key,
                relevance = CASE
                    WHEN items.relevance = 'core' OR excluded.relevance = 'core' THEN 'core'
                    ELSE excluded.relevance
                END,
                level = COALESCE(NULLIF(excluded.level, ''), items.level),
                std_code = COALESCE(NULLIF(excluded.std_code, ''), items.std_code),
                plan_code = COALESCE(NULLIF(excluded.plan_code, ''), items.plan_code),
                status = COALESCE(NULLIF(excluded.status, ''), items.status),
                title = excluded.title,
                summary = CASE
                    WHEN length(excluded.summary) >= length(items.summary) THEN excluded.summary
                    ELSE items.summary
                END,
                org = COALESCE(NULLIF(excluded.org, ''), items.org),
                drafting_orgs_json = CASE
                    WHEN excluded.drafting_orgs_json != '[]' THEN excluded.drafting_orgs_json
                    ELSE items.drafting_orgs_json
                END,
                published_at = COALESCE(excluded.published_at, items.published_at),
                attachments_json = CASE
                    WHEN excluded.attachments_json != '[]' THEN excluded.attachments_json
                    ELSE items.attachments_json
                END,
                tags_json = excluded.tags_json,
                raw_payload_json = excluded.raw_payload_json,
                last_seen = excluded.last_seen,
                last_run_id = excluded.last_run_id
            """,
            (
                project_key,
                item.source_id,
                item.source_name,
                item.track,
                item.relevance,
                item.level,
                item.std_code,
                item.plan_code,
                item.status,
                item.title,
                item.summary,
                item.org,
                json.dumps(item.drafting_orgs, ensure_ascii=False),
                item.published_at,
                item.url,
                json.dumps(item.attachments, ensure_ascii=False),
                json.dumps(item.tags, ensure_ascii=False),
                json.dumps(item.raw_payload, ensure_ascii=False, default=str),
                ts,
                ts,
                run_id,
                run_id,
            ),
        )

    def _insert_event(
        self,
        *,
        project_key: str,
        event_date: str,
        event_type: str,
        source_id: str,
        source_name: str,
        url: str,
        old_status: str | None,
        new_status: str | None,
        run_id: int,
        created_at: str,
    ) -> bool:
        cur = self.conn.execute(
            """
            INSERT OR IGNORE INTO events (
                project_key, event_date, event_type, source_id, source_name, url,
                old_status, new_status, run_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_key,
                event_date,
                event_type,
                source_id,
                source_name,
                url,
                old_status,
                new_status,
                run_id,
                created_at,
            ),
        )
        return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Read / Query APIs (used by exporter & CLI)
    # ------------------------------------------------------------------

    def get_latest_run(self) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM fetch_runs ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return dict(row) if row else None

    def get_latest_run_id(self) -> int | None:
        row = self.conn.execute("SELECT MAX(id) AS max_id FROM fetch_runs").fetchone()
        if row and row["max_id"] is not None:
            return int(row["max_id"])
        return None

    def list_sources(self, enabled_only: bool = False) -> list[dict[str, Any]]:
        sql = "SELECT * FROM sources"
        if enabled_only:
            sql += " WHERE enabled = 1"
        sql += " ORDER BY track ASC, id ASC"
        rows = self.conn.execute(sql).fetchall()
        result: list[dict[str, Any]] = []
        for r in rows:
            result.append(
                {
                    "id": r["id"],
                    "name": r["name"],
                    "track": r["track"],
                    "adapter": r["adapter"],
                    "url": r["url"],
                    "homepage": r["homepage"] or r["url"],
                    "enabled": bool(r["enabled"]),
                    "status": r["last_status"] or "pending",
                    "http_status": r["last_http_status"],
                    "latency_ms": int(r["last_latency_ms"] or 0),
                    "fetched_count": int(r["last_fetched_count"] or 0),
                    "kept_count": int(r["last_kept_count"] or 0),
                    "new_count": int(r["last_new_count"] or 0),
                    "consecutive_failures": int(r["consecutive_failures"] or 0),
                    "last_checked": r["last_checked"],
                    "last_success": r["last_success"],
                    "error": r["last_error"],
                }
            )
        return result

    def _load_events_by_project(self, project_keys: list[str] | None = None) -> dict[str, list[dict[str, Any]]]:
        if project_keys is not None:
            if not project_keys:
                return {}
            placeholders = ",".join("?" for _ in project_keys)
            rows = self.conn.execute(
                f"""
                SELECT project_key, event_date, event_type, source_name, url
                FROM events
                WHERE project_key IN ({placeholders})
                ORDER BY event_date DESC, id DESC
                """,
                project_keys,
            ).fetchall()
        else:
            rows = self.conn.execute(
                """
                SELECT project_key, event_date, event_type, source_name, url
                FROM events
                ORDER BY event_date DESC, id DESC
                """
            ).fetchall()
        grouped: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            grouped.setdefault(str(r["project_key"]), []).append(
                {
                    "date": r["event_date"],
                    "type": r["event_type"],
                    "source_name": r["source_name"],
                    "url": r["url"],
                }
            )
        return grouped

    def _row_to_project_dict(
        self,
        row: sqlite3.Row,
        events: list[dict[str, Any]],
        latest_run_id: int | None,
    ) -> dict[str, Any]:
        project_key = str(row["project_key"])
        return {
            "id": project_key,
            "project_key": project_key,
            "track": row["track"],
            "relevance": row["relevance"],
            "level": row["level"],
            "std_code": row["std_code"],
            "plan_code": row["plan_code"],
            "status": row["status"],
            "title": row["title"],
            "summary": row["summary"],
            "org": row["org"],
            "drafting_orgs": json.loads(row["drafting_orgs_json"] or "[]"),
            "published_at": row["published_at"],
            "first_seen": row["first_seen"],
            "last_seen": row["last_seen"],
            "source_id": row["primary_source_id"],
            "source_name": row["primary_source_name"],
            "url": row["primary_url"],
            "attachments": json.loads(row["attachments_json"] or "[]"),
            "tags": json.loads(row["tags_json"] or "[]"),
            "is_new": bool(
                latest_run_id is not None and row["discovered_run_id"] == latest_run_id
            ),
            "events": events,
        }

    def list_projects(
        self,
        *,
        track: str | None = None,
        relevance: str | None = None,
        status: str | None = None,
        source_id: str | None = None,
        only_new_run_id: int | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        latest_run_id = self.get_latest_run_id()
        clauses: list[str] = []
        params: list[Any] = []
        if track:
            clauses.append("track = ?")
            params.append(track)
        if relevance:
            clauses.append("relevance = ?")
            params.append(relevance)
        if status:
            clauses.append("status = ?")
            params.append(status)
        if source_id:
            clauses.append("primary_source_id = ?")
            params.append(source_id)
        if only_new_run_id is not None:
            clauses.append("discovered_run_id = ?")
            params.append(only_new_run_id)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        limit_sql = f"LIMIT {int(limit)}" if limit is not None and limit > 0 else ""

        rows = self.conn.execute(
            f"""
            SELECT * FROM projects
            {where_sql}
            ORDER BY
                COALESCE(NULLIF(published_at, ''), substr(first_seen, 1, 10)) DESC,
                CASE WHEN relevance = 'core' THEN 0 ELSE 1 END ASC,
                first_seen DESC,
                project_key ASC
            {limit_sql}
            """,
            params,
        ).fetchall()

        keys = [str(r["project_key"]) for r in rows]
        events_map = self._load_events_by_project(keys if limit is not None else None)
        return [
            self._row_to_project_dict(r, events_map.get(str(r["project_key"]), []), latest_run_id)
            for r in rows
        ]

    def get_project(self, project_key: str) -> dict[str, Any] | None:
        key = str(project_key or "").strip()
        if not key:
            return None
        row = self.conn.execute(
            "SELECT * FROM projects WHERE project_key = ? LIMIT 1", (key,)
        ).fetchone()
        if not row:
            return None
        latest_run_id = self.get_latest_run_id()
        events_map = self._load_events_by_project([key])
        return self._row_to_project_dict(row, events_map.get(key, []), latest_run_id)

    def count_projects(
        self,
        *,
        track: str | None = None,
        relevance: str | None = None,
        status: str | None = None,
        source_id: str | None = None,
        only_new_run_id: int | None = None,
    ) -> int:
        clauses: list[str] = []
        params: list[Any] = []
        if track:
            clauses.append("track = ?")
            params.append(track)
        if relevance:
            clauses.append("relevance = ?")
            params.append(relevance)
        if status:
            clauses.append("status = ?")
            params.append(status)
        if source_id:
            clauses.append("primary_source_id = ?")
            params.append(source_id)
        if only_new_run_id is not None:
            clauses.append("discovered_run_id = ?")
            params.append(only_new_run_id)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return int(
            self.conn.execute(f"SELECT COUNT(*) FROM projects {where_sql}", params).fetchone()[0]
        )

    def count_search_projects(self, keyword: str) -> int:
        kw = keyword.strip()
        if not kw:
            return self.count_projects()
        pattern = f"%{kw}%"
        return int(
            self.conn.execute(
                """
                SELECT COUNT(*) FROM projects
                WHERE title LIKE ? COLLATE NOCASE
                   OR std_code LIKE ? COLLATE NOCASE
                   OR plan_code LIKE ? COLLATE NOCASE
                   OR org LIKE ? COLLATE NOCASE
                   OR summary LIKE ? COLLATE NOCASE
                   OR tags_json LIKE ? COLLATE NOCASE
                   OR drafting_orgs_json LIKE ? COLLATE NOCASE
                """,
                (pattern, pattern, pattern, pattern, pattern, pattern, pattern),
            ).fetchone()[0]
        )

    def count_status_changes(self, *, run_id: int | None = None) -> int:
        target_run_id = run_id if run_id is not None else self.get_latest_run_id()
        if target_run_id is None:
            return 0
        return int(
            self.conn.execute(
                """
                SELECT COUNT(*)
                FROM events
                WHERE run_id = ?
                  AND old_status IS NOT NULL
                  AND new_status IS NOT NULL
                  AND old_status != new_status
                  AND old_status NOT GLOB '[0-9]*'
                """,
                (target_run_id,),
            ).fetchone()[0]
        )

    def search_projects(self, keyword: str, limit: int = 50) -> list[dict[str, Any]]:
        kw = keyword.strip()
        if not kw:
            return self.list_projects(limit=limit)
        pattern = f"%{kw}%"
        latest_run_id = self.get_latest_run_id()
        rows = self.conn.execute(
            """
            SELECT * FROM projects
            WHERE title LIKE ? COLLATE NOCASE
               OR std_code LIKE ? COLLATE NOCASE
               OR plan_code LIKE ? COLLATE NOCASE
               OR org LIKE ? COLLATE NOCASE
               OR summary LIKE ? COLLATE NOCASE
               OR tags_json LIKE ? COLLATE NOCASE
               OR drafting_orgs_json LIKE ? COLLATE NOCASE
            ORDER BY
                CASE WHEN relevance = 'core' THEN 0 ELSE 1 END ASC,
                COALESCE(NULLIF(published_at, ''), substr(first_seen, 1, 10)) DESC,
                first_seen DESC
            LIMIT ?
            """,
            (pattern, pattern, pattern, pattern, pattern, pattern, pattern, int(limit)),
        ).fetchall()
        keys = [str(r["project_key"]) for r in rows]
        events_map = self._load_events_by_project(keys)
        return [
            self._row_to_project_dict(r, events_map.get(str(r["project_key"]), []), latest_run_id)
            for r in rows
        ]

    def get_status_changes(
        self, *, run_id: int | None = None, limit: int | None = None
    ) -> list[dict[str, Any]]:
        target_run_id = run_id if run_id is not None else self.get_latest_run_id()
        if target_run_id is None:
            return []
        limit_sql = f"LIMIT {int(limit)}" if limit is not None and limit > 0 else ""
        rows = self.conn.execute(
            f"""
            SELECT e.project_key, p.title, e.old_status, e.new_status, e.created_at, e.url
            FROM events e
            JOIN projects p ON p.project_key = e.project_key
            WHERE e.run_id = ?
              AND e.old_status IS NOT NULL
              AND e.new_status IS NOT NULL
              AND e.old_status != e.new_status
              AND e.old_status NOT GLOB '[0-9]*'
            ORDER BY e.id DESC
            {limit_sql}
            """,
            (target_run_id,),
        ).fetchall()
        return [
            {
                "project_key": r["project_key"],
                "title": r["title"],
                "old_status": r["old_status"],
                "new_status": r["new_status"],
                "changed_at": r["created_at"],
                "url": r["url"],
            }
            for r in rows
        ]

    def get_stats(self) -> dict[str, Any]:
        total_projects = int(
            self.conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
        )
        total_items = int(
            self.conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        )
        tracks = {t: 0 for t in TRACKS}
        for r in self.conn.execute(
            "SELECT track, COUNT(*) AS cnt FROM projects GROUP BY track"
        ).fetchall():
            track_name = str(r["track"])
            tracks[track_name] = int(r["cnt"])

        healthy = degraded = error = 0
        for r in self.conn.execute(
            "SELECT last_status FROM sources WHERE enabled = 1"
        ).fetchall():
            st = r["last_status"]
            if st == "ok":
                healthy += 1
            elif st == "degraded":
                degraded += 1
            elif st == "error":
                error += 1

        return {
            "total_items": total_items,
            "total_projects": total_projects,
            "tracks": tracks,
            "healthy_sources": healthy,
            "degraded_sources": degraded,
            "error_sources": error,
        }

    # ------------------------------------------------------------------
    # Email lead subscribers & SQLite hourly incremental rollup
    # ------------------------------------------------------------------

    def add_subscriber(
        self,
        raw_email: str,
        *,
        source: str = "web",
        created_at: str | None = None,
    ) -> dict[str, Any]:
        """Validate and upsert a weekly digest email subscriber."""
        email = validate_subscriber_email(raw_email)
        src = str(source or "web").strip()[:64] or "web"
        ts = str(created_at or now_iso())
        existing = self.conn.execute(
            "SELECT email, source, created_at FROM subscribers WHERE email = ?",
            (email,),
        ).fetchone()
        already = existing is not None
        if already:
            self.conn.execute(
                "UPDATE subscribers SET source = ? WHERE email = ?",
                (src, email),
            )
            saved_ts = str(existing["created_at"])
        else:
            self.conn.execute(
                "INSERT INTO subscribers (email, source, created_at) VALUES (?, ?, ?)",
                (email, src, ts),
            )
            saved_ts = ts
        self.conn.commit()
        return {
            "email": email,
            "source": src,
            "created_at": saved_ts,
            "already_subscribed": already,
        }

    def list_subscribers(self, limit: int = 500) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT email, source, created_at FROM subscribers ORDER BY created_at DESC LIMIT ?",
            (max(1, int(limit)),),
        ).fetchall()
        return [
            {
                "email": str(r["email"]),
                "source": str(r["source"]),
                "created_at": str(r["created_at"]),
            }
            for r in rows
        ]

    def count_subscribers(self) -> int:
        return int(self.conn.execute("SELECT COUNT(*) FROM subscribers").fetchone()[0])

    def get_recent_status_changes(self, limit: int = 30) -> list[dict[str, Any]]:
        """Return recent status transition events across all runs, newest first."""
        rows = self.conn.execute(
            """
            SELECT e.project_key, p.title, e.old_status, e.new_status, e.created_at, e.url
            FROM events e
            JOIN projects p ON p.project_key = e.project_key
            WHERE e.old_status IS NOT NULL
              AND e.new_status IS NOT NULL
              AND e.old_status != e.new_status
              AND e.old_status NOT GLOB '[0-9]*'
            ORDER BY e.created_at DESC, e.id DESC
            LIMIT ?
            """,
            (max(1, int(limit)),),
        ).fetchall()
        return [
            {
                "project_key": str(r["project_key"]),
                "title": str(r["title"]),
                "old_status": str(r["old_status"]),
                "new_status": str(r["new_status"]),
                "changed_at": str(r["created_at"]),
                "url": str(r["url"]),
            }
            for r in rows
        ]

    def build_hourly_pulse(
        self,
        *,
        projects: list[dict[str, Any]] | None = None,
        ref_ts: str | None = None,
        open_deadlines_count: int = 0,
    ) -> dict[str, Any]:
        """Build SQLite-backed `hourly_pulse` summary from `fetch_runs`, `sources`, `projects`, and `events`."""
        total_sources = int(
            self.conn.execute("SELECT COUNT(*) FROM sources WHERE enabled = 1").fetchone()[0]
        )
        if total_sources == 0:
            total_sources = int(self.conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0])
        healthy_sources = int(
            self.conn.execute(
                "SELECT COUNT(*) FROM sources WHERE enabled = 1 AND last_status = 'ok'"
            ).fetchone()[0]
        )
        run_row = self.conn.execute(
            """
            SELECT id, started_at, finished_at, new_items_count, status_changes_count
            FROM fetch_runs
            WHERE finished_at IS NOT NULL
            ORDER BY id DESC
            LIMIT 1
            """
        ).fetchone()
        if run_row is None:
            run_row = self.conn.execute(
                "SELECT id, started_at, finished_at, new_items_count, status_changes_count FROM fetch_runs ORDER BY id DESC LIMIT 1"
            ).fetchone()

        synced_at = str(
            ref_ts
            or (run_row["finished_at"] if run_row and run_row["finished_at"] else None)
            or (run_row["started_at"] if run_row else None)
            or now_iso()
        )
        last_run = (
            {
                "run_id": int(run_row["id"]),
                "new_count": int(run_row["new_items_count"] or 0),
                "status_changes_count": int(run_row["status_changes_count"] or 0),
                "started_at": str(run_row["started_at"] or synced_at),
                "finished_at": str(run_row["finished_at"] or synced_at),
            }
            if run_row is not None
            else {
                "new_count": 0,
                "status_changes_count": 0,
                "started_at": synced_at,
            }
        )
        proj_list = projects if projects is not None else self.list_projects()
        recent_scs = self.get_recent_status_changes(limit=40)
        return build_hourly_pulse_from_items(
            proj_list,
            ref_ts=synced_at,
            total_sources=total_sources,
            healthy_sources=healthy_sources,
            last_run=last_run,
            status_changes=recent_scs,
            open_deadlines_count=open_deadlines_count,
        )

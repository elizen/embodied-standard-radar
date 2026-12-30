"""Normalized SQLite storage with coherent in-memory read/search index."""
from __future__ import annotations; import contextlib, functools, json, os, re, sqlite3, time; from datetime import datetime, timedelta, timezone; from pathlib import Path
from typing import Any, Iterator
from .models import (TRACKS, NormalizedItem, SourceConfig, SourceRunReport, StatusChange,
                     dedupe_attachments, dedupe_str_list, now_iso, stage_rank)
DEFAULT_DB_PATH = Path.home() / ".local" / "share" / "standard-tracker" / "standards.db"; AUTHORITATIVE_ADAPTERS = {"samr_gb_api"}
_T, _J, _I, _N = "TEXT NOT NULL DEFAULT ''", "TEXT NOT NULL DEFAULT '[]'", "INTEGER NOT NULL DEFAULT 0", "TEXT NOT NULL"
_STD = f"level {_T}, std_code {_T}, plan_code {_T}, status {_T}"; _IDX = ("projects(std_code)", "projects(plan_code)", "projects(title_norm)", "projects(track)", "projects(relevance)",
        "projects(status)", "projects(discovered_run_id:discovered_run)", "items(project_key)", "items(source_id)",
        "events(project_key)", "events(run_id)", "source_runs(run_id)", "source_runs(source_id)")
SCHEMA_SQL = "\n".join([
    f"CREATE TABLE IF NOT EXISTS {tb} ({cols});" for tb, cols in (
        ("sources", f"id TEXT PRIMARY KEY, name {_N}, track {_N}, level {_T}, adapter {_N}, url {_N}, homepage {_T}, "
                    f"enabled INTEGER NOT NULL DEFAULT 1, cadence TEXT NOT NULL DEFAULT 'daily', notes {_T}, last_checked TEXT, "
                    f"last_success TEXT, last_status TEXT, last_http_status INTEGER, last_latency_ms {_I}, last_fetched_count {_I}, "
                    f"last_kept_count {_I}, last_new_count {_I}, consecutive_failures {_I}, last_error TEXT, "
                    f"has_ever_succeeded_with_items {_I}"),
        ("fetch_runs", f"id INTEGER PRIMARY KEY AUTOINCREMENT, started_at {_N}, finished_at TEXT, "
                       f"status TEXT NOT NULL DEFAULT 'running', total_sources {_I}, healthy_sources {_I}, "
                       f"degraded_sources {_I}, error_sources {_I}, new_items_count {_I}, status_changes_count {_I}"),
        ("source_runs", f"id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER NOT NULL REFERENCES fetch_runs(id) ON DELETE CASCADE, "
                        f"source_id {_N} REFERENCES sources(id) ON DELETE CASCADE, checked_at {_N}, status {_N}, http_status INTEGER, "
                        f"latency_ms {_I}, fetched_count {_I}, kept_count {_I}, new_count {_I}, consecutive_failures {_I}, "
                        f"last_success TEXT, error TEXT"),
        ("projects", f"project_key TEXT PRIMARY KEY, title {_N}, title_norm {_N}, track {_N}, relevance TEXT NOT NULL DEFAULT 'related', "
                     f"{_STD}, summary {_T}, org {_T}, drafting_orgs_json {_J}, published_at TEXT, first_seen {_N}, last_seen {_N}, "
                     f"primary_source_id {_N}, primary_source_name {_N}, primary_url {_N}, attachments_json {_J}, tags_json {_J}, "
                     f"discovered_run_id INTEGER, last_run_id INTEGER"),
        ("items", f"id INTEGER PRIMARY KEY AUTOINCREMENT, project_key {_N} REFERENCES projects(project_key) ON UPDATE CASCADE ON DELETE CASCADE, "
                  f"source_id {_N} REFERENCES sources(id), source_name {_N}, track {_N}, relevance {_N}, {_STD}, title {_N}, "
                  f"summary {_T}, org {_T}, drafting_orgs_json {_J}, published_at TEXT, url {_N} UNIQUE, attachments_json {_J}, "
                  f"tags_json {_J}, raw_payload_json TEXT NOT NULL DEFAULT '{{}}', first_seen {_N}, last_seen {_N}, "
                  f"discovered_run_id INTEGER, last_run_id INTEGER"),
        ("events", f"id INTEGER PRIMARY KEY AUTOINCREMENT, project_key {_N} REFERENCES projects(project_key) ON UPDATE CASCADE ON DELETE CASCADE, "
                   f"event_date {_N}, event_type {_N}, source_id {_N}, source_name {_N}, url {_N}, old_status TEXT, new_status TEXT, "
                   f"run_id INTEGER, created_at {_N}, UNIQUE(project_key, event_type, event_date, url)"),
        ("subscribers", f"email TEXT PRIMARY KEY, source TEXT NOT NULL DEFAULT 'web', created_at {_N}"),
    )
] + [f"CREATE INDEX IF NOT EXISTS idx_{tb}_{c.split(':')[1] if ':' in c else c} ON {tb}({c.split(':')[0]});"
     for sp in _IDX for tb, c in [sp[:-1].split("(")]])
_ITEM_UPSERT_SQL = (
    "INSERT INTO items (project_key,source_id,source_name,track,relevance,level,std_code,plan_code,status,title,summary,"
    "org,drafting_orgs_json,published_at,url,attachments_json,tags_json,raw_payload_json,first_seen,last_seen,"
    "discovered_run_id,last_run_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET "
    "project_key=excluded.project_key, "
    "relevance=CASE WHEN items.relevance='core' OR excluded.relevance='core' THEN 'core' ELSE excluded.relevance END, "
    + ", ".join(f"{c}=COALESCE(NULLIF(excluded.{c},''),items.{c})" for c in ("level", "std_code", "plan_code", "status", "org"))
    + ", title=excluded.title, summary=CASE WHEN length(excluded.summary)>=length(items.summary) THEN excluded.summary ELSE items.summary END, "
    "drafting_orgs_json=CASE WHEN excluded.drafting_orgs_json!='[]' THEN excluded.drafting_orgs_json ELSE items.drafting_orgs_json END, "
    "published_at=COALESCE(excluded.published_at,items.published_at), "
    "attachments_json=CASE WHEN excluded.attachments_json!='[]' THEN excluded.attachments_json ELSE items.attachments_json END, "
    "tags_json=excluded.tags_json, raw_payload_json=excluded.raw_payload_json, last_seen=excluded.last_seen, last_run_id=excluded.last_run_id"
); _EMAIL_RE, _YMD_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$"), re.compile(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})"); _CST = timezone(timedelta(hours=8))
_SC_COND = "old_status IS NOT NULL AND new_status IS NOT NULL AND old_status != new_status AND old_status NOT GLOB '[0-9]*'"
_jd = lambda v: json.dumps(v, ensure_ascii=False, default=str)
def validate_subscriber_email(raw_email: str) -> str:
    email = str(raw_email or "").strip().lower()
    if not email or len(email) > 254 or not _EMAIL_RE.match(email):
        raise ValueError("请输入有效的邮箱地址")
    return email
@functools.lru_cache(maxsize=8192)
def _parse_iso_cached(s: str) -> datetime | None:
    if not s:
        return None
    try:
        dt = datetime.fromisoformat((s[:-1] + "+00:00") if s.endswith("Z") else s)
        return (dt.replace(tzinfo=_CST) if dt.tzinfo is None else dt).astimezone(timezone.utc)
    except ValueError:
        if m := _YMD_RE.match(s):
            with contextlib.suppress(ValueError):
                return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=_CST).astimezone(timezone.utc)
    return None
parse_iso_utc = lambda raw_ts=None: _parse_iso_cached(str(raw_ts or "").strip()) if raw_ts else None
def classify_item_tab_bucket(item: dict[str, Any]) -> str:
    u = str(item.get("url") or item.get("primary_url") or "")
    if item.get("media_type") == "video" or item.get("level") == "视频" or item.get("video_id") or "youtube.com/watch" in u or "youtu.be/" in u:
        return "video"
    tr = str(item.get("track") or "").strip().lower()
    return "policy_standard" if tr in ("standard", "policy", "committee") else ("market" if tr == "industry" else "agi_tech")
def build_hourly_pulse_from_items(items: list[dict[str, Any]], *, ref_ts: str | None = None, total_sources: int = 0,
                                  healthy_sources: int = 0, last_run: dict[str, Any] | None = None,
                                  status_changes: list[dict[str, Any]] | None = None, open_deadlines_count: int = 0) -> dict[str, Any]:
    synced = str(ref_ts or now_iso()); ref_dt = parse_iso_utc(synced) or datetime.now(timezone.utc)
    cut24, cut7, epoch = ref_dt - timedelta(hours=24), ref_dt - timedelta(days=7), datetime(1970, 1, 1, tzinfo=timezone.utc); clean = [it for it in (items or []) if isinstance(it, dict)
             and not (isinstance(it.get("feedback"), dict) and it["feedback"].get("vote") == "down")]
    by_key = {pk: it for it in clean if (pk := str(it.get("project_key") or it.get("id") or ""))}; bt24 = {"agi_tech": 0, "market": 0, "policy_standard": 0, "video": 0}
    bt7, cands, incs, seen, w24_sc, w7_sc = dict(bt24), [], [], set(), 0, 0
    for it in clean:
        dt, bkt = parse_iso_utc(str(it.get("first_seen") or it.get("published_at") or "")), classify_item_tab_bucket(it)
        if dt is not None:
            bt24[bkt], bt7[bkt] = bt24[bkt] + int(dt >= cut24), bt7[bkt] + int(dt >= cut7)
        cands.append((dt or epoch, it))
    def _push(dt: datetime, src: dict[str, Any], pk: str, ttl: str, kind: str, lbl: str, ing: str, st: str, u: str) -> None:
        if (dk := (pk or ttl, kind)) not in seen:
            seen.add(dk); incs.append((dt, {"id": str(src.get("id") or pk or u), "project_key": pk, "title": ttl, "delta_kind": kind,
                              "delta_label": lbl, "tab_bucket": classify_item_tab_bucket(src or {"track": "standard", "url": u}),
                              "track": str(src.get("track") or "standard"), "org": str(src.get("org") or src.get("source_name") or ""),
                              "ingested_at": ing, "published_at": str(src.get("published_at") or src.get("effective_date") or ing[:10])[:10],
                              "std_code": str(src.get("std_code") or src.get("plan_code") or ""), "status": st, "url": u}))
    for sc in (x for x in (status_changes or []) if isinstance(x, dict)):
        pk = str(sc.get("project_key") or ""); proj, ch_raw = by_key.get(pk, {}), str(sc.get("changed_at") or sc.get("created_at") or synced)
        ch_dt = parse_iso_utc(ch_raw) or ref_dt; w24_sc, w7_sc = w24_sc + int(ch_dt >= cut24), w7_sc + int(ch_dt >= cut7)
        ost, nst = str(sc.get("old_status") or "").strip(), str(sc.get("new_status") or proj.get("status") or "").strip()
        if ost and nst and ost != nst:
            _push(ch_dt, proj, pk, str(sc.get("title") or proj.get("title") or ""), "status_change",
                  f"状态更新：{ost}→{nst}", ch_raw, nst, str(sc.get("url") or proj.get("url") or ""))
    cands.sort(key=lambda p: (p[0], str(p[1].get("published_at") or "")[:10], int(p[1].get("relevance") == "core")), reverse=True)
    for dt, it in cands[:24]:
        _push(dt, it, str(it.get("project_key") or it.get("id") or ""), str(it.get("title") or ""), "new", "新入库",
              str(it.get("first_seen") or it.get("published_at") or synced), str(it.get("status") or ""),
              str(it.get("url") or it.get("primary_url") or ""))
    incs.sort(key=lambda p: p[0], reverse=True); w24_n, w7_n = sum(bt24.values()), sum(bt7.values())
    fmt = lambda b: f"AI与技术 {b['agi_tech']} · 出货与融资 {b['market']} · 政策与标准 {b['policy_standard']} · 访谈视频 {b['video']}"
    if w24_n > 0 or w24_sc > 0:
        wlbl, hl = "最近 24 小时", f"最近 24 小时新收录 {w24_n} 条动态（{fmt(bt24)}）{f'，{w24_sc} 项标准进度更新。' if w24_sc > 0 else '。'}"
    elif w7_n > 0:
        wlbl, hl = "最近一批入库动态", f"最近 24 小时暂无新增；近 7 天累计收录 {w7_n} 条动态（{fmt(bt7)}）。"
    else:
        wlbl, pfx = "最近一批入库动态", (f"每小时自动巡检 {total_sources} 个公开信源，" if total_sources > 0 else ""); hl = f"{pfx}当前累计收录 {len(clean)} 条动态，以下为最近一批入库记录。"
    lr = last_run or {"new_count": w24_n, "status_changes_count": w24_sc, "started_at": synced}
    return {"synced_at": synced, "total_sources": int(total_sources), "healthy_sources": int(healthy_sources),
            "total_projects": len(clean), "window_label": wlbl,
            "last_run": {"new_count": int(lr.get("new_count") or 0),
                         "status_changes_count": int(lr.get("status_changes_count") or 0), "started_at": str(lr.get("started_at") or synced)},
            "window_24h": {"new_count": w24_n, "status_changes_count": w24_sc, "by_tab": bt24, "headline_summary": hl},
            "window_7d": {"new_count": w7_n, "status_changes_count": w7_sc, "by_tab": bt7, "open_deadlines_count": int(open_deadlines_count)},
            "recent_increments": [r for _, r in incs[:16]]}
def resolve_db_path(cli_db: str | Path | None = None) -> Path:
    raw = (str(cli_db).strip() if cli_db is not None else "") or os.environ.get("STANDARD_TRACKER_DB", "").strip(); path = Path(raw).expanduser() if raw else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
_auth_rank = lambda ad, tr, hc: ((4 if tr == "standard" else 3) if ad in ("samr_gb_api", "std_miit_api")
                                 else ((3 if hc else 2) if tr == "standard" else 1))
class RadarStorage:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = resolve_db_path(db_path); self.conn = sqlite3.connect(str(self.db_path), timeout=30.0); self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        with contextlib.suppress(sqlite3.DatabaseError):
            self.conn.execute("PRAGMA journal_mode = WAL")
        self._dv_cur = self.conn.cursor(); self._dv_cur.row_factory = None
        self._in_tx, self._cache_key, self._last_tc, self._last_dv, self._last_dv_ts, self._adapter_map = False, None, -1, -1, 0.0, {}
        self._cached_list, self._cached_plain_list, self._cached_search = [], [], []; self.conn.executescript(SCHEMA_SQL); self.conn.commit()
    def close(self) -> None:
        self.conn.close()
    def __enter__(self) -> RadarStorage:
        return self
    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        (self.conn.commit if exc_type is None else self.conn.rollback)(); self.close()
    @contextlib.contextmanager
    def transaction(self) -> Iterator[RadarStorage]:
        if self._in_tx:
            yield self
            return
        self._in_tx = True
        try:
            yield self
            self.conn.commit()
        except BaseException:
            self.conn.rollback(); raise
        finally:
            self._in_tx = False
    def _maybe_commit(self) -> None:
        if not self._in_tx:
            self.conn.commit()
    def _cnt(self, tail: str, params: tuple[Any, ...] = ()) -> int:
        return int(self._dv_cur.execute(f"SELECT COUNT(*) FROM {tail}", params).fetchone()[0])
    def _ensure_cache(self) -> None:
        tc, now_m = self.conn.total_changes, time.monotonic()
        if tc == self._last_tc and (now_m - self._last_dv_ts) < 0.05 and self._cache_key is not None:
            return
        self._last_tc, self._last_dv_ts = tc, now_m; dv = int(self._dv_cur.execute("PRAGMA data_version").fetchone()[0]); stamp = (tc, dv)
        if self._cache_key == stamp:
            return
        lrid, ev_map = self.get_latest_run_id(), self._load_events(None)
        rows = self.conn.execute("SELECT * FROM projects ORDER BY COALESCE(NULLIF(published_at,''), substr(first_seen,1,10)) DESC, "
                                 "CASE WHEN relevance='core' THEN 0 ELSE 1 END ASC, first_seen DESC, project_key ASC").fetchall()
        le, pl, sc = [], [], []
        for r in rows:
            d = self._to_dict(r, ev_map.get(str(r["project_key"]), []), lrid); le.append((int(r["discovered_run_id"]) if r["discovered_run_id"] is not None else None, d))
            pl.append(d); hay = "\x00".join(str(r[k] or "") for k in ("title", "std_code", "plan_code", "org", "summary", "tags_json", "drafting_orgs_json")).lower()
            sc.append(((0 if r["relevance"] == "core" else 1, r["published_at"] or str(r["first_seen"] or "")[:10], str(r["first_seen"] or "")), hay, d))
        sc.sort(key=lambda x: (x[0][1], x[0][2]), reverse=True); sc.sort(key=lambda x: x[0][0])
        self._cached_list, self._cached_plain_list, self._cached_search, self._cache_key = le, pl, [(h, d) for _, h, d in sc], stamp
    def sync_sources(self, sources: list[SourceConfig]) -> None:
        sql = ("INSERT INTO sources (id,name,track,level,adapter,url,homepage,enabled,cadence,notes) VALUES (?,?,?,?,?,?,?,?,?,?) "
               "ON CONFLICT(id) DO UPDATE SET name=excluded.name, track=excluded.track, level=excluded.level, adapter=excluded.adapter, "
               "url=excluded.url, homepage=excluded.homepage, enabled=excluded.enabled, cadence=excluded.cadence, notes=excluded.notes")
        for s in sources:
            self._adapter_map[s.id] = s.adapter; self.conn.execute(sql, (s.id, s.name, s.track, s.level, s.adapter, s.url, s.homepage, int(s.enabled), s.cadence, s.notes))
        self._maybe_commit()
    def start_run(self, total_sources: int, started_at: str | None = None) -> int:
        cur = self.conn.execute("INSERT INTO fetch_runs (started_at, status, total_sources) VALUES (?, 'running', ?)",
                                (started_at or now_iso(), total_sources))
        self._maybe_commit()
        return int(cur.lastrowid)
    def finish_run(self, run_id: int, *, healthy_sources: int, degraded_sources: int, error_sources: int,
                   new_items_count: int, status_changes_count: int, finished_at: str | None = None) -> None:
        tot = healthy_sources + degraded_sources + error_sources; st = "error" if (tot > 0 and error_sources == tot) else ("partial" if (error_sources or degraded_sources) else "ok")
        self.conn.execute("UPDATE fetch_runs SET finished_at=?,status=?,healthy_sources=?,degraded_sources=?,error_sources=?,"
                          "new_items_count=?,status_changes_count=? WHERE id=?",
                          (finished_at or now_iso(), st, healthy_sources, degraded_sources, error_sources,
                           new_items_count, status_changes_count, run_id))
        self._maybe_commit()
    def record_source_run(self, run_id: int, source: SourceConfig, *, http_status: int | None, latency_ms: int, fetched_count: int,
                          kept_count: int, new_count: int, error: str | None, checked_at: str | None = None) -> SourceRunReport:
        ts = checked_at or now_iso(); pr = self.conn.execute("SELECT consecutive_failures,last_success,has_ever_succeeded_with_items FROM sources WHERE id=?", (source.id,)).fetchone()
        pfail, pok, had = (int(pr[0]), pr[1], bool(pr[2])) if pr else (0, None, False)
        deg = not error and http_status is not None and 200 <= http_status < 300 and fetched_count == 0 and had
        err = "HTTP 200 returned 0 items (previously returned items)" if deg else error; st, fails = ("error", pfail + 1) if error else (("degraded", pfail + 1) if deg else ("ok", 0))
        lok, flg = (pok if (error or deg) else ts), int(had or (not error and fetched_count > 0))
        self.conn.execute("INSERT INTO source_runs (run_id,source_id,checked_at,status,http_status,latency_ms,fetched_count,"
                          "kept_count,new_count,consecutive_failures,last_success,error) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                          (run_id, source.id, ts, st, http_status, latency_ms, fetched_count, kept_count, new_count, fails, lok, err))
        self.conn.execute("UPDATE sources SET last_checked=?,last_success=?,last_status=?,last_http_status=?,last_latency_ms=?,"
                          "last_fetched_count=?,last_kept_count=?,last_new_count=?,consecutive_failures=?,last_error=?,"
                          "has_ever_succeeded_with_items=? WHERE id=?",
                          (ts, lok, st, http_status, latency_ms, fetched_count, kept_count, new_count, fails, err, flg, source.id))
        self._maybe_commit()
        return SourceRunReport(source.id, source.name, source.track, source.adapter, source.url, source.homepage,
                               st, http_status, latency_ms, fetched_count, kept_count, new_count, fails, ts, lok, err)
    def _find_match(self, item: NormalizedItem) -> sqlite3.Row | None:
        for col, val in (("std_code", item.std_code), ("plan_code", item.plan_code), ("project_key", item.project_key)):
            if val and (r := self.conn.execute(f"SELECT * FROM projects WHERE {col}=? LIMIT 1", (val,)).fetchone()):
                return r
        if item.title_norm and len(item.title_norm) >= 8:
            for c in self.conn.execute("SELECT * FROM projects WHERE title_norm=?", (item.title_norm,)):
                if not (item.std_code and c["std_code"] and item.std_code != c["std_code"]) and not (
                    item.plan_code and c["plan_code"] and item.plan_code != c["plan_code"]
                ):
                    return c
        return None
    def _adapter_of(self, sid: str) -> str:
        if sid not in self._adapter_map and (r := self.conn.execute("SELECT adapter FROM sources WHERE id=?", (sid,)).fetchone()) and r[0]:
            self._adapter_map[sid] = str(r[0])
        return self._adapter_map.get(sid, "")
    def upsert_item(self, item: NormalizedItem, *, run_id: int, seen_at: str | None = None,
                    source_adapter: str = "") -> tuple[str, bool, StatusChange | None]:
        ts = seen_at or now_iso(); ev_d, ev_t = (item.published_at or ts[:10]), (item.status or "收录")
        if (ex := self._find_match(item)) is None:
            pk = item.project_key; self.conn.execute("INSERT INTO projects VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                              (pk, item.title, item.title_norm, item.track, item.relevance, item.level, item.std_code, item.plan_code,
                               item.status, item.summary, item.org, _jd(item.drafting_orgs), item.published_at, ts, ts,
                               item.source_id, item.source_name, item.url, _jd(item.attachments), _jd(item.tags), run_id, run_id))
            self._save_ev(item, pk, ts, run_id, ev_d, ev_t, None, item.status or None); self._maybe_commit()
            return pk, True, None
        pk, dk = str(ex["project_key"]), item.project_key
        if dk != pk and ((dk.startswith("std:") and not pk.startswith("std:")) or (dk.startswith("plan:") and pk.startswith("title:"))):
            if not self.conn.execute("SELECT 1 FROM projects WHERE project_key=?", (dk,)).fetchone():
                self.conn.execute("UPDATE projects SET project_key=? WHERE project_key=?", (dk, pk)); pk = dk
        ea = _auth_rank(self._adapter_of(str(ex["primary_source_id"])), str(ex["track"]), bool(ex["std_code"] or ex["plan_code"]))
        ia = _auth_rank(source_adapter, item.track, bool(item.std_code or item.plan_code))
        more, same_s, pick = (ia > ea), (ex["primary_source_id"] == item.source_id), (lambda nv, ov: nv if (nv and ia > ea) else (ov or nv))
        rel = "core" if ("core" in (ex["relevance"], item.relevance)) else "related"
        ttl = item.title if ((more and item.title) or (len(item.title) > len(ex["title"]) and same_s)) else ex["title"]
        ost, ork = str(ex["status"] or ""), stage_rank(str(ex["status"] or "")); nrk, msum = (stage_rank(item.status) if item.status else ork), ex["summary"]
        if item.summary and (not msum or (bool(item.status) and nrk > ork and ia >= ea)
                             or (not (bool(item.status) and nrk < ork) and (more or same_s or len(item.summary) > len(msum) + 20))):
            msum = item.summary
        draft = dedupe_str_list(json.loads(ex["drafting_orgs_json"] or "[]") + item.drafting_orgs)
        atts = dedupe_attachments(json.loads(ex["attachments_json"] or "[]") + item.attachments); tags = dedupe_str_list(json.loads(ex["tags_json"] or "[]") + item.tags)
        pub = item.published_at if (item.published_at and (not ex["published_at"] or item.published_at > ex["published_at"])) else ex["published_at"]
        trk, psid, psn, purl = ((item.track, item.source_id, item.source_name, item.url) if more
                                else (ex["track"], ex["primary_source_id"], ex["primary_source_name"], ex["primary_url"]))
        nst, sc = ost, None
        if item.status and item.status != ost:
            if not ost or ost.isdigit():
                nst = item.status
            elif nrk > ork or (nrk == ork and (more or same_s)):
                nst = item.status
                if nrk > ork and ia >= ea:
                    psid, psn, purl, trk = item.source_id, item.source_name, item.url, (item.track if item.track == "standard" else trk)
                if ex["discovered_run_id"] != run_id and (nrk > ork or nrk > 1):
                    sc = StatusChange(pk, ttl, ost, nst, ts, item.url or purl)
        self.conn.execute("UPDATE projects SET title=?,track=?,relevance=?,level=?,std_code=?,plan_code=?,status=?,summary=?,org=?,"
                          "drafting_orgs_json=?,published_at=?,last_seen=?,primary_source_id=?,primary_source_name=?,primary_url=?,"
                          "attachments_json=?,tags_json=?,last_run_id=? WHERE project_key=?",
                          (ttl, trk, rel, pick(item.level, ex["level"]), pick(item.std_code, ex["std_code"]),
                           pick(item.plan_code, ex["plan_code"]), nst, msum, pick(item.org, ex["org"]),
                           _jd(draft), pub, ts, psid, psn, purl, _jd(atts), _jd(tags), run_id, pk))
        ins = self._save_ev(item, pk, ts, run_id, ev_d, ev_t, sc.old_status if sc else None, sc.new_status if sc else (item.status or None)); self._maybe_commit()
        return pk, False, (sc if ins else None)
    def _save_ev(self, it: NormalizedItem, pk: str, ts: str, rid: int, ev_d: str, ev_t: str, ost: str | None, nst: str | None) -> bool:
        self.conn.execute(_ITEM_UPSERT_SQL, (pk, it.source_id, it.source_name, it.track, it.relevance, it.level, it.std_code,
                                             it.plan_code, it.status, it.title, it.summary, it.org, _jd(it.drafting_orgs),
                                             it.published_at, it.url, _jd(it.attachments), _jd(it.tags), _jd(it.raw_payload),
                                             ts, ts, rid, rid))
        return self.conn.execute("INSERT OR IGNORE INTO events (project_key,event_date,event_type,source_id,source_name,url,"
                                 "old_status,new_status,run_id,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                                 (pk, ev_d, ev_t, it.source_id, it.source_name, it.url, ost, nst, rid, ts)).rowcount > 0
    def get_latest_run(self) -> dict[str, Any] | None:
        return dict(r) if (r := self.conn.execute("SELECT * FROM fetch_runs ORDER BY id DESC LIMIT 1").fetchone()) else None
    def get_latest_run_id(self) -> int | None:
        return int(r[0]) if ((r := self._dv_cur.execute("SELECT MAX(id) FROM fetch_runs").fetchone()) and r[0] is not None) else None
    def list_sources(self, enabled_only: bool = False) -> list[dict[str, Any]]:
        q = f"SELECT * FROM sources{' WHERE enabled=1' if enabled_only else ''} ORDER BY track ASC, id ASC"
        return [{**{k: r[k] for k in ("id", "name", "track", "adapter", "url", "last_checked", "last_success")},
                 "homepage": r["homepage"] or r["url"], "enabled": bool(r["enabled"]), "status": r["last_status"] or "pending",
                 "http_status": r["last_http_status"], "error": r["last_error"],
                 **{k: int(r[rk] or 0) for k, rk in (("latency_ms", "last_latency_ms"), ("fetched_count", "last_fetched_count"),
                                                     ("kept_count", "last_kept_count"), ("new_count", "last_new_count"),
                                                     ("consecutive_failures", "consecutive_failures"))}} for r in self.conn.execute(q)]
    def _load_events(self, pks: list[str] | None) -> dict[str, list[dict[str, Any]]]:
        if pks is not None and not pks:
            return {}
        w, out = (f" WHERE project_key IN ({','.join('?' for _ in pks)})" if pks else ""), {}
        for r in self.conn.execute(f"SELECT project_key,event_date,event_type,source_name,url FROM events{w} ORDER BY event_date DESC, id DESC", pks or ()):
            out.setdefault(str(r[0]), []).append({"date": r[1], "type": r[2], "source_name": r[3], "url": r[4]})
        return out
    def _to_dict(self, r: sqlite3.Row, events: list[dict[str, Any]], lrid: int | None) -> dict[str, Any]:
        pk = str(r["project_key"])
        return {**{k: r[k] for k in ("track", "relevance", "level", "std_code", "plan_code", "status", "title", "summary",
                                     "org", "published_at", "first_seen", "last_seen")},
                "id": pk, "project_key": pk, "source_id": r["primary_source_id"], "source_name": r["primary_source_name"],
                "url": r["primary_url"], "drafting_orgs": json.loads(r["drafting_orgs_json"] or "[]"),
                "attachments": json.loads(r["attachments_json"] or "[]"), "tags": json.loads(r["tags_json"] or "[]"),
                "is_new": bool(lrid is not None and r["discovered_run_id"] == lrid), "events": events}
    def list_projects(self, *, track: str | None = None, relevance: str | None = None, status: str | None = None,
                      source_id: str | None = None, only_new_run_id: int | None = None, limit: int | None = None) -> list[dict[str, Any]]:
        self._ensure_cache()
        if not (track or relevance or status or source_id or only_new_run_id is not None):
            return self._cached_plain_list[: int(limit)] if (limit is not None and limit > 0) else list(self._cached_plain_list)
        m = [p for dr, p in self._cached_list if (not track or p["track"] == track) and (not relevance or p["relevance"] == relevance)
             and (not status or p["status"] == status) and (not source_id or p["source_id"] == source_id)
             and (only_new_run_id is None or dr == only_new_run_id)]
        return m[: int(limit)] if (limit is not None and limit > 0) else m
    def get_project(self, project_key: str) -> dict[str, Any] | None:
        if not (k := str(project_key or "").strip()):
            return None
        r = self.conn.execute("SELECT * FROM projects WHERE project_key=? LIMIT 1", (k,)).fetchone()
        return self._to_dict(r, self._load_events([k]).get(k, []), self.get_latest_run_id()) if r else None
    def count_projects(self, **flt: Any) -> int:
        if not any(v is not None and v != "" for v in flt.values()):
            self._ensure_cache()
            return len(self._cached_plain_list)
        return len(self.list_projects(**flt))
    def count_search_projects(self, keyword: str) -> int:
        if not (kw := keyword.strip().lower()):
            return self.count_projects()
        self._ensure_cache()
        return sum(1 for hay, _ in self._cached_search if kw in hay)
    def search_projects(self, keyword: str, limit: int = 50) -> list[dict[str, Any]]:
        if not (kw := keyword.strip().lower()):
            return self.list_projects(limit=limit)
        self._ensure_cache(); out, cap = [], int(limit)
        for hay, d in self._cached_search:
            if kw in hay:
                out.append(d)
                if len(out) >= cap:
                    break
        return out
    def count_status_changes(self, *, run_id: int | None = None) -> int:
        t = run_id if run_id is not None else self.get_latest_run_id()
        return self._cnt(f"events WHERE run_id=? AND {_SC_COND}", (t,)) if t is not None else 0
    def _query_sc(self, tail: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:
        q = (f"SELECT e.project_key,p.title,e.old_status,e.new_status,e.created_at,e.url FROM events e "
             f"JOIN projects p ON p.project_key=e.project_key WHERE {_SC_COND} {tail}")
        return [dict(zip(("project_key", "title", "old_status", "new_status", "changed_at", "url"), (str(r[i]) for i in range(6))))
                for r in self.conn.execute(q, params)]
    def get_status_changes(self, *, run_id: int | None = None, limit: int | None = None) -> list[dict[str, Any]]:
        t = run_id if run_id is not None else self.get_latest_run_id(); lim = f" LIMIT {int(limit)}" if (limit is not None and limit > 0) else ""
        return self._query_sc(f"AND e.run_id=? ORDER BY e.id DESC{lim}", (t,)) if t is not None else []
    def get_recent_status_changes(self, limit: int = 30) -> list[dict[str, Any]]:
        return self._query_sc("ORDER BY e.created_at DESC, e.id DESC LIMIT ?", (max(1, int(limit)),))
    def get_stats(self) -> dict[str, Any]:
        tr = {**{t: 0 for t in TRACKS}, **{str(r[0]): int(r[1]) for r in self.conn.execute("SELECT track, COUNT(*) FROM projects GROUP BY track")}}
        sts = [r[0] for r in self.conn.execute("SELECT last_status FROM sources WHERE enabled=1")]
        return {"total_items": self._cnt("items"), "total_projects": self._cnt("projects"), "tracks": tr,
                "healthy_sources": sts.count("ok"), "degraded_sources": sts.count("degraded"), "error_sources": sts.count("error")}
    def add_subscriber(self, raw_email: str, *, source: str = "web", created_at: str | None = None) -> dict[str, Any]:
        email, src, ts = validate_subscriber_email(raw_email), (str(source or "web").strip()[:64] or "web"), str(created_at or now_iso())
        if ex := self.conn.execute("SELECT created_at FROM subscribers WHERE email=?", (email,)).fetchone():
            self.conn.execute("UPDATE subscribers SET source=? WHERE email=?", (src, email)); saved, already = str(ex[0]), True
        else:
            self.conn.execute("INSERT INTO subscribers (email, source, created_at) VALUES (?,?,?)", (email, src, ts)); saved, already = ts, False
        self._maybe_commit()
        return {"email": email, "source": src, "created_at": saved, "already_subscribed": already}
    def list_subscribers(self, limit: int = 500) -> list[dict[str, Any]]:
        return [{"email": str(r[0]), "source": str(r[1]), "created_at": str(r[2])}
                for r in self.conn.execute("SELECT email,source,created_at FROM subscribers ORDER BY created_at DESC LIMIT ?", (max(1, int(limit)),))]
    def count_subscribers(self) -> int:
        return self._cnt("subscribers")
    def build_hourly_pulse(self, *, projects: list[dict[str, Any]] | None = None, ref_ts: str | None = None,
                           open_deadlines_count: int = 0) -> dict[str, Any]:
        tot = self._cnt("sources WHERE enabled=1") or self._cnt("sources"); q = "SELECT id,started_at,finished_at,new_items_count,status_changes_count FROM fetch_runs"
        rr = (self.conn.execute(f"{q} WHERE finished_at IS NOT NULL ORDER BY id DESC LIMIT 1").fetchone()
              or self.conn.execute(f"{q} ORDER BY id DESC LIMIT 1").fetchone())
        synced = str(ref_ts or (rr["finished_at"] if rr and rr["finished_at"] else None) or (rr["started_at"] if rr else None) or now_iso())
        lr = ({"run_id": int(rr["id"]), "new_count": int(rr["new_items_count"] or 0), "status_changes_count": int(rr["status_changes_count"] or 0),
               "started_at": str(rr["started_at"] or synced), "finished_at": str(rr["finished_at"] or synced)} if rr else None)
        return build_hourly_pulse_from_items(projects if projects is not None else self.list_projects(), ref_ts=synced, total_sources=tot,
                                             healthy_sources=self._cnt("sources WHERE enabled=1 AND last_status='ok'"),
                                             last_run=lr, status_changes=self.get_recent_status_changes(limit=40),
                                             open_deadlines_count=open_deadlines_count)

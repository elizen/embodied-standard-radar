"""Rich stdlib-only terminal CLI and local HTTP server for Embodied AI & Standard Radar."""
from __future__ import annotations; import argparse, contextlib, http.server, json, os, re, secrets, sys, threading, time, unicodedata
import urllib.error, urllib.parse, urllib.request; from collections import Counter; from datetime import datetime, timedelta, timezone; from pathlib import Path
from typing import Any, Callable, Sequence; from .auditor import format_audit_markdown, run_self_audit
from .digest import DEFAULT_LIBRARY_DIR, build_digest, build_special_digest, list_digests
from .exporter import (DEFAULT_EDGE_ADMIN_ENDPOINT, DEFAULT_EDGE_SYNC_ENDPOINT, _build_standards_analytics,
                       _collect_open_deadlines, _read_json_optional, _redact_items_for_public_artifacts,
                       _sanitize_digest_for_public_artifact, build_atom_feed_xml, build_llms_full_txt_content,
                       build_llms_txt_content, build_openapi_spec, enrich_item_presentation, export_all,
                       export_public_site, publish_public_to_edge, register_pro_access_key)
from .feedback import DEFAULT_FEEDBACK_PATH, FeedbackEngine
from .framework import VALID_CHAIN_IDS, build_framework_payload, format_framework_markdown, query_framework_matrix, query_market_ledgers
from .mcp_server import filter_theses, load_theses_from_dir, run_stdio_mcp_server; from .models import TRACKS, UpdateReport, now_iso
from .pipeline import DEFAULT_CONFIG_PATH, DEFAULT_OUTPUT_DIR, PROJECT_ROOT, run_update
from .research import extract_arxiv_pdf_sections, fetch_youtube_transcript, load_theses; from .storage import RadarStorage, resolve_db_path
from .taxonomy import COMPLIANCE_MARKETS, COMPLIANCE_MORPHOLOGIES, build_taxonomy_payload, evaluate_compliance, generate_pro_key, hash_pro_key
from .x_sync import DEFAULT_X_ACCOUNTS_PATH, sync_x_wire; DEFAULT_SITE_DIR = PROJECT_ROOT / "site"
TRACK_LABELS = {"committee": "标委会", "standard": "标准", "policy": "政策", "industry": "产业资本", "tech": "前沿技术"}
STATUS_LABELS = {"ok": "正常", "degraded": "降级", "error": "异常", "pending": "待检"}; _DYNAMIC_DATA_FILES = ("theses.json", "taxonomy.json", "framework.json", "standards.json")
_LEDGER_ALIASES = {"": "all", "all": "all", "pillars": "pillars", "chains": "pillars", "cross_verification": "cross_matrix",
                   "cross": "cross_matrix", "cross_matrix": "cross_matrix", "agi_spillover": "agi_spillover", "agi": "agi_spillover",
                   "shipments_ledger": "shipments", "shipments": "shipments", "funding_ledger": "funding", "funding": "funding",
                   "policy_signals": "policy_via_standards", "policy": "policy_via_standards", "policy_via_standards": "policy_via_standards"}
_tier = lambda tid, nm, cny, usd, per, lb, ulb, st, fs: {
    "id": tid, "name": nm, "price_cny": cny, "price_usd": usd, "billing_period": per,
    "price_label": lb, "price_usd_label": ulb, "seats": st, "features": fs,
}; _BILLING_TIERS: list[dict[str, Any]] = [
    _tier("free", "全站免费开放", 0, 0, "forever", "¥0 / 永久", "$0", 1, [
        "首页精选与四大领域浏览（前沿技术、产业与资本、政策法规、标准体系）",
        "189 项国家与行业标准全库免费检索、起草单位反查、50 子门类与合规自检", "精选封面专题全文阅读"]),
    _tier("pro_annual", "个人订阅", 299, 45, "year", "¥299 / 年", "$45 / yr", 1, [
        "解锁全部深度研报全文（深度专题、周期周报、月度复盘完整归档）",
        "解锁全部数据接口访问（REST API v1 与 MCP 10 项工具直连）", "个人订阅码（rbt_live_*）支持跨设备激活（1 席位）"]),
    _tier("team_enterprise", "团队订阅", 2999, 429, "year", "¥2,999 / 年", "$429 / yr", 10, [
        "含全部深度研报完整全文与历史归档权限（10 席位共享）", "含全部 REST API v1、MCP 工具与结构化数据接口授权",
        "支持重点课题资料核对、企业对公转账与增值税发票开具"]),
]; _cw = lambda ch: 0 if unicodedata.combining(ch) else (2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1); display_width = lambda text: sum(_cw(ch) for ch in text)
def truncate_display(text: str, max_width: int) -> str:
    if max_width <= 0 or display_width(text) <= max_width:
        return "" if max_width <= 0 else text
    if max_width == 1:
        return "…"
    out, cur = [], 0
    for ch in text:
        if cur + (w := _cw(ch)) > max_width - 1:
            break
        out.append(ch); cur += w
    return "".join(out) + "…"
def pad_display(text: str, width: int, align: str = "left") -> str:
    t = truncate_display(text, width); p = max(0, width - display_width(t))
    return (" " * p + t) if align == "right" else ((" " * (p // 2) + t + " " * (p - p // 2)) if align == "center" else (t + " " * p))
def format_table(headers: Sequence[str], rows: Sequence[Sequence[Any]], *, max_widths: Sequence[int | None] | None = None,
                 alignments: Sequence[str] | None = None) -> str:
    nc, srows = len(headers), [[str(c if c is not None else "-") for c in r] for r in rows]
    cws = [max(min(w, max_widths[i]) if (max_widths and i < len(max_widths) and max_widths[i] is not None) else w, 2)
           for i in range(nc) for w in [max([display_width(headers[i]), *(display_width(r[i] if i < len(r) else "") for r in srows)])]]
    als = list(alignments) if alignments else ["left"] * nc; brd = lambda l, m, r: l + m.join("─" * (w + 2) for w in cws) + r
    rstr = lambda cs: "│" + "│".join(f" {pad_display(cs[i] if i < len(cs) else '', cws[i], als[i])} " for i in range(nc)) + "│"
    body = [rstr(r) for r in srows] if srows else [rstr(["(无记录)", *[""] * (nc - 1)])]
    return "\n".join([brd("┌", "┬", "┐"), rstr(list(headers)), brd("├", "┼", "┤"), *body, brd("└", "┴", "┘")])
_short_t = lambda s: "-" if not s else (x[:16].replace("T", " ") if len(x := str(s)) >= 16 and "T" in x else x[:16])
def _render_projects_table(items: list[dict[str, Any]]) -> str:
    rows = [[it.get("published_at") or str(it.get("first_seen") or "")[:10] or "-",
             f"{tr}/{lv}" if (lv := str(it.get("level") or "").strip()) else tr, it.get("std_code") or it.get("plan_code") or "-",
             it.get("status") or "-", f"{'[NEW] ' if it.get('is_new') else ''}{'★ ' if it.get('relevance') == 'core' else ''}{it.get('title') or ''}",
             it.get("source_name") or "-"]
            for it in items for tr in [TRACK_LABELS.get(str(it.get("track") or ""), str(it.get("track") or "-"))]]
    return format_table(["日期", "分类/层级", "编号", "状态", "标题", "来源"], rows, max_widths=[10, 14, 20, 10, 48, 22])
def _render_update_report(rep: UpdateReport, new_items: list[dict[str, Any]]) -> str:
    srows = [[f"{r.source_name} ({r.source_id})", TRACK_LABELS.get(r.track, r.track), STATUS_LABELS.get(r.status, r.status),
              str(r.http_status) if r.http_status is not None else "-", f"{r.latency_ms}ms", f"{r.fetched_count}/{r.kept_count}/{r.new_count}",
              str(r.consecutive_failures), r.error or "OK"] for r in rep.source_reports]
    lines = [
        f"具身智能与标准动态雷达 · 巡检完成 (Run #{rep.run_id} | {rep.generated_at})",
        f"信源状态: 正常 {rep.healthy_sources} · 降级 {rep.degraded_sources} · 异常 {rep.error_sources}  |  "
        f"项目总量: {rep.total_projects} (证据条目 {rep.total_items})  |  新增: {rep.new_items_count}  |  状态变更: {rep.status_changes_count}",
        *([f"静态数据已导出至: {rep.output_dir}"] if rep.output_dir else []), "",
        format_table(["信源", "赛道", "状态", "HTTP", "耗时", "抓/留/新", "连败", "诊断"], srows,
                     max_widths=[32, 8, 6, 5, 8, 11, 4, 30], alignments=["left", "left", "center", "right", "right", "right", "right", "left"]),
    ]
    if rep.status_changes:
        crows = [[s.project_key, f"{s.old_status} → {s.new_status}", s.title] for s in rep.status_changes[:15]]
        lines.extend(["", f"状态变更 ({len(rep.status_changes)}):", format_table(["项目键", "状态变化", "标题"], crows, max_widths=[22, 22, 52])])
    if new_items:
        lines.extend(["", f"本次新增项目 (显示前 {min(15, len(new_items))}/{len(new_items)} 条):", _render_projects_table(new_items[:15])])
    return "\n".join(lines)
_qparam = lambda qp, *ns, default="": next((v[0].strip() for n in ns if (v := qp.get(n))), default)
def _fetch_cached_asset(cfile: Path, urls: Sequence[str], *, timeout: int, mcache: dict[str, bytes] | None = None, ckey: str = "") -> bytes | None:
    if mcache is not None and ckey in mcache:
        return mcache[ckey]
    if cfile.is_file():
        with contextlib.suppress(OSError):
            if (raw := cfile.read_bytes()) and mcache is not None and len(mcache) < 256:
                mcache[ckey] = raw
            return raw
    for u in urls:
        with contextlib.suppress(urllib.error.URLError, OSError, TimeoutError):
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=timeout) as r:
                if r.status == 200 and (raw := r.read()):
                    if mcache is not None:
                        if len(mcache) >= 256:
                            mcache.clear()
                        mcache[ckey] = raw
                    with contextlib.suppress(OSError):
                        cfile.parent.mkdir(parents=True, exist_ok=True); (tmp := cfile.with_suffix(".tmp")).write_bytes(raw); tmp.replace(cfile)
                    return raw
    return None
def _is_pro_auth(auth_hdr: str) -> bool:
    env = os.environ.get("RADAR_LOCAL_PRO_KEYS", "").strip()
    if not auth_hdr.startswith("Bearer ") or not (tok := auth_hdr[7:].strip()) or not env:
        return False
    th = hash_pro_key(tok)
    return any(c in (tok, th) or c.lower() == th for c in (x.strip() for x in env.split(",") if x.strip()))
def _std_payload(an: dict[str, Any], ts: str, items: list[dict[str, Any]] | None = None, *, ok: bool = False, dl_cnt: bool = True) -> dict[str, Any]:
    return {**({"ok": True} if ok else {}), "generated_at": ts, "total": len(an["standards"]),
            **({"count": len(items)} if items is not None else {}), "stage_counts": an["stage_counts"],
            **({"open_deadlines_count": len(an["deadlines"])} if dl_cnt else {}), "level_breakdown": an["level_breakdown"],
            "deadlines": an["deadlines"], "top_orgs": an["top_orgs"], "top_committees": an["top_committees"],
            "items": an["standards"] if items is None else items}
def _resolve_taxonomy(ddir: Path, *, pub_items: list[dict[str, Any]] | None = None, ts: str = "", db_path: str | Path | None = None) -> dict[str, Any]:
    if (d := _read_json_optional(ddir / "taxonomy.json")).get("pillars") and d.get("compliance_profiles"):
        return d
    if pub_items is None:
        rdoc = _read_json_optional(ddir / "radar.json"); pub_items = [it for it in (rdoc.get("items") or []) if isinstance(it, dict)]
        if not pub_items and db_path and (dbp := resolve_db_path(db_path)).is_file():
            with RadarStorage(dbp) as st:
                pub_items = [enrich_item_presentation(it) for it in st.list_projects()]
        ts = ts or str(rdoc.get("generated_at") or now_iso())
    return build_taxonomy_payload(pub_items, ts or now_iso(), public_safe=True)
def _resolve_framework(ddir: Path, *, pub_items: list[dict[str, Any]] | None = None, ts: str = "", library_dir: str | Path | None = None) -> dict[str, Any]:
    if (d := _read_json_optional(ddir / "framework.json")).get("chains") and d.get("market_ledgers"):
        return d
    if pub_items is None:
        rdoc = _read_json_optional(ddir / "radar.json")
        pub_items, ts = _redact_items_for_public_artifacts([it for it in (rdoc.get("items") or []) if isinstance(it, dict)]), (ts or str(rdoc.get("generated_at") or now_iso()))
    return build_framework_payload(pub_items, library_dir=library_dir, generated_at=ts or now_iso())
def _vote_meta(dbp: Path, pk: str, ttl: str = "", sid: str = "", trk: str = "", tags: list[str] | None = None) -> tuple[str, str, str, list[str] | None]:
    if dbp.is_file() and (not ttl or not sid):
        with RadarStorage(dbp) as st:
            if p := st.get_project(pk):
                return ttl or str(p.get("title") or ""), sid or str(p.get("source_id") or ""), trk or str(p.get("track") or ""), (list(p.get("tags") or []) if tags is None else tags)
    return ttl, sid, trk, tags
def _reexport(db_path: str | Path | None, out_dir: str | Path | None, *, fb: str | Path | None = None, lib: str | Path | None = None) -> None:
    if out_dir and (dbp := resolve_db_path(db_path)).is_file():
        with RadarStorage(dbp) as st:
            export_all(st, out_dir, feedback_path=fb, library_dir=lib)
def _v1_ledgers(b: dict[str, Any], qp: dict[str, list[str]]) -> dict[str, Any]:
    if (ns := _LEDGER_ALIASES.get(_qparam(qp, "section").lower())) is None:
        raise ValueError("Invalid section parameter")
    rq, fw = _qparam(qp, "q", "query"), (b["fw"] or {}); toks = [t for t in rq.lower().split() if t]
    lg = fw.get("market_ledgers") if isinstance(fw.get("market_ledgers"), dict) else {}; rf = lg.get("funding") if isinstance(lg.get("funding"), dict) else {}
    pk = lambda s, seq: ([x for x in (seq or []) if isinstance(x, dict) and (not toks or all(t in json.dumps(x, ensure_ascii=False).lower() for t in toks))]
                         if ns in ("all", s) else [])
    ch, cm, sh = pk("pillars", fw.get("chains")), pk("cross_matrix", fw.get("cross_matrix")), pk("shipments", lg.get("shipments"))
    ag, rs, dl, ps = pk("agi_spillover", lg.get("agi_spillover")), pk("funding", rf.get("rotation_summary")), pk("funding", rf.get("deals")), pk("policy_via_standards", fw.get("policy_via_standards"))
    return {"ok": True, "canonical_source": "framework.json", "version": int(fw.get("version") or 1),
            "generated_at": str(fw.get("generated_at") or b["ts"]), "updated_at": str(fw.get("updated_at") or fw.get("generated_at") or b["ts"]),
            "thesis_statement": str(fw.get("thesis_statement") or ""), "section": ns, "query": {"section": ns, "q": rq},
            "counts": {"chains": len(ch), "cross_matrix": len(cm), "shipments": len(sh), "funding_deals": len(dl),
                       "agi_spillover": len(ag), "policy_via_standards": len(ps)},
            "chains": ch, "cross_matrix": cm, "shipments": sh, "funding": {"rotation_summary": rs, "deals": dl},
            "agi_spillover": ag, "policy_via_standards": ps}
def create_server(*, host: str = "127.0.0.1", port: int = 8765, site_dir: str | Path = DEFAULT_SITE_DIR,
                  db_path: str | Path | None = None, config_path: str | Path | None = None,
                  feedback_path: str | Path | None = None, library_dir: str | Path | None = None) -> http.server.ThreadingHTTPServer:
    sroot = Path(site_dir).resolve(); odir, rdb = sroot / "data", resolve_db_path(db_path)
    cfg_p, fb_p, lib_d = Path(config_path or DEFAULT_CONFIG_PATH), Path(feedback_path or DEFAULT_FEEDBACK_PATH), Path(library_dir or DEFAULT_LIBRARY_DIR)
    rlock, flock, fcache_d, tcache_d, tmem = threading.Lock(), threading.Lock(), rdb.parent / "font-cache", rdb.parent / "thumb-cache", {}
    font_re = re.compile(r"^/fonts/s/(notoserifsc|inter|newsreader|ibmplexmono)/(v[0-9]+)/([A-Za-z0-9._-]+\.woff2)$"); thumb_re = re.compile(r"^/thumb/([A-Za-z0-9_-]{11})\.jpg$")
    def _bundle() -> dict[str, Any]:
        md, rd, dd, bd = (_read_json_optional(odir / f) for f in ("meta.json", "radar.json", "digests.json", "bootstrap.json"))
        raw = [it for it in (rd.get("items") or []) if isinstance(it, dict)]
        if not raw and rdb.is_file():
            with RadarStorage(rdb) as st:
                raw = [enrich_item_presentation(it) for it in st.list_projects()]
        ts, pub = str(md.get("generated_at") or rd.get("generated_at") or now_iso()), _redact_items_for_public_artifacts(raw)
        uat, theses = load_theses_from_dir(odir, lib_d, default_updated=ts[:10]); sdig = dd or list_digests(library_dir=lib_d)
        rsp, rwk, rmo = ([e for e in (sdig.get(k) or []) if isinstance(e, dict)] for k in ("special", "weekly", "monthly")); spf = any(bool(e.get("free_full")) for e in rsp)
        return {"ts": ts, "raw": raw, "pub": pub, "theses": theses, "uat": uat, "boot": bd,
                "tax": _resolve_taxonomy(odir, pub_items=pub, ts=ts), "fw": _resolve_framework(odir, pub_items=pub, ts=ts, library_dir=lib_d),
                "rsp": rsp, "rwk": rwk, "rmo": rmo,
                "psp": [_sanitize_digest_for_public_artifact(e, full_text=(bool(e.get("free_full")) if spf else i == 0)) for i, e in enumerate(rsp)],
                "pwk": [_sanitize_digest_for_public_artifact(e, full_text=(i == 0)) for i, e in enumerate(rwk)]}
    def _v1_standards(b: dict[str, Any], qp: dict[str, list[str]]) -> dict[str, Any]:
        an, st_q, org_q, kw_q = _build_standards_analytics(b["pub"], b["ts"]), _qparam(qp, "stage", "status"), _qparam(qp, "org").lower(), _qparam(qp, "q", "query").lower()
        flt = [it for it in an["standards"]
               if (not st_q or st_q.lower() in ("all", "全部") or st_q in str(it.get("status") or ""))
               and (not org_q or org_q in f"{it.get('org') or ''} {' '.join(str(x) for x in (it.get('drafting_orgs') or []))}".lower())
               and (not kw_q or kw_q in f"{it.get('title') or ''} {it.get('std_code') or ''} {it.get('plan_code') or ''} {it.get('org') or ''} {it.get('summary') or ''}".lower())]
        return _std_payload(an, b["ts"], flt, ok=True)
    def _v1_pulse(b: dict[str, Any], _qp: dict[str, list[str]]) -> dict[str, Any]:
        pub, boot, docs = b["pub"], b["boot"], [it for it in b["pub"] if it.get("media_type") != "video"]
        core, dls, tsum = [it for it in docs if it.get("relevance") == "core"], _collect_open_deadlines(pub, b["ts"]), ((b["tax"] or {}).get("summary") or {})
        cov = (boot.get("frontpage") or {}).get("cover") or (
            {"period": "special", "key": s0.get("key") or "", "headline": s0.get("headline") or s0.get("title") or "",
             "deck": s0.get("deck") or s0.get("summary") or "", "free_full": not bool(s0.get("locked"))} if (b["psp"] and (s0 := b["psp"][0])) else None)
        hp = boot.get("hourly_pulse") or _read_json_optional(odir / "meta.json").get("hourly_pulse")
        if not hp and rdb.is_file():
            with RadarStorage(rdb) as st:
                hp = st.build_hourly_pulse(projects=pub, ref_ts=b["ts"], open_deadlines_count=len(dls))
        ss = boot.get("standards_summary") or {"total": tsum.get("mapped_standards_count", 0), "open_deadlines_count": len(dls), "mandatory_count": tsum.get("mandatory_count", 0)}
        return {"ok": True, "generated_at": b["ts"], "counts": boot.get("counts") or {"core_docs": len(core), "all_docs": len(docs), "videos": len(pub) - len(docs)},
                "hourly_pulse": hp, "tab_rollups": (b["fw"] or {}).get("tab_rollups") or {}, "standards_summary": ss, "cover": cov, "open_deadlines": dls[:5], "top_signals": core[:10]}
    def _v1_deadlines(b: dict[str, Any], qp: dict[str, list[str]]) -> dict[str, Any]:
        dls, rm = _collect_open_deadlines(b["pub"], b["ts"]), _qparam(qp, "max_days")
        if rm and not rm.isdigit():
            raise ValueError("max_days must be a non-negative integer")
        dls = [d for d in dls if int(d.get("days_left") or 0) <= int(rm)] if rm else dls
        return {"ok": True, "generated_at": b["ts"], "count": len(dls), "deadlines": dls}
    def _v1_taxonomy(b: dict[str, Any], qp: dict[str, list[str]]) -> dict[str, Any]:
        tax, pq = b["tax"], _qparam(qp, "pillar").upper()
        if pq and pq not in ("A", "B", "C", "D", "E", "F"):
            raise ValueError("pillar must be one of A..F")
        return {"ok": True, "guideline_ref": tax.get("guideline_ref"), "generated_at": tax.get("generated_at"),
                "summary": tax.get("summary"), "pillars": [p for p in (tax.get("pillars") or []) if not pq or p.get("code") == pq]}
    v1_routes: dict[str, Callable[[dict[str, Any], dict[str, list[str]]], dict[str, Any]]] = {
        "/api/v1/standards": _v1_standards, "/api/v1/ledgers": _v1_ledgers, "/api/v1/pulse": _v1_pulse,
        "/api/v1/deadlines": _v1_deadlines, "/api/v1/taxonomy": _v1_taxonomy,
        "/api/v1/framework": lambda b, qp: query_framework_matrix(b["fw"], diagnosis=_qparam(qp, "diagnosis"), chain=_qparam(qp, "chain"), q=_qparam(qp, "q", "query")),
        "/api/v1/market": lambda b, qp: query_market_ledgers(b["fw"], section=_qparam(qp, "section", default="all").lower(), q=_qparam(qp, "q", "query")),
        "/api/v1/theses": lambda b, qp: {"ok": True, "updated_at": b["uat"], "count": len(th := filter_theses(b["theses"], lens=_qparam(qp, "lens"), category=_qparam(qp, "category"), query=_qparam(qp, "q", "query"))), "theses": th},
        "/api/v1/compliance": lambda b, qp: evaluate_compliance(b["tax"], morphology=_qparam(qp, "morphology", default="biped_humanoid"), market=_qparam(qp, "market", default="cn").lower(), subsystems=",".join(qp.get("subsystems") or []) or None),
    }; text_routes: dict[str, tuple[str, str, Callable[[dict[str, Any]], str]]] = {
        "/llms.txt": ("llms.txt", "text/plain; charset=utf-8", lambda b: build_llms_txt_content(generated_at=b["ts"], public_items=b["pub"], taxonomy=b["tax"], theses=b["theses"], public_special=b["psp"], public_weekly=b["pwk"], framework=b["fw"])),
        "/llms-full.txt": ("llms-full.txt", "text/plain; charset=utf-8", lambda b: build_llms_full_txt_content(generated_at=b["ts"], public_items=b["pub"], taxonomy=b["tax"], theses=b["theses"], public_special=b["psp"], public_weekly=b["pwk"], framework=b["fw"])),
        "/feed.xml": ("feed.xml", "application/atom+xml; charset=utf-8", lambda b: build_atom_feed_xml(generated_at=b["ts"], public_items=b["pub"], public_special=b["psp"], public_weekly=b["pwk"])),
    }
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a: Any, **kw: Any) -> None:
            super().__init__(*a, directory=str(sroot), **kw)
        def log_message(self, fmt: str, *a: Any) -> None:
            if os.environ.get("RADAR_HTTP_LOG") == "1":
                super().log_message(fmt, *a)
        def end_headers(self) -> None:
            if urllib.parse.urlsplit(self.path).path.startswith(("/data/", "/api/")):
                self.send_header("Cache-Control", "no-store")
            super().end_headers()
        def _bytes(self, code: int, body: bytes, ctype: str, *, cors: bool = True, cc: str = "") -> None:
            self.send_response(code)
            for k, v in (("Content-Type", ctype), ("Content-Length", str(len(body))), *((("Cache-Control", cc),) if cc else ()), *((("Access-Control-Allow-Origin", "*"),) if cors else ())):
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        def _json(self, code: int, obj: dict[str, Any], *, cors: bool = True) -> None:
            self._bytes(code, (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"), "application/json; charset=utf-8", cors=cors)
        def _404(self, cc: str = "") -> None:
            self.send_response(404)
            if cc:
                self.send_header("Cache-Control", cc)
            self.end_headers()
        def _body_json(self, *, max_b: int = 200_000, pfx: str = "Invalid JSON") -> dict[str, Any] | None:
            try:
                if (cl := int(self.headers.get("Content-Length") or 0)) <= 0:
                    return {}
                if cl > max_b or not isinstance(d := json.loads(self.rfile.read(cl).decode("utf-8")), dict):
                    raise ValueError("Invalid request body")
                return d
            except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._json(400, {"ok": False, "error": f"{pfx}: {exc}"})
                return None
        def do_OPTIONS(self) -> None:
            self.send_response(204)
            for k, v in (("Access-Control-Allow-Origin", "*"), ("Access-Control-Allow-Methods", "GET, HEAD, POST, OPTIONS"),
                         ("Access-Control-Allow-Headers", "Authorization, Content-Type"), ("Access-Control-Max-Age", "86400")):
                self.send_header(k, v)
            self.end_headers()
        def do_HEAD(self) -> None:
            p = urllib.parse.urlsplit(self.path).path
            if p.startswith(("/api/", "/thumb/")) or p in (*text_routes, "/openapi.json") or any(p == f"/data/{fn}" and not (odir / fn).is_file() for fn in _DYNAMIC_DATA_FILES):
                return self.do_GET()
            super().do_HEAD()
        def do_GET(self) -> None:
            sp = urllib.parse.urlsplit(self.path); path, qp = sp.path, urllib.parse.parse_qs(sp.query, keep_blank_values=False)
            if tm := thumb_re.match(path):
                vid, mx = tm.group(1), _qparam(qp, "q") == "max"; ck = f"{vid}_{'max' if mx else 'mq'}.jpg"; us = [f"https://robotics.elizen.me/thumb/{vid}.jpg{'?q=max' if mx else ''}",
                      f"https://i.ytimg.com/vi/{vid}/{'maxresdefault' if mx else 'mqdefault'}.jpg", f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"]
                raw = _fetch_cached_asset(tcache_d / ck, us, timeout=4, mcache=tmem, ckey=ck)
                return self._bytes(200, raw, "image/jpeg", cc="public, max-age=2592000, immutable") if raw else self._404("public, max-age=300")
            if fm := font_re.match(path):
                raw = _fetch_cached_asset(fcache_d / "_".join(fm.groups()), [f"https://fonts.gstatic.com{path[6:]}"], timeout=8)
                return self._bytes(200, raw, "font/woff2", cors=False, cc="public, max-age=31536000, immutable") if raw else self._404("public, max-age=300")
            if path.startswith(("/thumb/", "/fonts/")):
                return self._404()
            if path in text_routes:
                fn, ct, bld = text_routes[path]
                return self._bytes(200, (sroot / fn).read_bytes() if (sroot / fn).is_file() else bld(_bundle()).encode("utf-8"), ct)
            if path == "/openapi.json":
                return self._bytes(200, (sroot / "openapi.json").read_bytes(), "application/json; charset=utf-8") if (sroot / "openapi.json").is_file() else self._json(200, build_openapi_spec())
            if path in {f"/data/{fn}" for fn in _DYNAMIC_DATA_FILES} and not (odir / path[6:]).is_file():
                b = _bundle(); dyn = {"theses.json": {"version": 1, "generated_at": b["ts"], "updated_at": b["uat"], "count": len(b["theses"]), "theses": b["theses"]},
                       "taxonomy.json": b["tax"], "framework.json": b["fw"]}
                return self._json(200, dyn[path[6:]] if path[6:] in dyn else _std_payload(_build_standards_analytics(b["pub"], b["ts"]), b["ts"]))
            if v1_fn := v1_routes.get(path):
                try:
                    return self._json(200, v1_fn(_bundle(), qp))
                except ValueError as exc:
                    return self._json(400, {"ok": False, "error": str(exc)})
            if path in ("/api/v1/pro/standards", "/api/v1/pro/digests"):
                if not _is_pro_auth(self.headers.get("Authorization") or ""):
                    return self._json(401, {"ok": False, "error": "Pro authentication required", "upgrade_url": "https://robotics.elizen.me/?subscribe=1"}, cors=False)
                b = _bundle()
                if path.endswith("standards"):
                    return self._json(200, _std_payload(_build_standards_analytics(b["raw"], b["ts"]), b["ts"], ok=True, dl_cnt=False), cors=False)
                digs = {k: [_sanitize_digest_for_public_artifact(e, full_text=True) for e in b[rk]] for k, rk in (("special", "rsp"), ("weekly", "rwk"), ("monthly", "rmo"))}
                return self._json(200, {"ok": True, "generated_at": b["ts"], "theses": b["theses"], **digs}, cors=False)
            if path == "/api/billing/plans":
                return self._json(200, {"ok": True, "checkout_mode": "concierge", "tiers": _BILLING_TIERS})
            if path == "/api/auth/session":
                return self._json(200, {"pro": False}, cors=False)
            if path == "/api/health":
                return self._json(200, {"ok": True, "mode": "local", "db_path": str(rdb), "has_data": (odir / "radar.json").is_file()})
            if path == "/api/feedback":
                with flock:
                    eng = FeedbackEngine(feedback_path=fb_p)
                    return self._json(200, {"ok": True, "votes": dict(eng.votes), "profile": eng.compute_profile()})
            super().do_GET()
        def do_POST(self) -> None:
            path = urllib.parse.urlsplit(self.path).path
            if path == "/api/feedback":
                if (d := self._body_json()) is None:
                    return
                pk, vote = str(d.get("project_key") or "").strip(), str(d.get("vote") or "").strip().lower()
                if not pk or vote not in ("up", "down", "clear"):
                    return self._json(400, {"ok": False, "error": "project_key and vote ('up'|'down'|'clear') are required"})
                with flock:
                    try:
                        rtags = d.get("tags") if isinstance(d.get("tags"), list) else None
                        ttl, sid, trk, tags = _vote_meta(rdb, pk, str(d.get("title") or ""), str(d.get("source_id") or ""), str(d.get("track") or ""), rtags)
                        votes, prof = FeedbackEngine(feedback_path=fb_p).record_vote(pk, vote, reason=str(d.get("reason") or ""), title=ttl, source_id=sid, track=trk, tags=tags)
                        _reexport(rdb, odir, fb=fb_p, lib=lib_d)
                        return self._json(200, {"ok": True, "votes": votes, "profile": prof})
                    except ValueError as exc:
                        return self._json(400, {"ok": False, "error": str(exc)})
                    except Exception as exc:
                        return self._json(500, {"ok": False, "error": str(exc)})
            if path == "/api/leads/subscribe":
                if (d := self._body_json(max_b=16_000, pfx="请求格式无效")) is None:
                    return
                try:
                    with RadarStorage(rdb) as st:
                        rec = st.add_subscriber(str(d.get("email") or "").strip(), source=str(d.get("source") or "web").strip() or "web")
                except ValueError as exc:
                    return self._json(400, {"ok": False, "error": str(exc)})
                msg = "该邮箱已在订阅列表中，每周日将继续为您发送重点动态汇总。" if rec["already_subscribed"] else "订阅登记成功，每周日将为您免费发送重点动态汇总。"
                return self._json(200, {"ok": True, "email": rec["email"], "already_subscribed": rec["already_subscribed"], "message": msg})
            if path == "/api/billing/checkout":
                if (d := self._body_json()) is None:
                    return
                if (plan := str(d.get("plan") or "").strip()) not in ("pro_annual", "team_enterprise"):
                    return self._json(400, {"ok": False, "error": "plan must be 'pro_annual' or 'team_enterprise'"})
                return self._json(200, {"ok": True, "mode": "concierge", "order_ref": f"ord_{int(time.time())}_{secrets.token_hex(4)}",
                                        "plan": plan, "message": "订单意向已登记，可复制采购编号联系开通或直接输入订阅码激活。"})
            if path == "/api/billing/claim":
                return self._json(404, {"ok": False, "error": "Claim session not found"}, cors=False)
            if path != "/api/refresh":
                return self._json(404, {"ok": False, "error": "Not found"})
            if not rlock.acquire(blocking=False):
                return self._json(409, {"ok": False, "error": "Refresh already in progress"})
            try:
                cl, enrich = int(self.headers.get("Content-Length") or 0), False
                if 0 < cl <= 10_000:
                    with contextlib.suppress(ValueError, UnicodeDecodeError):
                        b = json.loads(self.rfile.read(cl).decode("utf-8")); enrich = bool(b.get("enrich_details", False)) if isinstance(b, dict) else False
                rep = run_update(config_path=cfg_p, db_path=rdb, output_dir=odir, enrich_details=enrich, feedback_path=fb_p, library_dir=lib_d)
                self._json(200, {"ok": True, "run_id": rep.run_id, "generated_at": rep.generated_at, "total_projects": rep.total_projects,
                                 "new_items_count": rep.new_items_count, "status_changes_count": rep.status_changes_count,
                                 "healthy_sources": rep.healthy_sources, "degraded_sources": rep.degraded_sources, "error_sources": rep.error_sources})
            except Exception as exc:
                self._json(500, {"ok": False, "error": str(exc)})
            finally:
                rlock.release()
    return http.server.ThreadingHTTPServer((host, port), Handler)
def _out_text(text: str, out_path: str | Path | None = None) -> None:
    if out_path:
        Path(out_path).parent.mkdir(parents=True, exist_ok=True); Path(out_path).write_text(text + "\n", encoding="utf-8")
    print(text)
def _cmd_update(args: argparse.Namespace) -> int:
    sids = [x.strip() for v in (args.source or []) for x in v.split(",") if x.strip()] or None
    rep = run_update(config_path=args.config, db_path=args.db, output_dir=args.output_dir, source_ids=sids,
                     enrich_details=args.enrich_details, max_workers=args.max_workers,
                     feedback_path=getattr(args, "feedback_path", None), library_dir=getattr(args, "library_dir", None))
    with RadarStorage(args.db) as st:
        print(_render_update_report(rep, st.list_projects(only_new_run_id=rep.run_id)))
    tot = len(rep.source_reports)
    return 1 if ((tot > 0 and rep.error_sources == tot) or (args.strict and rep.error_sources > 0)) else 0
def _cmd_status(args: argparse.Namespace) -> None:
    with RadarStorage(args.db) as st:
        srcs, lr, stats = st.list_sources(enabled_only=False), st.get_latest_run(), st.get_stats()
    rl = f"最近巡检: Run #{lr['id']} ({_short_t(lr.get('finished_at') or lr.get('started_at'))})" if lr else "尚未执行巡检"
    rows = [[f"{s.get('name')} ({s.get('id')})", TRACK_LABELS.get(str(s.get("track") or ""), str(s.get("track") or "-")),
             STATUS_LABELS.get(str(s.get("status") or ""), str(s.get("status") or "-")),
             str(s["http_status"]) if s.get("http_status") is not None else "-", f"{s.get('latency_ms', 0)}ms",
             f"{s.get('fetched_count', 0)}/{s.get('kept_count', 0)}", str(s.get("consecutive_failures", 0)),
             _short_t(s.get("last_success")), s.get("error") or "-"] for s in srcs]
    hdr = f"信源健康状态 · {rl} | 正常 {stats['healthy_sources']} · 降级 {stats['degraded_sources']} · 异常 {stats['error_sources']}"
    print(hdr + "\n" + format_table(["信源", "赛道", "状态", "HTTP", "耗时", "抓取/保留", "连败", "最近成功", "错误"], rows,
                                    max_widths=[30, 8, 6, 5, 8, 9, 4, 16, 28],
                                    alignments=["left", "left", "center", "right", "right", "right", "right", "left", "left"]))
def _cmd_list(args: argparse.Namespace) -> None:
    flt = {"track": args.track, "relevance": args.relevance, "status": args.status, "source_id": args.source}
    with RadarStorage(args.db) as st:
        tot, items = st.count_projects(**flt), st.list_projects(**flt, limit=args.limit)
    print((f"收录动态 (共 {tot} 条，展示前 {len(items)} 条):\n" if len(items) < tot else f"收录动态 (共 {tot} 条):\n") + _render_projects_table(items))
def _cmd_new(args: argparse.Namespace) -> None:
    with RadarStorage(args.db) as st:
        if (rid := st.get_latest_run_id()) is None:
            return print("数据库暂无运行记录，请先执行 `python3 tracker.py update`。")
        tn, tc = st.count_projects(only_new_run_id=rid), st.count_status_changes(run_id=rid)
        ni, chgs = st.list_projects(only_new_run_id=rid, limit=args.limit), st.get_status_changes(run_id=rid, limit=args.limit)
    print(f"最新一轮变动 (Run #{rid}) · 新增 {tn} 条{f'（展示前 {len(ni)} 条）' if len(ni) < tn else ''} · "
          f"状态变更 {tc} 条{f'（展示前 {len(chgs)} 条）' if len(chgs) < tc else ''}")
    if chgs:
        crows = [[_short_t(s["changed_at"]), s["project_key"], f"{s['old_status']} → {s['new_status']}", s["title"]] for s in chgs]
        print("\n状态变更:\n" + format_table(["变更时间", "项目键", "状态迁移", "标题"], crows, max_widths=[16, 20, 20, 48]))
    print("\n新增项目:\n" + _render_projects_table(ni))
def _cmd_search(args: argparse.Namespace) -> None:
    kw = " ".join(args.keyword).strip()
    with RadarStorage(args.db) as st:
        tot, items = st.count_search_projects(kw), st.search_projects(kw, limit=args.limit)
    print((f"检索「{kw}」命中 {tot} 条（展示前 {len(items)} 条）:\n" if len(items) < tot else f"检索「{kw}」命中 {tot} 条:\n") + _render_projects_table(items))
def _cmd_export(args: argparse.Namespace) -> None:
    with RadarStorage(args.db) as st:
        paths = export_all(st, args.output_dir, feedback_path=getattr(args, "feedback_path", None), library_dir=getattr(args, "library_dir", None)); stats = st.get_stats()
    print(f"已导出 {stats['total_projects']} 个项目 ({stats['total_items']} 条证据) 至 {Path(args.output_dir)}\n"
          + "\n".join(f"  - {k}: {p}" for k, p in paths.items()))
def _cmd_export_public(args: argparse.Namespace) -> None:
    paths = export_public_site(args.site_dir, args.out_dir, pro_dir=args.pro_dir); print(f"已构建脱敏公网静态站点至 {Path(args.out_dir)}\n" + "\n".join(f"  - {k}: {p}" for k, p in paths.items()))
def _cmd_publish_kv(args: argparse.Namespace) -> None:
    if args.site_dir:
        export_public_site(args.site_dir, args.out_dir, pro_dir=args.pro_dir)
    ddir = str(Path(args.out_dir) / "data") if args.site_dir else args.data_dir; res = publish_public_to_edge(ddir, pro_dir=args.pro_dir, include_wire=bool(args.include_wire),
                                 endpoint=args.endpoint, token=args.token, timeout=args.timeout)
    print(f"已同步数据至 Cloudflare KV ({args.endpoint}):\n"
          + "\n".join(f"  - {r['file']}: {r['bytes']} bytes (HTTP {r['status']}, updated_at={r['updated_at']})" for r in res))
def _cmd_keygen(args: argparse.Namespace) -> None:
    r = register_pro_access_key(days=args.days, note=args.note or "", endpoint=args.endpoint, token=args.token, timeout=args.timeout)
    print(f"已生成并注册新的 Pro 订阅码（仅显示一次）:\n  订阅码:   {r['key']}\n  有效期至: {r['expires_at']}"
          f"{chr(10) + '  备注:     ' + r['note'] if r['note'] else ''}\n  Hash前8位:{r['hash'][:8]}")
def _cmd_sync_x(args: argparse.Namespace) -> None:
    r = sync_x_wire(args.output, config_path=args.accounts, per_account_limit=args.per_account, max_total=args.max_total)
    print(f"X 快讯同步完成 (模式={r['mode']}) · 账号 {r['accounts_fetched']}/{r['accounts_configured']} · 收录 {r['items_count']} 条 -> {r['output_path']}")
    if r["errors"]:
        print(f"  部分账号跳过 ({len(r['errors'])}): " + "; ".join(r["errors"][:3]))
    if args.publish_kv and r["items_count"] > 0:
        publish_public_to_edge(Path(args.output).parent, include_wire=True, endpoint=args.endpoint, token=args.token); print(f"  已同步 wire.json 至 Cloudflare KV ({args.endpoint})")
def _cmd_feedback(args: argparse.Namespace) -> None:
    fb_p, act = (Path(args.feedback_path) if args.feedback_path else DEFAULT_FEEDBACK_PATH), getattr(args, "fb_action", None); eng = FeedbackEngine(feedback_path=fb_p)
    if act in (None, "summary"):
        prof = eng.compute_profile()
        for ln in prof.get("summary_lines") or []:
            print(ln)
        if sw := (prof.get("source_weights") or {}):
            srows = [[s, str(i["up"]), str(i["down"]), f"{i['down_rate'] * 100:.0f}%", f"{i['weight_delta']:+d}", i["status"]]
                     for s, i in sorted(sw.items(), key=lambda kv: kv[1]["weight_delta"])]
            print("\n信源反馈统计:\n" + format_table(["信源 ID", "赞", "踩", "差评率", "权重调整", "状态"], srows))
        if pats := (prof.get("downweighted_patterns") or []):
            prows = [[p["pattern"], str(p["count"]), f"{p['weight_delta']:+d}", "、".join(p.get("reasons") or []) or "-"] for p in pats[:15]]
            print("\n已提炼负向关键词模式:\n" + format_table(["模式", "命中次数", "权重调整", "原因"], prows))
        return
    if act == "vote":
        vv = "up" if args.up else "down"; ttl, sid, trk, tags = _vote_meta(resolve_db_path(args.db), args.project_key)
        _, prof = eng.record_vote(args.project_key, vv, reason=args.reason or "", title=ttl, source_id=sid, track=trk, tags=tags)
        msg = f"已记录 {'👍' if vv == 'up' else '👎'} 反馈: {args.project_key}" + (f" ({args.reason})" if args.reason else "")
    elif act == "clear":
        _, prof = eng.record_vote(args.project_key, "clear"); msg = f"已清除反馈记录: {args.project_key}"
    elif act == "import":
        if not (sp := Path(args.json_path)).is_file():
            raise FileNotFoundError(f"Feedback JSON file not found: {sp}")
        merged, _, prof = eng.import_votes(sp); msg = f"已从 {sp} 合并 {merged} 条反馈至 {fb_p}"
    else:
        return
    _reexport(args.db, args.output_dir, fb=fb_p, lib=args.library_dir); print(msg + "".join(f"\n  {ln}" for ln in (prof.get("summary_lines") or [])))
def _cmd_digest(args: argparse.Namespace) -> None:
    act, lib_d = getattr(args, "digest_action", None), Path(args.library_dir or DEFAULT_LIBRARY_DIR)
    if act in (None, "list"):
        g, lb = list_digests(library_dir=lib_d), {"weekly": "周报", "monthly": "月报", "special": "专题"}
        rows = [[lb[p], d["key"], d["date_range"] or "-", str(d["item_count"]), str(d["archived_count"]), d["title"]]
                for p in ("special", "weekly", "monthly") for d in (g.get(p) or [])]
        print(f"本地研报库 ({lib_d}) · 专题 {len(g.get('special') or [])} 篇 · 周报 {len(g['weekly'])} 期 · 月报 {len(g['monthly'])} 期\n"
              + format_table(["类型", "期号", "周期", "条目", "已归档", "标题"], rows, max_widths=[6, 26, 25, 6, 8, 44]))
    elif act == "build" and args.period == "special":
        sk = args.key or "special-draft"; r = build_special_digest(key=sk, title=args.title or f"深度专题 · {sk}", force_report=args.force_report, library_dir=lib_d)
        _reexport(args.db, args.output_dir, fb=args.feedback_path, lib=lib_d); print(f"已创建专题框架: {r['manifest']['title']} ({r['report_path']})")
    elif act == "build":
        with RadarStorage(args.db) as st:
            r = build_digest(st, period=args.period, key=args.key, limit=args.limit, archive=args.archive, force=args.force,
                             force_report=args.force_report, library_dir=lib_d, feedback_path=args.feedback_path)
            if args.output_dir:
                export_all(st, args.output_dir, feedback_path=args.feedback_path, library_dir=lib_d)
        m = r["manifest"]; print(f"已生成 {m['title']} ({m['date_range']}) · 收录 {m['item_count']} 条 · 已归档 {m['archived_count']} 条\n"
              f"  - manifest: {r['manifest_path']}\n  - report:   {r['report_path']} ({'已写入基线' if r['report_written'] else '保留已有精编版'})")
        if ars := r["archive_results"]:
            via = Counter(a.fetched_via for a in ars)
            print(f"  - sources:  {', '.join(f'{k}={v}' for k, v in sorted(via.items()))} | 本地 PDF 附件 {sum(len(a.local_attachments) for a in ars)} 份")
def _cmd_research(args: argparse.Namespace) -> int:
    act = getattr(args, "research_action", None)
    if act == "transcript":
        if args.url:
            urls = [(args.url, "", "")]
        elif args.latest:
            with RadarStorage(args.db) as st:
                ps = st.list_projects()
            is_yt = lambda p: (("youtube.com/watch" in str(p.get("url") or "") or "youtu.be/" in str(p.get("url") or ""))
                               and str(p.get("status") or "") in ("大佬访谈", "真机与系统", "前沿圆桌"))
            vs = sorted(filter(is_yt, ps), key=lambda x: str(x.get("published_at") or x.get("first_seen") or ""), reverse=True)
            urls = [(str(v["url"]), str(v.get("title") or ""), str(v.get("published_at") or "")) for v in vs[: max(1, int(args.latest))]]
        else:
            raise ValueError("请提供 --url <youtube_url> 或 --latest <N>")
        ok = 0
        for u, ttl, pub in urls:
            r = fetch_youtube_transcript(u, output_dir=args.output_dir, title=ttl, published_at=pub); ok += int(bool(r["ok"]))
            print(f"[OK] {r['video_id']} | {r['fetched_via']} ({r['language']}) | {r['chars']} chars -> {r['output_path']}"
                  if r["ok"] else f"[SKIP] {r['video_id']} | {r['error']}")
        return 0 if ok > 0 else 1
    if act == "paper":
        r = extract_arxiv_pdf_sections(args.arxiv, output_dir=args.output_dir)
        print(f"[OK] arXiv:{r['arxiv_id']} | {r['title']} | {r['total_chars']} chars | sections={r['sections']} -> {r['output_path']}"
              if r["ok"] else f"[SKIP] arXiv:{r['arxiv_id']} | {r['error']}")
        return 0 if r["ok"] else 1
    theses = load_theses(library_dir=getattr(args, "library_dir", None)).get("theses") or []
    if (getattr(args, "dossier_action", None) or "list") == "show":
        tgt = str(getattr(args, "thesis_id", "") or "").strip()
        if not (found := next((t for t in theses if t["id"] == tgt or t["slug"] == tgt), None)):
            raise FileNotFoundError(f"未找到议题: {tgt}")
        print(json.dumps(found, ensure_ascii=False, indent=2))
        return 0
    rows = [[t["id"], t["category"], t["confidence"], str(len(t["pro_evidence"])), str(len(t["counter_evidence"])), t["title"]] for t in theses]
    print(f"长期路线分歧台账 · 共 {len(theses)} 项核心命题\n" + format_table(["ID", "类别", "置信度", "正方", "反方", "命题"], rows, max_widths=[18, 12, 8, 4, 4, 52]))
    return 0
def _cmd_audit(args: argparse.Namespace) -> int:
    rep = run_self_audit(config_path=args.config, db_path=args.db, feedback_path=args.feedback_path)
    _out_text(json.dumps(rep.to_dict(), ensure_ascii=False, indent=2) if args.json else format_audit_markdown(rep), args.output)
    return 1 if (args.strict and rep.count_by_severity("high") > 0) else 0
def _cmd_framework(args: argparse.Namespace) -> None:
    fw = _resolve_framework(Path(args.data_dir), library_dir=args.library_dir)
    sec, dg, ch, q = str(args.section or "overview").strip().lower(), str(args.diagnosis or "").strip(), str(args.chain or "").strip(), str(args.query or "").strip()
    obj = (query_market_ledgers(fw, section=sec, q=q) if sec in ("shipments", "funding", "agi") else query_framework_matrix(fw, diagnosis=dg, chain=ch, q=q)) if args.format == "json" else None
    _out_text(json.dumps(obj, ensure_ascii=False, indent=2) if obj is not None else format_framework_markdown(fw, section=sec, diagnosis=dg, chain=ch, q=q).rstrip("\n"), args.output)
def _cmd_compliance(args: argparse.Namespace) -> None:
    tax = _resolve_taxonomy(Path(args.data_dir), db_path=args.db); subs = list(dict.fromkeys(p.strip() for raw in (args.subsystems or []) for p in str(raw).split(",") if p.strip()))
    res = evaluate_compliance(tax, morphology=args.morphology, market=args.market, subsystems=subs or None)
    _out_text(json.dumps(res, ensure_ascii=False, indent=2) if args.format == "json" else res["markdown"].rstrip("\n"), args.output)
def _cmd_pro_key(args: argparse.Namespace) -> None:
    act = getattr(args, "pro_key_action", None)
    if act == "issue":
        rk, kh = generate_pro_key(prefix=args.prefix); now, er = datetime.now(timezone.utc), str(args.expires or "").strip()
        exp = (f"{er}T23:59:59+00:00" if re.match(r"^\d{4}-\d{2}-\d{2}$", er) else er) if er else (now + timedelta(days=max(1, int(args.days)))).isoformat(timespec="seconds")
        pl = {"key": rk, "hash": kh, "label": (args.label or "").strip(), "active": True, "created_at": now.isoformat(timespec="seconds"), "expires_at": exp}
        lbl_s = f"\n  标签备注:   {pl['label']}" if pl["label"] else ""; print(json.dumps(pl, ensure_ascii=False, indent=2) if getattr(args, "json", False)
              else f"已签发新的本地/边缘 Pro 访问凭证（明文仅显示一次）:\n  订阅码:     {rk}\n  SHA-256:    {kh}{lbl_s}\n  有效期至:   {exp}")
    elif act == "hash":
        if not (tk := (getattr(args, "key", "") or getattr(args, "key_opt", "") or "").strip()):
            raise ValueError("请提供待计算 SHA-256 的订阅码")
        print(json.dumps({"hash": hash_pro_key(tk)}, ensure_ascii=False, indent=2) if getattr(args, "json", False) else hash_pro_key(tk))
    else:
        raise ValueError("请指定子命令: `tracker.py pro-key issue` 或 `tracker.py pro-key hash <key>`")
def _cmd_serve(args: argparse.Namespace) -> None:
    srv = create_server(host=args.host, port=args.port, site_dir=args.site_dir, db_path=args.db,
                        config_path=args.config, feedback_path=args.feedback_path, library_dir=args.library_dir)
    print(f"具身智能与标准动态雷达已启动: http://{args.host}:{srv.server_address[1]}/\n"
          f"静态目录: {Path(args.site_dir).resolve()}  |  数据库: {resolve_db_path(args.db)}\n按 Ctrl+C 停止服务。")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已安全停止。")
    finally:
        srv.server_close()
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tracker.py", description="具身智能与标准动态雷达 CLI"); sub = parser.add_subparsers(dest="command", metavar="<command>")
    cmn_map: dict[str, tuple[str, dict[str, Any]]] = {
        "config": ("--config", {"default": str(DEFAULT_CONFIG_PATH)}), "db": ("--db", {"default": None}),
        "output_dir": ("--output-dir", {"default": str(DEFAULT_OUTPUT_DIR)}), "data_dir": ("--data-dir", {"default": str(DEFAULT_OUTPUT_DIR)}),
        "feedback": ("--feedback-path", {"default": None}), "feedback!": ("--feedback-path", {"default": argparse.SUPPRESS}),
        "library": ("--library-dir", {"default": None}), "library!": ("--library-dir", {"default": argparse.SUPPRESS}),
        "limit": ("--limit", {"type": int, "default": 30}), "json": ("--json", {"action": "store_true"}),
        "strict": ("--strict", {"action": "store_true"}), "token": ("--token", {"default": None}),
    }
    def _mk(par: Any, name: str, fn: Any, cmn: str = "", args: Sequence[tuple[str | tuple[str, ...], Any]] = ()) -> argparse.ArgumentParser:
        p = par.add_parser(name)
        for f in cmn.split():
            if f == "fmt_out":
                p.add_argument("--format", choices=["markdown", "json"], default="markdown"); p.add_argument("--output", default=None)
            else:
                p.add_argument(cmn_map[f][0], **cmn_map[f][1])
        for opt, sp in args:
            akw = sp if isinstance(sp, dict) else ({"action": "store_true"} if sp is True else ({"type": int, "default": sp} if isinstance(sp, int) and not isinstance(sp, bool) else {"default": sp}))
            p.add_argument(*((opt,) if isinstance(opt, str) else opt), **akw)
        p.set_defaults(func=fn)
        return p
    for nm, fn, cm, ar in (
        ("update", _cmd_update, "config db output_dir feedback library strict", (("--source", {"action": "append"}), ("--enrich-details", True), ("--max-workers", 4))),
        ("status", _cmd_status, "db", ()),
        ("list", _cmd_list, "db limit", (("--track", {"choices": list(TRACKS), "default": None}), ("--relevance", {"choices": ["core", "related"], "default": None}), ("--status", None), ("--source", None))),
        ("new", _cmd_new, "db limit", ()),
        ("search", _cmd_search, "db limit", (("keyword", {"nargs": "+"}),)),
        ("export", _cmd_export, "db output_dir feedback library", ()),
        ("export-public", _cmd_export_public, "", (("--site-dir", str(DEFAULT_SITE_DIR)), ("--out-dir", str(PROJECT_ROOT / "dist-public")), ("--pro-dir", None))),
        ("publish-kv", _cmd_publish_kv, "token", (("--data-dir", str(PROJECT_ROOT / "dist-public" / "data")), ("--pro-dir", None), ("--include-wire", True), ("--site-dir", None), ("--out-dir", str(PROJECT_ROOT / "dist-public")), ("--endpoint", DEFAULT_EDGE_SYNC_ENDPOINT), ("--timeout", 30))),
        ("keygen", _cmd_keygen, "token", (("--days", 365), ("--note", ""), ("--endpoint", DEFAULT_EDGE_ADMIN_ENDPOINT), ("--timeout", 20))),
        ("sync-x", _cmd_sync_x, "token", (("--accounts", str(DEFAULT_X_ACCOUNTS_PATH)), ("--output", str(DEFAULT_OUTPUT_DIR / "wire.json")), ("--per-account", 4), ("--max-total", 36), ("--publish-kv", True), ("--endpoint", DEFAULT_EDGE_SYNC_ENDPOINT))),
        ("audit", _cmd_audit, "config db feedback json strict", (("--output", None),)),
        ("mcp", lambda a: run_stdio_mcp_server(data_dir=a.data_dir, library_dir=getattr(a, "library_dir", None)), "data_dir library", ()),
        ("framework", _cmd_framework, "data_dir library fmt_out", (("--section", {"choices": ["overview", "matrix", "chains", "cases", "shipments", "funding", "agi", "policy"], "default": "overview"}), ("--diagnosis", ""), ("--chain", {"choices": ["", *VALID_CHAIN_IDS], "default": ""}), (("--query", "-q"), ""))),
        ("compliance", _cmd_compliance, "data_dir db fmt_out", (("--morphology", {"choices": [m["id"] for m in COMPLIANCE_MORPHOLOGIES], "default": "biped_humanoid"}), ("--market", {"choices": [m["id"] for m in COMPLIANCE_MARKETS], "default": "cn"}), ("--subsystems", {"action": "append", "default": None}))),
        ("serve", _cmd_serve, "db config feedback library", (("--host", "127.0.0.1"), ("--port", 8765), ("--site-dir", str(DEFAULT_SITE_DIR)))),
    ):
        _mk(sub, nm, fn, cm, ar)
    fb_s = _mk(sub, "feedback", _cmd_feedback, "feedback").add_subparsers(dest="fb_action", metavar="<action>"); _mk(fb_s, "summary", _cmd_feedback, "feedback!")
    vgrp = _mk(fb_s, "vote", _cmd_feedback, "db output_dir feedback! library", (("project_key", {}), ("--reason", ""))).add_mutually_exclusive_group(required=True)
    vgrp.add_argument("--up", action="store_true"); vgrp.add_argument("--down", action="store_true")
    _mk(fb_s, "import", _cmd_feedback, "db output_dir feedback! library", (("json_path", {}),))
    _mk(fb_s, "clear", _cmd_feedback, "db output_dir feedback! library", (("project_key", {}),))
    dg_s = _mk(sub, "digest", _cmd_digest, "library").add_subparsers(dest="digest_action", metavar="<action>")
    _mk(dg_s, "build", _cmd_digest, "db output_dir feedback library!", (("--period", {"choices": ["weekly", "monthly", "special"], "required": True}), ("--key", None), ("--title", None), ("--limit", {"type": int, "default": None}), ("--archive", True), ("--force", True), ("--force-report", True)))
    _mk(dg_s, "list", _cmd_digest, "library!"); rs_s = _mk(sub, "research", _cmd_research).add_subparsers(dest="research_action", metavar="<action>")
    _mk(rs_s, "transcript", _cmd_research, "db", (("--url", None), ("--latest", {"type": int, "default": None}), ("--output-dir", None)))
    _mk(rs_s, "paper", _cmd_research, "", (("--arxiv", {"required": True}), ("--output-dir", None)))
    _mk(rs_s, "dossier", _cmd_research, "library", (("dossier_action", {"nargs": "?", "choices": ["list", "show"], "default": "list"}), ("thesis_id", {"nargs": "?", "default": ""})))
    pk_s = _mk(sub, "pro-key", _cmd_pro_key).add_subparsers(dest="pro_key_action", metavar="<issue|hash>")
    _mk(pk_s, "issue", _cmd_pro_key, "json", (("--label", ""), ("--expires", None), ("--days", 365), ("--prefix", "rbt_live_")))
    _mk(pk_s, "hash", _cmd_pro_key, "json", (("key", {"nargs": "?", "default": ""}), ("--key", {"dest": "key_opt", "default": ""})))
    return parser
def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser(); args = parser.parse_args(list(argv) if argv is not None else None)
    if not getattr(args, "command", None):
        parser.print_help()
        return 0
    try:
        return 0 if (rc := args.func(args)) is None else int(rc)
    except FileNotFoundError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"参数错误: {exc}", file=sys.stderr)
        return 2
if __name__ == "__main__":
    raise SystemExit(main())

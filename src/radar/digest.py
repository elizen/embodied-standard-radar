"""Weekly & monthly balanced 5-track digest selection, archiving, and library export."""
from __future__ import annotations; import calendar, json, re; from datetime import date, datetime, timedelta; from pathlib import Path; from typing import Any, Callable
from .adapters import Fetcher, http_fetch; from .archiver import ArchiveResult, archive_items
from .feedback import FeedbackEngine, _write_text_atomic, apply_feedback_to_items; from .models import TRACKS, clean_text, now_iso; from .storage import RadarStorage
Obj = dict[str, Any]; DEFAULT_LIBRARY_DIR = Path(__file__).resolve().parents[2] / "library"; WEEKLY_DEFAULT_LIMIT, MONTHLY_DEFAULT_LIMIT = 12, 18
WEEKLY_QUOTAS = {"standard": 3, "committee": 2, "policy": 2, "industry": 3, "tech": 2}; MONTHLY_QUOTAS = {"standard": 5, "committee": 3, "policy": 3, "industry": 4, "tech": 3}
TRACK_CN = {"standard": "标准追踪", "committee": "标委会动态", "policy": "政策法规", "industry": "产业与资本", "tech": "前沿技术"}
_ORDERED_TRACKS = ("standard", "committee", "policy", "industry", "tech"); _TRACK_ORDER = {t: i for i, t in enumerate(_ORDERED_TRACKS)}
_MANIFEST_KEYS = ("level", "std_code", "plan_code", "status", "title", "summary", "org", "source_id", "source_name", "url"); _UTR_HINTS = tuple((
    "gbz-registry tc591 tc260 tc28 miit-tc1-plans iso-tc299 iso-sc42 itu ieee-sa ieee-ras samr-db samr-hb nist eu- weekly-robotics "
    "ros-discourse robohub import-ai interconnects semianalysis ifr a3 gh-genesis gh-nvidia-gr00t gh-huggingface-lerobot "
    "gh-deepmind-mujoco gh-nvidia-isaaclab x-humanoid galbot 1x agility beijing-jxj shanghai-gov"
).split()); _FIRST_HAND = tuple("samr-gb sac- miit- tc260- itu- iso- gov-cn nda- eu- beijing- shanghai- oem- gh- hf-daily-papers deepmind- nvidia- huggingface-".split())
_CAP_TAGS, _MILE_ST = frozenset({"融资", "并购", "IPO", "量产", "商业化", "供应链", "新品发布"}), frozenset({"征求意见", "正在审批", "即将实施", "现行", "已发布"})
_WK_RE, _MO_RE = re.compile(r"^(20\d{2})-W(\d{2})$"), re.compile(r"^(20\d{2})-(\d{2})$")
_FENCE_RE, _CJK_RE, _LAT_RE = re.compile(r"```[\s\S]*?```"), re.compile(r"[\u4e00-\u9fff]"), re.compile(r"[A-Za-z0-9_]+")
def _finalize(ddir: Path, mf: Obj, render_fn: Callable[[Obj], str], force: bool, arcs: list[ArchiveResult]) -> Obj:
    mp, rp = ddir / "manifest.json", ddir / "REPORT.md"; _write_text_atomic(mp, json.dumps(mf, ensure_ascii=False, indent=2) + "\n")
    if wr := (force or not rp.is_file()):
        _write_text_atomic(rp, render_fn(mf))
    return {"digest_dir": ddir, "manifest_path": mp, "report_path": rp, "report_written": wr, "manifest": mf, "archive_results": arcs}
def compute_date_window(period: str, key: str, *, reference_date: date | None = None) -> tuple[date, date]:
    ref = reference_date or datetime.now().date()
    if period == "weekly" and (m := _WK_RE.match(key.strip())):
        mon, sun = date.fromisocalendar(int(m[1]), int(m[2]), 1), date.fromisocalendar(int(m[1]), int(m[2]), 7)
        return (min(mon, ref - timedelta(days=6)), ref) if mon <= ref <= sun else (mon, sun)
    if period == "monthly" and (m := _MO_RE.match(key.strip())):
        s, e = date(y := int(m[1]), mo := int(m[2]), 1), date(y, mo, calendar.monthrange(y, mo)[1])
        return (s, ref) if s <= ref <= e else (s, e)
    raise ValueError(f"Invalid digest period/key: {period}/{key}")
def _iso_d(v: Any) -> date | None:
    try:
        return date.fromisoformat(str(v).strip()[:10]) if v else None
    except ValueError:
        return None
def _rank_score(it: Obj, period: str, ws: date, we: date) -> tuple[int, float, str]:
    pd, sd = _iso_d(it.get("published_at")), _iso_d(it.get("first_seen")); ed, ext = (pd or sd), ws - timedelta(days=21 if period == "weekly" else 30)
    tier = 3 if (pd and ws <= pd <= we) else (2 if (sd and ws <= sd <= we and (not pd or pd >= ext)) else int(bool(ed and ext <= ed <= we)))
    core, cap, att = (it.get("relevance") == "core"), bool(set(it.get("tags") or []) & _CAP_TAGS), bool(it.get("attachments"))
    bkt = 4 if (tier == 3 and core) else (3 if (tier == 3 or (tier in (1, 2) and core)) else (2 if tier in (1, 2) else int(core)))
    sc = float(it.get("score") or 50) + (12.0 if core else 0.0) + (4.0 if tier == 3 else 0.0); sc += 5.0 if str(it.get("source_id") or "").lower().startswith(_FIRST_HAND) else 0.0
    if period == "monthly":
        sc += (8.0 if len(it.get("events") or []) >= 2 else 0.0) + (5.0 if str(it.get("status") or "") in _MILE_ST else 0.0)
        sc += (4.0 if str(it.get("level") or "") in ("国家级", "部委", "国标", "国际") else 0.0) + (5.0 if cap else 0.0) + (4.0 if att else 0.0)
    else:
        sc += (3.0 if cap else 0.0) + (2.0 if att else 0.0)
    return (bkt, sc, ed.isoformat() if ed else "")
def select_digest_items(items: list[Obj], *, period: str, key: str, limit: int | None = None,
                        reference_date: date | None = None) -> tuple[list[Obj], date, date]:
    if period not in ("weekly", "monthly"):
        raise ValueError(f"Unsupported digest period: {period}")
    t_lim = limit if limit is not None else (WEEKLY_DEFAULT_LIMIT if period == "weekly" else MONTHLY_DEFAULT_LIMIT)
    ws, we = compute_date_window(period, key, reference_date=reference_date); bq = WEEKLY_QUOTAS if period == "weekly" else MONTHLY_QUOTAS
    ex = {t: (bq.get(t, 1) / sum(bq.values())) * max(0, t_lim) for t in TRACKS}
    quotas = {t: (1 if t_lim >= len(TRACKS) and int(v) == 0 else int(v)) for t, v in ex.items()} if t_lim > 0 else {t: 0 for t in TRACKS}
    for _, t in sorted(((ex[t] - quotas[t], t) for t in TRACKS), reverse=True)[:max(0, t_lim - sum(quotas.values()))]:
        quotas[t] += 1
    while sum(quotas.values()) > max(0, t_lim) and quotas[tm := max(quotas, key=quotas.__getitem__)] > 0:
        quotas[tm] -= 1
    by_tr: dict[str, list[tuple[tuple[int, float, str], Obj]]] = {t: [] for t in TRACKS}
    for it in items:
        fb, pd = it.get("feedback"), _iso_d(it.get("published_at"))
        if not ((isinstance(fb, dict) and fb.get("vote") == "down") or int(it.get("weight_delta") or 0) <= -20 or (pd and pd > we)):
            by_tr.setdefault(str(it.get("track") or "standard"), []).append((_rank_score(it, period, ws, we), it))
    for pool in by_tr.values():
        pool.sort(key=lambda p: p[0], reverse=True)
    sel, sel_k, src_c = [], set(), {}
    def _pick(pool: list[Any], need: int, max_s: int, in_w: bool) -> int:
        got = 0
        for rk, it in pool:
            if got >= need or len(sel) >= t_lim:
                break
            pk, sid = str(it.get("project_key") or it.get("id") or ""), str(it.get("source_id") or "")
            if pk and pk not in sel_k and not (in_w and rk[0] < 3) and src_c.get(sid, 0) < max_s:
                sel.append(dict(it)); sel_k.add(pk); src_c[sid], got = src_c.get(sid, 0) + 1, got + 1
        return got
    for t in _ORDERED_TRACKS:
        q, got = quotas.get(t, 0), 0
        for ms, iw in ((1, True), (1, False), (2, True), (2, False), (5, False)):
            got += _pick(by_tr.get(t, []), q - got, ms, iw) if got < q else 0
    rem = sorted((p for pool in by_tr.values() for p in pool), key=lambda x: x[0], reverse=True)
    for ms, iw in (((3, True), (6, False)) if len(sel) < t_lim else ()):
        _pick(rem, t_lim - len(sel), ms, iw)
    is_utr = lambda it: (any(h in str(it.get("source_id") or "").lower() for h in _UTR_HINTS) or bool(it.get("plan_code"))
                         or str(it.get("std_code") or "").upper().startswith(("GB/Z", "ISO", "IEC", "DB", "YD/T", "SJ/T")))
    utr_s = set(sorted([i for i, it in enumerate(sel) if is_utr(it)],
                       key=lambda i: (sel[i].get("track") in ("standard", "committee", "policy"), int(sel[i].get("score") or 0)),
                       reverse=True)[:min(4 if period == "weekly" else 5, max(1, len(sel) // 3))])
    for i in range(len(sel) - 1, -1, -1):
        if len(utr_s) >= min(3, len(sel)):
            break
        utr_s.add(i)
    for i, it in enumerate(sel):
        it["section"] = "under_the_radar" if i in utr_s else "core_must_read"
    sel.sort(key=lambda it: (it["section"] != "core_must_read", _TRACK_ORDER.get(str(it.get("track") or ""), 9), -int(it.get("score") or 0)))
    for rk, it in enumerate(sel, 1):
        it["rank"] = rk
    return sel, ws, we
def _render_baseline(mf: Obj) -> str:
    pcn, items, tc = ("周报" if mf["period"] == "weekly" else "月报"), (mf.get("items") or []), (mf.get("track_counts") or {})
    tsum = " · ".join(f"{TRACK_CN.get(t, t)} {tc.get(t, 0)}" for t in _ORDERED_TRACKS)
    out = [f"# {mf['title']}\n\n> **统计周期**：{mf['date_range']} | **类型**：{pcn} | **收录条目**：{len(items)} 条"
           f"（已归档全文 {mf.get('archived_count', 0)} 条）\n> **赛道分布**：{tsum}\n\n## 一、核心必读动态\n"]
    def _bul(it: Obj, wt: bool = False) -> list[str]:
        c, tr = (it.get("std_code") or it.get("plan_code")), TRACK_CN.get(it.get("track", ""), it.get("track", ""))
        meta = f"{it.get('source_name')} · {it.get('published_at') or '-'}" + ("" if wt else f" · {it.get('status') or '动态'}")
        return [f"- **[{it['rank']:02d}] {f'[{tr}] ' if wt else ''}{f'`{c}` ' if c else ''}[{it['title']}]({it['url']})**（{meta}）",
                *([f"  - {clean_text(it['summary'], max_len=220)}"] if it.get("summary") else [])]
    for t in _ORDERED_TRACKS:
        if grp := [it for it in items if it.get("section") != "under_the_radar" and it.get("track") == t]:
            out.extend([f"### {TRACK_CN.get(t, t)}\n", *(ln for it in grp for ln in _bul(it)), ""])
    if utr := [it for it in items if it.get("section") == "under_the_radar"]:
        out.extend(["## 二、防遗漏盲区（Under the Radar）\n", *(ln for it in utr for ln in _bul(it, True)), ""])
    out.append("## 三、本期收录原文清单\n\n| 序号 | 板块 | 赛道 | 日期 | 标题 | 来源 | 归档通道 |\n| :---: | :--- | :--- | :--- | :--- | :--- | :--- |")
    for it in items:
        sec = "防遗漏盲区" if it.get("section") == "under_the_radar" else "核心必读"
        via, ttl = (it.get("fetched_via") or "未归档") + (" + PDF" if it.get("has_pdf") else ""), str(it.get("title") or "").replace("|", "\\|")
        out.append(f"| {it['rank']:02d} | {sec} | {TRACK_CN.get(str(it.get('track') or ''), '')} | {it.get('published_at') or '-'} | [{ttl}]({it['url']}) | {it.get('source_name') or '-'} | {via} |")
    return "\n".join([*out, ""])
def build_digest(storage: RadarStorage, *, period: str, key: str | None = None, limit: int | None = None, archive: bool = False,
                 force: bool = False, force_report: bool = False, library_dir: str | Path | None = None,
                 feedback_path: str | Path | None = None, fetcher: Fetcher = http_fetch, jina_delay: float = 1.0,
                 reference_date: date | None = None) -> Obj:
    if period not in ("weekly", "monthly"):
        raise ValueError(f"Unsupported digest period: {period}")
    ref = reference_date or datetime.now().date()
    dkey = (key.strip() if key and key.strip() else (f"{ref.isocalendar()[0]}-W{ref.isocalendar()[1]:02d}" if period == "weekly" else f"{ref.year}-{ref.month:02d}"))
    (ddir := (Path(library_dir) if library_dir else DEFAULT_LIBRARY_DIR) / period / dkey).mkdir(parents=True, exist_ok=True); fb = FeedbackEngine(feedback_path=feedback_path)
    sel, ws, we = select_digest_items(apply_feedback_to_items(storage.list_projects(), fb.compute_profile(), fb.votes, reference_date=ref),
                                      period=period, key=dkey, limit=limit, reference_date=ref)
    arcs = archive_items(sel, ddir / "sources", fetcher=fetcher, force=force, jina_delay=jina_delay) if (archive and sel) else []
    amap, m_items, tc = {r.project_key: r for r in arcs}, [], {t: 0 for t in TRACKS}
    for it in sel:
        pk, t = str(it.get("project_key") or ""), str(it.get("track") or "standard"); tc[t], ar = tc.get(t, 0) + 1, amap.get(pk)
        atts, rel = (list(ar.local_attachments) if ar else []), (ar.relative_path if ar else "")
        m_items.append({**{k: str(it.get(k) or "") for k in _MANIFEST_KEYS}, "rank": int(it["rank"]), "project_key": pk, "track": t,
                        "section": str(it.get("section") or "core_must_read"), "relevance": str(it.get("relevance") or "related"),
                        "drafting_orgs": list(it.get("drafting_orgs") or []), "published_at": it.get("published_at"),
                        "tags": list(it.get("tags") or []), "score": int(it.get("score") or 0), "archive_file": rel, "archived_file": rel,
                        "fetched_via": ar.fetched_via if ar else "", "local_attachments": atts, "pdf_url": ar.pdf_url if ar else "",
                        "has_pdf": bool(atts or (ar and ar.pdf_url))})
    pcn, dr, uc = ("周报" if period == "weekly" else "月报"), f"{ws.isoformat()} ~ {we.isoformat()}", sum(1 for x in m_items if x["section"] == "under_the_radar")
    summ = f"本期（{dr}）精选 {len(m_items)} 条重点动态（含 {uc} 条补充线索），覆盖标准 {tc['standard']}、标委会 {tc['committee']}、政策 {tc['policy']}、产业与资本 {tc['industry']}、前沿技术 {tc['tech']}。"
    mf = {"version": 1, "period": period, "key": dkey, "title": f"具身智能与标准动态{pcn} · {dkey}", "date_range": dr,
          "window_start": ws.isoformat(), "window_end": we.isoformat(), "generated_at": now_iso(), "item_count": len(m_items),
          "archived_count": sum(1 for x in m_items if x["archive_file"]), "track_counts": tc, "summary": summ, "items": m_items}
    return _finalize(ddir, mf, _render_baseline, force_report, arcs)
def build_special_digest(*, key: str, title: str, headline: str = "", deck: str = "", kicker: str = "深度专题 · SPECIAL DOSSIER",
                         anchors: list[str] | None = None, free_full: bool = True, featured: bool = True, force_report: bool = False,
                         library_dir: str | Path | None = None, reference_date: date | None = None) -> Obj:
    if not (dkey := key.strip()):
        raise ValueError("Special digest requires a non-empty --key")
    ((ddir := (Path(library_dir) if library_dir else DEFAULT_LIBRARY_DIR) / "specials" / dkey) / "sources").mkdir(parents=True, exist_ok=True)
    mf = {"version": 1, "period": "special", "key": dkey, "title": title.strip() or f"深度专题 · {dkey}", "items": [],
          "kicker": kicker.strip() or "深度专题 · SPECIAL DOSSIER", "headline": (headline or title).strip(), "deck": deck.strip(),
          "anchors": list(anchors or []), "date_range": (reference_date or datetime.now().date()).isoformat(), "item_count": 0,
          "generated_at": now_iso(), "featured": bool(featured), "free_full": bool(free_full), "archived_count": 0,
          "track_counts": {t: 0 for t in TRACKS}, "summary": deck.strip() or title.strip()}
    tpl = lambda m: (f"# {m.get('headline') or m['title']}\n\n> {m.get('deck') or m.get('summary') or '围绕核心命题展开的跨源深度分析。'}\n\n"
                     + (f"**关键词锚点**：{' · '.join(str(a) for a in m['anchors'])}\n\n" if m.get("anchors") else "")
                     + "## 一、核心判断与对照总表\n\n| 维度 | 主流路径 | 实测约束 | 证据来源 |\n| :--- | :--- | :--- | :--- |\n"
                     "| 模型架构 | （待补） | （待补） | （待补） |\n\n## 二、关键路线与下一步验证指标\n\n1. （待补可观测指标与时间窗口）\n")
    return _finalize(ddir, mf, tpl, force_report, [])
def list_digests(library_dir: str | Path | None = None) -> dict[str, list[Obj]]:
    root, res = (Path(library_dir) if library_dir else DEFAULT_LIBRARY_DIR), {"weekly": [], "monthly": [], "special": []}
    for per, fld, pcn in (("weekly", "weekly", "周报"), ("monthly", "monthly", "月报"), ("special", "specials", "专题")):
        for ch in (sorted(pdir.iterdir(), key=lambda p: p.name, reverse=True) if (pdir := root / fld).is_dir() else ()):
            rp, mp = ch / "REPORT.md", ch / "manifest.json"
            if not ch.is_dir() or ch.name.startswith(".") or (not rp.is_file() and not mp.is_file()):
                continue
            try:
                mf = json.loads(mp.read_text(encoding="utf-8")) if mp.is_file() else {}
            except (OSError, json.JSONDecodeError):
                mf = {}
            md, k = (rp.read_text(encoding="utf-8") if rp.is_file() else ""), str(mf.get("key") or ch.name)
            ttl = next((s[2:].strip() for ln in md.splitlines() if (s := ln.strip()).startswith("# ")),
                       str(mf.get("title") or f"具身智能与标准动态{pcn} · {k}"))
            ql: list[str] = []
            for ln in md.splitlines():
                if (s := ln.strip()).startswith(">"):
                    ql.extend([q] if (q := s.lstrip(">").strip()) else [])
                elif ql:
                    break
            summ = clean_text(" ".join(ql), max_len=280) if len(" ".join(ql)) >= 20 else str(mf.get("summary") or "")
            cmd, its = _FENCE_RE.sub("", md), list(mf.get("items") or []); cjk, lat = len(_CJK_RE.findall(cmd)), len(_LAT_RE.findall(cmd))
            rmin = int(mf.get("reading_time_min") or (max(1, round(cjk / 450.0 + lat / 220.0)) if (cjk or lat) else 1))
            dk = "深度专题 · SPECIAL DOSSIER" if per == "special" else (f"周期周报 · {k}" if per == "weekly" else f"月度复盘 · {k}")
            res[per].append({"key": k, "period": per, "title": ttl, "kicker": str(mf.get("kicker") or dk).strip(), "reading_time_min": rmin,
                             "headline": str(mf.get("headline") or ttl).strip(), "deck": str(mf.get("deck") or summ).strip(),
                             "anchors": [s for a in (mf.get("anchors") or []) if (s := str(a).strip())][:6], "markdown": md, "items": its,
                             "featured": bool(mf.get("featured", False)), "free_full": bool(mf.get("free_full", per == "weekly")),
                             "date_range": str(mf.get("date_range") or ""), "item_count": int(mf.get("item_count") or len(its)),
                             "archived_count": int(mf.get("archived_count") or sum(1 for it in its if it.get("archive_file"))),
                             "track_counts": dict(mf.get("track_counts") or {}), "summary": summ, "generated_at": str(mf.get("generated_at") or "")})
    return res

"""Static JSON exporter & two-tier Public/Pro edge sync for Embodied AI & Standard Radar."""
from __future__ import annotations; from datetime import datetime, timedelta, timezone
import functools, hashlib, json, os, re, shutil, tempfile, time, urllib.error, urllib.request, xml.etree.ElementTree as ET; from pathlib import Path
from typing import Any, Callable; from .digest import list_digests; from .feedback import FeedbackEngine, _write_text_atomic, apply_feedback_to_items
from .framework import VALID_CHAIN_IDS, VALID_DIAGNOSIS_CODES, build_framework_payload, format_framework_markdown; from .models import now_iso, safe_url
from .research import load_theses; from .storage import RadarStorage, build_hourly_pulse_from_items
from .taxonomy import (COMPLIANCE_MARKETS, COMPLIANCE_MORPHOLOGIES, COMPLIANCE_SUBSYSTEMS, GUIDELINE_REF, _low_rx, _md_tbl,
                       build_taxonomy_payload, extract_deadline_info, generate_pro_key, is_tracked_standard, parse_ref_datetime)
Obj = dict[str, Any]; DEFAULT_EDGE_SYNC_ENDPOINT = "https://robotics.elizen.me/data/_sync"; DEFAULT_EDGE_ADMIN_ENDPOINT = "https://robotics.elizen.me/api/_admin/keys"
DEFAULT_SYNC_TOKEN_PATH = Path.home() / ".local/share/standard-tracker/sync-token"; _PUBLIC_INTERNAL_ITEM_KEYS = ("feedback", "weight_delta", "downweight_reasons", "score", "is_new")
_PUBLIC_INTERNAL_DIGEST_ITEM_KEYS = ("local_file", "archive_file", "archived_file", "fetched_via", "archive_badge", "local_attachments", "score")
def _write_text(path: Path, content: str, *, atomic: bool = True) -> None:
    if atomic:
        _write_text_atomic(path, content)
    else:
        path.parent.mkdir(parents=True, exist_ok=True); path.write_text(content, encoding="utf-8")
def _write_json(path: Path, payload: Obj, *, compact: bool = False, atomic: bool = True) -> None:
    txt = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) if compact else json.dumps(payload, ensure_ascii=False, indent=2) + "\n"; _write_text(path, txt, atomic=atomic)
_CSS_TOKEN_RE = re.compile(r"""(?P<str>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|(?P<cmt>/\*[\s\S]*?(?:\*/|$))|(?P<ws>\s+)""")
_CSS_TIGHT_RE = re.compile(r" ?([{};,>+~)]) ?|([:(]) ")
@functools.lru_cache(maxsize=16)
def _minify_css(css_text: str) -> str:
    chunks, buf, pos, tight = [], [], 0, (lambda b: _CSS_TIGHT_RE.sub(lambda x: x[1] or x[2], "".join(b)))
    for m in _CSS_TOKEN_RE.finditer(css_text):
        buf.extend([css_text[pos:m.start()]] if m.start() > pos else [])
        if m.lastgroup == "str":
            chunks.extend([tight(buf), m[0]] if buf else [m[0]]); buf.clear()
        elif m.lastgroup == "ws":
            buf.append(" ")
        pos = m.end()
    buf.extend([css_text[pos:]] if pos < len(css_text) else [])
    return "".join([*chunks, *([tight(buf)] if buf else [])]).strip()
def _minify_html(html: str) -> str:
    kept: list[str] = []; stash = lambda m: (kept.append(m[0]), f"\x00RADAR_KEEP_{len(kept) - 1}\x00")[1]
    work = re.sub(r"<!--[\s\S]*?-->", "", re.sub(r"<(script|style)\b[^>]*>[\s\S]*?</\1>", stash, html, flags=re.I))
    return functools.reduce(lambda s, iv: s.replace(f"\x00RADAR_KEEP_{iv[0]}\x00", iv[1]), enumerate(kept),
                            re.sub(r">\s+<", "><", "\n".join(s for ln in work.splitlines() if (s := ln.strip()))))
_JS_TOK_RE = re.compile(
    r"""(?P<str>"(?:\\.|[^"\\\r\n])*"|'(?:\\.|[^'\\\r\n])*')|(?P<bcmt>/\*[\s\S]*?(?:\*/|$))|(?P<lcmt>//[^\r\n]*)"""
    r"""|(?P<tpl>`)|(?P<inc>\+\+|--)|(?P<word>[A-Za-z_$][A-Za-z0-9_$]*)|(?P<num>\d[\dA-Za-z_.]*)"""
    r"""|(?P<hws>[ \t]+)|(?P<nl>\r?\n)|(?P<punct>[(){}\[\]/;,=:?!&|^~+\-*%<>])""")
_JS_TPL_RE, _JS_RX_LIT_RE = re.compile(r"(?:\\.|(?!\$\{)[^`\\])*(?:\$\{|`|$)", re.S), re.compile(r"/(?:\\.|\[(?:\\.|[^\]\\\r\n])*\]|[^/\\\[\r\n])+/[A-Za-z]*")
_JS_RX_KWS = frozenset("return case throw typeof void delete in instanceof yield await of else do".split())
_JS_COND_KWS, _JS_RX_PREVS = frozenset(("if", "while", "for", "with")), frozenset(("", "(", "[", "{", ",", ";", "=", ":", "?", "!", "&", "|", "^", "~", "+", "-", "*", "%", "<", ">", "cond)", "kw"))
_MIN_DISK_DIR = Path(tempfile.gettempdir()) / "radar-min-cache-v2"
@functools.lru_cache(maxsize=16)
def _minify_js(js_text: str) -> str:
    cf = _MIN_DISK_DIR / f"{hashlib.sha256(js_text.encode('utf-8')).hexdigest()[:20]}.js"
    if cf.is_file():
        try:
            return cf.read_text(encoding="utf-8")
        except OSError:
            pass
    res = _minify_js_core(js_text)
    try:
        _MIN_DISK_DIR.mkdir(parents=True, exist_ok=True); cf.write_text(res, encoding="utf-8")
    except OSError:
        pass
    return res
def _minify_js_core(js_text: str) -> str:
    out, pos, n, prev, lword, bdepth, tpl_st, par_st = [], 0, len(js_text), "", "", 0, [], []; is_id = lambda c: c.isalnum() or c in "_$"
    def _scan_tpl(sp: int) -> int:
        if mt := _JS_TPL_RE.match(js_text, sp):
            out.append(ch := mt[0]); tpl_st.extend([bdepth] if ch.endswith("${") else [])
            return mt.end()
        return sp
    while pos < n:
        if not (m := _JS_TOK_RE.match(js_text, pos)):
            out.append(c := js_text[pos]); prev, lword, pos = (prev, lword, pos + 1) if c.isspace() else (c, "", pos + 1)
            continue
        kind, tok, pos = m.lastgroup, m[0], m.end()
        if kind in ("str", "num", "word", "inc"):
            out.append(tok)
            prev = '"' if kind == "str" else ("num" if kind == "num" else (("kw" if tok in _JS_RX_KWS else "id") if kind == "word" else ("post" if prev in ("id", "num", ")", "]") else "+")))
            lword = tok if kind == "word" else ""
        elif kind == "tpl":
            out.append("`"); pos, prev, lword = _scan_tpl(pos), ("(" if (tpl_st and out[-1].endswith("${")) else "`"), ""
        elif kind == "bcmt":
            out.extend(["\n"] if ("\n" in tok or "\r" in tok) else ([" "] if (out and out[-1] and is_id(out[-1][-1]) and pos < n and is_id(js_text[pos])) else []))
        elif kind == "hws":
            out.extend([" "] if (out and out[-1] not in (" ", "\n")) else [])
        elif kind == "nl":
            if out and out[-1] == " ":
                out.pop()
            out.extend(["\n"] if (not out or out[-1] != "\n") else [])
        elif kind != "lcmt":
            if tok == "/" and prev in _JS_RX_PREVS and (mr := _JS_RX_LIT_RE.match(js_text, m.start())):
                out.append(mr[0]); prev, lword, pos = "/", "", mr.end()
            elif tok == "}":
                out.append("}")
                if tpl_st and bdepth == tpl_st[-1]:
                    tpl_st.pop(); pos, prev = _scan_tpl(pos), ("(" if (tpl_st and out[-1].endswith("${")) else "`")
                else:
                    bdepth, prev = max(0, bdepth - 1), "}"
                lword = ""
            else:
                par_st.extend([lword in _JS_COND_KWS] if tok == "(" else []); bdepth += int(tok == "{"); out.append(tok)
                prev, lword = (("cond)" if (par_st.pop() if par_st else False) else ")") if tok == ")" else tok), ""
    return ("\n".join(kept) + "\n") if (kept := [s for ln in "".join(out).splitlines() if (s := ln.strip())]) else ""
_FLASH_NEWS_RE, _YMD_SORT_RE = _low_rx(r"早报|Daily|快讯|短讯|速递"), re.compile(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})")
_YT_ID_RE, _DEADLINE_RE, _RFC3339_RE = re.compile(r"(?:youtube\.com/watch\?v=|youtu\.be/)([A-Za-z0-9_-]{11})"), re.compile(r"截止\s*(\d{4}-\d{2}-\d{2})"), re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})$")
_VALID_TRACKS = frozenset(("committee", "standard", "policy", "industry", "tech")); _TRACK_INFER_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("standard", _low_rx(r"标准体系|国标|行标|立项|报批|征求意见|GB/|YD/|SJ/|\b(?:ISO|IEC)\b")),
    ("committee", _low_rx(r"标委会|\bTC\d+\b|\bWG\d+\b|工作组|IEEE\s+RAS")),
    ("policy", _low_rx(r"部委|工信部|市场监管|市监|发改委|行动方案|指导意见|政策|九部门|办公厅|通知")),
    ("industry", _low_rx(r"量产|融资|出货|产线|整机|本体|优必选|宇树|智元|Figure|(?<![A-Za-z0-9])1X(?![A-Za-z0-9])|Tesla|Agility|Boston\s+Dynamics|Apptronik|Sanctuary|企业|产业|商业化")),
    ("tech", _low_rx(r"世界模型|VLA|灵巧手|触觉|强化学习|论文|arXiv|Hugging\s+Face|World\s+Model|Manipulation|Humanoid|Physical\s+Intelligence|DeepMind|Dwarkesh|Robot\s+Brains")))
def _cap(val: Any, max_len: int) -> Any:
    return (val[:max_len - 1].rstrip() + "…") if (isinstance(val, str) and len(val) > max_len) else val
def _slim_public_item(item: Obj) -> Obj:
    is_std, iid = item.get("track") == "standard", item.get("id")
    return {k: (_cap(v, 320) if k == "summary" else v) for k, v in item.items()
            if k not in ("thumbnail_url", "last_seen") and v not in (None, "", []) and not (k in ("events_count", "drafting_orgs_count") and v == 0)
            and not (k == "project_key" and iid and v == iid) and not (k == "events" and not is_std and isinstance(v, list) and len(v) <= 1)}
def _sort_date_key(item: Obj) -> str:
    raw = str(item.get("published_at") or item.get("first_seen") or "").strip()
    return f"{m[1]}-{m[2].zfill(2)}-{m[3].zfill(2)}" if (m := _YMD_SORT_RE.match(raw)) else raw[:10]
@functools.lru_cache(maxsize=4096)
def _infer_tracks_cached(primary: str, hay: str) -> tuple[str, ...]:
    out = [primary] if primary in _VALID_TRACKS else []
    for tr, pat in _TRACK_INFER_PATTERNS:
        if tr not in out and pat.search(hay):
            out.append(tr)
        if len(out) >= 3:
            break
    return tuple(out or (["standard"] if primary not in _VALID_TRACKS else [primary]))
def compute_item_tracks(item: Obj) -> list[str]:
    hay = f"{item.get('title') or ''} {item.get('summary') or ''} {item.get('org') or ''} {' '.join(str(t) for t in (item.get('tags') or []))}".lower()
    return list(_infer_tracks_cached(str(item.get("track") or "").strip().lower(), hay))
def enrich_item_presentation(item: Obj) -> Obj:
    if isinstance(item.get("tracks"), list) and item["tracks"] and item.get("media_type"):
        return dict(item)
    enr, url = {**item, "tracks": compute_item_tracks(item)}, str(item.get("url") or "")
    if (ym := _YT_ID_RE.search(url)) or str(enr.get("level") or "") == "视频":
        enr["media_type"], enr["video_category"] = "video", {"大佬访谈": "interview", "真机与系统": "demo", "前沿圆桌": "talk"}.get(str(enr.get("status") or ""), "interview")
        if vid := (ym[1] if ym else ""):
            enr["video_id"], enr["thumbnail_url"] = vid, f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg"
    else:
        enr["media_type"] = "wechat" if "mp.weixin.qq.com" in url else ("signal" if any(d in url for d in ("x.com/", "twitter.com/", "weibo.com/")) else "doc")
    return enr
_ARCHIVE_MD_PATTERNS = (
    re.compile(r"\s*[|｜]\s*归档(?:文件)?\s*[:：]\s*`?sources/[^`\n|｜]+`?"),
    re.compile(r"[，,]\s*归档(?:文件)?\s*[:：]\s*`?sources/[^`\n，,。)]+`?"),
    re.compile(r"\s*[|｜]\s*全文归档\s*[:：]\s*\d+\s*条(?:\s*（[^）\n]*）|\s*\([^)\n]*\))?"))
_KITCHEN_LINE_RE = re.compile(
    r"^\s*(?:>\s*)*(?:(?:[-*+•]|\d+[.)、])\s+)?(?:\*\*|__|\*)?(?:统计周期|全文归档|赛道分布|元数据|归档文件|数据口径|覆盖信源)(?:\*\*|__|\*)?\s*[:：]")
_ED_CLEAN_SUBS = (
    re.compile(r"（深度逐篇解读）|（含同期追溯补录[^）]*）|（[^）]*防遗漏[^）]*）"),
    re.compile(r"；\*注：[^*]*`metadata_fallback`[^*]*\*|\*归档范围(?:如实)?说明\*[:：][^\n]+"),
    re.compile(r"\s*`?归档(?:文件)?\s*[:：]\s*sources/[^`\n]+`?|[（(]\s*`?metadata_fallback`?\s*[）)]|`?metadata_fallback`?"),
    re.compile(r"（\s*）|\(\s*\)"))
_ED_WORD_REPLS = (
    ("二、防遗漏高信号盲区（Under-the-Radar Picks）", "二、易被忽略的重要动态"), ("防遗漏高信号盲区", "易被忽略的重要动态"),
    ("防遗漏盲区", "补充动态"), ("防遗漏", ""), ("高信号情报", "重点动态"), ("高信号动态", "重点动态"),
    ("本雷达库", "公开数据"), ("雷达库", "公开数据"), ("实时快照", "公开汇总"), ("每小时增量", "最新动态"))
def sanitize_public_markdown(markdown: str) -> str:
    return functools.reduce(lambda t, p: p.sub("", t), _ARCHIVE_MD_PATTERNS, str(markdown or ""))
@functools.lru_cache(maxsize=64)
def sanitize_editorial_markdown(markdown: str) -> str:
    kept: list[str] = []
    for ln in sanitize_public_markdown(markdown).splitlines():
        if _KITCHEN_LINE_RE.match(ln):
            continue
        w_cln = functools.reduce(lambda t, kv: t.replace(*kv) if kv[0] in t else t, _ED_WORD_REPLS, ln); cln = functools.reduce(lambda t, rx: rx.sub("", t), _ED_CLEAN_SUBS, w_cln)
        if not ln.strip() or cln.strip():
            kept.append(cln)
    return "\n".join(kept).strip()
def _extract_preview_markdown(markdown: str, max_paragraphs: int | None = None, *, max_chars: int = 1150) -> str:
    if not (cleaned := sanitize_editorial_markdown(markdown)):
        return ""
    blocks, cur = [], []
    for st in (raw.strip() for raw in cleaned.splitlines()):
        if not st or re.match(r"^---+$", st):
            blocks.extend(["\n".join(cur)] if cur else []); cur = []
        elif blocks or cur or not st.startswith("# "):
            cur.append(st)
    blocks.extend(["\n".join(cur)] if cur else [])
    if not blocks or max_paragraphs is not None:
        return "\n\n".join(blocks[:max(1, max_paragraphs or 1)]) if blocks else ""
    if len(cleaned) < 400:
        return "\n\n".join(blocks[:(min(2, max(1, len(blocks) - 1)) if len(blocks) >= 2 else 1)])
    budget, max_ok, chosen, used = min(max_chars, max(360, int(len(cleaned) * 0.35))), (max(1, len(blocks) - 1) if len(blocks) >= 2 else 1), [], 0
    for blk in blocks[:max_ok]:
        if chosen and used + len(blk) > budget:
            if len(blns := blk.splitlines()) >= 3 and blns[0].startswith("|") and "---" in blns[1]:
                tbl, tlen = blns[:2], len(blns[0]) + len(blns[1]) + 2
                for rln in blns[2:]:
                    if used + tlen + len(rln) > budget + 140 and len(tbl) >= 4:
                        break
                    tbl.append(rln); tlen += len(rln) + 1
                chosen.extend(["\n".join(tbl)] if len(tbl) >= 3 else [])
            break
        chosen.append(blk)
        if (used := used + len(blk) + 2) >= budget:
            break
    return "\n\n".join(chosen)
def _read_json_optional(path: Path) -> Obj:
    try:
        return d if (path.is_file() and isinstance(d := json.loads(path.read_text(encoding="utf-8")), dict)) else {}
    except Exception:
        return {}
def _mk_dl(it: Obj, dl_s: str, days: int, code_plan_first: bool = False) -> Obj:
    c1, c2 = ("plan_code", "std_code") if code_plan_first else ("std_code", "plan_code")
    return {"id": str(it.get("id") or it.get("project_key") or ""), "title": str(it.get("title") or ""),
            "code": str(it.get(c1) or it.get(c2) or it.get("level") or "标准"), "status": str(it.get("status") or ""),
            "org": str(it.get("org") or ""), "deadline": dl_s, "days_left": days,
            "drafting_orgs_count": int(it.get("drafting_orgs_count") or len(it.get("drafting_orgs") or [])), "url": str(it.get("url") or "")}
def _build_standards_analytics(full_items: list[Obj], ref_date: str) -> Obj:
    stds = [it for it in full_items if it.get("track") == "standard" and it.get("relevance") == "core"]; st_cnt = {k: 0 for k in ("拟立项", "立项", "正在审批", "已发布", "即将实施", "现行")}
    org_c, comm_c, lvl_c, dls, ref_dt = {}, {}, {}, [], parse_ref_datetime(ref_date)
    for it in stds:
        st, lv, org = str(it.get("status") or ""), str(it.get("level") or ""), str(it.get("org") or "")
        if st in st_cnt:
            st_cnt[st] += 1
        if lv:
            lvl_c[lv] = lvl_c.get(lv, 0) + 1
        if org:
            comm_c[org] = comm_c.get(org, 0) + 1
        for ds in (do.strip() for do in (it.get("drafting_orgs") or []) if isinstance(do, str) and do.strip()):
            org_c[ds] = org_c.get(ds, 0) + 1
        dl_s, days = extract_deadline_info(it, ref_dt)
        if days is not None:
            dls.append(_mk_dl(it, dl_s, days, True))
    dls.sort(key=lambda x: (x["days_left"], x["deadline"])); top = lambda d, k, n: [{k: nm, "count": c} for nm, c in sorted(d.items(), key=lambda kv: (-kv[1], kv[0]))[:n]]
    return {"standards": stds, "stage_counts": st_cnt, "deadlines": dls, "top_orgs": top(org_c, "name", 20),
            "top_committees": top(comm_c, "name", 15), "level_breakdown": top(lvl_c, "level", 99)}
def _load_editorial_config(editorial_path: str | Path | None = None, site_dir: Path | None = None) -> Obj:
    cand = Path(editorial_path) if editorial_path is not None else ((site_dir.parent / "config/editorial.json") if site_dir is not None else None)
    return _read_json_optional(cand) if cand is not None else {}
def _pick_single_free_special_index(raw_special: list[Obj], cover_key: str = "") -> int | None:
    if not raw_special:
        return None
    if (ck := str(cover_key or "").strip()) and (idx := next((i for i, e in enumerate(raw_special) if str(e.get("key") or "").strip() == ck), None)) is not None:
        return idx
    return next((i for i, e in enumerate(raw_special) if e.get("featured") and e.get("free_full")),
                next((i for i, e in enumerate(raw_special) if e.get("free_full")), 0))
def _sanitize_digest_for_public_artifact(entry: Obj, *, full_text: bool, cap_unlocked_items: bool = True) -> Obj:
    dc, raw_md = {k: v for k, v in entry.items() if k != "archived_count"}, str(entry.get("markdown") or "")
    dc.update({"markdown": sanitize_editorial_markdown(raw_md), "locked": False} if full_text
              else {"markdown": "", "preview_markdown": _extract_preview_markdown(raw_md), "locked": True})
    its = [{k: v for k, v in it.items() if k not in _PUBLIC_INTERNAL_DIGEST_ITEM_KEYS} for it in (dc.get("items") or []) if isinstance(it, dict)]
    return {**dc, "items": (its[:50] if cap_unlocked_items else its) if full_text else its[:5]}
def _prepare_public_items(raw_items: list[Obj]) -> tuple[list[Obj], list[Obj], list[Obj], dict[str, int]]:
    full_san, pub_raw, pub_slim, tr_cnt = [], [], [], {"committee": 0, "standard": 0, "policy": 0, "industry": 0, "tech": 0}
    for raw in raw_items or []:
        if not isinstance(raw, dict) or (isinstance(raw.get("feedback"), dict) and raw["feedback"].get("vote") == "down"):
            continue
        full_san.append(cf := enrich_item_presentation({k: v for k, v in raw.items() if k not in _PUBLIC_INTERNAL_ITEM_KEYS}))
        d_orgs = [str(x) for x in (cf.get("drafting_orgs") or []) if str(x).strip()]
        pi = {**cf, "drafting_orgs": d_orgs, "drafting_orgs_count": len(d_orgs), "events_count": len(list(cf.get("events") or [])),
              **({"drafting_orgs_preview": d_orgs[:3]} if d_orgs else {})}
        pub_raw.append(pi); pub_slim.append(_slim_public_item(pi))
        if (tr := str(pi.get("track") or "")) in tr_cnt:
            tr_cnt[tr] += 1
    return full_san, pub_raw, pub_slim, tr_cnt
def _redact_items_for_public_artifacts(raw_items: list[Obj]) -> list[Obj]:
    return sorted(_prepare_public_items(raw_items)[2], key=_sort_date_key, reverse=True)
def _build_frontpage_payload(*, editorial: Obj, public_special: list[Obj], public_weekly: list[Obj], public_monthly: list[Obj],
                             theses: list[Obj], standards_summary: Obj, deadlines: list[Obj], video_items: list[Obj],
                             public_items: list[Obj], framework: Obj | None = None) -> Obj:
    ck = str(editorial.get("cover_key") or "").strip()
    hit = next(((e, pn) for pool, pn in (((public_special, "special"), (public_weekly, "weekly"), (public_monthly, "monthly")) if ck else ())
                for e in pool if e.get("key") == ck), None)
    if not hit:
        sp = next((e for e in public_special if e.get("featured")), public_special[0] if public_special else None)
        hit = (sp, "special") if sp else ((public_weekly[0], "weekly") if public_weekly else (None, "special"))
    ce, cp = hit; cover = {"period": cp, "key": str(ce.get("key") or ""),
             "kicker": str(ce.get("kicker") or ("深度专题 · 免费全文" if cp == "special" else "周期周报 · 本期免费试读")),
             "headline": _cap(str(ce.get("headline") or ce.get("title") or ""), 64), "deck": _cap(str(ce.get("deck") or ce.get("summary") or ""), 150),
             "date_range": str(ce.get("date_range") or ""), "reading_time_min": int(ce.get("reading_time_min") or 0),
             "anchors": [str(a) for a in (ce.get("anchors") or [])[:5]], "free_full": not bool(ce.get("locked", False))} if ce else None
    fws = (framework or {}).get("summary") if isinstance(framework, dict) and isinstance((framework or {}).get("summary"), dict) else {}
    mcnt = int(fws.get("matrix_tracks_count") or len((framework or {}).get("cross_matrix") or []) or 9)
    sc, dc, ac, pc = (int(fws.get(k) or 0) for k in ("shipments_count", "funding_deals_count", "agi_milestones_count", "policy_decodings_count"))
    stot, p_keys = int((standards_summary or {}).get("total") or 0), ("id", "chain_id", "code", "name", "support_formula", "essence", "headline_metric", "target_view", "target_sub")
    pillars = [dict(zip(p_keys, r)) for r in (
        ("tech", "agi_to_ceiling", "01", "前沿技术", "模型边界 · 路线辩题 · 访谈", "跟进大模型能力边界、12 条核心路线分歧正反实证与一线研究者深度访谈视频。",
         f"{ac} 项进展 · {len(theses or [])} 条辩题" if ac > 0 else "前沿技术与访谈", "tech", "agi"),
        ("industry", "market_to_reality", "02", "产业与资本", "方向判断 · 厂商进展 · 资本", "评估细分方向落地进度，核实重点厂商实际交付与客户复购，梳理一二级投融资与并购动向。",
         f"{sc} 家厂商 · {dc} 笔融资" if (sc > 0 and dc > 0) else f"{mcnt} 个方向判断", "industry", "matrix"),
        ("policy", "policy_to_market", "03", "政策法规", "部委规划 · 海外法规 · 动态", "拆解部委联合发文意图与财政支持导向，持续跟进欧盟及国际 AI/机械法规生效节点。",
         f"{pc} 项政策解读" if pc > 0 else "政策与法规动态", "policy", "lens"),
        ("standards", "standard_to_policy", "04", "标准体系", "标委会 · 189 项标准 · 合规", "合并标委会动态与全部国标/行标检索，支持起草单位反查、50 子门类分布、合规自检与公示提醒。",
         f"{stot} 项标准免费开放" if stot > 0 else "50 子门类与合规自检", "standards", "atlas"))]
    wvid = str(editorial.get("featured_video_id") or "").strip(); fv = (next((v for v in video_items if v.get("video_id") == wvid), None) if wvid else None) or next(
        (v for v in video_items if v.get("video_category") == "interview"), video_items[0] if video_items else None)
    feat_vid = {"id": fv.get("id") or fv.get("video_id"), "video_id": fv.get("video_id"), "title": _cap(str(fv.get("title") or ""), 96),
                "org": str(fv.get("org") or fv.get("source_name") or ""), "status": str(fv.get("status") or "大佬访谈"),
                "effective_date": _sort_date_key(fv), "summary": _cap(str(fv.get("summary") or ""), 140), "url": str(fv.get("url") or ""),
                "takeaway": _cap(str(editorial.get("featured_video_takeaway") or ""), 120), "tracks": list(fv.get("tracks") or ["tech"])} if fv else None
    rnotes = editorial.get("editor_notes") if isinstance(editorial.get("editor_notes"), dict) else {}
    known = {str(k) for it in public_items for k in (it.get("project_key"), it.get("id")) if k}
    notes = {ks: _cap(vs, 110) for k, v in rnotes.items() if (ks := str(k).strip()) and (vs := str(v or "").strip()) and (not known or ks in known)}
    return {"cover": cover, "pillars": pillars, "dossiers": [], "deadlines": deadlines[:3], "featured_video": feat_vid, "editor_notes": notes}
def _to_rfc3339(raw_ts: str | None, fallback_ts: str) -> str:
    s = str(raw_ts or "").strip()
    return s if _RFC3339_RE.match(s) else (f"{m[1]}-{m[2].zfill(2)}-{m[3].zfill(2)}T08:00:00+08:00"
                                           if (m := _YMD_SORT_RE.match(s)) else (fallback_ts if _RFC3339_RE.match(fallback_ts) else now_iso()))
def _collect_open_deadlines(public_items: list[Obj], ref_ts: str) -> list[Obj]:
    ref_dt = parse_ref_datetime(ref_ts)
    return sorted([_mk_dl(it, ds, dy) for it in public_items for ds, dy in (extract_deadline_info(it, ref_dt),) if dy is not None],
                  key=lambda x: (x["days_left"], x["deadline"], x["title"]))
def build_llms_txt_content(*, generated_at: str, public_items: list[Obj], taxonomy: Obj, theses: list[Obj],
                           public_special: list[Obj], public_weekly: list[Obj], framework: Obj | None = None,
                           base_url: str = "https://robotics.elizen.me") -> str:
    base = base_url.rstrip("/"); fw = framework if (isinstance(framework, dict) and framework.get("chains")) else build_framework_payload(public_items, generated_at=generated_at)
    fws, txs, dls = fw.get("summary") or {}, (taxonomy or {}).get("summary") or {}, _collect_open_deadlines(public_items, generated_at)
    fsp = [sp for sp in public_special if not sp.get("locked")][:1]
    sp_ln = (f"- [{fsp[0].get('headline') or fsp[0].get('title') or str(fsp[0].get('key') or '')}]({base}/?view=reports&tab=special&key={str(fsp[0].get('key') or '')}): "
             f"{_cap(str(fsp[0].get('deck') or fsp[0].get('summary') or ''), 140)}"
             if fsp else f"- [深度研报专栏]({base}/?view=reports): 1 篇封面专题免费全文，其余专题、周报与月报均需订阅阅读。")
    return "\n".join([
        "# 具身纪要 (robotics.elizen.me)", "",
        f"> 面向具身智能与人形机器人领域的行业观察、厂商核实、政策法规与标准体系平台（{base}/）。围绕**前沿技术**、**产业与资本**、**政策法规**、**标准体系**持续更新。", "",
        f"更新日期：{generated_at[:10]} | 公开动态：{len(public_items)} 条 | 细分方向评估：{fws.get('matrix_tracks_count', 0)} 项 | "
        f"厂商进展台账：{fws.get('shipments_count', 0)} 家 | 重点融资样本：{fws.get('funding_deals_count', 0)} 笔 | "
        f"路线辩题：{len(theses)} 项 | 标准体系映射：{txs.get('mapped_standards_count', 0)} 项（正在公示 {len(dls)} 项）", "",
        "## 数据接口与订阅说明", "",
        "- **订阅专享 REST API 与 MCP**：全部 `/api/v1/*` 接口及深度研报往期全文均需订阅凭证（`Authorization: Bearer rbt_live_...`）访问。",
        f"- [OpenAPI 3.1 接口规范 (openapi.json)]({base}/openapi.json): `/api/v1/*` 订阅接口契约。",
        f"- [Atom 1.0 订阅源 (feed.xml)]({base}/feed.xml): 核心动态与精选公开专题更新。", "", "## 四大领域", "",
        *[f"- [{c.get('kicker')}: {c.get('title')}]({base}/?view=industry&sub=matrix): {_cap(str(c.get('essence_rule') or ''), 140)}（`{c.get('id') or ''}`）"
          for c in (fw.get("chains") or [])],
        "", "## 精选公开专题", "", sp_ln, "", "## 长期关键分歧与正反实证 (Core Route Questions)", "",
        *[f"- [{t.get('title') or ''}]({base}/?view=reports&tab=theses&thesis={t.get('id') or t.get('slug') or ''}): [{t.get('category') or ''}] {_cap(str(t.get('verdict') or ''), 130)}"
          for t in theses[:12]],
        "", "## 政策与标准解读及近期公示窗口 (Policy & Open Deadlines)", "",
        *[f"- [政策解读 · {p.get('policy_intent_title')}]({base}/?view=standards&sub=policy-lens): {_cap(str(p.get('underlying_policy_goal') or ''), 130)}"
          for p in (fw.get("policy_via_standards") or [])[:4]],
        *[f"- [{d['title']}]({safe_url(d.get('url')) or f'{base}/?view=standards&sub=deadlines'}): 截止 {d['deadline']}（剩 {d['days_left']} 天） · `{d['code']}` · {d['status']} · {d['org']}"
          for d in dls[:8]],
        "", "## 本地 MCP Server 接入 (Model Context Protocol)", "",
        "- 启动命令：`python3 tracker.py mcp`（纯 Python 3 标准库 stdio JSON-RPC 2.0，零第三方依赖）",
        "- 内置 10 项工具：`radar_framework_diagnose`、`radar_market_ledger`、`radar_search`、`radar_theses`、`radar_latest_digest`、"
        "`radar_deadlines`、`radar_standard_detail`、`radar_compliance_check`、`radar_taxonomy_matrix`、`radar_coalition_org`",
        "- 内置 4 项资源：`radar://framework/4d-essence`、`radar://llms/overview`、`radar://theses/all`、`radar://taxonomy/2026-guidelines`", ""])
def build_llms_full_txt_content(*, generated_at: str, public_items: list[Obj], taxonomy: Obj, theses: list[Obj],
                                public_special: list[Obj], public_weekly: list[Obj], framework: Obj | None = None,
                                base_url: str = "https://robotics.elizen.me") -> str:
    base = base_url.rstrip("/"); fw = framework if (isinstance(framework, dict) and framework.get("chains")) else build_framework_payload(public_items, generated_at=generated_at)
    txs, dls, gref = (taxonomy or {}).get("summary") or {}, _collect_open_deadlines(public_items, generated_at), ((taxonomy or {}).get("guideline_ref") or GUIDELINE_REF)
    tax_rows = [(f"`{sub.get('code')}`", f"{p.get('code')} {p.get('name')}", f"**{sub.get('name')}**", sub.get("count", 0), sub.get("mandatory_count", 0),
                 "**空白区（立项机会）**" if sub.get("is_whitespace") else ("**含强标红线**" if int(sub.get("mandatory_count") or 0) > 0 else "已覆盖"),
                 f"{smp[0].get('code') or ''} {smp[0].get('title') or ''}".strip() if (smp := sub.get("sample_standards") or []) else "—")
                for p in ((taxonomy or {}).get("pillars") or []) for sub in (p.get("subcategories") or [])]
    dl_blk = (_md_tbl(("截止日期", "剩余天数", "编号/层级", "当前阶段", "标准名称", "归口机构"),
                      [(f"**{d['deadline']}**", f"剩 {d['days_left']} 天", f"`{d['code']}`", d["status"],
                        f"[{d['title']}]({u})" if (u := safe_url(d.get("url"))) else d["title"], d.get("org") or "—") for d in dls])
              if dls else ["当前暂无处于未截止公示期的标准条目。", ""])
    lines = ["# 具身纪要 · 公开知识库 (llms-full.txt)", "", f"- **站点地址**：{base}/", f"- **更新日期**：{generated_at[:10]}",
             "- **订阅权益**：订阅后可阅读全部深度专题、周期周报、月度复盘完整正文，并开通 `/api/v1/*` 数据接口与 MCP 工具。", "",
             format_framework_markdown(fw, section="overview").strip(), "",
             f"## 国家人形机器人产业标准体系（2026版）6 大板块与 50 子门类全景矩阵（{gref}）", "",
             f"总计 6 大板块、50 个二级子门类；已映射标准 **{txs.get('mapped_standards_count', 0)}** 项，已覆盖 **{txs.get('covered_subcategories', 0)}** 个子门类，"
             f"空白区 **{txs.get('whitespace_subcategories', 0)}** 个，强制性标准红线 **{txs.get('mandatory_count', 0)}** 项。", "",
             *_md_tbl(("子门类代码", "一级板块", "子门类名称", "收录数", "强标数", "状态标识", "代表标准示例"), tax_rows),
             "## 正在公示与报批截止倒计时清单", "", *dl_blk, "## 长期技术路线与商业化核心辩题（正反实证台账）", ""]
    for idx, t in enumerate(theses, 1):
        lines.extend([f"### {idx}. [{t.get('category', '路线分歧')}] {t.get('title', '')}", "",
                      f"- **辩题 ID**：`{t.get('id') or t.get('slug')}` | **置信度**：{t.get('confidence', '中等')} | **更新日期**：{t.get('updated_at', '')}",
                      f"- **核心真问题**：{t.get('core_question', '')}", f"- **阶段性判断**：{t.get('verdict', '')}"])
        for ek, eh in (("pro_evidence", "- **支持实证**："), ("counter_evidence", "- **反方与边界实证**：")):
            if evs := (t.get(ek) or []):
                lines.extend([eh, *[f"  - {ev.get('claim', '')}（{f'[{s}]({u})' if (u := safe_url(ev.get('url'))) else s}，{ev.get('date', '')}）"
                                    for ev in evs for s in (ev.get("source") or "一手来源",)]])
        lines.extend([f"- **关联标准**：{'；'.join(str(x) for x in rs)}" for rs in (t.get("related_standards") or [],) if rs])
        lines.extend([f"- **2027 观察指标**：{'；'.join(str(x) for x in wm)}" for wm in (t.get("watch_metrics") or [],) if wm]); lines.append("")
    std_rows = []
    for it in [x for x in public_items if is_tracked_standard(x) and x.get("relevance") == "core"][:40]:
        orgs = [str(x) for x in (it.get("drafting_orgs") or it.get("drafting_orgs_preview") or []) if str(x).strip()]; cnt = int(it.get("drafting_orgs_count") or len(orgs))
        pcell = ("、".join(orgs[:6]) + (f" 等共 {cnt} 家" if cnt > 6 else f"（共 {cnt} 家）")) if orgs else (f"共 {cnt} 家" if cnt > 0 else "—")
        u, ttl, cd = safe_url(it.get("url")), str(it.get("title") or ""), str(it.get("std_code") or it.get("plan_code") or it.get("level") or "标准")
        std_rows.append((_sort_date_key(it) or "—", f"`{cd}`", it.get("status") or "—", f"[{ttl}]({u})" if u else ttl, it.get("org") or "—", pcell))
    lines.extend(["## 代表性核心标准台账（公开全库）", "", *_md_tbl(("日期", "编号/计划号", "阶段", "标准名称", "归口机构", "主要起草单位"), std_rows),
                  "## 免费公开深度专题与本周试读周报摘要", ""])
    fsp = [sp for sp in public_special if not sp.get("locked") and sp.get("featured")][:1] or [sp for sp in public_special if not sp.get("locked")][:1]
    for per, rep in ([("special", s) for s in fsp] + [("weekly", w) for w in public_weekly[:1] if not w.get("locked")]):
        k = str(rep.get("key") or "")
        lines.extend([f"### [{per.upper()}] {rep.get('headline') or rep.get('title') or k}（`{k}`）", "", f"- **永久阅读链接**：{base}/?view=reports&tab={per}&key={k}",
                      *([f"- **覆盖周期**：{rep['date_range']}"] if rep.get("date_range") else []),
                      *([f"- **核心导读**：{dk}"] if (dk := str(rep.get("deck") or rep.get("summary") or "")) else []),
                      *(["", _cap(mdb, 4800)] if (mdb := sanitize_editorial_markdown(str(rep.get("markdown") or ""))) else []), ""])
    return "\n".join(lines).strip() + "\n"
def _xml_sub(parent: ET.Element, tag: str, text: str | None = None, **attrs: str) -> ET.Element:
    el = ET.SubElement(parent, tag, attrs)
    if text is not None:
        el.text = text
    return el
def build_atom_feed_xml(*, generated_at: str, public_items: list[Obj], public_special: list[Obj],
                        public_weekly: list[Obj], base_url: str = "https://robotics.elizen.me") -> str:
    base, upd = base_url.rstrip("/"), _to_rfc3339(generated_at, now_iso()); feed = ET.Element("feed", {"xmlns": "http://www.w3.org/2005/Atom", "xml:lang": "zh-CN"})
    for tag, txt in (("title", "具身纪要 · robotics.elizen.me"), ("subtitle", "前沿技术 · 产业与资本 · 政策法规 · 标准体系 · 深度研报"),
                     ("id", f"{base}/"), ("updated", upd)):
        _xml_sub(feed, tag, txt)
    _xml_sub(feed, "link", href=f"{base}/", rel="alternate", type="text/html"); _xml_sub(feed, "link", href=f"{base}/feed.xml", rel="self", type="application/atom+xml")
    au = _xml_sub(feed, "author"); _xml_sub(au, "name", "具身纪要"); _xml_sub(au, "uri", f"{base}/")
    def _entry(eid: str, ttl: str, href: str, ts_u: str, cat: str, summ: str, ltype: str = "") -> None:
        e = _xml_sub(feed, "entry")
        for t, v in (("id", eid), ("title", ttl), ("updated", ts_u)):
            _xml_sub(e, t, v)
        _xml_sub(e, "link", href=href, rel="alternate", **({"type": ltype} if ltype else {})); _xml_sub(e, "category", term=cat); _xml_sub(e, "summary", summ, type="text")
    for per, pool in (("special", public_special), ("weekly", public_weekly)):
        for rep in (r for r in pool if not r.get("locked") and str(r.get("key") or "").strip()):
            k, dr = str(rep["key"]).strip(), str(rep.get("date_range") or "")
            stxt = str(rep.get("deck") or rep.get("summary") or _extract_preview_markdown(str(rep.get("markdown") or ""), max_paragraphs=1) or "")
            _entry(f"urn:robotics-elizen-me:report:{per}:{k}", str(rep.get("headline") or rep.get("title") or k),
                   f"{base}/?view=reports&tab={per}&key={k}", _to_rfc3339(dr.split("~")[-1].strip() if "~" in dr else dr, upd), f"report:{per}", _cap(stxt, 360), "text/html")
    for it in (x for x in [i for i in public_items if i.get("relevance") == "core"][:25] if str(x.get("title") or "").strip()):
        rt, iid, cd = str(it["title"]).strip(), str(it.get("id") or it.get("project_key") or "").strip(), str(it.get("std_code") or it.get("plan_code") or "").strip()
        eu = safe_url(it.get("url")) or f"{base}/?item={iid}"
        mp, bs = " · ".join(x for x in (str(it.get("org") or it.get("source_name") or ""), str(it.get("status") or "")) if x), str(it.get("summary") or "")
        _entry(f"urn:robotics-elizen-me:item:{iid or hashlib.sha1(eu.encode('utf-8')).hexdigest()[:16]}", f"[{cd}] {rt}" if cd and cd not in rt else rt,
               eu, _to_rfc3339(str(it.get("published_at") or _sort_date_key(it) or ""), upd), str(it.get("track") or "standard"), _cap(f"{mp} — {bs}" if (mp and bs) else (bs or mp), 320))
    ET.indent(feed, space="  ")
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(feed, encoding="unicode") + "\n"
def build_openapi_spec(*, base_url: str = "https://robotics.elizen.me") -> Obj:
    jok = lambda d: {"description": d, "content": {"application/json": {"schema": {"type": "object"}}}}
    qp = lambda n, s, d="": {"name": n, "in": "query", "required": False, "schema": s, **({"description": d} if d else {})}
    gop = lambda oid, sm, ps=None, pro=False: {"get": {"operationId": oid, "summary": sm, **({"parameters": ps} if ps else {}),
                                                       **({"security": [{"ProBearerAuth": []}]} if pro else {}),
                                                       "responses": {"200": jok(sm), **({"401": {"description": "未提供有效 Pro 订阅凭证"}} if pro else {})}}}
    sq = lambda *ns: [qp(n, {"type": "string"}) for n in ns]; paths: Obj = {
        "/api/v1/pulse": gop("getRadarPulse", "获取雷达实时脉搏、五赛道计数与公示倒计时"),
        "/api/v1/deadlines": gop("listOpenDeadlines", "查询处于公示期的标准倒计时", [qp("max_days", {"type": "integer", "minimum": 0, "default": 90})]),
        "/api/v1/theses": gop("listDebateTheses", "查询长期技术与商业路线分歧台账", [qp("lens", {"type": "string", "enum": ["agi", "tech_industry", "market", "standard_policy"]}), *sq("category", "q")]),
        "/api/v1/framework": gop("getIndustryJudgmentFramework", "查询四个分析维度与细分方向落地进度评估", [qp("diagnosis", {"type": "string", "enum": list(VALID_DIAGNOSIS_CODES)}), qp("chain", {"type": "string", "enum": list(VALID_CHAIN_IDS)}), *sq("q")]),
        "/api/v1/market": gop("getMarketRealityLedgers", "查询出货核实台账、资金流向与大模型能力边界", [qp("section", {"type": "string", "enum": ["all", "shipments", "funding", "agi"], "default": "all"}), *sq("q")]),
        "/api/v1/standards": gop("getPublicStandardsLibrary", "查询完整公开标准库与参与单位统计", sq("stage", "org", "q")),
        "/api/leads/subscribe": {"post": {"operationId": "subscribeWeeklyBriefing", "summary": "免费登记邮箱订阅每周重点动态汇总", "responses": {"200": jok("订阅登记成功"), "400": {"description": "邮箱格式无效"}}}},
        "/api/v1/taxonomy": gop("getStandardTaxonomy", "查询 2026 版国家标准体系 6 大板块与 50 子门类矩阵", [qp("pillar", {"type": "string", "enum": ["A", "B", "C", "D", "E", "F"]})]),
        "/api/v1/compliance": gop("evaluateProductCompliance", "按本体构型、目标市场与子系统生成合规清单",
                                  [qp("morphology", {"type": "string", "enum": [m["id"] for m in COMPLIANCE_MORPHOLOGIES], "default": "biped_humanoid"}),
                                   qp("market", {"type": "string", "enum": [m["id"] for m in COMPLIANCE_MARKETS], "default": "cn"}),
                                   qp("subsystems", {"type": "string"}, ", ".join(s["id"] for s in COMPLIANCE_SUBSYSTEMS))]),
        "/api/v1/pro/standards": gop("getProStandardsAtlas", "获取完整起草单位阵营与生命周期时间线", pro=True),
        "/api/v1/pro/digests": gop("getProDigestsArchive", "获取全量月报、专题与往期周报全文", pro=True)}
    return {"openapi": "3.1.0", "security": [{"ProBearerAuth": []}], "paths": paths,
            "info": {"title": "具身纪要 API (robotics.elizen.me)", "version": "2.0.0",
                     "summary": "订阅专享 REST API：动态概览、产业与资本台账、标准体系全库、50子门类矩阵与产品合规自检接口",
                     "description": "全部 /api/v1/* 接口均需订阅凭证（Authorization: Bearer rbt_live_...）鉴权访问。"},
            "servers": [{"url": base_url.rstrip("/"), "description": "Cloudflare Edge Production API"},
                        {"url": "http://127.0.0.1:8765", "description": "Local Stdlib Radar Server"}],
            "components": {"securitySchemes": {"ProBearerAuth": {"type": "http", "scheme": "bearer", "bearerFormat": "rbt_live_<hex>"}}}}
def write_ai_native_artifacts(root_dir: str | Path, *, generated_at: str, public_items: list[Obj], taxonomy: Obj, theses: list[Obj],
                              public_special: list[Obj], public_weekly: list[Obj], framework: Obj | None = None,
                              base_url: str = "https://robotics.elizen.me", atomic: bool = True) -> dict[str, Path]:
    (root := Path(root_dir)).mkdir(parents=True, exist_ok=True)
    paths = {"llms_txt": root / "llms.txt", "llms_full_txt": root / "llms-full.txt", "feed_xml": root / "feed.xml", "openapi_json": root / "openapi.json"}
    kw = dict(generated_at=generated_at, public_items=public_items, taxonomy=taxonomy, theses=theses,
              public_special=public_special, public_weekly=public_weekly, framework=framework, base_url=base_url)
    _write_text(paths["llms_txt"], build_llms_txt_content(**kw), atomic=atomic); _write_text(paths["llms_full_txt"], build_llms_full_txt_content(**kw), atomic=atomic)
    _write_text(paths["feed_xml"], build_atom_feed_xml(generated_at=generated_at, public_items=public_items,
                                                       public_special=public_special, public_weekly=public_weekly, base_url=base_url), atomic=atomic)
    _write_json(paths["openapi_json"], build_openapi_spec(base_url=base_url), compact=False, atomic=atomic)
    return paths
def _std_base_dict(an: Obj) -> Obj:
    return {"total": len(an["standards"]), "stage_counts": an["stage_counts"], "open_deadlines_count": len(an["deadlines"]),
            "level_breakdown": an["level_breakdown"], "deadlines": an["deadlines"], "top_orgs": an["top_orgs"], "top_committees": an["top_committees"]}
def _sanitize_pools(dig_doc: Obj, cover_key: str, *, cap_unlocked: bool = True) -> tuple[list[Obj], list[Obj], list[Obj], list[Obj], list[Obj], list[Obj]]:
    r_wk, r_mo, r_sp = ([e for e in (dig_doc.get(k) or []) if isinstance(e, dict)] for k in ("weekly", "monthly", "special")); fidx = _pick_single_free_special_index(r_sp, cover_key)
    p_sp = [_sanitize_digest_for_public_artifact(e, full_text=(i == fidx), cap_unlocked_items=cap_unlocked) for i, e in enumerate(r_sp)]
    return r_wk, r_mo, r_sp, [_sanitize_digest_for_public_artifact(e, full_text=False) for e in r_wk], [_sanitize_digest_for_public_artifact(e, full_text=False) for e in r_mo], p_sp
def export_all(storage: RadarStorage, output_dir: str | Path, *, generated_at: str | None = None, run_id: int | None = None,
               feedback_path: str | Path | None = None, library_dir: str | Path | None = None) -> dict[str, Path]:
    (out := Path(output_dir)).mkdir(parents=True, exist_ok=True)
    ts, rid, fb = (generated_at or now_iso()), (run_id if run_id is not None else storage.get_latest_run_id()), FeedbackEngine(feedback_path=feedback_path)
    fb_prof = fb.compute_profile(generated_at=ts); enr_fb = lambda arr: [enrich_item_presentation(it) for it in apply_feedback_to_items(arr, fb_prof, fb.votes)]
    projects, new_items = enr_fb(storage.list_projects()), enr_fb(storage.list_projects(only_new_run_id=rid) if rid is not None else [])
    sources = storage.list_sources(enabled_only=True) or storage.list_sources(enabled_only=False)
    st_chg, stats, digs, th_doc = storage.get_status_changes(run_id=rid), storage.get_stats(), list_digests(library_dir=library_dir), load_theses(library_dir=library_dir)
    th_list, sp_raw = list(th_doc.get("theses") or []), list(digs.get("special") or [])
    tax, pub_items = build_taxonomy_payload(projects, ts, public_safe=True), _redact_items_for_public_artifacts(projects); an = _build_standards_analytics(pub_items, ts)
    hp, fw = storage.build_hourly_pulse(projects=projects, ref_ts=ts, open_deadlines_count=len(an["deadlines"])), build_framework_payload(pub_items, library_dir=library_dir, generated_at=ts)
    sfields = ("id", "name", "track", "adapter", "url", "homepage", "status", "http_status", "latency_ms", "fetched_count",
               "kept_count", "new_count", "consecutive_failures", "last_checked", "last_success", "error")
    payloads: dict[str, tuple[Path, Obj]] = {
        "meta": (out / "meta.json", {"generated_at": ts, "run_id": rid, "total_items": stats["total_items"], "total_projects": stats["total_projects"],
                                     "new_items_count": len(new_items), "status_changes_count": len(st_chg), "healthy_sources": stats["healthy_sources"],
                                     "degraded_sources": stats["degraded_sources"], "error_sources": stats["error_sources"], "tracks": stats["tracks"],
                                     "feedback_summary": fb.summarize_for_meta(fb_prof), "hourly_pulse": hp,
                                     "digests_count": {"weekly": len(digs["weekly"]), "monthly": len(digs["monthly"]), "special": len(sp_raw)}}),
        "radar": (out / "radar.json", {"generated_at": ts, "items": projects}),
        "standards": (out / "standards.json", {"generated_at": ts, **_std_base_dict(an), "items": an["standards"]}),
        "sources": (out / "sources.json", {"generated_at": ts, "sources": [{k: s[k] for k in sfields} for s in sources]}),
        "changes": (out / "changes.json", {"generated_at": ts, "new_items": new_items, "status_changes": st_chg}),
        "feedback_profile": (out / "feedback_profile.json", fb_prof),
        "digests": (out / "digests.json", {"generated_at": ts, "weekly": digs["weekly"], "monthly": digs["monthly"], "special": sp_raw, "theses": th_list}),
        "theses": (out / "theses.json", {"version": int(th_doc.get("version") or 1), "generated_at": ts,
                                         "updated_at": str(th_doc.get("updated_at") or ts[:10]), "count": len(th_list), "theses": th_list}),
        "taxonomy": (out / "taxonomy.json", tax), "framework": (out / "framework.json", fw)}
    paths: dict[str, Path] = {}
    for k, (fp, data) in payloads.items():
        _write_json(fp, data); paths[k] = fp
    if ed_cfg := _load_editorial_config(site_dir=out.parent):
        _write_json(out / "editorial.json", ed_cfg); paths["editorial"] = out / "editorial.json"
    if out.name == "data" and (out.parent / "index.html").is_file():
        _, _, _, pwk, _, psp = _sanitize_pools(digs, str((ed_cfg or {}).get("cover_key") or "").strip())
        paths.update(write_ai_native_artifacts(out.parent, generated_at=ts, public_items=pub_items, taxonomy=tax,
                                               theses=th_list, public_special=psp, public_weekly=pwk, framework=fw))
    return paths
_PUBLIC_HEADERS = (
    "/assets/*\n  Cache-Control: public, max-age=31536000, immutable\n\n/sw.js\n  Cache-Control: public, max-age=0, must-revalidate\n\n"
    "/data/*\n  Cache-Control: public, max-age=120, stale-while-revalidate=600\n\n"
    + "\n".join(f"/{fn}\n  Content-Type: {ct}\n  Access-Control-Allow-Origin: *\n" for fn, ct in (
        ("llms.txt", "text/plain; charset=utf-8"), ("llms-full.txt", "text/plain; charset=utf-8"),
        ("feed.xml", "application/atom+xml; charset=utf-8"), ("openapi.json", "application/json; charset=utf-8"))))
def export_public_site(site_dir: str | Path, out_dir: str | Path, *, pro_dir: str | Path | None = None,
                       editorial_path: str | Path | None = None) -> dict[str, Path]:
    src_site, dst_site = Path(site_dir), Path(out_dir); src_data, src_assets = src_site / "data", src_site / "assets"
    if not (src_site / "index.html").is_file():
        raise FileNotFoundError(f"未找到前端入口文件: {src_site / 'index.html'}")
    if dst_site.exists():
        shutil.rmtree(dst_site)
    dst_site.mkdir(parents=True, exist_ok=True)
    if src_assets.is_dir():
        shutil.copytree(src_assets, dst_site / "assets",
                        ignore=lambda d, ns: [n for n in ns if n.startswith(".") or (Path(d) == src_assets and n in ("app.js", "app.css"))])
    html, js_hash, css_hash, f_hash = (src_site / "index.html").read_text(encoding="utf-8"), "", "", ""
    if (js_src := src_assets / "app.js").is_file():
        _write_text(dst_site / "assets/app.js", js_min := _minify_js(js_src.read_text(encoding="utf-8")), atomic=False)
        js_hash = hashlib.sha256(js_min.encode("utf-8")).hexdigest()[:10]; html = html.replace("./assets/app.js", f"./assets/app.js?v={js_hash}")
    if (css_src := src_assets / "app.css").is_file():
        _write_text(dst_site / "assets/app.css", css_min := _minify_css(css_src.read_text(encoding="utf-8")), atomic=False)
        css_hash, ltag = hashlib.sha256(css_min.encode("utf-8")).hexdigest()[:10], '<link rel="stylesheet" href="./assets/app.css" />'
        html = html.replace(ltag, f'<style id="radar-inline-css">{css_min}</style>') if ltag in html else html.replace("./assets/app.css", f"./assets/app.css?v={css_hash}")
    if (f_file := dst_site / "assets/fonts.css").is_file():
        f_hash = hashlib.sha256(f_file.read_bytes()).hexdigest()[:10]; html = html.replace("./assets/fonts.css", f"./assets/fonts.css?v={f_hash}")
    if js_hash and 'rel="modulepreload"' not in html:
        html = html.replace("</head>", f'  <link rel="modulepreload" href="./assets/app.js?v={js_hash}" />\n</head>')
    if (sw_src := src_site / "sw.js").is_file():
        precache_urls = ["/"] + ([f"/assets/app.js?v={js_hash}"] if js_hash else [])
        sw_ver = hashlib.sha256(f"{js_hash}:{css_hash}:{f_hash}:{len(precache_urls)}".encode("utf-8")).hexdigest()[:10]
        _write_text(dst_site / "sw.js", sw_src.read_text(encoding="utf-8").replace("__SW_VERSION__", sw_ver).replace(
            "/*__SW_PRECACHE__*/[]", json.dumps(precache_urls, ensure_ascii=False)), atomic=False)
    priv_f = ("sources.json", "feedback_profile.json", "feedback.json", "pro-standards.json", "pro-digests.json")
    for fname, body in (
        ("index.html", _minify_html(html)), (".nojekyll", ""), ("_headers", _PUBLIC_HEADERS),
        ("404.html", '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>404 Not Found</title></head><body><h1>404 Not Found</h1><p><a href="/">返回首页</a></p></body></html>\n'),
        ("_redirects", "".join(f"/data/{f} /404.html 404\n" for f in priv_f))):
        _write_text(dst_site / fname, body, atomic=False)
    (dst_data := dst_site / "data").mkdir(parents=True, exist_ok=True)
    meta_raw, radar_raw, chg_raw, dig_raw, wire_raw = (_read_json_optional(src_data / f) for f in ("meta.json", "radar.json", "changes.json", "digests.json", "wire.json"))
    ts = str(meta_raw.get("generated_at") or radar_raw.get("generated_at") or now_iso())
    full_san, pub_raw_order, public_items, tr_counts = _prepare_public_items(radar_raw.get("items") or []); sorted_pub = sorted(public_items, key=_sort_date_key, reverse=True)
    doc_all = [it for it in sorted_pub if it.get("media_type") != "video"]
    doc_core, video_items = [it for it in doc_all if it.get("relevance") == "core"], [it for it in sorted_pub if it.get("media_type") == "video" and it.get("video_id")]
    tkeys, vc_cnt = ("committee", "standard", "policy", "industry", "tech"), (lambda c: sum(1 for v in video_items if (v.get("video_category") or "interview") == c))
    boot_counts = {"core_docs": len(doc_core), "all_docs": len(doc_all), "videos": len(video_items),
                   "core_tracks": {k: sum(1 for it in doc_core if k in (it.get("tracks") or [it.get("track")])) for k in tkeys},
                   "all_tracks": {k: sum(1 for it in doc_all if k in (it.get("tracks") or [it.get("track")])) for k in tkeys},
                   "video_cats": {"all": len(video_items), "interview": vc_cnt("interview"), "demo": vc_cnt("demo"), "talk": vc_cnt("talk")}}
    slim_boot = lambda it: {k: (_cap(v, 160) if k == "summary" else (v[:5] if k == "drafting_orgs" and isinstance(v, list) else v))
                            for k, v in it.items() if k not in ("tags", "source_id", "level") and not (k == "events" and isinstance(v, list) and len(v) <= 1)}
    uid = lambda it: str(it.get("id") or it.get("project_key") or it.get("url") or "")
    flash_picks = [it for it in doc_all if _FLASH_NEWS_RE.search(f"{it.get('source_name') or ''} {it.get('title') or ''}".lower())
                   and str(it.get("track") or "") not in ("standard", "policy")][:5]
    flash_ids, seen_b, boot_items = {uid(it) for it in flash_picks}, set(), []
    for it in [*[it for it in doc_core if uid(it) not in flash_ids][:16], *flash_picks]:
        if (u := uid(it)) not in seen_b:
            seen_b.add(u); boot_items.append(slim_boot(it))
    wire_list = list(wire_raw.get("items") or [])[:8] if isinstance(wire_raw.get("items"), list) else []; an = _build_standards_analytics(full_san, ts); std_base = _std_base_dict(an)
    smp_stds = [{**{k: (it.get(k) or "") for k in ("title", "std_code", "plan_code", "status", "org", "summary", "url")},
                 "id": it.get("id") or it.get("project_key"), "published_at": it.get("published_at") or it.get("first_seen") or "",
                 "drafting_orgs": list(it.get("drafting_orgs") or []), "drafting_orgs_count": len(it.get("drafting_orgs") or [])} for it in an["standards"][:3]]
    std_summary = {**std_base, "top_orgs_preview": an["top_orgs"][:3], "top_committees_preview": an["top_committees"][:3],
                   "sample_deadlines": an["deadlines"][:3], "sample_standards": smp_stds}
    pub_stds_full = {"generated_at": ts, **std_base, "items": [_slim_public_item(dict(it)) for it in an["standards"]]}
    th_src, ed_cfg = _read_json_optional(src_data / "theses.json"), _load_editorial_config(editorial_path=editorial_path, site_dir=src_site)
    r_th = [t for t in (th_src["theses"] if isinstance(th_src.get("theses"), list) and th_src["theses"] else (dig_raw.get("theses") or [])) if isinstance(t, dict)]
    r_wk, r_mo, r_sp, pub_wk, pub_mo, pub_sp = _sanitize_pools(dig_raw, str(ed_cfg.get("cover_key") or "").strip(), cap_unlocked=False)
    pub_tax, fw_src = build_taxonomy_payload(pub_raw_order, ts, public_safe=True), _read_json_optional(src_data / "framework.json")
    pub_fw = build_framework_payload(sorted_pub, library_dir=src_site.parent / "library", generated_at=ts, base_dossier=fw_src if fw_src.get("chains") else None)
    frontpage = _build_frontpage_payload(editorial=ed_cfg, public_special=pub_sp, public_weekly=pub_wk, public_monthly=pub_mo, theses=r_th,
                                         standards_summary=std_summary, deadlines=an["deadlines"], video_items=video_items, public_items=pub_raw_order, framework=pub_fw)
    st_chg, rhp = list(chg_raw.get("status_changes") or []), meta_raw.get("hourly_pulse")
    if isinstance(rhp, dict) and rhp.get("window_24h") and rhp.get("recent_increments") is not None:
        w7 = {"window_7d": {**rhp["window_7d"], "open_deadlines_count": len(an["deadlines"])}} if isinstance(rhp.get("window_7d"), dict) else {}
        hp = {**rhp, "total_projects": len(public_items), **w7}
    else:
        tot_s = sum(int(meta_raw.get(k) or 0) for k in ("healthy_sources", "degraded_sources", "error_sources"))
        hp = build_hourly_pulse_from_items(pub_raw_order, ref_ts=ts, total_sources=tot_s, healthy_sources=int(meta_raw.get("healthy_sources") or 0),
                                           status_changes=st_chg, open_deadlines_count=len(an["deadlines"]))
    bundles: dict[str, tuple[Path, Obj]] = {
        "meta": (dst_data / "meta.json", {"generated_at": ts, "total_items": len(public_items), "total_projects": len(public_items),
                                          "tracks": tr_counts, "hourly_pulse": hp, "digests_count": {"weekly": len(pub_wk), "monthly": len(pub_mo), "special": len(pub_sp)}}),
        "bootstrap": (dst_data / "bootstrap.json", {"generated_at": ts, "counts": boot_counts, "hourly_pulse": hp, "tab_rollups": pub_fw.get("tab_rollups") or {},
                                                    "items": boot_items, "wire": wire_list, "has_weekly_digest": len(pub_wk) > 0, "frontpage": frontpage,
                                                    "standards_summary": {"total": std_base["total"], "open_deadlines_count": std_base["open_deadlines_count"], "stage_counts": std_base["stage_counts"]},
                                                    "public_standards": std_base}),
        "videos": (dst_data / "videos.json", {"generated_at": ts, "items": video_items}),
        "radar": (dst_data / "radar.json", {"generated_at": ts, "items": public_items, "standards_summary": std_summary, "public_standards": pub_stds_full}),
        "standards": (dst_data / "standards.json", pub_stds_full),
        "changes": (dst_data / "changes.json", {"generated_at": ts, "new_items": [], "status_changes": st_chg}),
        "digests": (dst_data / "digests.json", {"generated_at": ts, "weekly": pub_wk, "monthly": pub_mo, "special": pub_sp, "theses": r_th}),
        "theses": (dst_data / "theses.json", {"version": int(th_src.get("version") or 1), "generated_at": ts,
                                              "updated_at": str(th_src.get("updated_at") or ts[:10]), "count": len(r_th), "theses": r_th}),
        "taxonomy": (dst_data / "taxonomy.json", pub_tax), "framework": (dst_data / "framework.json", pub_fw)}
    out_paths: dict[str, Path] = {}
    for k, (fp, doc) in bundles.items():
        _write_json(fp, doc, compact=True, atomic=False); out_paths[k] = fp
    out_paths.update(write_ai_native_artifacts(dst_site, generated_at=ts, public_items=sorted_pub, taxonomy=pub_tax, theses=r_th,
                                               public_special=pub_sp, public_weekly=pub_wk, framework=pub_fw, atomic=False))
    if wire_raw and isinstance(wire_raw.get("items"), list):
        _write_json(dst_data / "wire.json", {"generated_at": str(wire_raw.get("generated_at") or ts), "items": wire_raw["items"]}, compact=True, atomic=False)
        out_paths["wire"] = dst_data / "wire.json"
    if pro_dir is not None:
        (p_out := Path(pro_dir)).mkdir(parents=True, exist_ok=True); ps_fp, pd_fp = p_out / "pro-standards.json", p_out / "pro-digests.json"
        _write_json(ps_fp, {"generated_at": ts, **{k: v for k, v in std_base.items() if k != "open_deadlines_count"}, "items": an["standards"]}, compact=True, atomic=False)
        unl = lambda pool: [_sanitize_digest_for_public_artifact(e, full_text=True, cap_unlocked_items=False) for e in pool]
        _write_json(pd_fp, {"generated_at": ts, "weekly": unl(r_wk), "monthly": unl(r_mo), "special": unl(r_sp), "theses": r_th}, compact=True, atomic=False)
        out_paths["pro_standards"], out_paths["pro_digests"] = ps_fp, pd_fp
    return out_paths
_EDGE_OPTIONAL_ORDER = ("videos.json", "standards.json", "bootstrap.json", "framework.json", "theses.json", "taxonomy.json")
_EDGE_ROOT_ARTIFACTS, _EDGE_PUBLISH_ORDER, _PRO_PUBLISH_FILES = ("llms.txt", "llms-full.txt", "feed.xml", "openapi.json"), ("radar.json", "changes.json", "digests.json", "meta.json"), ("pro-standards.json", "pro-digests.json")
_EDGE_CONTENT_TYPES = {"llms.txt": "text/plain; charset=utf-8", "llms-full.txt": "text/plain; charset=utf-8", "feed.xml": "application/atom+xml; charset=utf-8"}
def _sync_token(token: str | None = None) -> str:
    return (token or "").strip() or os.environ.get("RADAR_SYNC_TOKEN", "").strip() or (
        DEFAULT_SYNC_TOKEN_PATH.read_text(encoding="utf-8").strip() if DEFAULT_SYNC_TOKEN_PATH.is_file() else "")
def _chk_json_b(fp: Path, pfx: str) -> bytes:
    if not isinstance(json.loads((raw := fp.read_bytes()).decode("utf-8")), dict):
        raise ValueError(f"{pfx}: {fp}")
    return raw
def publish_public_to_edge(data_dir: str | Path, *, pro_dir: str | Path | None = None, include_wire: bool = False,
                           endpoint: str = DEFAULT_EDGE_SYNC_ENDPOINT, token: str | None = None, timeout: int = 30, retries: int = 2,
                           uploader: Callable[[str, bytes, dict[str, str], int], tuple[int, str]] | None = None) -> list[Obj]:
    if not (tok := _sync_token(token)):
        raise ValueError("未找到同步令牌：请通过 --token、环境变量 RADAR_SYNC_TOKEN 或本地 sync-token 提供。")
    sdir = d / "data" if ((d := Path(data_dir)) / "data").is_dir() and not (d / "meta.json").is_file() else d
    payloads: list[tuple[str, bytes]] = [(pf, _chk_json_b(fp, "Pro 数据文件不是 JSON 对象")) for pf in (_PRO_PUBLISH_FILES if pro_dir is not None else ())
                                         if (fp := Path(pro_dir) / pf).is_file()]  # type: ignore[arg-type]
    if include_wire and (wfp := sdir / "wire.json").is_file() and isinstance(parsed := json.loads((rb := wfp.read_bytes()).decode("utf-8")), dict) and parsed.get("items"):
        payloads.append(("wire.json", rb))
    for rf in (_EDGE_ROOT_ARTIFACTS if sdir.name == "data" else ()):
        if (rfp := sdir.parent / rf).is_file() and (rb := rfp.read_bytes()):
            if rf.endswith(".json") and not isinstance(json.loads(rb.decode("utf-8")), dict):
                raise ValueError(f"公网规范文件不是 JSON 对象: {rfp}")
            payloads.append((rf, rb))
    payloads.extend((of, _chk_json_b(ofp, "公网数据文件不是 JSON 对象")) for of in _EDGE_OPTIONAL_ORDER if (ofp := sdir / of).is_file())
    for fn in _EDGE_PUBLISH_ORDER:
        if not (fp := sdir / fn).is_file():
            raise FileNotFoundError(f"缺少公网数据文件: {fp}")
        payloads.append((fn, _chk_json_b(fp, "公网数据文件不是 JSON 对象")))
    def _put(url: str, body: bytes, hdrs: dict[str, str], to: int) -> tuple[int, str]:
        with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=hdrs, method="PUT"), timeout=to) as r:
            return int(getattr(r, "status", r.getcode())), r.read().decode("utf-8", errors="replace")
    do_up, base_ep, results = (uploader or _put), endpoint.rstrip("/"), []
    for fn, raw_b in payloads:
        url = f"{base_ep}/{fn}"; hdrs = {"Authorization": f"Bearer {tok}", "Content-Type": _EDGE_CONTENT_TYPES.get(fn, "application/json; charset=utf-8"),
                "User-Agent": "embodied-standard-radar-sync/2.0"}
        last_err: Exception | None = None
        for att in range(retries + 1):
            try:
                st, rtxt = do_up(url, raw_b, hdrs, timeout)
                if 200 <= st < 300:
                    ro = json.loads(rtxt) if rtxt.strip().startswith("{") else {}
                    results.append({"file": fn, "bytes": len(raw_b), "status": st, "updated_at": ro.get("updated_at") or ""}); last_err = None
                    break
                last_err = RuntimeError(f"HTTP {st}: {rtxt[:200]}")
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
                last_err = exc
            if att < retries:
                time.sleep(1.0 * (att + 1))
        if last_err is not None:
            raise RuntimeError(f"上传 {fn} 至 {url} 失败: {last_err}") from last_err
    return results
def register_pro_access_key(*, days: int = 365, note: str = "", endpoint: str = DEFAULT_EDGE_ADMIN_ENDPOINT,
                            token: str | None = None, timeout: int = 20) -> Obj:
    if not (tok := _sync_token(token)):
        raise ValueError("未找到管理员同步令牌（RADAR_SYNC_TOKEN 或本地 sync-token）。")
    pkey, khash = generate_pro_key(); now = datetime.now(timezone.utc); exp = (now + timedelta(days=max(1, int(days)))).isoformat(timespec="seconds")
    doc = {"hash": khash, "active": True, "note": note.strip(), "created_at": now.isoformat(timespec="seconds"), "expires_at": exp}
    hdrs = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=utf-8", "User-Agent": "embodied-standard-radar-keygen/2.0"}
    req = urllib.request.Request(endpoint.rstrip("/"), data=json.dumps(doc, ensure_ascii=False).encode("utf-8"), headers=hdrs, method="PUT")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        rbody = json.loads(resp.read().decode("utf-8"))
    return {"key": pkey, "hash": khash, "note": note.strip(), "expires_at": exp, "edge_response": rbody}

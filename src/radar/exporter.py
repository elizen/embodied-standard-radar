"""Static JSON exporter & two-tier Public/Pro edge sync for Embodied AI & Standard Radar."""

from __future__ import annotations

import functools
import hashlib
import json
import os
import re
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
    content = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) if compact else (json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    _write_text_atomic(path, content)


_CSS_TOKEN_RE = re.compile(r"""(?P<str>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|(?P<cmt>/\*[\s\S]*?(?:\*/|$))|(?P<ws>\s+)""")
_CSS_TIGHT_RE = re.compile(r" ?([{};,>+~)]) ?|([:(]) ")


@functools.lru_cache(maxsize=16)
def _minify_css(css_text: str) -> str:
    """Pure-stdlib safe CSS minifier preserving quoted strings, calc() spacing, and descendant `:pseudo` selectors."""
    chunks: list[str] = []
    pos = 0
    buf: list[str] = []
    for m in _CSS_TOKEN_RE.finditer(css_text):
        start, end = m.span()
        if start > pos:
            buf.append(css_text[pos:start])
        kind = m.lastgroup
        if kind == "str":
            if buf:
                chunks.append(_CSS_TIGHT_RE.sub(lambda x: x.group(1) or x.group(2), "".join(buf)))
                buf.clear()
            chunks.append(m.group(0))
        elif kind == "ws":
            buf.append(" ")
        pos = end
    if pos < len(css_text):
        buf.append(css_text[pos:])
    if buf:
        chunks.append(_CSS_TIGHT_RE.sub(lambda x: x.group(1) or x.group(2), "".join(buf)))
    return "".join(chunks).strip()


def _minify_html(html: str) -> str:
    protected: list[str] = []

    def _stash(match: re.Match[str]) -> str:
        protected.append(match.group(0))
        return f"\x00RADAR_KEEP_{len(protected) - 1}\x00"

    work = re.sub(r"<(script|style)\b[^>]*>[\s\S]*?</\1>", _stash, html, flags=re.I)
    work = re.sub(r"<!--[\s\S]*?-->", "", work)
    work = re.sub(r">\s+<", "><", "\n".join(ln.strip() for ln in work.splitlines() if ln.strip()))
    for idx, orig in enumerate(protected):
        work = work.replace(f"\x00RADAR_KEEP_{idx}\x00", orig)
    return work


_JS_CODE_TOKEN_RE = re.compile(
    r"""(?P<str>"(?:\\.|[^"\\\r\n])*"|'(?:\\.|[^'\\\r\n])*')|(?P<bcmt>/\*[\s\S]*?(?:\*/|$))|(?P<lcmt>//[^\r\n]*)"""
    r"""|(?P<tpl>`)|(?P<inc>\+\+|--)|(?P<word>[A-Za-z_$][A-Za-z0-9_$]*)|(?P<num>\d[\dA-Za-z_.]*)"""
    r"""|(?P<hws>[ \t]+)|(?P<nl>\r?\n)|(?P<punct>[(){}\[\]/;,=:?!&|^~+\-*%<>])"""
)
_JS_TPL_CHUNK_RE = re.compile(r"(?:\\.|(?!\$\{)[^`\\])*(?:\$\{|`|$)", re.S)
_JS_REGEX_LIT_RE = re.compile(r"/(?:\\.|\[(?:\\.|[^\]\\\r\n])*\]|[^/\\\[\r\n])+/[A-Za-z]*")
_JS_REGEX_KWS = frozenset({"return", "case", "throw", "typeof", "void", "delete", "in", "instanceof", "yield", "await", "of", "else", "do"})
_JS_COND_KWS = frozenset({"if", "while", "for", "with"})
_JS_REGEX_PREVS = frozenset({"", "(", "[", "{", ",", ";", "=", ":", "?", "!", "&", "|", "^", "~", "+", "-", "*", "%", "<", ">", "cond)", "kw"})


@functools.lru_cache(maxsize=16)
def _minify_js(js_text: str) -> str:
    """Lexically sound pure-stdlib JS minifier with nested `${...}` template & regex-vs-division stacks."""
    out: list[str] = []
    pos, n = 0, len(js_text)
    prev_sig = last_word = ""
    brace_depth = 0
    tpl_stack: list[int] = []
    paren_stack: list[bool] = []

    def _scan_tpl(start_pos: int) -> int:
        m_tpl = _JS_TPL_CHUNK_RE.match(js_text, start_pos)
        if not m_tpl:
            return start_pos
        chunk = m_tpl.group(0)
        out.append(chunk)
        if chunk.endswith("${"):
            tpl_stack.append(brace_depth)
        return m_tpl.end()

    while pos < n:
        m = _JS_CODE_TOKEN_RE.match(js_text, pos)
        if not m:
            ch = js_text[pos]
            out.append(ch)
            if not ch.isspace():
                prev_sig, last_word = ch, ""
            pos += 1
            continue

        kind, tok, end = m.lastgroup, m.group(0), m.end()
        if kind == "str":
            out.append(tok)
            prev_sig, last_word, pos = '"', "", end
        elif kind == "tpl":
            out.append("`")
            pos = _scan_tpl(end)
            prev_sig = "(" if (tpl_stack and out[-1].endswith("${")) else "`"
            last_word = ""
        elif kind == "bcmt":
            if "\n" in tok or "\r" in tok:
                out.append("\n")
            elif out and out[-1] and (out[-1][-1].isalnum() or out[-1][-1] in "_$") and end < n and (js_text[end].isalnum() or js_text[end] in "_$"):
                out.append(" ")
            pos = end
        elif kind == "lcmt":
            pos = end
        elif kind == "hws":
            if out and out[-1] not in (" ", "\n"):
                out.append(" ")
            pos = end
        elif kind == "nl":
            if out and out[-1] == " ":
                out.pop()
            if not out or out[-1] != "\n":
                out.append("\n")
            pos = end
        elif kind == "word":
            out.append(tok)
            last_word = tok
            prev_sig = "kw" if tok in _JS_REGEX_KWS else "id"
            pos = end
        elif kind == "num":
            out.append(tok)
            prev_sig, last_word, pos = "num", "", end
        elif kind == "inc":
            out.append(tok)
            prev_sig = "post" if prev_sig in ("id", "num", ")", "]") else "+"
            last_word, pos = "", end
        else:
            if tok == "/":
                if prev_sig in _JS_REGEX_PREVS and (m_rx := _JS_REGEX_LIT_RE.match(js_text, pos)):
                    out.append(m_rx.group(0))
                    prev_sig, last_word, pos = "/", "", m_rx.end()
                    continue
                out.append("/")
                prev_sig, last_word, pos = "/", "", end
            elif tok == "(":
                paren_stack.append(last_word in _JS_COND_KWS)
                out.append("(")
                prev_sig, last_word, pos = "(", "", end
            elif tok == ")":
                is_cond = paren_stack.pop() if paren_stack else False
                out.append(")")
                prev_sig, last_word, pos = ("cond)" if is_cond else ")"), "", end
            elif tok == "{":
                brace_depth += 1
                out.append("{")
                prev_sig, last_word, pos = "{", "", end
            elif tok == "}":
                if tpl_stack and brace_depth == tpl_stack[-1]:
                    tpl_stack.pop()
                    out.append("}")
                    pos = _scan_tpl(end)
                    prev_sig = "(" if (tpl_stack and out[-1].endswith("${")) else "`"
                else:
                    brace_depth = max(0, brace_depth - 1)
                    out.append("}")
                    prev_sig, pos = "}", end
                last_word = ""
            else:
                out.append(tok)
                prev_sig, last_word, pos = tok, "", end

    kept = [s for ln in "".join(out).splitlines() if (s := ln.strip())]
    return "\n".join(kept) + ("\n" if kept else "")


def _compile_low_rx(rx: str) -> re.Pattern[str]:
    return re.compile(re.sub(r"\\.|[A-Z]+", lambda m: m.group(0) if m.group(0).startswith("\\") else m.group(0).lower(), rx))


_REDUNDANT_PUBLIC_KEYS = ("thumbnail_url", "last_seen")
_FLASH_NEWS_RE = _compile_low_rx(r"早报|Daily|快讯|短讯|速递")
_YMD_SORT_RE = re.compile(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})")
_YT_ID_RE = re.compile(r"(?:youtube\.com/watch\?v=|youtu\.be/)([A-Za-z0-9_-]{11})")
_DEADLINE_RE = re.compile(r"截止\s*(\d{4}-\d{2}-\d{2})")
_TRACK_INFER_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("standard", _compile_low_rx(r"标准体系|国标|行标|立项|报批|征求意见|GB/|YD/|SJ/|\b(?:ISO|IEC)\b")),
    ("committee", _compile_low_rx(r"标委会|\bTC\d+\b|\bWG\d+\b|工作组|IEEE\s+RAS")),
    ("policy", _compile_low_rx(r"部委|工信部|市场监管|市监|发改委|行动方案|指导意见|政策|九部门|办公厅|通知")),
    ("industry", _compile_low_rx(r"量产|融资|出货|产线|整机|本体|优必选|宇树|智元|Figure|(?<![A-Za-z0-9])1X(?![A-Za-z0-9])|Tesla|Agility|Boston\s+Dynamics|Apptronik|Sanctuary|企业|产业|商业化")),
    ("tech", _compile_low_rx(r"世界模型|VLA|灵巧手|触觉|强化学习|论文|arXiv|Hugging\s+Face|World\s+Model|Manipulation|Humanoid|Physical\s+Intelligence|DeepMind|Dwarkesh|Robot\s+Brains")),
)
_VIDEO_CAT_BY_STATUS = {"大佬访谈": "interview", "真机与系统": "demo", "前沿圆桌": "talk"}


def _cap_text(val: Any, max_len: int) -> Any:
    return (val[: max_len - 1].rstrip() + "…") if (isinstance(val, str) and len(val) > max_len) else val


def _slim_public_item(item: dict[str, Any]) -> dict[str, Any]:
    slim: dict[str, Any] = {}
    is_std, item_id = item.get("track") == "standard", item.get("id")
    for k, v in item.items():
        if k in _REDUNDANT_PUBLIC_KEYS or v is None or v == "" or v == []:
            continue
        if (k == "project_key" and item_id and v == item_id) or (k == "events" and not is_std and isinstance(v, list) and len(v) <= 1):
            continue
        if k in ("events_count", "drafting_orgs_count") and v == 0:
            continue
        slim[k] = _cap_text(v, 320) if k == "summary" else v
    return slim


def _is_flash_news(item: dict[str, Any]) -> bool:
    return bool(_FLASH_NEWS_RE.search(f"{item.get('source_name') or ''} {item.get('title') or ''}".lower())) and str(item.get("track") or "") not in ("standard", "policy")


def _sort_date_key(item: dict[str, Any]) -> str:
    raw = str(item.get("published_at") or item.get("first_seen") or "").strip()
    if m := _YMD_SORT_RE.match(raw):
        return f"{m.group(1)}-{m.group(2).zfill(2)}-{m.group(3).zfill(2)}"
    return raw[:10]


def compute_item_tracks(item: dict[str, Any]) -> list[str]:
    valid = {"committee", "standard", "policy", "industry", "tech"}
    primary = str(item.get("track") or "").strip().lower()
    out = [primary] if primary in valid else []
    hay = f"{item.get('title') or ''} {item.get('summary') or ''} {item.get('org') or ''} {' '.join(str(t) for t in (item.get('tags') or []))}".lower()
    for tr, pat in _TRACK_INFER_PATTERNS:
        if tr not in out and pat.search(hay):
            out.append(tr)
        if len(out) >= 3:
            break
    return out or (["standard"] if primary not in valid else [primary])


def enrich_item_presentation(item: dict[str, Any]) -> dict[str, Any]:
    enriched = dict(item)
    enriched["tracks"] = compute_item_tracks(enriched)
    url, level = str(enriched.get("url") or ""), str(enriched.get("level") or "")
    yt_m = _YT_ID_RE.search(url)
    if yt_m or level == "视频":
        enriched["media_type"] = "video"
        if vid := (yt_m.group(1) if yt_m else ""):
            enriched["video_id"] = vid
            enriched["thumbnail_url"] = f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg"
        enriched["video_category"] = _VIDEO_CAT_BY_STATUS.get(str(enriched.get("status") or ""), "interview")
    elif "mp.weixin.qq.com" in url:
        enriched["media_type"] = "wechat"
    elif "x.com/" in url or "twitter.com/" in url or "weibo.com/" in url:
        enriched["media_type"] = "signal"
    else:
        enriched["media_type"] = "doc"
    return enriched


_PUBLIC_INTERNAL_ITEM_KEYS = ("feedback", "weight_delta", "downweight_reasons", "score", "is_new")
_PUBLIC_INTERNAL_DIGEST_ITEM_KEYS = ("local_file", "archive_file", "archived_file", "fetched_via", "archive_badge", "local_attachments", "score")
_ARCHIVE_MD_PATTERNS = (
    re.compile(r"\s*[|｜]\s*归档文件\s*[:：]\s*`?sources/[^`\n|｜]+`?"),
    re.compile(r"\s*[|｜]\s*归档\s*[:：]\s*`?sources/[^`\n|｜]+`?"),
    re.compile(r"[，,]\s*归档(?:文件)?\s*[:：]\s*`?sources/[^`\n，,。)]+`?"),
    re.compile(r"\s*[|｜]\s*全文归档\s*[:：]\s*\d+\s*条(?:\s*（[^）\n]*）|\s*\([^)\n]*\))?"),
)
_KITCHEN_LINE_RE = re.compile(
    r"^\s*(?:>\s*)*(?:(?:[-*+•]|\d+[.)、])\s+)?(?:\*\*|__|\*)?(?:统计周期|全文归档|赛道分布|元数据|归档文件|数据口径|覆盖信源)(?:\*\*|__|\*)?\s*[:：]"
)


def sanitize_public_markdown(markdown: str) -> str:
    text = str(markdown or "")
    for pat in _ARCHIVE_MD_PATTERNS:
        text = pat.sub("", text)
    return text


_ED_CLEAN_SUBS: tuple[re.Pattern[str], ...] = (
    re.compile(r"（深度逐篇解读）|（含同期追溯补录[^）]*）|（[^）]*防遗漏[^）]*）"),
    re.compile(r"；\*注：[^*]*`metadata_fallback`[^*]*\*|\*归档范围(?:如实)?说明\*[:：][^\n]+"),
    re.compile(r"\s*`?归档(?:文件)?\s*[:：]\s*sources/[^`\n]+`?|[（(]\s*`?metadata_fallback`?\s*[）)]|`?metadata_fallback`?"),
)
_ED_WORD_REPLS: tuple[tuple[str, str], ...] = (
    ("二、防遗漏高信号盲区（Under-the-Radar Picks）", "二、易被忽略的重要动态"),
    ("防遗漏高信号盲区", "易被忽略的重要动态"), ("防遗漏盲区", "补充动态"),
    ("高信号情报", "重点动态"), ("高信号动态", "重点动态"),
    ("本雷达库", "公开数据"), ("雷达库", "公开数据"),
    ("实时快照", "公开汇总"), ("每小时增量", "最新动态"),
)


@functools.lru_cache(maxsize=64)
def sanitize_editorial_markdown(markdown: str) -> str:
    base = sanitize_public_markdown(markdown)
    kept_lines: list[str] = []
    for line in base.splitlines():
        if _KITCHEN_LINE_RE.match(line):
            continue
        cleaned = line
        for src_w, dst_w in _ED_WORD_REPLS:
            if src_w in cleaned:
                cleaned = cleaned.replace(src_w, dst_w)
        for rx in _ED_CLEAN_SUBS:
            cleaned = rx.sub("", cleaned)
        if line.strip() and not cleaned.strip():
            continue
        kept_lines.append(cleaned)
    return "\n".join(kept_lines).strip()


def _extract_preview_markdown(markdown: str, max_paragraphs: int | None = None, *, max_chars: int = 1150) -> str:
    cleaned = sanitize_editorial_markdown(markdown)
    if not cleaned:
        return ""
    blocks: list[str] = []
    cur: list[str] = []
    for raw_line in cleaned.splitlines():
        stripped = raw_line.strip()
        if not stripped or re.match(r"^---+$", stripped):
            if cur:
                blocks.append("\n".join(cur))
                cur = []
            continue
        if not blocks and not cur and stripped.startswith("# "):
            continue
        cur.append(stripped)
    if cur:
        blocks.append("\n".join(cur))
    if not blocks:
        return ""
    if max_paragraphs is not None:
        return "\n\n".join(blocks[: max(1, max_paragraphs)])
    total_len = len(cleaned)
    if total_len < 400:
        cap = min(2, max(1, len(blocks) - 1)) if len(blocks) >= 2 else 1
        return "\n\n".join(blocks[:cap])
    budget = min(max_chars, max(360, int(total_len * 0.35)))
    max_allowed = max(1, len(blocks) - 1) if len(blocks) >= 2 else 1
    chosen: list[str] = []
    used = 0
    for idx, blk in enumerate(blocks):
        if idx >= max_allowed:
            break
        if chosen and used + len(blk) > budget:
            blns = blk.splitlines()
            if len(blns) >= 3 and blns[0].startswith("|") and "---" in blns[1]:
                kept_tbl = blns[:2]
                tlen = len(blns[0]) + len(blns[1]) + 2
                for rln in blns[2:]:
                    if used + tlen + len(rln) > budget + 140 and len(kept_tbl) >= 4:
                        break
                    kept_tbl.append(rln)
                    tlen += len(rln) + 1
                if len(kept_tbl) >= 3:
                    chosen.append("\n".join(kept_tbl))
            break
        chosen.append(blk)
        used += len(blk) + 2
        if used >= budget:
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
    stds = [it for it in full_items if it.get("track") == "standard" and it.get("relevance") == "core"]
    stage_counts = {k: 0 for k in ("拟立项", "立项", "正在审批", "已发布", "即将实施", "现行")}
    org_counts: dict[str, int] = {}
    comm_counts: dict[str, int] = {}
    level_counts: dict[str, int] = {}
    deadlines: list[dict[str, Any]] = []
    cst = timezone(timedelta(hours=8))
    ref_dt = datetime.strptime(ref_date[:10], "%Y-%m-%d").replace(tzinfo=cst) if re.match(r"^\d{4}-\d{2}-\d{2}", ref_date) else datetime.now(cst)

    for it in stds:
        st, lv, org = str(it.get("status") or ""), str(it.get("level") or ""), str(it.get("org") or "")
        if st in stage_counts:
            stage_counts[st] += 1
        if lv:
            level_counts[lv] = level_counts.get(lv, 0) + 1
        if org:
            comm_counts[org] = comm_counts.get(org, 0) + 1
        for do in it.get("drafting_orgs") or []:
            if isinstance(do, str) and (ds := do.strip()):
                org_counts[ds] = org_counts.get(ds, 0) + 1
        if dm := _DEADLINE_RE.search(str(it.get("summary") or "")):
            dl_str = dm.group(1)
            try:
                days_left = max(0, round((datetime.strptime(dl_str, "%Y-%m-%d").replace(tzinfo=cst) - ref_dt).total_seconds() / 86400))
            except ValueError:
                days_left = 0
            deadlines.append({
                "id": it.get("id") or it.get("project_key"), "title": it.get("title") or "",
                "code": it.get("plan_code") or it.get("std_code") or lv or "标准", "status": st, "org": org,
                "deadline": dl_str, "days_left": days_left,
                "drafting_orgs_count": len(it.get("drafting_orgs") or []), "url": it.get("url") or "",
            })

    deadlines.sort(key=lambda x: (x["days_left"], x["deadline"]))
    return {
        "standards": stds,
        "stage_counts": stage_counts,
        "deadlines": deadlines,
        "top_orgs": [{"name": k, "count": v} for k, v in sorted(org_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:20]],
        "top_committees": [{"name": k, "count": v} for k, v in sorted(comm_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:15]],
        "level_breakdown": [{"level": k, "count": v} for k, v in sorted(level_counts.items(), key=lambda kv: (-kv[1], kv[0]))],
    }


def _load_editorial_config(editorial_path: str | Path | None = None, site_dir: Path | None = None) -> dict[str, Any]:
    cand = Path(editorial_path) if editorial_path is not None else ((site_dir.parent / "config" / "editorial.json") if site_dir is not None else None)
    if cand is not None and cand.is_file():
        try:
            data = json.loads(cand.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}
    return {}


def _pick_single_free_special_index(raw_special: list[dict[str, Any]], cover_key: str = "") -> int | None:
    if not raw_special:
        return None
    if ck := str(cover_key or "").strip():
        for idx, e in enumerate(raw_special):
            if str(e.get("key") or "").strip() == ck:
                return idx
    for idx, e in enumerate(raw_special):
        if e.get("featured") and e.get("free_full"):
            return idx
    for idx, e in enumerate(raw_special):
        if e.get("free_full"):
            return idx
    return 0


def _pick_single_free_special_key(raw_special: list[dict[str, Any]], cover_key: str = "") -> str:
    idx = _pick_single_free_special_index(raw_special, cover_key)
    return str(raw_special[idx].get("key") or "") if idx is not None else ""


def _sanitize_digest_for_public_artifact(entry: dict[str, Any], *, full_text: bool, cap_unlocked_items: bool = True) -> dict[str, Any]:
    d_copy = {k: v for k, v in entry.items() if k != "archived_count"}
    raw_md = str(d_copy.get("markdown") or "")
    if full_text:
        d_copy["markdown"] = sanitize_editorial_markdown(raw_md)
        d_copy["locked"] = False
    else:
        d_copy["markdown"] = ""
        d_copy["preview_markdown"] = _extract_preview_markdown(raw_md)
        d_copy["locked"] = True
    cleaned_items = [{k: v for k, v in d_it.items() if k not in _PUBLIC_INTERNAL_DIGEST_ITEM_KEYS} for d_it in (d_copy.get("items") or []) if isinstance(d_it, dict)]
    d_copy["items"] = (cleaned_items[:50] if cap_unlocked_items else cleaned_items) if full_text else cleaned_items[:5]
    return d_copy


def _redact_items_for_public_artifacts(raw_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for raw in raw_items or []:
        if not isinstance(raw, dict) or (isinstance(raw.get("feedback"), dict) and raw["feedback"].get("vote") == "down"):
            continue
        cleaned = enrich_item_presentation({k: v for k, v in raw.items() if k not in _PUBLIC_INTERNAL_ITEM_KEYS})
        if d_orgs := [str(x) for x in (cleaned.get("drafting_orgs") or []) if str(x).strip()]:
            cleaned["drafting_orgs"], cleaned["drafting_orgs_count"], cleaned["drafting_orgs_preview"] = d_orgs, len(d_orgs), d_orgs[:3]
        if evs := list(cleaned.get("events") or []):
            cleaned["events_count"] = len(evs)
        out.append(_slim_public_item(cleaned))
    out.sort(key=_sort_date_key, reverse=True)
    return out


def _build_frontpage_payload(
    *, editorial: dict[str, Any], public_special: list[dict[str, Any]], public_weekly: list[dict[str, Any]],
    public_monthly: list[dict[str, Any]], theses: list[dict[str, Any]], standards_summary: dict[str, Any],
    deadlines: list[dict[str, Any]], video_items: list[dict[str, Any]], public_items: list[dict[str, Any]],
    framework: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cover_key = str(editorial.get("cover_key") or "").strip()
    cover_entry, cover_period = None, "special"
    if cover_key:
        for pool, p_name in ((public_special, "special"), (public_weekly, "weekly"), (public_monthly, "monthly")):
            if found := next((e for e in pool if e.get("key") == cover_key), None):
                cover_entry, cover_period = found, p_name
                break
    if cover_entry is None:
        if featured_sp := next((e for e in public_special if e.get("featured")), None):
            cover_entry, cover_period = featured_sp, "special"
        elif public_special:
            cover_entry, cover_period = public_special[0], "special"
        elif public_weekly:
            cover_entry, cover_period = public_weekly[0], "weekly"

    cover = None
    if cover_entry:
        fb_kicker = "深度专题 · 免费全文" if cover_period == "special" else "周期周报 · 本期免费试读"
        cover = {
            "period": cover_period, "key": str(cover_entry.get("key") or ""),
            "kicker": str(cover_entry.get("kicker") or fb_kicker),
            "headline": _cap_text(str(cover_entry.get("headline") or cover_entry.get("title") or ""), 64),
            "deck": _cap_text(str(cover_entry.get("deck") or cover_entry.get("summary") or ""), 150),
            "date_range": str(cover_entry.get("date_range") or ""),
            "reading_time_min": int(cover_entry.get("reading_time_min") or 0),
            "anchors": [str(a) for a in (cover_entry.get("anchors") or [])[:5]],
            "free_full": not bool(cover_entry.get("locked", False)),
        }

    fw_sum = (framework or {}).get("summary") if isinstance(framework, dict) and isinstance((framework or {}).get("summary"), dict) else {}
    matrix_cnt = int(fw_sum.get("matrix_tracks_count") or len((framework or {}).get("cross_matrix") or []) or 9)
    ship_cnt, deal_cnt = int(fw_sum.get("shipments_count") or 0), int(fw_sum.get("funding_deals_count") or 0)
    agi_cnt, pol_cnt = int(fw_sum.get("agi_milestones_count") or 0), int(fw_sum.get("policy_decodings_count") or 0)
    std_total = int((standards_summary or {}).get("total") or 0)

    pillars = [
        {"id": "tech", "chain_id": "agi_to_ceiling", "code": "01", "name": "前沿技术", "support_formula": "模型边界 · 路线辩题 · 访谈", "essence": "跟进大模型能力边界、12 条核心路线分歧正反实证与一线研究者深度访谈视频。", "headline_metric": f"{agi_cnt} 项进展 · {len(theses or [])} 条辩题" if agi_cnt > 0 else "前沿技术与访谈", "target_view": "tech", "target_sub": "agi"},
        {"id": "industry", "chain_id": "market_to_reality", "code": "02", "name": "产业与资本", "support_formula": "方向判断 · 厂商进展 · 资本", "essence": "评估细分方向落地进度，核实重点厂商实际交付与客户复购，梳理一二级投融资与并购动向。", "headline_metric": f"{ship_cnt} 家厂商 · {deal_cnt} 笔融资" if (ship_cnt > 0 and deal_cnt > 0) else f"{matrix_cnt} 个方向判断", "target_view": "industry", "target_sub": "matrix"},
        {"id": "policy", "chain_id": "policy_to_market", "code": "03", "name": "政策法规", "support_formula": "部委规划 · 海外法规 · 动态", "essence": "拆解部委联合发文意图与财政支持导向，持续跟进欧盟及国际 AI/机械法规生效节点。", "headline_metric": f"{pol_cnt} 项政策解读" if pol_cnt > 0 else "政策与法规动态", "target_view": "policy", "target_sub": "lens"},
        {"id": "standards", "chain_id": "standard_to_policy", "code": "04", "name": "标准体系", "support_formula": "标委会 · 189 项标准 · 合规", "essence": "合并标委会动态与全部国标/行标检索，支持起草单位反查、50 子门类分布、合规自检与公示提醒。", "headline_metric": f"{std_total} 项标准免费开放" if std_total > 0 else "50 子门类与合规自检", "target_view": "standards", "target_sub": "atlas"},
    ]

    wanted_vid = str(editorial.get("featured_video_id") or "").strip()
    fv_raw = (
        (next((v for v in video_items if v.get("video_id") == wanted_vid), None) if wanted_vid else None)
        or next((v for v in video_items if v.get("video_category") == "interview"), None)
        or (video_items[0] if video_items else None)
    )
    featured_video = (
        {
            "id": fv_raw.get("id") or fv_raw.get("video_id"), "video_id": fv_raw.get("video_id"),
            "title": _cap_text(str(fv_raw.get("title") or ""), 96),
            "org": str(fv_raw.get("org") or fv_raw.get("source_name") or ""),
            "status": str(fv_raw.get("status") or "大佬访谈"), "effective_date": _sort_date_key(fv_raw),
            "summary": _cap_text(str(fv_raw.get("summary") or ""), 140),
            "takeaway": _cap_text(str(editorial.get("featured_video_takeaway") or ""), 120),
            "url": str(fv_raw.get("url") or ""), "tracks": list(fv_raw.get("tracks") or ["tech"]),
        }
        if fv_raw else None
    )

    raw_notes = editorial.get("editor_notes") if isinstance(editorial.get("editor_notes"), dict) else {}
    known_keys = {str(k) for it in public_items for k in (it.get("project_key"), it.get("id")) if k}
    editor_notes = {
        ks: _cap_text(vs, 110)
        for k, v in raw_notes.items()
        if (ks := str(k).strip()) and (vs := str(v or "").strip()) and (not known_keys or ks in known_keys)
    }
    return {"cover": cover, "pillars": pillars, "dossiers": [], "deadlines": deadlines[:3], "featured_video": featured_video, "editor_notes": editor_notes}


def _to_rfc3339(raw_ts: str | None, fallback_ts: str) -> str:
    s = str(raw_ts or "").strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})$", s):
        return s
    if m := _YMD_SORT_RE.match(s):
        return f"{m.group(1)}-{m.group(2).zfill(2)}-{m.group(3).zfill(2)}T08:00:00+08:00"
    return fallback_ts if re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})$", fallback_ts) else now_iso()


def _collect_open_deadlines(public_items: list[dict[str, Any]], ref_ts: str) -> list[dict[str, Any]]:
    ref_dt = parse_ref_datetime(ref_ts)
    deadlines: list[dict[str, Any]] = []
    for it in public_items:
        dl_str, days_left = extract_deadline_info(it, ref_dt)
        if days_left is None:
            continue
        deadlines.append({
            "id": str(it.get("id") or it.get("project_key") or ""),
            "code": str(it.get("std_code") or it.get("plan_code") or it.get("level") or "标准"),
            "title": str(it.get("title") or ""), "status": str(it.get("status") or ""),
            "org": str(it.get("org") or ""), "deadline": dl_str, "days_left": days_left,
            "drafting_orgs_count": int(it.get("drafting_orgs_count") or 0), "url": str(it.get("url") or ""),
        })
    deadlines.sort(key=lambda x: (x["days_left"], x["deadline"], x["title"]))
    return deadlines


def build_llms_txt_content(
    *, generated_at: str, public_items: list[dict[str, Any]], taxonomy: dict[str, Any], theses: list[dict[str, Any]],
    public_special: list[dict[str, Any]], public_weekly: list[dict[str, Any]], framework: dict[str, Any] | None = None,
    base_url: str = "https://robotics.elizen.me",
) -> str:
    base = base_url.rstrip("/")
    fw = framework if (isinstance(framework, dict) and framework.get("chains")) else build_framework_payload(public_items, generated_at=generated_at)
    fw_sum, tax_sum = fw.get("summary") or {}, (taxonomy or {}).get("summary") or {}
    deadlines = _collect_open_deadlines(public_items, generated_at)
    lines = [
        "# 具身纪要 (robotics.elizen.me)", "",
        f"> 面向具身智能与人形机器人领域的行业观察、厂商核实、政策法规与标准体系平台（{base}/）。围绕四大领域——**前沿技术**（大模型边界、核心路线辩题与访谈视频）、**产业与资本**（方向判断、厂商进展与资本动向）、**政策法规**（部委规划与海外监管生效节点）、**标准体系**（标委会与 189 项国家/行业标准全库免费开放）——持续更新。", "",
        f"更新日期：{generated_at[:10]} | 公开动态：{len(public_items)} 条 | 细分方向评估：{fw_sum.get('matrix_tracks_count', 0)} 项 | 厂商进展台账：{fw_sum.get('shipments_count', 0)} 家 | 重点融资样本：{fw_sum.get('funding_deals_count', 0)} 笔 | 路线辩题：{len(theses)} 项 | 标准体系映射：{tax_sum.get('mapped_standards_count', 0)} 项（正在公示 {len(deadlines)} 项）", "",
        "## 数据接口与订阅说明", "",
        "- **订阅专享 REST API 与 MCP**：全部 `/api/v1/*` 接口及深度研报往期全文（含除封面专题外的深度专题、全部周报与月报）均需订阅凭证（`Authorization: Bearer rbt_live_...`）访问。",
        f"- [OpenAPI 3.1 接口规范 (openapi.json)]({base}/openapi.json): `/api/v1/*` 订阅接口契约。",
        f"- [Atom 1.0 订阅源 (feed.xml)]({base}/feed.xml): 核心动态与精选公开专题更新。", "",
        "## 四大领域", "",
    ]
    for ch in fw.get("chains") or []:
        lines.append(f"- [{ch.get('kicker')}: {ch.get('title')}]({base}/?view=industry&sub=matrix): {_cap_text(str(ch.get('essence_rule') or ''), 140)}（`{ch.get('id') or ''}`）")
    lines.extend(["", "## 精选公开专题", ""])
    free_sp = [sp for sp in public_special if not sp.get("locked")][:1]
    if free_sp:
        rep = free_sp[0]
        key = str(rep.get("key") or "")
        lines.append(f"- [{rep.get('headline') or rep.get('title') or key}]({base}/?view=reports&tab=special&key={key}): {_cap_text(str(rep.get('deck') or rep.get('summary') or ''), 140)}")
    else:
        lines.append(f"- [深度研报专栏]({base}/?view=reports): 1 篇封面专题免费全文，其余专题、周报与月报均需订阅阅读。")
    lines.extend(["", "## 长期关键分歧与正反实证 (Core Route Questions)", ""])
    for t in theses[:12]:
        tid = str(t.get("id") or t.get("slug") or "")
        lines.append(f"- [{t.get('title') or ''}]({base}/?view=reports&tab=theses&thesis={tid}): [{t.get('category') or ''}] {_cap_text(str(t.get('verdict') or ''), 130)}")
    lines.extend(["", "## 政策与标准解读及近期公示窗口 (Policy & Open Deadlines)", ""])
    for pol in (fw.get("policy_via_standards") or [])[:4]:
        lines.append(f"- [政策解读 · {pol.get('policy_intent_title')}]({base}/?view=standards&sub=policy-lens): {_cap_text(str(pol.get('underlying_policy_goal') or ''), 130)}")
    for d in deadlines[:8]:
        link = safe_url(d.get("url")) or f"{base}/?view=standards&sub=deadlines"
        lines.append(f"- [{d['title']}]({link}): 截止 {d['deadline']}（剩 {d['days_left']} 天） · `{d['code']}` · {d['status']} · {d['org']}")
    lines.extend([
        "", "## 本地 MCP Server 接入 (Model Context Protocol)", "",
        "- 启动命令：`python3 tracker.py mcp`（纯 Python 3 标准库 stdio JSON-RPC 2.0，零第三方依赖）",
        "- 内置 10 项工具：`radar_framework_diagnose`、`radar_market_ledger`、`radar_search`、`radar_theses`、`radar_latest_digest`、`radar_deadlines`、`radar_standard_detail`、`radar_compliance_check`、`radar_taxonomy_matrix`、`radar_coalition_org`",
        "- 内置 4 项资源：`radar://framework/4d-essence`、`radar://llms/overview`、`radar://theses/all`、`radar://taxonomy/2026-guidelines`", "",
    ])
    return "\n".join(lines)


def build_llms_full_txt_content(
    *, generated_at: str, public_items: list[dict[str, Any]], taxonomy: dict[str, Any], theses: list[dict[str, Any]],
    public_special: list[dict[str, Any]], public_weekly: list[dict[str, Any]], framework: dict[str, Any] | None = None,
    base_url: str = "https://robotics.elizen.me",
) -> str:
    base = base_url.rstrip("/")
    fw = framework if (isinstance(framework, dict) and framework.get("chains")) else build_framework_payload(public_items, generated_at=generated_at)
    ledgers = fw.get("market_ledgers") or {}
    shipments = ledgers.get("shipments") or []
    funding = ledgers.get("funding") if isinstance(ledgers.get("funding"), dict) else {}
    agi_list = ledgers.get("agi_spillover") or []
    tax_sum = (taxonomy or {}).get("summary") or {}
    deadlines = _collect_open_deadlines(public_items, generated_at)
    esc = lambda v: str(v or "").replace("|", "｜")

    lines = [
        "# 具身纪要 · 公开知识库 (llms-full.txt)", "",
        f"- **站点地址**：{base}/", f"- **更新日期**：{generated_at[:10]}",
        f"- **核心判断**：{fw.get('thesis_statement') or ''}",
        "- **订阅权益**：订阅后可阅读全部深度专题、周期周报、月度复盘完整正文，并开通 `/api/v1/*` 数据接口与 MCP 工具。", "",
        "## 一、产业与资本：四个分析维度与细分方向评估表", "",
    ]
    for ch in fw.get("chains") or []:
        lines.extend([
            f"### 1.{ch.get('order', 1)} {ch.get('kicker')} — {ch.get('title')}（`{ch.get('id')}`）",
            f"- **常见现象**：{ch.get('phenomenon')}",
            f"- **关键变量**：{'；'.join(str(x) for x in (ch.get('support_variables') or []))}",
            f"- **判断标准**：**{ch.get('essence_rule')}**",
            f"- **核验问题**：{' / '.join(str(x) for x in (ch.get('falsification_questions') or []))}", "",
        ])
    if fw.get("cross_matrix"):
        lines.extend(["### 细分方向落地进度评估表（开始落地 / 卡在工程关 / 路线在变 / 宣传过热）", "", "| 细分方向 | 当前状态 | AI 与大模型 | 技术与量产 | 出货与融资 | 政策与标准 | 结论与行动建议 |", "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |"])
        for r in fw["cross_matrix"]:
            fc = lambda k: esc(f"{r[k].get('level', '')}：{r[k].get('detail', '')}")
            lines.append(f"| **{r.get('track_name')}** | **{r.get('diagnosis')}** | {fc('agi_signal')} | {fc('tech_industry_signal')} | {fc('market_signal')} | {fc('policy_standard_signal')} | {esc(r.get('essence_verdict'))}（建议：{esc(r.get('action_implication'))}） |")
        lines.append("")
    if fw.get("case_decodings"):
        lines.extend(["### 典型现象与产业原因拆解", ""])
        for c in fw["case_decodings"]:
            lines.extend([f"- **{c.get('title')}**（主维度：`{c.get('primary_chain')}`，{c.get('date', '')}）", f"  - 现象：{c.get('surface_phenomenon')}", f"  - 原因拆解：{c.get('structural_breakdown')}", f"  - 多方印证：{c.get('cross_check')}", f"  - 结论：**{c.get('essence_takeaway')}**"])
        lines.append("")
    lines.extend(["## 二、出货与融资台账：整机厂商核实交付、一二级资金流向与大模型能力边界", ""])
    if shipments:
        lines.extend(["### 2.1 企业公开宣传口径 vs 已核实交付台账", "", "| 企业 | 区域 | 代表产品/构型 | 企业公开宣传口径 | 已核实交付与在岗规模 | 商业阶段与回本周期 | 证据等级 |", "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |"])
        for s in shipments:
            lines.append(f"| **{esc(s.get('company'))}** | {s.get('region')} | {esc(s.get('flagship_product'))}（{esc(s.get('morphology'))}） | {esc(s.get('claimed_narrative'))} | **{esc(s.get('verified_delivery'))}** | {esc(s.get('commercial_stage'))}｜{esc(s.get('unit_economics'))} | {esc(s.get('evidence_tier'))} |")
        lines.append("")
    if funding.get("rotation_summary") or funding.get("deals"):
        lines.extend(["### 2.2 一二级市场资金流向与重点融资记录", ""])
        for r in funding.get("rotation_summary") or []:
            lines.append(f"- **{r.get('layer')}**（{r.get('trend')} · {r.get('share_hint')}）：{r.get('essence')}")
        if funding.get("deals"):
            lines.extend(["", "| 企业 | 区域 | 环节 | 轮次与金额 | 估值/规模 | 主要投资方 | 时间 | 备注 |", "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |"])
            for d in funding["deals"]:
                lines.append(f"| **{esc(d.get('entity'))}** | {d.get('region')} | {d.get('layer')} | {esc(d.get('round_and_amount'))} | {esc(d.get('valuation_or_scale'))} | {esc(d.get('key_backers'))} | {d.get('date')} | {esc(d.get('essence_note'))} |")
        lines.append("")
    if agi_list:
        lines.extend(["### 2.3 AI 与大模型关键进展及物理能力边界", "", "| 重要进展 | 机构 | 日期 | 解决的问题 | 可替代的旧方案 | 仍需真机攻关的硬门槛 |", "| :--- | :--- | :--- | :--- | :--- | :--- |"])
        for a in agi_list:
            lines.append(f"| **{esc(a.get('milestone'))}** | {a.get('org')} | {a.get('date')} | {esc(a.get('capability_leap'))} | {esc(a.get('absorbed_stack'))} | **{esc(a.get('remaining_moat'))}** |")
        lines.append("")
    lines.extend(["## 三、政策与标准：政策支持方向解读、50 子门类矩阵与近期公示窗口", ""])
    if fw.get("policy_via_standards"):
        lines.extend(["### 3.1 从标准推进与起草结构看国家产业政策支持重点", ""])
        for pol in fw["policy_via_standards"]:
            codes_str = "、".join(f"`{c}`" for c in (pol.get("linked_standard_codes") or []))
            lines.extend([f"- **{pol.get('policy_intent_title')}**（关联标准：{codes_str or '—'}）", f"  - 表面标准动作：{pol.get('surface_standard_signal')}", f"  - 底层政策意图：{pol.get('underlying_policy_goal')}", f"  - 受益方与壁垒：{pol.get('beneficiaries_and_barriers')}"])
        lines.append("")
    lines.extend([
        f"### 3.2 国家人形机器人产业标准体系（2026版）6 大板块与 50 子门类全景矩阵（{(taxonomy or {}).get('guideline_ref') or GUIDELINE_REF}）", "",
        f"总计 6 大板块、50 个二级子门类；当前已映射标准 **{tax_sum.get('mapped_standards_count', 0)}** 项，已覆盖 **{tax_sum.get('covered_subcategories', 0)}** 个子门类，标准空白区（立项机会）**{tax_sum.get('whitespace_subcategories', 0)}** 个，强制性标准红线 **{tax_sum.get('mandatory_count', 0)}** 项。", "",
        "| 子门类代码 | 一级板块 | 子门类名称 | 收录数 | 强标数 | 状态标识 | 代表标准示例 |", "| :--- | :--- | :--- | :---: | :---: | :--- | :--- |",
    ])
    for p in (taxonomy or {}).get("pillars") or []:
        p_label = f"{p.get('code')} {p.get('name')}"
        for sub in p.get("subcategories") or []:
            samples = sub.get("sample_standards") or []
            sample_txt = esc(f"{samples[0].get('code') or ''} {samples[0].get('title') or ''}".strip() if samples else "—")
            flag = "**空白区（立项机会）**" if sub.get("is_whitespace") else ("**含强标红线**" if int(sub.get("mandatory_count") or 0) > 0 else "已覆盖")
            lines.append(f"| `{sub.get('code')}` | {p_label} | **{sub.get('name')}** | {sub.get('count', 0)} | {sub.get('mandatory_count', 0)} | {flag} | {sample_txt} |")
    lines.extend(["", "## 二、正在公示与报批截止倒计时清单", ""])
    if deadlines:
        lines.extend(["| 截止日期 | 剩余天数 | 编号/层级 | 当前阶段 | 标准名称 | 归口机构 |", "| :--- | :---: | :--- | :--- | :--- | :--- |"])
        for d in deadlines:
            u = safe_url(d.get("url"))
            ttl = f"[{d['title']}]({u})" if u else d["title"]
            lines.append(f"| **{d['deadline']}** | 剩 {d['days_left']} 天 | `{d['code']}` | {d['status']} | {esc(ttl)} | {esc(d.get('org') or '—')} |")
    else:
        lines.append("当前暂无处于未截止公示期的标准条目。")
    lines.extend(["", "## 三、长期技术路线与商业化核心辩题（正反实证台账）", ""])
    for idx, t in enumerate(theses, start=1):
        lines.extend([
            f"### 3.{idx} [{t.get('category', '路线分歧')}] {t.get('title', '')}", "",
            f"- **辩题 ID**：`{t.get('id') or t.get('slug')}` | **置信度**：{t.get('confidence', '中等')} | **更新日期**：{t.get('updated_at', '')}",
            f"- **核心真问题**：{t.get('core_question', '')}", f"- **阶段性判断**：{t.get('verdict', '')}",
        ])
        for ev_key, ev_hdr in (("pro_evidence", "- **支持实证**："), ("counter_evidence", "- **反方与边界实证**：")):
            if evs := (t.get(ev_key) or []):
                lines.append(ev_hdr)
                for ev in evs:
                    src, u = ev.get("source") or "一手来源", safe_url(ev.get("url"))
                    lines.append(f"  - {ev.get('claim', '')}（{f'[{src}]({u})' if u else src}，{ev.get('date', '')}）")
        if rel_stds := (t.get("related_standards") or []):
            lines.append(f"- **关联标准**：{'；'.join(str(x) for x in rel_stds)}")
        if watch := (t.get("watch_metrics") or []):
            lines.append(f"- **2027 观察指标**：{'；'.join(str(x) for x in watch)}")
        lines.append("")
    lines.extend(["## 四、代表性核心标准台账（公开全库）", "", "| 日期 | 编号/计划号 | 阶段 | 标准名称 | 归口机构 | 主要起草单位 |", "| :--- | :--- | :--- | :--- | :--- | :--- |"])
    for it in [x for x in public_items if is_tracked_standard(x) and x.get("relevance") == "core"][:40]:
        dt = _sort_date_key(it) or "—"
        code = esc(it.get("std_code") or it.get("plan_code") or it.get("level") or "标准")
        u, ttl = safe_url(it.get("url")), esc(it.get("title"))
        full_orgs = [str(x) for x in (it.get("drafting_orgs") or it.get("drafting_orgs_preview") or []) if str(x).strip()]
        cnt = int(it.get("drafting_orgs_count") or len(full_orgs))
        if full_orgs:
            shown = full_orgs[:6]
            preview_cell = esc("、".join(shown) + (f" 等共 {cnt} 家" if cnt > len(shown) else f"（共 {cnt} 家）"))
        else:
            preview_cell = f"共 {cnt} 家" if cnt > 0 else "—"
        lines.append(f"| {dt} | `{code}` | {esc(it.get('status') or '—')} | {f'[{ttl}]({u})' if u else ttl} | {esc(it.get('org') or '—')} | {preview_cell} |")
    lines.extend(["", "## 五、免费公开深度专题与本周试读周报摘要", ""])
    featured_sp = [sp for sp in public_special if not sp.get("locked") and sp.get("featured")]
    chosen_sp = featured_sp[:1] if featured_sp else [sp for sp in public_special if not sp.get("locked")][:1]
    unlocked = [("special", sp) for sp in chosen_sp] + [("weekly", wk) for wk in public_weekly[:1] if not wk.get("locked")]
    for period, rep in unlocked:
        key = str(rep.get("key") or "")
        headline = str(rep.get("headline") or rep.get("title") or key)
        lines.extend([f"### [{period.upper()}] {headline}（`{key}`）", "", f"- **永久阅读链接**：{base}/?view=reports&tab={period}&key={key}"])
        if rep.get("date_range"):
            lines.append(f"- **覆盖周期**：{rep['date_range']}")
        if deck := str(rep.get("deck") or rep.get("summary") or ""):
            lines.append(f"- **核心导读**：{deck}")
        if md_body := sanitize_editorial_markdown(str(rep.get("markdown") or "")):
            lines.extend(["", _cap_text(md_body, 4800)])
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def build_atom_feed_xml(
    *, generated_at: str, public_items: list[dict[str, Any]], public_special: list[dict[str, Any]],
    public_weekly: list[dict[str, Any]], base_url: str = "https://robotics.elizen.me",
) -> str:
    base = base_url.rstrip("/")
    feed_updated = _to_rfc3339(generated_at, now_iso())
    feed = ET.Element("feed", {"xmlns": "http://www.w3.org/2005/Atom", "xml:lang": "zh-CN"})
    ET.SubElement(feed, "title").text = "具身纪要 · robotics.elizen.me"
    ET.SubElement(feed, "subtitle").text = "前沿技术 · 产业与资本 · 政策法规 · 标准体系 · 深度研报"
    ET.SubElement(feed, "id").text = f"{base}/"
    ET.SubElement(feed, "link", {"href": f"{base}/", "rel": "alternate", "type": "text/html"})
    ET.SubElement(feed, "link", {"href": f"{base}/feed.xml", "rel": "self", "type": "application/atom+xml"})
    ET.SubElement(feed, "updated").text = feed_updated
    author = ET.SubElement(feed, "author")
    ET.SubElement(author, "name").text = "具身纪要"
    ET.SubElement(author, "uri").text = f"{base}/"

    for period, pool in (("special", public_special), ("weekly", public_weekly)):
        for rep in pool:
            if rep.get("locked") or not (key := str(rep.get("key") or "").strip()):
                continue
            entry = ET.SubElement(feed, "entry")
            ET.SubElement(entry, "id").text = f"urn:robotics-elizen-me:report:{period}:{key}"
            ET.SubElement(entry, "title").text = str(rep.get("headline") or rep.get("title") or key)
            ET.SubElement(entry, "link", {"href": f"{base}/?view=reports&tab={period}&key={key}", "rel": "alternate", "type": "text/html"})
            dr = str(rep.get("date_range") or "")
            ET.SubElement(entry, "updated").text = _to_rfc3339(dr.split("~")[-1].strip() if "~" in dr else dr, feed_updated)
            ET.SubElement(entry, "category", {"term": f"report:{period}"})
            sum_txt = str(rep.get("deck") or rep.get("summary") or _extract_preview_markdown(str(rep.get("markdown") or ""), max_paragraphs=1) or "")
            ET.SubElement(entry, "summary", {"type": "text"}).text = _cap_text(sum_txt, 360)

    for it in [x for x in public_items if x.get("relevance") == "core"][:25]:
        if not (raw_title := str(it.get("title") or "").strip()):
            continue
        iid = str(it.get("id") or it.get("project_key") or "").strip()
        ext_url = safe_url(it.get("url")) or f"{base}/?item={iid}"
        code = str(it.get("std_code") or it.get("plan_code") or "").strip()
        entry = ET.SubElement(feed, "entry")
        ET.SubElement(entry, "id").text = f"urn:robotics-elizen-me:item:{iid or hashlib.sha1(ext_url.encode('utf-8')).hexdigest()[:16]}"
        ET.SubElement(entry, "title").text = f"[{code}] {raw_title}" if code and code not in raw_title else raw_title
        ET.SubElement(entry, "link", {"href": ext_url, "rel": "alternate"})
        ET.SubElement(entry, "updated").text = _to_rfc3339(str(it.get("published_at") or _sort_date_key(it) or ""), feed_updated)
        ET.SubElement(entry, "category", {"term": str(it.get("track") or "standard")})
        meta_prefix = " · ".join(x for x in (str(it.get("org") or it.get("source_name") or ""), str(it.get("status") or "")) if x)
        body_sum = str(it.get("summary") or "")
        ET.SubElement(entry, "summary", {"type": "text"}).text = _cap_text(f"{meta_prefix} — {body_sum}" if (meta_prefix and body_sum) else (body_sum or meta_prefix), 320)

    ET.indent(feed, space="  ")
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(feed, encoding="unicode") + "\n"


def build_openapi_spec(*, base_url: str = "https://robotics.elizen.me") -> dict[str, Any]:
    base = base_url.rstrip("/")
    json_ok = lambda desc: {"description": desc, "content": {"application/json": {"schema": {"type": "object"}}}}
    qparam = lambda name, schema, desc="": {"name": name, "in": "query", "required": False, "schema": schema, **({"description": desc} if desc else {})}
    get_op = lambda op_id, summary, ok_desc, params=None, pro=False: {
        "get": {
            "operationId": op_id, "summary": summary,
            **({"parameters": params} if params else {}),
            **({"security": [{"ProBearerAuth": []}]} if pro else {}),
            "responses": {"200": json_ok(ok_desc), **({"401": {"description": "未提供有效 Pro 订阅凭证"}} if pro else {})},
        }
    }
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "具身纪要 API (robotics.elizen.me)", "version": "2.0.0",
            "summary": "订阅专享 REST API：动态概览、产业与资本台账、标准体系全库、50子门类矩阵与产品合规自检接口",
            "description": "全部 /api/v1/* 接口均需订阅凭证（Authorization: Bearer rbt_live_... 或订阅会话 Cookie）鉴权访问；涵盖前沿技术辩题、产业与资本核实台账、标准体系全库、50 子门类矩阵、合规自检与深度研报全文。",
        },
        "security": [{"ProBearerAuth": []}],
        "servers": [{"url": base, "description": "Cloudflare Edge Production API"}, {"url": "http://127.0.0.1:8765", "description": "Local Stdlib Radar Server"}],
        "components": {"securitySchemes": {"ProBearerAuth": {"type": "http", "scheme": "bearer", "bearerFormat": "rbt_live_<hex>", "description": "Pro / Team 订阅访问令牌（Authorization: Bearer rbt_live_...）"}}},
        "paths": {
            "/api/v1/pulse": get_op("getRadarPulse", "获取雷达实时脉搏、五赛道计数、封面专题与紧急公示倒计时", "实时脉搏快照 JSON"),
            "/api/v1/deadlines": get_op("listOpenDeadlines", "查询当前处于立项公示、征求意见或报批公示期的标准倒计时", "按剩余天数升序排列的公示清单", [qparam("max_days", {"type": "integer", "minimum": 0, "default": 90}, "最大剩余天数过滤")]),
            "/api/v1/theses": get_op("listDebateTheses", "查询长期技术与商业路线分歧及正反实证台账", "核心路线分歧数组", [qparam("lens", {"type": "string", "enum": ["agi", "tech_industry", "market", "standard_policy"]}, "按四个分析维度筛选"), qparam("category", {"type": "string"}, "按类别筛选"), qparam("q", {"type": "string"}, "关键词模糊检索")]),
            "/api/v1/framework": get_op("getIndustryJudgmentFramework", "查询四个分析维度、细分方向落地进度评估、现象拆解案例与政策标准解读", "行业判断与细分方向评估结果", [qparam("diagnosis", {"type": "string", "enum": list(VALID_DIAGNOSIS_CODES)}, "按状态筛选"), qparam("chain", {"type": "string", "enum": list(VALID_CHAIN_IDS)}, "按分析维度筛选"), qparam("q", {"type": "string"}, "关键词检索")]),
            "/api/v1/market": get_op("getMarketRealityLedgers", "查询整机厂商出货核实台账、一二级市场资金流向与大模型能力边界", "出货核实台账、投融资记录与大模型进展数据", [qparam("section", {"type": "string", "enum": ["all", "shipments", "funding", "agi"], "default": "all"}, "台账分区筛选"), qparam("q", {"type": "string"}, "按企业、产品、投资方或模型关键词检索")]),
            "/api/v1/standards": get_op("getPublicStandardsLibrary", "免费查询完整公开标准库、全部起草单位名单、历次状态变更节点与参与单位排行", "完整公开标准库与参与单位统计", [qparam("stage", {"type": "string"}, "按生命周期阶段筛选"), qparam("org", {"type": "string"}, "按起草单位或归口标委会名称反查"), qparam("q", {"type": "string"}, "按标准号、计划号或标题关键词检索")]),
            "/api/leads/subscribe": {"post": {"operationId": "subscribeWeeklyBriefing", "summary": "免费登记邮箱订阅每周重点动态汇总", "responses": {"200": json_ok("订阅登记成功"), "400": {"description": "邮箱格式无效"}}}},
            "/api/v1/taxonomy": get_op("getStandardTaxonomy", "查询《国家人形机器人产业标准体系建设指南（2026版）》6大板块与50子门类矩阵", "50子门类标准覆盖与空白立项机会分布", [qparam("pillar", {"type": "string", "enum": ["A", "B", "C", "D", "E", "F"]}, "可选过滤单个一级板块（A..F）")]),
            "/api/v1/compliance": get_op("evaluateProductCompliance", "按本体构型、目标市场与关键子系统生成产品合规清单与 Markdown 底稿", "匹配合规条款、强标红线计数、紧急公示窗口与 Markdown 审计底稿", [qparam("morphology", {"type": "string", "enum": [m["id"] for m in COMPLIANCE_MORPHOLOGIES], "default": "biped_humanoid"}), qparam("market", {"type": "string", "enum": [m["id"] for m in COMPLIANCE_MARKETS], "default": "cn"}), qparam("subsystems", {"type": "string"}, "逗号分隔的子系统 ID（" + ", ".join(s["id"] for s in COMPLIANCE_SUBSYSTEMS) + "）")]),
            "/api/v1/pro/standards": get_op("getProStandardsAtlas", "获取完整起草单位阵营与多节点生命周期时间线（需 Pro 鉴权）", "完整 Pro 标准图谱数据", pro=True),
            "/api/v1/pro/digests": get_op("getProDigestsArchive", "获取全量月度深度复盘、专题与往期周报全文（需 Pro 鉴权）", "完整 Pro 研报档案数据", pro=True),
        },
    }


def write_ai_native_artifacts(
    root_dir: str | Path, *, generated_at: str, public_items: list[dict[str, Any]], taxonomy: dict[str, Any],
    theses: list[dict[str, Any]], public_special: list[dict[str, Any]], public_weekly: list[dict[str, Any]],
    framework: dict[str, Any] | None = None, base_url: str = "https://robotics.elizen.me",
) -> dict[str, Path]:
    root = Path(root_dir)
    root.mkdir(parents=True, exist_ok=True)
    paths = {"llms_txt": root / "llms.txt", "llms_full_txt": root / "llms-full.txt", "feed_xml": root / "feed.xml", "openapi_json": root / "openapi.json"}
    common = dict(generated_at=generated_at, public_items=public_items, taxonomy=taxonomy, theses=theses, public_special=public_special, public_weekly=public_weekly, framework=framework, base_url=base_url)
    _write_text_atomic(paths["llms_txt"], build_llms_txt_content(**common))
    _write_text_atomic(paths["llms_full_txt"], build_llms_full_txt_content(**common))
    _write_text_atomic(paths["feed_xml"], build_atom_feed_xml(generated_at=generated_at, public_items=public_items, public_special=public_special, public_weekly=public_weekly, base_url=base_url))
    _write_json_atomic(paths["openapi_json"], build_openapi_spec(base_url=base_url), compact=False)
    return paths


def export_all(
    storage: RadarStorage, output_dir: str | Path, *, generated_at: str | None = None,
    run_id: int | None = None, feedback_path: str | Path | None = None, library_dir: str | Path | None = None,
) -> dict[str, Path]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    ts = generated_at or now_iso()
    latest_run_id = run_id if run_id is not None else storage.get_latest_run_id()

    fb_engine = FeedbackEngine(feedback_path=feedback_path)
    fb_profile = fb_engine.compute_profile(generated_at=ts)
    projects = [enrich_item_presentation(it) for it in apply_feedback_to_items(storage.list_projects(), fb_profile, fb_engine.votes)]
    sources = storage.list_sources(enabled_only=True) or storage.list_sources(enabled_only=False)
    raw_new = storage.list_projects(only_new_run_id=latest_run_id) if latest_run_id is not None else []
    new_items = [enrich_item_presentation(it) for it in apply_feedback_to_items(raw_new, fb_profile, fb_engine.votes)]
    status_changes = storage.get_status_changes(run_id=latest_run_id)
    stats = storage.get_stats()

    digests_grouped = list_digests(library_dir=library_dir)
    theses_doc = load_theses(library_dir=library_dir)
    theses_list = list(theses_doc.get("theses") or [])

    taxonomy_payload = build_taxonomy_payload(projects, ts, public_safe=True)
    pub_safe_items = _redact_items_for_public_artifacts(projects)
    analytics_local = _build_standards_analytics(pub_safe_items, ts)
    hourly_pulse = storage.build_hourly_pulse(projects=projects, ref_ts=ts, open_deadlines_count=len(analytics_local["deadlines"]))
    framework_payload = build_framework_payload(pub_safe_items, library_dir=library_dir, generated_at=ts)

    source_fields = ("id", "name", "track", "adapter", "url", "homepage", "status", "http_status", "latency_ms", "fetched_count", "kept_count", "new_count", "consecutive_failures", "last_checked", "last_success", "error")
    payloads: dict[str, tuple[Path, dict[str, Any]]] = {
        "meta": (out / "meta.json", {
            "generated_at": ts, "run_id": latest_run_id, "total_items": stats["total_items"], "total_projects": stats["total_projects"],
            "new_items_count": len(new_items), "status_changes_count": len(status_changes),
            "healthy_sources": stats["healthy_sources"], "degraded_sources": stats["degraded_sources"], "error_sources": stats["error_sources"],
            "tracks": stats["tracks"], "feedback_summary": fb_engine.summarize_for_meta(fb_profile),
            "digests_count": {"weekly": len(digests_grouped["weekly"]), "monthly": len(digests_grouped["monthly"]), "special": len(digests_grouped.get("special") or [])},
            "hourly_pulse": hourly_pulse,
        }),
        "radar": (out / "radar.json", {"generated_at": ts, "items": projects}),
        "standards": (out / "standards.json", {
            "generated_at": ts, "total": len(analytics_local["standards"]), "stage_counts": analytics_local["stage_counts"],
            "open_deadlines_count": len(analytics_local["deadlines"]), "level_breakdown": analytics_local["level_breakdown"],
            "deadlines": analytics_local["deadlines"], "top_orgs": analytics_local["top_orgs"],
            "top_committees": analytics_local["top_committees"], "items": analytics_local["standards"],
        }),
        "sources": (out / "sources.json", {"generated_at": ts, "sources": [{k: s[k] for k in source_fields} for s in sources]}),
        "changes": (out / "changes.json", {"generated_at": ts, "new_items": new_items, "status_changes": status_changes}),
        "feedback_profile": (out / "feedback_profile.json", fb_profile),
        "digests": (out / "digests.json", {"generated_at": ts, "weekly": digests_grouped["weekly"], "monthly": digests_grouped["monthly"], "special": digests_grouped.get("special") or [], "theses": theses_list}),
        "theses": (out / "theses.json", {"version": int(theses_doc.get("version") or 1), "generated_at": ts, "updated_at": str(theses_doc.get("updated_at") or ts[:10]), "count": len(theses_list), "theses": theses_list}),
        "taxonomy": (out / "taxonomy.json", taxonomy_payload),
        "framework": (out / "framework.json", framework_payload),
    }
    paths: dict[str, Path] = {}
    for key, (fp, data) in payloads.items():
        _write_json_atomic(fp, data)
        paths[key] = fp

    ed_cfg = _load_editorial_config(site_dir=out.parent)
    if ed_cfg:
        ed_out = out / "editorial.json"
        _write_json_atomic(ed_out, ed_cfg)
        paths["editorial"] = ed_out

    if out.name == "data" and (out.parent / "index.html").is_file():
        ed_cover_key = str(ed_cfg.get("cover_key") or "").strip() if ed_cfg else ""
        raw_sp = [e for e in (digests_grouped.get("special") or []) if isinstance(e, dict)]
        free_sp_idx = _pick_single_free_special_index(raw_sp, ed_cover_key)
        pub_sp = [_sanitize_digest_for_public_artifact(e, full_text=(idx == free_sp_idx)) for idx, e in enumerate(raw_sp)]
        pub_wk = [_sanitize_digest_for_public_artifact(e, full_text=False) for e in digests_grouped["weekly"] if isinstance(e, dict)]
        paths.update(write_ai_native_artifacts(out.parent, generated_at=ts, public_items=pub_safe_items, taxonomy=taxonomy_payload, theses=theses_list, public_special=pub_sp, public_weekly=pub_wk, framework=framework_payload))
    return paths


def export_public_site(
    site_dir: str | Path, out_dir: str | Path, *, pro_dir: str | Path | None = None, editorial_path: str | Path | None = None,
) -> dict[str, Path]:
    src_site, dst_site = Path(site_dir), Path(out_dir)
    src_data = src_site / "data"
    if not (src_site / "index.html").is_file():
        raise FileNotFoundError(f"未找到前端入口文件: {src_site / 'index.html'}")
    if dst_site.exists():
        shutil.rmtree(dst_site)
    dst_site.mkdir(parents=True, exist_ok=True)
    if (src_site / "assets").is_dir():
        shutil.copytree(src_site / "assets", dst_site / "assets")

    index_html = (src_site / "index.html").read_text(encoding="utf-8")
    js_hash = css_hash = fonts_css_hash = ""
    if (app_js_file := dst_site / "assets/app.js").is_file():
        js_min = _minify_js(app_js_file.read_text(encoding="utf-8"))
        app_js_file.write_text(js_min, encoding="utf-8")
        js_hash = hashlib.sha256(js_min.encode("utf-8")).hexdigest()[:10]
        index_html = index_html.replace("./assets/app.js", f"./assets/app.js?v={js_hash}")
    if (app_css_file := dst_site / "assets/app.css").is_file():
        css_min = _minify_css(app_css_file.read_text(encoding="utf-8"))
        css_hash = hashlib.sha256(css_min.encode("utf-8")).hexdigest()[:10]
        app_css_file.write_text(css_min, encoding="utf-8")
        link_tag = '<link rel="stylesheet" href="./assets/app.css" />'
        index_html = index_html.replace(link_tag, f'<style id="radar-inline-css">{css_min}</style>') if link_tag in index_html else index_html.replace("./assets/app.css", f"./assets/app.css?v={css_hash}")
    if (fonts_css_file := dst_site / "assets/fonts.css").is_file():
        fonts_css_hash = hashlib.sha256(fonts_css_file.read_bytes()).hexdigest()[:10]
        index_html = index_html.replace("./assets/fonts.css", f"./assets/fonts.css?v={fonts_css_hash}")
    if js_hash and 'rel="modulepreload"' not in index_html:
        index_html = index_html.replace("</head>", f'  <link rel="modulepreload" href="./assets/app.js?v={js_hash}" />\n</head>')
    (dst_site / "index.html").write_text(_minify_html(index_html), encoding="utf-8")

    if (sw_src := src_site / "sw.js").is_file():
        precache_urls = ["/"] + ([f"/assets/app.js?v={js_hash}"] if js_hash else [])
        if (fonts_dir := dst_site / "assets/fonts").is_dir():
            precache_urls.extend(f"/assets/fonts/{fp.name}" for fp in sorted(fonts_dir.glob("*.woff2")))
        sw_ver = hashlib.sha256(f"{js_hash}:{css_hash}:{fonts_css_hash}:{len(precache_urls)}".encode("utf-8")).hexdigest()[:10]
        (dst_site / "sw.js").write_text(sw_src.read_text(encoding="utf-8").replace("__SW_VERSION__", sw_ver).replace("/*__SW_PRECACHE__*/[]", json.dumps(precache_urls, ensure_ascii=False)), encoding="utf-8")

    (dst_site / ".nojekyll").write_text("", encoding="utf-8")
    (dst_site / "404.html").write_text('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>404 Not Found</title></head><body><h1>404 Not Found</h1><p><a href="/">返回首页</a></p></body></html>\n', encoding="utf-8")
    (dst_site / "_redirects").write_text("".join(f"/data/{f} /404.html 404\n" for f in ("sources.json", "feedback_profile.json", "feedback.json", "pro-standards.json", "pro-digests.json")), encoding="utf-8")
    (dst_site / "_headers").write_text(
        "/assets/*\n  Cache-Control: public, max-age=31536000, immutable\n\n/sw.js\n  Cache-Control: public, max-age=0, must-revalidate\n\n/data/*\n  Cache-Control: public, max-age=120, stale-while-revalidate=600\n\n"
        "/llms.txt\n  Content-Type: text/plain; charset=utf-8\n  Access-Control-Allow-Origin: *\n\n/llms-full.txt\n  Content-Type: text/plain; charset=utf-8\n  Access-Control-Allow-Origin: *\n\n"
        "/feed.xml\n  Content-Type: application/atom+xml; charset=utf-8\n  Access-Control-Allow-Origin: *\n\n/openapi.json\n  Content-Type: application/json; charset=utf-8\n  Access-Control-Allow-Origin: *\n",
        encoding="utf-8",
    )

    dst_data = dst_site / "data"
    dst_data.mkdir(parents=True, exist_ok=True)
    meta_raw, radar_raw = _read_json_optional(src_data / "meta.json"), _read_json_optional(src_data / "radar.json")
    changes_raw, digests_raw, wire_raw = _read_json_optional(src_data / "changes.json"), _read_json_optional(src_data / "digests.json"), _read_json_optional(src_data / "wire.json")
    ts = str(meta_raw.get("generated_at") or radar_raw.get("generated_at") or now_iso())

    full_sanitized_items: list[dict[str, Any]] = []
    public_items: list[dict[str, Any]] = []
    public_items_raw_order: list[dict[str, Any]] = []
    track_counts = {"committee": 0, "standard": 0, "policy": 0, "industry": 0, "tech": 0}

    for raw_item in radar_raw.get("items") or []:
        if not isinstance(raw_item, dict) or (isinstance(raw_item.get("feedback"), dict) and raw_item["feedback"].get("vote") == "down"):
            continue
        cleaned_full = enrich_item_presentation({k: v for k, v in raw_item.items() if k not in _PUBLIC_INTERNAL_ITEM_KEYS})
        full_sanitized_items.append(cleaned_full)
        pub_item = dict(cleaned_full)
        d_orgs = [str(x) for x in (pub_item.get("drafting_orgs") or []) if str(x).strip()]
        pub_item["drafting_orgs"], pub_item["drafting_orgs_count"] = d_orgs, len(d_orgs)
        if d_orgs:
            pub_item["drafting_orgs_preview"] = d_orgs[:3]
        pub_item["events_count"] = len(list(pub_item.get("events") or []))
        public_items_raw_order.append(pub_item)
        public_items.append(_slim_public_item(pub_item))
        if (tr := str(pub_item.get("track") or "")) in track_counts:
            track_counts[tr] += 1

    sorted_pub = sorted(public_items, key=_sort_date_key, reverse=True)
    doc_all = [it for it in sorted_pub if it.get("media_type") != "video"]
    doc_core = [it for it in doc_all if it.get("relevance") == "core"]
    video_items = [it for it in sorted_pub if it.get("media_type") == "video" and it.get("video_id")]

    track_keys = ("committee", "standard", "policy", "industry", "tech")
    boot_counts = {
        "core_docs": len(doc_core), "all_docs": len(doc_all),
        "core_tracks": {k: sum(1 for it in doc_core if k in (it.get("tracks") or [it.get("track")])) for k in track_keys},
        "all_tracks": {k: sum(1 for it in doc_all if k in (it.get("tracks") or [it.get("track")])) for k in track_keys},
        "videos": len(video_items),
        "video_cats": {
            "all": len(video_items),
            "interview": sum(1 for v in video_items if (v.get("video_category") or "interview") == "interview"),
            "demo": sum(1 for v in video_items if v.get("video_category") == "demo"),
            "talk": sum(1 for v in video_items if v.get("video_category") == "talk"),
        },
    }

    def _slim_boot_item(item: dict[str, Any]) -> dict[str, Any]:
        bi = {k: v for k, v in item.items() if k not in ("tags", "source_id", "level")}
        if "summary" in bi:
            bi["summary"] = _cap_text(bi["summary"], 160)
        if isinstance(bi.get("drafting_orgs"), list) and len(bi["drafting_orgs"]) > 5:
            bi["drafting_orgs"] = bi["drafting_orgs"][:5]
        if isinstance(bi.get("events"), list) and len(bi["events"]) <= 1:
            bi.pop("events", None)
        return bi

    flash_picks = [it for it in doc_all if _is_flash_news(it)][:5]
    flash_id_set = {str(it.get("id") or it.get("project_key") or it.get("url") or "") for it in flash_picks}
    boot_items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for it in doc_core:
        iid = str(it.get("id") or it.get("project_key") or it.get("url") or "")
        if iid not in flash_id_set and iid not in seen_ids:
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
        "total": len(analytics["standards"]), "stage_counts": analytics["stage_counts"],
        "open_deadlines_count": len(analytics["deadlines"]), "level_breakdown": analytics["level_breakdown"],
        "deadlines": analytics["deadlines"], "top_orgs": analytics["top_orgs"], "top_committees": analytics["top_committees"],
        "top_orgs_preview": analytics["top_orgs"][:3], "top_committees_preview": analytics["top_committees"][:3],
        "sample_deadlines": analytics["deadlines"][:3],
        "sample_standards": [
            {
                "id": it.get("id") or it.get("project_key"), "title": it.get("title") or "",
                "std_code": it.get("std_code") or "", "plan_code": it.get("plan_code") or "",
                "status": it.get("status") or "", "org": it.get("org") or "", "summary": it.get("summary") or "",
                "published_at": it.get("published_at") or it.get("first_seen") or "",
                "drafting_orgs": list(it.get("drafting_orgs") or []),
                "drafting_orgs_count": len(it.get("drafting_orgs") or []), "url": it.get("url") or "",
            }
            for it in analytics["standards"][:3]
        ],
    }
    public_standards_full = {
        "generated_at": ts, "total": len(analytics["standards"]), "stage_counts": analytics["stage_counts"],
        "open_deadlines_count": len(analytics["deadlines"]), "level_breakdown": analytics["level_breakdown"],
        "deadlines": analytics["deadlines"], "top_orgs": analytics["top_orgs"], "top_committees": analytics["top_committees"],
        "items": [_slim_public_item(dict(it)) for it in analytics["standards"]],
    }

    raw_weekly = [e for e in (digests_raw.get("weekly") or []) if isinstance(e, dict)]
    raw_monthly = [e for e in (digests_raw.get("monthly") or []) if isinstance(e, dict)]
    raw_special = [e for e in (digests_raw.get("special") or []) if isinstance(e, dict)]
    theses_src_doc = _read_json_optional(src_data / "theses.json")
    raw_theses = [t for t in (theses_src_doc.get("theses") if isinstance(theses_src_doc.get("theses"), list) and theses_src_doc.get("theses") else (digests_raw.get("theses") or [])) if isinstance(t, dict)]

    editorial_cfg = _load_editorial_config(editorial_path=editorial_path, site_dir=src_site)
    free_special_idx = _pick_single_free_special_index(raw_special, str(editorial_cfg.get("cover_key") or "").strip())
    public_weekly = [_sanitize_digest_for_public_artifact(e, full_text=False) for e in raw_weekly]
    public_monthly = [_sanitize_digest_for_public_artifact(e, full_text=False) for e in raw_monthly]
    public_special = [_sanitize_digest_for_public_artifact(e, full_text=(idx == free_special_idx), cap_unlocked_items=False) for idx, e in enumerate(raw_special)]

    public_taxonomy = build_taxonomy_payload(public_items_raw_order, ts, public_safe=True)
    fw_src_doc = _read_json_optional(src_data / "framework.json")
    public_framework = build_framework_payload(sorted_pub, library_dir=src_site.parent / "library", generated_at=ts, base_dossier=fw_src_doc if fw_src_doc.get("chains") else None)
    frontpage = _build_frontpage_payload(editorial=editorial_cfg, public_special=public_special, public_weekly=public_weekly, public_monthly=public_monthly, theses=raw_theses, standards_summary=standards_summary, deadlines=analytics["deadlines"], video_items=video_items, public_items=public_items_raw_order, framework=public_framework)

    status_changes_list = list(changes_raw.get("status_changes") or [])
    raw_hp = meta_raw.get("hourly_pulse")
    if isinstance(raw_hp, dict) and raw_hp.get("window_24h") and raw_hp.get("recent_increments") is not None:
        hourly_pulse = dict(raw_hp)
        hourly_pulse["total_projects"] = len(public_items)
        if isinstance(hourly_pulse.get("window_7d"), dict):
            hourly_pulse["window_7d"] = {**hourly_pulse["window_7d"], "open_deadlines_count": len(analytics["deadlines"])}
    else:
        hourly_pulse = build_hourly_pulse_from_items(
            public_items_raw_order, ref_ts=ts,
            total_sources=int((meta_raw.get("healthy_sources") or 0) + (meta_raw.get("degraded_sources") or 0) + (meta_raw.get("error_sources") or 0)),
            healthy_sources=int(meta_raw.get("healthy_sources") or 0), status_changes=status_changes_list, open_deadlines_count=len(analytics["deadlines"]),
        )

    pub_bundles: dict[str, tuple[Path, dict[str, Any]]] = {
        "meta": (dst_data / "meta.json", {"generated_at": ts, "total_items": len(public_items), "total_projects": len(public_items), "tracks": track_counts, "digests_count": {"weekly": len(public_weekly), "monthly": len(public_monthly), "special": len(public_special)}, "hourly_pulse": hourly_pulse}),
        "bootstrap": (dst_data / "bootstrap.json", {
            "generated_at": ts, "counts": boot_counts, "hourly_pulse": hourly_pulse, "tab_rollups": public_framework.get("tab_rollups") or {},
            "items": boot_items, "wire": wire_list, "has_weekly_digest": len(public_weekly) > 0, "frontpage": frontpage,
            "standards_summary": {"total": standards_summary["total"], "open_deadlines_count": standards_summary["open_deadlines_count"], "stage_counts": standards_summary["stage_counts"]},
            "public_standards": {"total": standards_summary["total"], "open_deadlines_count": standards_summary["open_deadlines_count"], "stage_counts": standards_summary["stage_counts"], "level_breakdown": standards_summary["level_breakdown"], "deadlines": analytics["deadlines"], "top_orgs": analytics["top_orgs"], "top_committees": analytics["top_committees"]},
        }),
        "videos": (dst_data / "videos.json", {"generated_at": ts, "items": video_items}),
        "radar": (dst_data / "radar.json", {"generated_at": ts, "items": public_items, "standards_summary": standards_summary, "public_standards": public_standards_full}),
        "standards": (dst_data / "standards.json", public_standards_full),
        "changes": (dst_data / "changes.json", {"generated_at": ts, "new_items": [], "status_changes": status_changes_list}),
        "digests": (dst_data / "digests.json", {"generated_at": ts, "weekly": public_weekly, "monthly": public_monthly, "special": public_special, "theses": raw_theses}),
        "theses": (dst_data / "theses.json", {"version": int(theses_src_doc.get("version") or 1), "generated_at": ts, "updated_at": str(theses_src_doc.get("updated_at") or ts[:10]), "count": len(raw_theses), "theses": raw_theses}),
        "taxonomy": (dst_data / "taxonomy.json", public_taxonomy),
        "framework": (dst_data / "framework.json", public_framework),
    }
    out_paths: dict[str, Path] = {}
    for k, (fp, doc) in pub_bundles.items():
        _write_json_atomic(fp, doc, compact=True)
        out_paths[k] = fp

    out_paths.update(write_ai_native_artifacts(dst_site, generated_at=ts, public_items=sorted_pub, taxonomy=public_taxonomy, theses=raw_theses, public_special=public_special, public_weekly=public_weekly, framework=public_framework))

    if wire_raw and isinstance(wire_raw.get("items"), list):
        wire_out = dst_data / "wire.json"
        _write_json_atomic(wire_out, {"generated_at": str(wire_raw.get("generated_at") or ts), "items": wire_raw["items"]}, compact=True)
        out_paths["wire"] = wire_out

    if pro_dir is not None:
        p_out = Path(pro_dir)
        p_out.mkdir(parents=True, exist_ok=True)
        pro_std_path, pro_dig_path = p_out / "pro-standards.json", p_out / "pro-digests.json"
        _write_json_atomic(pro_std_path, {"generated_at": ts, "total": len(analytics["standards"]), "stage_counts": analytics["stage_counts"], "level_breakdown": analytics["level_breakdown"], "deadlines": analytics["deadlines"], "top_orgs": analytics["top_orgs"], "top_committees": analytics["top_committees"], "items": analytics["standards"]}, compact=True)
        _write_json_atomic(pro_dig_path, {
            "generated_at": ts,
            "weekly": [_sanitize_digest_for_public_artifact(e, full_text=True, cap_unlocked_items=False) for e in raw_weekly],
            "monthly": [_sanitize_digest_for_public_artifact(e, full_text=True, cap_unlocked_items=False) for e in raw_monthly],
            "special": [_sanitize_digest_for_public_artifact(e, full_text=True, cap_unlocked_items=False) for e in raw_special],
            "theses": raw_theses,
        }, compact=True)
        out_paths["pro_standards"], out_paths["pro_digests"] = pro_std_path, pro_dig_path
    return out_paths


DEFAULT_EDGE_SYNC_ENDPOINT = "https://robotics.elizen.me/data/_sync"
DEFAULT_EDGE_ADMIN_ENDPOINT = "https://robotics.elizen.me/api/_admin/keys"
DEFAULT_SYNC_TOKEN_PATH = Path.home() / ".local" / "share" / "standard-tracker" / "sync-token"
_EDGE_OPTIONAL_ORDER = ("videos.json", "standards.json", "bootstrap.json", "framework.json", "theses.json", "taxonomy.json")
_EDGE_ROOT_ARTIFACTS = ("llms.txt", "llms-full.txt", "feed.xml", "openapi.json")
_EDGE_CONTENT_TYPES: dict[str, str] = {"llms.txt": "text/plain; charset=utf-8", "llms-full.txt": "text/plain; charset=utf-8", "feed.xml": "application/atom+xml; charset=utf-8"}
_EDGE_PUBLISH_ORDER = ("radar.json", "changes.json", "digests.json", "meta.json")
_PRO_PUBLISH_FILES = ("pro-standards.json", "pro-digests.json")


def resolve_sync_token(token: str | None = None) -> str:
    if token and token.strip():
        return token.strip()
    if env_tok := os.environ.get("RADAR_SYNC_TOKEN", "").strip():
        return env_tok
    if DEFAULT_SYNC_TOKEN_PATH.is_file() and (file_tok := DEFAULT_SYNC_TOKEN_PATH.read_text(encoding="utf-8").strip()):
        return file_tok
    return ""


def _read_checked_json_bytes(fp: Path, err_prefix: str) -> bytes:
    raw = fp.read_bytes()
    if not isinstance(json.loads(raw.decode("utf-8")), dict):
        raise ValueError(f"{err_prefix}: {fp}")
    return raw


def publish_public_to_edge(
    data_dir: str | Path, *, pro_dir: str | Path | None = None, include_wire: bool = False,
    endpoint: str = DEFAULT_EDGE_SYNC_ENDPOINT, token: str | None = None, timeout: int = 30, retries: int = 2,
    uploader: Callable[[str, bytes, dict[str, str], int], tuple[int, str]] | None = None,
) -> list[dict[str, Any]]:
    resolved_token = resolve_sync_token(token)
    if not resolved_token:
        raise ValueError("未找到同步令牌：请通过 --token、环境变量 RADAR_SYNC_TOKEN 或 ~/.local/share/standard-tracker/sync-token 提供。")
    src_dir = Path(data_dir)
    if (src_dir / "data").is_dir() and not (src_dir / "meta.json").is_file():
        src_dir = src_dir / "data"

    payloads: list[tuple[str, bytes]] = []
    if pro_dir is not None:
        for p_file in _PRO_PUBLISH_FILES:
            if (fp := Path(pro_dir) / p_file).is_file():
                payloads.append((p_file, _read_checked_json_bytes(fp, "Pro 数据文件不是 JSON 对象")))
    if include_wire and (wire_fp := src_dir / "wire.json").is_file():
        raw_b = wire_fp.read_bytes()
        if isinstance((parsed := json.loads(raw_b.decode("utf-8"))), dict) and parsed.get("items"):
            payloads.append(("wire.json", raw_b))
    if src_dir.name == "data":
        for root_file in _EDGE_ROOT_ARTIFACTS:
            if (rfp := src_dir.parent / root_file).is_file() and (raw_b := rfp.read_bytes()):
                if root_file.endswith(".json") and not isinstance(json.loads(raw_b.decode("utf-8")), dict):
                    raise ValueError(f"公网规范文件不是 JSON 对象: {rfp}")
                payloads.append((root_file, raw_b))
    for opt_file in _EDGE_OPTIONAL_ORDER:
        if (opt_fp := src_dir / opt_file).is_file():
            payloads.append((opt_file, _read_checked_json_bytes(opt_fp, "公网数据文件不是 JSON 对象")))
    for filename in _EDGE_PUBLISH_ORDER:
        fp = src_dir / filename
        if not fp.is_file():
            raise FileNotFoundError(f"缺少公网数据文件: {fp}")
        payloads.append((filename, _read_checked_json_bytes(fp, "公网数据文件不是 JSON 对象")))

    def _default_upload(url: str, body: bytes, headers: dict[str, str], to: int) -> tuple[int, str]:
        req = urllib.request.Request(url, data=body, headers=headers, method="PUT")
        with urllib.request.urlopen(req, timeout=to) as resp:
            return int(getattr(resp, "status", resp.getcode())), resp.read().decode("utf-8", errors="replace")

    do_upload = uploader or _default_upload
    base_ep = endpoint.rstrip("/")
    results: list[dict[str, Any]] = []
    for filename, raw_bytes in payloads:
        target_url = f"{base_ep}/{filename}"
        headers = {"Authorization": f"Bearer {resolved_token}", "Content-Type": _EDGE_CONTENT_TYPES.get(filename, "application/json; charset=utf-8"), "User-Agent": "embodied-standard-radar-sync/2.0"}
        last_err: Exception | None = None
        for attempt in range(retries + 1):
            try:
                status, resp_text = do_upload(target_url, raw_bytes, headers, timeout)
                if 200 <= status < 300:
                    try:
                        resp_obj = json.loads(resp_text)
                    except json.JSONDecodeError:
                        resp_obj = {}
                    results.append({"file": filename, "bytes": len(raw_bytes), "status": status, "updated_at": resp_obj.get("updated_at") or ""})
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
    *, days: int = 365, note: str = "", endpoint: str = DEFAULT_EDGE_ADMIN_ENDPOINT, token: str | None = None, timeout: int = 20,
) -> dict[str, Any]:
    resolved_token = resolve_sync_token(token)
    if not resolved_token:
        raise ValueError("未找到管理员同步令牌（RADAR_SYNC_TOKEN 或本地 sync-token）。")
    plain_key, key_hash = generate_pro_key()
    now = datetime.now(timezone.utc)
    expires_at = (now + timedelta(days=max(1, int(days)))).isoformat(timespec="seconds")
    body = json.dumps({"hash": key_hash, "active": True, "note": note.strip(), "created_at": now.isoformat(timespec="seconds"), "expires_at": expires_at}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(endpoint.rstrip("/"), data=body, headers={"Authorization": f"Bearer {resolved_token}", "Content-Type": "application/json; charset=utf-8", "User-Agent": "embodied-standard-radar-keygen/2.0"}, method="PUT")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        resp_body = json.loads(resp.read().decode("utf-8"))
    return {"key": plain_key, "hash": key_hash, "note": note.strip(), "expires_at": expires_at, "edge_response": resp_body}

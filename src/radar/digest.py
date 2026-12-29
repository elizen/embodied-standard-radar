"""Weekly & monthly balanced 5-track digest selection, archiving, and library export."""

from __future__ import annotations

import calendar
import json
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable

from .adapters import Fetcher, http_fetch
from .archiver import ArchiveResult, archive_items
from .feedback import FeedbackEngine, apply_feedback_to_items
from .models import TRACKS, clean_text, now_iso
from .storage import RadarStorage

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LIBRARY_DIR = PROJECT_ROOT / "library"

WEEKLY_DEFAULT_LIMIT, MONTHLY_DEFAULT_LIMIT = 12, 18
WEEKLY_QUOTAS: dict[str, int] = {"standard": 3, "committee": 2, "policy": 2, "industry": 3, "tech": 2}
MONTHLY_QUOTAS: dict[str, int] = {"standard": 5, "committee": 3, "policy": 3, "industry": 4, "tech": 3}
TRACK_CN: dict[str, str] = {"standard": "标准追踪", "committee": "标委会动态", "policy": "政策法规", "industry": "产业与资本", "tech": "前沿技术"}
_ORDERED_TRACKS = ("standard", "committee", "policy", "industry", "tech")
_TRACK_ORDER = {t: i for i, t in enumerate(_ORDERED_TRACKS)}
_MANIFEST_STR_KEYS = ("level", "std_code", "plan_code", "status", "title", "summary", "org", "source_id", "source_name", "url")

_UNDER_THE_RADAR_SOURCE_HINTS: tuple[str, ...] = (
    "gbz-registry", "tc591", "tc260", "tc28", "miit-tc1-plans", "iso-tc299", "iso-sc42",
    "itu", "ieee-sa", "ieee-ras", "samr-db", "samr-hb", "nist", "eu-", "weekly-robotics",
    "ros-discourse", "robohub", "import-ai", "interconnects", "semianalysis", "ifr", "a3",
    "gh-genesis", "gh-nvidia-gr00t", "gh-huggingface-lerobot", "gh-deepmind-mujoco",
    "gh-nvidia-isaaclab", "x-humanoid", "galbot", "1x", "agility", "beijing-jxj", "shanghai-gov",
)
_FIRST_HAND_SOURCE_PREFIXES: tuple[str, ...] = (
    "samr-gb", "sac-", "miit-", "tc260-", "itu-", "iso-", "gov-cn", "nda-", "eu-",
    "beijing-", "shanghai-", "oem-", "gh-", "hf-daily-papers", "deepmind-", "nvidia-", "huggingface-",
)
_CAPITAL_TAGS = {"融资", "并购", "IPO", "量产", "商业化", "供应链", "新品发布"}
_MILESTONE_STATUSES = {"征求意见", "正在审批", "即将实施", "现行", "已发布"}

_WEEK_KEY_RE, _MONTH_KEY_RE = re.compile(r"^(20\d{2})-W(\d{2})$"), re.compile(r"^(20\d{2})-(\d{2})$")
_CODE_FENCE_RE, _CJK_CHAR_RE, _LATIN_WORD_RE = re.compile(r"```[\s\S]*?```"), re.compile(r"[\u4e00-\u9fff]"), re.compile(r"[A-Za-z0-9_]+")


def _write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _finalize_digest_files(
    digest_dir: Path, manifest: dict[str, Any], render_fn: Callable[[dict[str, Any]], str], force_report: bool, archive_results: list[ArchiveResult]
) -> dict[str, Any]:
    manifest_path, report_path = digest_dir / "manifest.json", digest_dir / "REPORT.md"
    _write_text_atomic(manifest_path, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    report_written = force_report or not report_path.is_file()
    if report_written:
        _write_text_atomic(report_path, render_fn(manifest))
    return {"digest_dir": digest_dir, "manifest_path": manifest_path, "report_path": report_path, "report_written": report_written, "manifest": manifest, "archive_results": archive_results}


def default_digest_key(period: str, reference_date: date | None = None) -> str:
    ref = reference_date or datetime.now().date()
    if period == "weekly":
        y, w, _ = ref.isocalendar()
        return f"{y}-W{w:02d}"
    if period == "monthly":
        return f"{ref.year}-{ref.month:02d}"
    raise ValueError(f"Unsupported digest period: {period}")


def compute_date_window(period: str, key: str, *, reference_date: date | None = None) -> tuple[date, date]:
    ref = reference_date or datetime.now().date()
    if period == "weekly":
        if not (m := _WEEK_KEY_RE.match(key.strip())):
            raise ValueError(f"Invalid weekly key '{key}'. Expected YYYY-Www (e.g. 2026-W52)")
        iso_mon, iso_sun = date.fromisocalendar(int(m.group(1)), int(m.group(2)), 1), date.fromisocalendar(int(m.group(1)), int(m.group(2)), 7)
        return (min(iso_mon, ref - timedelta(days=6)), ref) if iso_mon <= ref <= iso_sun else (iso_mon, iso_sun)
    if period == "monthly":
        if not (m := _MONTH_KEY_RE.match(key.strip())):
            raise ValueError(f"Invalid monthly key '{key}'. Expected YYYY-MM (e.g. 2026-12)")
        y, mo = int(m.group(1)), int(m.group(2))
        start, end = date(y, mo, 1), date(y, mo, calendar.monthrange(y, mo)[1])
        return (start, ref) if start <= ref <= end else (start, end)
    raise ValueError(f"Unsupported digest period: {period}")


def _parse_iso_date(val: str | None) -> date | None:
    if not val:
        return None
    try:
        return date.fromisoformat(str(val).strip()[:10])
    except ValueError:
        return None


def is_under_the_radar_candidate(item: dict[str, Any]) -> bool:
    sid, std_code = str(item.get("source_id") or "").lower(), str(item.get("std_code") or "").upper()
    return any(h in sid for h in _UNDER_THE_RADAR_SOURCE_HINTS) or std_code.startswith(("GB/Z", "ISO", "IEC", "DB", "YD/T", "SJ/T")) or bool(item.get("plan_code"))


def _scale_quotas(base_quotas: dict[str, int], target_limit: int) -> dict[str, int]:
    total_base = sum(base_quotas.values())
    if target_limit == total_base:
        return dict(base_quotas)
    if target_limit <= 0:
        return {t: 0 for t in TRACKS}
    scaled, remainders, used = {}, [], 0
    for t in TRACKS:
        exact = (base_quotas.get(t, 1) / total_base) * target_limit
        floor_val = 1 if (target_limit >= len(TRACKS) and int(exact) == 0) else int(exact)
        scaled[t], used = floor_val, used + floor_val
        remainders.append((exact - floor_val, t))
    while used < target_limit:
        remainders.sort(reverse=True)
        for idx, (rem, t) in enumerate(remainders):
            if used >= target_limit:
                break
            scaled[t], used, remainders[idx] = scaled[t] + 1, used + 1, (rem - 1.0, t)
    while used > target_limit and scaled[t_max := max(scaled, key=lambda k: scaled[k])] > 0:
        scaled[t_max], used = scaled[t_max] - 1, used - 1
    return scaled


def _digest_rank_score(item: dict[str, Any], *, period: str, window_start: date, window_end: date) -> tuple[int, float, str]:
    pub_date, seen_date = _parse_iso_date(item.get("published_at")), _parse_iso_date(str(item.get("first_seen") or "")[:10])
    eff_date, ext_start = (pub_date or seen_date), window_start - timedelta(days=21 if period == "weekly" else 30)
    tier = (
        3 if (pub_date is not None and window_start <= pub_date <= window_end)
        else 2 if (seen_date is not None and window_start <= seen_date <= window_end and (pub_date is None or pub_date >= ext_start))
        else 1 if (eff_date is not None and ext_start <= eff_date <= window_end)
        else 0
    )
    is_core = item.get("relevance") == "core"
    bucket = 4 if (tier == 3 and is_core) else (3 if (tier == 3 or (tier in (1, 2) and is_core)) else (2 if tier in (1, 2) else int(is_core)))
    score = float(item.get("score") or 50) + (12.0 if is_core else 0.0) + (4.0 if tier == 3 else 0.0)
    score += 5.0 if str(item.get("source_id") or "").lower().startswith(_FIRST_HAND_SOURCE_PREFIXES) else 0.0
    has_cap, has_att = bool(set(item.get("tags") or []) & _CAPITAL_TAGS), bool(item.get("attachments"))
    if period == "monthly":
        score += (8.0 if len(item.get("events") or []) >= 2 else 0.0) + (5.0 if str(item.get("status") or "") in _MILESTONE_STATUSES else 0.0)
        score += (4.0 if str(item.get("level") or "") in ("国家级", "部委", "国标", "国际") else 0.0) + (5.0 if has_cap else 0.0) + (4.0 if has_att else 0.0)
    else:
        score += (3.0 if has_cap else 0.0) + (2.0 if has_att else 0.0)
    return (bucket, score, eff_date.isoformat() if eff_date else "")


def select_digest_items(
    items: list[dict[str, Any]], *, period: str, key: str, limit: int | None = None, reference_date: date | None = None
) -> tuple[list[dict[str, Any]], date, date]:
    if period not in ("weekly", "monthly"):
        raise ValueError(f"Unsupported digest period: {period}")
    target_limit = limit if limit is not None else (WEEKLY_DEFAULT_LIMIT if period == "weekly" else MONTHLY_DEFAULT_LIMIT)
    window_start, window_end = compute_date_window(period, key, reference_date=reference_date)
    quotas = _scale_quotas(WEEKLY_QUOTAS if period == "weekly" else MONTHLY_QUOTAS, target_limit)

    scored_by_track: dict[str, list[tuple[tuple[int, float, str], dict[str, Any]]]] = {t: [] for t in TRACKS}
    for it in items:
        fb, pub_d = it.get("feedback"), _parse_iso_date(it.get("published_at"))
        if (isinstance(fb, dict) and fb.get("vote") == "down") or int(it.get("weight_delta") or 0) <= -20 or (pub_d and pub_d > window_end):
            continue
        scored_by_track.setdefault(str(it.get("track") or "standard"), []).append(
            (_digest_rank_score(it, period=period, window_start=window_start, window_end=window_end), it)
        )
    for pool in scored_by_track.values():
        pool.sort(key=lambda pair: pair[0], reverse=True)

    selected, selected_keys, source_counts = [], set(), {}

    def _pick(pool: list[tuple[tuple[int, float, str], dict[str, Any]]], need: int, max_src: int, in_win: bool) -> int:
        picked = 0
        for rank_key, it in pool:
            if picked >= need or len(selected) >= target_limit:
                break
            pk, sid = str(it.get("project_key") or it.get("id") or ""), str(it.get("source_id") or "")
            if not pk or pk in selected_keys or (in_win and rank_key[0] < 3) or source_counts.get(sid, 0) >= max_src:
                continue
            selected.append(dict(it))
            selected_keys.add(pk)
            source_counts[sid], picked = source_counts.get(sid, 0) + 1, picked + 1
        return picked

    for t in _ORDERED_TRACKS:
        q, got, pool = quotas.get(t, 0), 0, scored_by_track.get(t, [])
        for max_src, in_win in ((1, True), (1, False), (2, True), (2, False), (5, False)):
            if got < q:
                got += _pick(pool, q - got, max_src, in_win)
    if len(selected) < target_limit:
        all_rem = sorted((pair for p in scored_by_track.values() for pair in p), key=lambda x: x[0], reverse=True)
        for max_src, in_win in ((3, True), (6, False)):
            if len(selected) < target_limit:
                _pick(all_rem, target_limit - len(selected), max_src, in_win)

    target_utr = min(4 if period == "weekly" else 5, max(1, len(selected) // 3))
    utr_indices = sorted(
        [i for i, it in enumerate(selected) if is_under_the_radar_candidate(it)],
        key=lambda i: (1 if selected[i].get("track") in ("standard", "committee", "policy") else 0, int(selected[i].get("score") or 0)),
        reverse=True,
    )
    chosen_utr, min_utr = set(utr_indices[:target_utr]), min(3, len(selected))
    for idx in range(len(selected) - 1, -1, -1):
        if len(chosen_utr) >= min_utr:
            break
        chosen_utr.add(idx)

    for idx, it in enumerate(selected):
        it["section"] = "under_the_radar" if idx in chosen_utr else "core_must_read"
    selected.sort(key=lambda it: (0 if it["section"] == "core_must_read" else 1, _TRACK_ORDER.get(str(it.get("track") or ""), 9), -int(it.get("score") or 0)))
    for rank, it in enumerate(selected, start=1):
        it["rank"] = rank
    return selected, window_start, window_end


def render_baseline_report(manifest: dict[str, Any]) -> str:
    period_cn = "周报" if manifest["period"] == "weekly" else "月报"
    items, tc = (manifest.get("items") or []), (manifest.get("track_counts") or {})
    track_summary = " · ".join(f"{TRACK_CN.get(t, t)} {tc.get(t, 0)}" for t in _ORDERED_TRACKS)
    core_items = [it for it in items if it.get("section") != "under_the_radar"]
    utr_items = [it for it in items if it.get("section") == "under_the_radar"]
    lines = [
        f"# {manifest['title']}", "",
        f"> **统计周期**：{manifest['date_range']} | **类型**：{period_cn} | **收录条目**：{len(items)} 条（已归档全文 {manifest.get('archived_count', 0)} 条）",
        f"> **赛道分布**：{track_summary}", "", "## 一、核心必读动态", "",
    ]

    def _append_bullet(it: dict[str, Any], *, with_track: bool = False) -> None:
        code = it.get("std_code") or it.get("plan_code")
        code_pfx, t_pfx = (f"`{code}` " if code else ""), (f"[{TRACK_CN.get(it.get('track', ''), it.get('track', ''))}] " if with_track else "")
        meta = f"{it.get('source_name')} · {it.get('published_at') or '-'}" + ("" if with_track else f" · {it.get('status') or '动态'}")
        lines.append(f"- **[{it['rank']:02d}] {t_pfx}{code_pfx}[{it['title']}]({it['url']})**（{meta}）")
        if it.get("summary"):
            lines.append(f"  - {clean_text(it['summary'], max_len=220)}")

    for t in _ORDERED_TRACKS:
        if group := [it for it in core_items if it.get("track") == t]:
            lines.extend([f"### {TRACK_CN.get(t, t)}", ""])
            for it in group:
                _append_bullet(it)
            lines.append("")
    if utr_items:
        lines.extend(["## 二、防遗漏盲区（Under the Radar）", ""])
        for it in utr_items:
            _append_bullet(it, with_track=True)
        lines.append("")

    lines.extend(["## 三、本期收录原文清单", "", "| 序号 | 板块 | 赛道 | 日期 | 标题 | 来源 | 归档通道 |", "| :---: | :--- | :--- | :--- | :--- | :--- | :--- |"])
    for it in items:
        sec_lbl = "防遗漏盲区" if it.get("section") == "under_the_radar" else "核心必读"
        via = (it.get("fetched_via") or "未归档") + (" + PDF" if it.get("has_pdf") else "")
        safe_title = str(it.get("title") or "").replace("|", "\\|")
        lines.append(f"| {it['rank']:02d} | {sec_lbl} | {TRACK_CN.get(str(it.get('track') or ''), str(it.get('track') or ''))} | {it.get('published_at') or '-'} | [{safe_title}]({it['url']}) | {it.get('source_name') or '-'} | {via} |")
    return "\n".join([*lines, ""])


def build_digest(
    storage: RadarStorage, *, period: str, key: str | None = None, limit: int | None = None, archive: bool = False,
    force: bool = False, force_report: bool = False, library_dir: str | Path | None = None,
    feedback_path: str | Path | None = None, fetcher: Fetcher = http_fetch, jina_delay: float = 1.0, reference_date: date | None = None,
) -> dict[str, Any]:
    if period not in ("weekly", "monthly"):
        raise ValueError(f"Unsupported digest period: {period}")
    ref = reference_date or datetime.now().date()
    digest_key = key.strip() if key and key.strip() else default_digest_key(period, reference_date=ref)
    digest_dir = (Path(library_dir) if library_dir else DEFAULT_LIBRARY_DIR) / period / digest_key
    digest_dir.mkdir(parents=True, exist_ok=True)

    fb_engine = FeedbackEngine(feedback_path=feedback_path)
    scored = apply_feedback_to_items(storage.list_projects(), fb_engine.compute_profile(), fb_engine.votes, reference_date=ref)
    selected, window_start, window_end = select_digest_items(scored, period=period, key=digest_key, limit=limit, reference_date=ref)

    archive_results = archive_items(selected, digest_dir / "sources", fetcher=fetcher, force=force, jina_delay=jina_delay) if (archive and selected) else []
    archive_by_key = {r.project_key: r for r in archive_results}

    manifest_items, track_counts, archived_count = [], {t: 0 for t in TRACKS}, 0
    for it in selected:
        pk, t = str(it.get("project_key") or ""), str(it.get("track") or "standard")
        track_counts[t] = track_counts.get(t, 0) + 1
        ar = archive_by_key.get(pk)
        local_atts, rel = (list(ar.local_attachments) if ar else []), (ar.relative_path if ar else "")
        archived_count += int(ar is not None)
        manifest_items.append({
            **{k: str(it.get(k) or "") for k in _MANIFEST_STR_KEYS},
            "rank": int(it["rank"]), "section": str(it.get("section") or "core_must_read"), "project_key": pk, "track": t,
            "relevance": str(it.get("relevance") or "related"), "drafting_orgs": list(it.get("drafting_orgs") or []),
            "published_at": it.get("published_at"), "tags": list(it.get("tags") or []), "score": int(it.get("score") or 0),
            "archive_file": rel, "archived_file": rel, "fetched_via": ar.fetched_via if ar else "",
            "local_attachments": local_atts, "pdf_url": ar.pdf_url if ar else "", "has_pdf": bool(local_atts or (ar and ar.pdf_url)),
        })

    period_cn, date_range = ("周报" if period == "weekly" else "月报"), f"{window_start.isoformat()} ~ {window_end.isoformat()}"
    utr_count = sum(1 for x in manifest_items if x["section"] == "under_the_radar")
    manifest: dict[str, Any] = {
        "version": 1, "period": period, "key": digest_key, "title": f"具身智能与标准动态{period_cn} · {digest_key}",
        "date_range": date_range, "window_start": window_start.isoformat(), "window_end": window_end.isoformat(),
        "generated_at": now_iso(), "item_count": len(manifest_items), "archived_count": archived_count, "track_counts": track_counts,
        "summary": (
            f"本期（{date_range}）精选 {len(manifest_items)} 条高信号动态（含 {utr_count} 条防遗漏盲区线索），"
            f"覆盖标准 {track_counts['standard']}、标委会 {track_counts['committee']}、"
            f"政策 {track_counts['policy']}、产业与资本 {track_counts['industry']}、前沿技术 {track_counts['tech']}。"
        ),
        "items": manifest_items,
    }
    return _finalize_digest_files(digest_dir, manifest, render_baseline_report, force_report, archive_results)


def render_special_template(manifest: dict[str, Any]) -> str:
    title = manifest.get("headline") or manifest["title"]
    deck = manifest.get("deck") or manifest.get("summary") or "围绕 3–4 个核心命题展开的跨源深度分析。"
    anchors = manifest.get("anchors") or []
    anchor_block = [f"**关键词锚点**：{' · '.join(str(a) for a in anchors)}", ""] if anchors else []
    return "\n".join([
        f"# {title}", "", f"> {deck}", "", *anchor_block,
        "## 一、核心判断与对照总表", "", "| 维度 | 主流路径 / 现有共识 | 实测约束 / 关键变化 | 证据来源 |", "| :--- | :--- | :--- | :--- |",
        "| 模型架构 | （待补） | （待补） | （待补） |", "| 硬件与系统 | （待补） | （待补） | （待补） |", "| 标准与合规 | （待补） | （待补） | （待补） |", "",
        "## 二、第一部分：模型分水岭与反方依据", "", "- 核心判断：", "- 支持证据：", "- 反方依据与限制条件：", "",
        "## 三、第二部分：硬件外壳、系统账与量产约束", "", "- 工程权衡（Trade-off）：", "",
        "## 四、第三部分：制度锚点与规模部署", "", "- 标准与政策衔接：", "",
        "## 五、开放分歧与下一步验证指标", "", "1. （待补可观测指标与时间窗口）", "",
    ])


def build_special_digest(
    *, key: str, title: str, headline: str = "", deck: str = "", kicker: str = "深度专题 · SPECIAL DOSSIER",
    anchors: list[str] | None = None, free_full: bool = True, featured: bool = True,
    force_report: bool = False, library_dir: str | Path | None = None, reference_date: date | None = None,
) -> dict[str, Any]:
    if not (digest_key := key.strip()):
        raise ValueError("Special digest requires a non-empty --key (e.g. 2026-12-embodied-inflection)")
    ref = reference_date or datetime.now().date()
    digest_dir = (Path(library_dir) if library_dir else DEFAULT_LIBRARY_DIR) / "specials" / digest_key
    (digest_dir / "sources").mkdir(parents=True, exist_ok=True)
    manifest: dict[str, Any] = {
        "version": 1, "period": "special", "key": digest_key, "title": title.strip() or f"深度专题 · {digest_key}",
        "kicker": kicker.strip() or "深度专题 · SPECIAL DOSSIER", "headline": (headline or title).strip(),
        "deck": deck.strip(), "anchors": list(anchors or []), "date_range": ref.isoformat(), "generated_at": now_iso(),
        "featured": bool(featured), "free_full": bool(free_full), "item_count": 0, "archived_count": 0,
        "track_counts": {t: 0 for t in TRACKS}, "summary": deck.strip() or title.strip(), "items": [],
    }
    return _finalize_digest_files(digest_dir, manifest, render_special_template, force_report, [])


def _estimate_reading_time_min(markdown: str) -> int:
    text = _CODE_FENCE_RE.sub("", str(markdown or ""))
    cjk, latin = len(_CJK_CHAR_RE.findall(text)), len(_LATIN_WORD_RE.findall(text))
    return max(1, int(round((cjk / 450.0) + (latin / 220.0)))) if (cjk or latin) else 1


def _extract_report_title_and_summary(markdown: str, fallback_title: str, fallback_summary: str) -> tuple[str, str]:
    title = next((s[2:].strip() for line in markdown.splitlines() if (s := line.strip()).startswith("# ")), fallback_title)
    quote_lines: list[str] = []
    for line in markdown.splitlines():
        if (s := line.strip()).startswith(">"):
            if txt := s.lstrip(">").strip():
                quote_lines.append(txt)
        elif quote_lines:
            break
    joined = " ".join(quote_lines)
    return title, (clean_text(joined, max_len=280) if len(joined) >= 20 else fallback_summary)


def list_digests(library_dir: str | Path | None = None) -> dict[str, list[dict[str, Any]]]:
    lib_root = Path(library_dir) if library_dir else DEFAULT_LIBRARY_DIR
    result: dict[str, list[dict[str, Any]]] = {"weekly": [], "monthly": [], "special": []}
    for period, folder_name, period_cn in (("weekly", "weekly", "周报"), ("monthly", "monthly", "月报"), ("special", "specials", "专题")):
        pdir = lib_root / folder_name
        if not pdir.is_dir():
            continue
        entries: list[dict[str, Any]] = []
        for child in sorted(pdir.iterdir(), key=lambda p: p.name, reverse=True):
            if not child.is_dir() or child.name.startswith("."):
                continue
            report_path, manifest_path = child / "REPORT.md", child / "manifest.json"
            if not report_path.is_file() and not manifest_path.is_file():
                continue
            manifest: dict[str, Any] = {}
            if manifest_path.is_file():
                try:
                    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    pass
            markdown = report_path.read_text(encoding="utf-8") if report_path.is_file() else ""
            key = str(manifest.get("key") or child.name)
            title, summary = _extract_report_title_and_summary(markdown, str(manifest.get("title") or f"具身智能与标准动态{period_cn} · {key}"), str(manifest.get("summary") or ""))
            default_kicker = "深度专题 · SPECIAL DOSSIER" if period == "special" else (f"周期周报 · {key}" if period == "weekly" else f"月度复盘 · {key}")
            items = list(manifest.get("items") or [])
            entries.append({
                "key": key, "period": period, "title": title, "kicker": str(manifest.get("kicker") or default_kicker).strip(),
                "headline": str(manifest.get("headline") or title).strip(), "deck": str(manifest.get("deck") or summary).strip(),
                "anchors": [s for a in (manifest.get("anchors") or []) if (s := str(a).strip())][:6],
                "reading_time_min": int(manifest.get("reading_time_min") or _estimate_reading_time_min(markdown)),
                "featured": bool(manifest.get("featured", False)), "free_full": bool(manifest.get("free_full", period == "weekly")),
                "date_range": str(manifest.get("date_range") or ""), "item_count": int(manifest.get("item_count") or len(items)),
                "archived_count": int(manifest.get("archived_count") or sum(1 for it in items if it.get("archive_file"))),
                "track_counts": dict(manifest.get("track_counts") or {}), "summary": summary, "markdown": markdown,
                "items": items, "generated_at": str(manifest.get("generated_at") or ""),
            })
        result[period] = entries
    return result

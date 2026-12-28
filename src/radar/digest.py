"""Weekly & monthly balanced 5-track digest selection, archiving, and library export."""

from __future__ import annotations

import calendar
import json
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from .adapters import Fetcher, http_fetch
from .archiver import ArchiveResult, archive_items
from .feedback import FeedbackEngine, apply_feedback_to_items
from .models import TRACKS, clean_text, now_iso
from .storage import RadarStorage

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LIBRARY_DIR = PROJECT_ROOT / "library"

WEEKLY_DEFAULT_LIMIT = 12
MONTHLY_DEFAULT_LIMIT = 18

WEEKLY_QUOTAS: dict[str, int] = {
    "standard": 3,
    "committee": 2,
    "policy": 2,
    "industry": 3,
    "tech": 2,
}

MONTHLY_QUOTAS: dict[str, int] = {
    "standard": 5,
    "committee": 3,
    "policy": 3,
    "industry": 4,
    "tech": 3,
}

TRACK_CN: dict[str, str] = {
    "standard": "标准追踪",
    "committee": "标委会动态",
    "policy": "政策法规",
    "industry": "产业与资本",
    "tech": "前沿技术",
}

# Sources / signals treated as high-signal "under_the_radar" (防遗漏盲区)
_UNDER_THE_RADAR_SOURCE_HINTS: tuple[str, ...] = (
    "gbz-registry",
    "tc591",
    "tc260",
    "tc28",
    "miit-tc1-plans",
    "iso-tc299",
    "iso-sc42",
    "itu",
    "ieee-sa",
    "ieee-ras",
    "samr-db",
    "samr-hb",
    "nist",
    "eu-",
    "weekly-robotics",
    "ros-discourse",
    "robohub",
    "import-ai",
    "interconnects",
    "semianalysis",
    "ifr",
    "a3",
    "gh-genesis",
    "gh-nvidia-gr00t",
    "gh-huggingface-lerobot",
    "gh-deepmind-mujoco",
    "gh-nvidia-isaaclab",
    "x-humanoid",
    "galbot",
    "1x",
    "agility",
    "beijing-jxj",
    "shanghai-gov",
)

_CAPITAL_TAGS = {"融资", "并购", "IPO", "量产", "商业化", "供应链", "新品发布"}
_MILESTONE_STATUSES = {"征求意见", "正在审批", "即将实施", "现行", "已发布"}

_WEEK_KEY_RE = re.compile(r"^(20\d{2})-W(\d{2})$")
_MONTH_KEY_RE = re.compile(r"^(20\d{2})-(\d{2})$")


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    content = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    tmp_path.write_text(content, encoding="utf-8")
    os.replace(tmp_path, path)


def default_digest_key(period: str, reference_date: date | None = None) -> str:
    ref = reference_date or datetime.now().date()
    if period == "weekly":
        iso_year, iso_week, _ = ref.isocalendar()
        return f"{iso_year}-W{iso_week:02d}"
    if period == "monthly":
        return f"{ref.year}-{ref.month:02d}"
    raise ValueError(f"Unsupported digest period: {period}")


def compute_date_window(
    period: str,
    key: str,
    *,
    reference_date: date | None = None,
) -> tuple[date, date]:
    """Compute inclusive (window_start, window_end) date range for a weekly or monthly key."""
    ref = reference_date or datetime.now().date()
    if period == "weekly":
        m = _WEEK_KEY_RE.match(key.strip())
        if not m:
            raise ValueError(f"Invalid weekly key '{key}'. Expected YYYY-Www (e.g. 2026-W52)")
        year, week = int(m.group(1)), int(m.group(2))
        iso_mon = date.fromisocalendar(year, week, 1)
        iso_sun = date.fromisocalendar(year, week, 7)
        if iso_mon <= ref <= iso_sun:
            # Rolling 7-day window ending on reference_date (e.g. 2026-12-18 ~ 2026-12-24)
            end = ref
            start = min(iso_mon, end - timedelta(days=6))
            return start, end
        return iso_mon, iso_sun

    if period == "monthly":
        m = _MONTH_KEY_RE.match(key.strip())
        if not m:
            raise ValueError(f"Invalid monthly key '{key}'. Expected YYYY-MM (e.g. 2026-12)")
        year, month = int(m.group(1)), int(m.group(2))
        last_day = calendar.monthrange(year, month)[1]
        start = date(year, month, 1)
        end = date(year, month, last_day)
        if start <= ref <= end:
            return start, ref
        return start, end

    raise ValueError(f"Unsupported digest period: {period}")


def _parse_iso_date(val: str | None) -> date | None:
    if not val:
        return None
    s = str(val).strip()[:10]
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def is_under_the_radar_candidate(item: dict[str, Any]) -> bool:
    """Identify high-signal non-mainstream items (GB/Z, TC plans, ISO mirrors, niche robotics)."""
    sid = str(item.get("source_id") or "").lower()
    if any(hint in sid for hint in _UNDER_THE_RADAR_SOURCE_HINTS):
        return True
    std_code = str(item.get("std_code") or "").upper()
    if std_code.startswith(("GB/Z", "ISO", "IEC", "DB", "YD/T", "SJ/T")):
        return True
    if item.get("plan_code"):
        return True
    return False


def _scale_quotas(base_quotas: dict[str, int], target_limit: int) -> dict[str, int]:
    total_base = sum(base_quotas.values())
    if target_limit == total_base:
        return dict(base_quotas)
    if target_limit <= 0:
        return {t: 0 for t in TRACKS}
    scaled: dict[str, int] = {}
    remainders: list[tuple[float, str]] = []
    used = 0
    for t in TRACKS:
        exact = (base_quotas.get(t, 1) / total_base) * target_limit
        floor_val = int(exact)
        if target_limit >= len(TRACKS) and floor_val == 0:
            floor_val = 1
        scaled[t] = floor_val
        used += floor_val
        remainders.append((exact - floor_val, t))
    while used < target_limit:
        remainders.sort(reverse=True)
        for idx, (rem, t) in enumerate(remainders):
            if used >= target_limit:
                break
            scaled[t] += 1
            used += 1
            remainders[idx] = (rem - 1.0, t)
    while used > target_limit:
        # Trim from highest quota track
        t_max = max(scaled.keys(), key=lambda k: scaled[k])
        if scaled[t_max] <= 0:
            break
        scaled[t_max] -= 1
        used -= 1
    return scaled


_FIRST_HAND_SOURCE_PREFIXES: tuple[str, ...] = (
    "samr-gb",
    "sac-",
    "miit-",
    "tc260-",
    "itu-",
    "iso-",
    "gov-cn",
    "nda-",
    "eu-",
    "beijing-",
    "shanghai-",
    "oem-",
    "gh-",
    "hf-daily-papers",
    "deepmind-",
    "nvidia-",
    "huggingface-",
)


def _digest_rank_score(
    item: dict[str, Any],
    *,
    period: str,
    window_start: date,
    window_end: date,
) -> tuple[int, float, str]:
    """Return sortable ranking tuple: (priority_bucket, composite_score, effective_date)."""
    pub_date = _parse_iso_date(item.get("published_at"))
    seen_date = _parse_iso_date(str(item.get("first_seen") or "")[:10])
    eff_date = pub_date or seen_date
    eff_str = eff_date.isoformat() if eff_date else ""

    # Tier 3: published_at strictly inside window
    # Tier 2: first_seen inside window (and published_at missing or within extended lookback)
    # Tier 1: within extended lookback window (weekly: -21d, monthly: -30d)
    # Tier 0: older fallback
    extended_start = window_start - timedelta(days=21 if period == "weekly" else 30)
    if pub_date is not None and window_start <= pub_date <= window_end:
        tier = 3
    elif seen_date is not None and window_start <= seen_date <= window_end and (
        pub_date is None or pub_date >= extended_start
    ):
        tier = 2
    elif eff_date is not None and extended_start <= eff_date <= window_end:
        tier = 1
    else:
        tier = 0

    is_core = item.get("relevance") == "core"
    if tier == 3 and is_core:
        bucket = 4
    elif (tier == 3 and not is_core) or (tier in (1, 2) and is_core):
        bucket = 3
    elif tier in (1, 2):
        bucket = 2
    elif is_core:
        bucket = 1
    else:
        bucket = 0

    score = float(item.get("score") or 50)
    if is_core:
        score += 12.0
    if tier == 3:
        score += 4.0

    sid = str(item.get("source_id") or "").lower()
    if sid.startswith(_FIRST_HAND_SOURCE_PREFIXES):
        score += 5.0

    # Monthly boosts milestones, status transitions, major policies, capital events, open-source releases
    if period == "monthly":
        if len(item.get("events") or []) >= 2:
            score += 8.0
        if str(item.get("status") or "") in _MILESTONE_STATUSES:
            score += 5.0
        if str(item.get("level") or "") in ("国家级", "部委", "国标", "国际"):
            score += 4.0
        if set(item.get("tags") or []) & _CAPITAL_TAGS:
            score += 5.0
        if item.get("attachments"):
            score += 4.0
    else:
        # Weekly boosts freshness, attachments, capital sub-tags
        if set(item.get("tags") or []) & _CAPITAL_TAGS:
            score += 3.0
        if item.get("attachments"):
            score += 2.0

    return (bucket, score, eff_str)


def select_digest_items(
    items: list[dict[str, Any]],
    *,
    period: str,
    key: str,
    limit: int | None = None,
    reference_date: date | None = None,
) -> tuple[list[dict[str, Any]], date, date]:
    """Select balanced 5-track items for a weekly or monthly digest with under_the_radar tags."""
    if period not in ("weekly", "monthly"):
        raise ValueError(f"Unsupported digest period: {period}")

    target_limit = limit if limit is not None else (
        WEEKLY_DEFAULT_LIMIT if period == "weekly" else MONTHLY_DEFAULT_LIMIT
    )
    window_start, window_end = compute_date_window(period, key, reference_date=reference_date)
    base_quotas = WEEKLY_QUOTAS if period == "weekly" else MONTHLY_QUOTAS
    quotas = _scale_quotas(base_quotas, target_limit)

    # 1. Filter out downvoted items and heavily downweighted noise
    eligible: list[dict[str, Any]] = []
    for it in items:
        fb = it.get("feedback")
        if isinstance(fb, dict) and fb.get("vote") == "down":
            continue
        if int(it.get("weight_delta") or 0) <= -20:
            continue
        # Do not pick items dated strictly after window_end
        pub_d = _parse_iso_date(it.get("published_at"))
        if pub_d is not None and pub_d > window_end:
            continue
        eligible.append(it)

    # Score & bucket by track
    scored_by_track: dict[str, list[tuple[tuple[int, float, str], dict[str, Any]]]] = {
        t: [] for t in TRACKS
    }
    for it in eligible:
        t = str(it.get("track") or "standard")
        if t not in scored_by_track:
            scored_by_track[t] = []
        rank_key = _digest_rank_score(
            it, period=period, window_start=window_start, window_end=window_end
        )
        scored_by_track[t].append((rank_key, it))

    for t in scored_by_track:
        scored_by_track[t].sort(key=lambda pair: pair[0], reverse=True)

    selected: list[dict[str, Any]] = []
    selected_keys: set[str] = set()
    source_counts: dict[str, int] = {}

    def _pick_from_pool(
        pool: list[tuple[tuple[int, float, str], dict[str, Any]]],
        need: int,
        *,
        max_per_source: int,
        require_in_window: bool,
    ) -> int:
        picked = 0
        for rank_key, it in pool:
            if picked >= need or len(selected) >= target_limit:
                break
            pk = str(it.get("project_key") or it.get("id") or "")
            if not pk or pk in selected_keys:
                continue
            if require_in_window and rank_key[0] < 3:
                continue
            sid = str(it.get("source_id") or "")
            if source_counts.get(sid, 0) >= max_per_source:
                continue
            selected.append(dict(it))
            selected_keys.add(pk)
            source_counts[sid] = source_counts.get(sid, 0) + 1
            picked += 1
        return picked

    # Pass 1: Fill per-track quotas preferring diverse sources (max 1/source first, then 2/source)
    track_picked: dict[str, int] = {t: 0 for t in TRACKS}
    for t in ("standard", "committee", "policy", "industry", "tech"):
        q = quotas.get(t, 0)
        if q <= 0:
            continue
        got = _pick_from_pool(scored_by_track.get(t, []), q, max_per_source=1, require_in_window=True)
        track_picked[t] += got
        if track_picked[t] < q:
            # Prefer a distinct source from extended lookback before doubling up on the same source
            got_ext1 = _pick_from_pool(
                scored_by_track.get(t, []), q - track_picked[t], max_per_source=1, require_in_window=False
            )
            track_picked[t] += got_ext1
        if track_picked[t] < q:
            got_div = _pick_from_pool(
                scored_by_track.get(t, []), q - track_picked[t], max_per_source=2, require_in_window=True
            )
            track_picked[t] += got_div
        if track_picked[t] < q:
            got2 = _pick_from_pool(
                scored_by_track.get(t, []), q - track_picked[t], max_per_source=2, require_in_window=False
            )
            track_picked[t] += got2
        if track_picked[t] < q:
            got3 = _pick_from_pool(
                scored_by_track.get(t, []), q - track_picked[t], max_per_source=5, require_in_window=False
            )
            track_picked[t] += got3

    # Pass 2: Flex-fill any remaining slots from highest-ranked remaining items across all tracks
    if len(selected) < target_limit:
        all_remaining: list[tuple[tuple[int, float, str], dict[str, Any]]] = []
        for pool in scored_by_track.values():
            all_remaining.extend(pool)
        all_remaining.sort(key=lambda pair: pair[0], reverse=True)
        _pick_from_pool(all_remaining, target_limit - len(selected), max_per_source=3, require_in_window=True)
    if len(selected) < target_limit:
        _pick_from_pool(all_remaining, target_limit - len(selected), max_per_source=6, require_in_window=False)

    # Tag 3-4 high-signal non-mainstream items as "under_the_radar" (4-5 for monthly)
    target_utr = min(4 if period == "weekly" else 5, max(1, len(selected) // 3))
    utr_indices = [idx for idx, it in enumerate(selected) if is_under_the_radar_candidate(it)]

    # Sort UTR candidates preferring standards/committee/policy niche registries & open-source gems
    utr_indices.sort(
        key=lambda i: (
            1 if selected[i].get("track") in ("standard", "committee", "policy") else 0,
            int(selected[i].get("score") or 0),
        ),
        reverse=True,
    )
    chosen_utr = set(utr_indices[:target_utr])

    # If fewer than 3 natural UTR candidates in selected, promote highest-scoring standard/committee/tech items
    if len(chosen_utr) < min(3, len(selected)):
        for idx in range(len(selected) - 1, -1, -1):
            if idx not in chosen_utr:
                chosen_utr.add(idx)
                if len(chosen_utr) >= min(3, len(selected)):
                    break

    # Order cleanly: core_must_read first (by track order & score), then under_the_radar
    track_order = {"standard": 0, "committee": 1, "policy": 2, "industry": 3, "tech": 4}
    annotated: list[dict[str, Any]] = []
    for idx, it in enumerate(selected):
        it["section"] = "under_the_radar" if idx in chosen_utr else "core_must_read"
        annotated.append(it)

    annotated.sort(
        key=lambda it: (
            0 if it["section"] == "core_must_read" else 1,
            track_order.get(str(it.get("track") or ""), 9),
            -int(it.get("score") or 0),
        )
    )
    for rank, it in enumerate(annotated, start=1):
        it["rank"] = rank

    return annotated, window_start, window_end


def render_baseline_report(manifest: dict[str, Any]) -> str:
    """Render a structured baseline editorial REPORT.md from manifest data."""
    period_cn = "周报" if manifest["period"] == "weekly" else "月报"
    title = manifest["title"]
    date_range = manifest["date_range"]
    items: list[dict[str, Any]] = manifest.get("items") or []
    tc = manifest.get("track_counts") or {}

    track_summary = " · ".join(
        f"{TRACK_CN.get(t, t)} {tc.get(t, 0)}" for t in ("standard", "committee", "policy", "industry", "tech")
    )
    core_items = [it for it in items if it.get("section") != "under_the_radar"]
    utr_items = [it for it in items if it.get("section") == "under_the_radar"]

    lines: list[str] = [
        f"# {title}",
        "",
        f"> **统计周期**：{date_range} | **类型**：{period_cn} | **收录条目**：{len(items)} 条（已归档全文 {manifest.get('archived_count', 0)} 条）",
        f"> **赛道分布**：{track_summary}",
        "",
        "## 一、核心必读动态",
        "",
    ]

    for t in ("standard", "committee", "policy", "industry", "tech"):
        group = [it for it in core_items if it.get("track") == t]
        if not group:
            continue
        lines.append(f"### {TRACK_CN.get(t, t)}")
        lines.append("")
        for it in group:
            code_prefix = f"`{it['std_code'] or it['plan_code']}` " if (it.get("std_code") or it.get("plan_code")) else ""
            pub = it.get("published_at") or "-"
            status = it.get("status") or "动态"
            lines.append(
                f"- **[{it['rank']:02d}] {code_prefix}[{it['title']}]({it['url']})**（{it.get('source_name')} · {pub} · {status}）"
            )
            if it.get("summary"):
                lines.append(f"  - {clean_text(it['summary'], max_len=220)}")
        lines.append("")

    if utr_items:
        lines.extend(["## 二、防遗漏盲区（Under the Radar）", ""])
        for it in utr_items:
            code_prefix = f"`{it['std_code'] or it['plan_code']}` " if (it.get("std_code") or it.get("plan_code")) else ""
            pub = it.get("published_at") or "-"
            lines.append(
                f"- **[{it['rank']:02d}] [{TRACK_CN.get(it.get('track', ''), it.get('track', ''))}] "
                f"{code_prefix}[{it['title']}]({it['url']})**（{it.get('source_name')} · {pub}）"
            )
            if it.get("summary"):
                lines.append(f"  - {clean_text(it['summary'], max_len=220)}")
        lines.append("")

    lines.extend(
        [
            "## 三、本期收录原文清单",
            "",
            "| 序号 | 板块 | 赛道 | 日期 | 标题 | 来源 | 归档通道 |",
            "| :---: | :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
    )
    for it in items:
        sec_lbl = "防遗漏盲区" if it.get("section") == "under_the_radar" else "核心必读"
        track_lbl = TRACK_CN.get(str(it.get("track") or ""), str(it.get("track") or ""))
        pub = it.get("published_at") or "-"
        via = it.get("fetched_via") or "未归档"
        if it.get("has_pdf"):
            via = f"{via} + PDF"
        safe_title = str(it.get("title") or "").replace("|", "\\|")
        lines.append(
            f"| {it['rank']:02d} | {sec_lbl} | {track_lbl} | {pub} | [{safe_title}]({it['url']}) | {it.get('source_name') or '-'} | {via} |"
        )
    lines.append("")
    return "\n".join(lines)


def build_digest(
    storage: RadarStorage,
    *,
    period: str,
    key: str | None = None,
    limit: int | None = None,
    archive: bool = False,
    force: bool = False,
    force_report: bool = False,
    library_dir: str | Path | None = None,
    feedback_path: str | Path | None = None,
    fetcher: Fetcher = http_fetch,
    jina_delay: float = 1.0,
    reference_date: date | None = None,
) -> dict[str, Any]:
    """Build manifest.json, optionally archive full texts to sources/, and create baseline REPORT.md."""
    if period not in ("weekly", "monthly"):
        raise ValueError(f"Unsupported digest period: {period}")

    ref = reference_date or datetime.now().date()
    digest_key = key.strip() if key and key.strip() else default_digest_key(period, reference_date=ref)
    lib_root = Path(library_dir) if library_dir else DEFAULT_LIBRARY_DIR
    digest_dir = lib_root / period / digest_key
    sources_dir = digest_dir / "sources"
    digest_dir.mkdir(parents=True, exist_ok=True)

    # Load and score all projects using feedback profile
    fb_engine = FeedbackEngine(feedback_path=feedback_path)
    fb_profile = fb_engine.compute_profile()
    projects = storage.list_projects()
    scored_projects = apply_feedback_to_items(
        projects, fb_profile, fb_engine.votes, reference_date=ref
    )

    selected, window_start, window_end = select_digest_items(
        scored_projects,
        period=period,
        key=digest_key,
        limit=limit,
        reference_date=ref,
    )

    archive_results: list[ArchiveResult] = []
    archive_by_key: dict[str, ArchiveResult] = {}
    if archive and selected:
        archive_results = archive_items(
            selected,
            sources_dir,
            fetcher=fetcher,
            force=force,
            jina_delay=jina_delay,
        )
        archive_by_key = {r.project_key: r for r in archive_results}

    manifest_items: list[dict[str, Any]] = []
    track_counts = {t: 0 for t in TRACKS}
    archived_count = 0
    for it in selected:
        pk = str(it.get("project_key") or "")
        t = str(it.get("track") or "standard")
        track_counts[t] = track_counts.get(t, 0) + 1
        ar = archive_by_key.get(pk)
        local_atts = list(ar.local_attachments) if ar else []
        if ar is not None:
            archived_count += 1
        manifest_items.append(
            {
                "rank": int(it["rank"]),
                "section": str(it.get("section") or "core_must_read"),
                "project_key": pk,
                "track": t,
                "relevance": str(it.get("relevance") or "related"),
                "level": str(it.get("level") or ""),
                "std_code": str(it.get("std_code") or ""),
                "plan_code": str(it.get("plan_code") or ""),
                "status": str(it.get("status") or ""),
                "title": str(it.get("title") or ""),
                "summary": str(it.get("summary") or ""),
                "org": str(it.get("org") or ""),
                "drafting_orgs": list(it.get("drafting_orgs") or []),
                "source_id": str(it.get("source_id") or ""),
                "source_name": str(it.get("source_name") or ""),
                "published_at": it.get("published_at"),
                "url": str(it.get("url") or ""),
                "tags": list(it.get("tags") or []),
                "score": int(it.get("score") or 0),
                "archive_file": ar.relative_path if ar else "",
                "archived_file": ar.relative_path if ar else "",
                "fetched_via": ar.fetched_via if ar else "",
                "local_attachments": local_atts,
                "pdf_url": ar.pdf_url if ar else "",
                "has_pdf": bool(local_atts or (ar and ar.pdf_url)),
            }
        )

    period_cn = "周报" if period == "weekly" else "月报"
    date_range = f"{window_start.isoformat()} ~ {window_end.isoformat()}"
    utr_count = sum(1 for x in manifest_items if x["section"] == "under_the_radar")
    summary = (
        f"本期（{date_range}）精选 {len(manifest_items)} 条高信号动态（含 {utr_count} 条防遗漏盲区线索），"
        f"覆盖标准 {track_counts['standard']}、标委会 {track_counts['committee']}、"
        f"政策 {track_counts['policy']}、产业与资本 {track_counts['industry']}、前沿技术 {track_counts['tech']}。"
    )

    manifest: dict[str, Any] = {
        "version": 1,
        "period": period,
        "key": digest_key,
        "title": f"具身智能与标准动态{period_cn} · {digest_key}",
        "date_range": date_range,
        "window_start": window_start.isoformat(),
        "window_end": window_end.isoformat(),
        "generated_at": now_iso(),
        "item_count": len(manifest_items),
        "archived_count": archived_count,
        "track_counts": track_counts,
        "summary": summary,
        "items": manifest_items,
    }

    manifest_path = digest_dir / "manifest.json"
    _write_json_atomic(manifest_path, manifest)

    report_path = digest_dir / "REPORT.md"
    report_written = False
    if force_report or not report_path.is_file():
        baseline_md = render_baseline_report(manifest)
        tmp_rep = report_path.with_name(f".{report_path.name}.tmp.{os.getpid()}")
        tmp_rep.write_text(baseline_md, encoding="utf-8")
        os.replace(tmp_rep, report_path)
        report_written = True

    return {
        "digest_dir": digest_dir,
        "manifest_path": manifest_path,
        "report_path": report_path,
        "report_written": report_written,
        "manifest": manifest,
        "archive_results": archive_results,
    }


def render_special_template(manifest: dict[str, Any]) -> str:
    """Render a thesis-driven Special Dossier REPORT.md scaffold."""
    title = manifest.get("headline") or manifest["title"]
    deck = manifest.get("deck") or manifest.get("summary") or "围绕 3–4 个核心命题展开的跨源深度分析。"
    anchors = manifest.get("anchors") or []
    lines: list[str] = [
        f"# {title}",
        "",
        f"> {deck}",
        "",
    ]
    if anchors:
        lines.extend([f"**关键词锚点**：{' · '.join(str(a) for a in anchors)}", ""])
    lines.extend(
        [
            "## 一、核心判断与对照总表",
            "",
            "| 维度 | 主流路径 / 现有共识 | 实测约束 / 关键变化 | 证据来源 |",
            "| :--- | :--- | :--- | :--- |",
            "| 模型架构 | （待补） | （待补） | （待补） |",
            "| 硬件与系统 | （待补） | （待补） | （待补） |",
            "| 标准与合规 | （待补） | （待补） | （待补） |",
            "",
            "## 二、第一部分：模型分水岭与反方依据",
            "",
            "- 核心判断：",
            "- 支持证据：",
            "- 反方依据与限制条件：",
            "",
            "## 三、第二部分：硬件外壳、系统账与量产约束",
            "",
            "- 工程权衡（Trade-off）：",
            "",
            "## 四、第三部分：制度锚点与规模部署",
            "",
            "- 标准与政策衔接：",
            "",
            "## 五、开放分歧与下一步验证指标",
            "",
            "1. （待补可观测指标与时间窗口）",
            "",
        ]
    )
    return "\n".join(lines)


def build_special_digest(
    *,
    key: str,
    title: str,
    headline: str = "",
    deck: str = "",
    kicker: str = "深度专题 · SPECIAL DOSSIER",
    anchors: list[str] | None = None,
    free_full: bool = True,
    featured: bool = True,
    force_report: bool = False,
    library_dir: str | Path | None = None,
    reference_date: date | None = None,
) -> dict[str, Any]:
    """Scaffold a special dossier under library/specials/<key>/ without clobbering curated text."""
    digest_key = key.strip()
    if not digest_key:
        raise ValueError("Special digest requires a non-empty --key (e.g. 2026-12-embodied-inflection)")
    ref = reference_date or datetime.now().date()
    lib_root = Path(library_dir) if library_dir else DEFAULT_LIBRARY_DIR
    digest_dir = lib_root / "specials" / digest_key
    digest_dir.mkdir(parents=True, exist_ok=True)
    (digest_dir / "sources").mkdir(parents=True, exist_ok=True)

    manifest: dict[str, Any] = {
        "version": 1,
        "period": "special",
        "key": digest_key,
        "title": title.strip() or f"深度专题 · {digest_key}",
        "kicker": kicker.strip() or "深度专题 · SPECIAL DOSSIER",
        "headline": (headline or title).strip(),
        "deck": deck.strip(),
        "anchors": list(anchors or []),
        "date_range": ref.isoformat(),
        "generated_at": now_iso(),
        "featured": bool(featured),
        "free_full": bool(free_full),
        "item_count": 0,
        "archived_count": 0,
        "track_counts": {t: 0 for t in TRACKS},
        "summary": deck.strip() or title.strip(),
        "items": [],
    }
    manifest_path = digest_dir / "manifest.json"
    _write_json_atomic(manifest_path, manifest)

    report_path = digest_dir / "REPORT.md"
    report_written = False
    if force_report or not report_path.is_file():
        tmp_rep = report_path.with_name(f".{report_path.name}.tmp.{os.getpid()}")
        tmp_rep.write_text(render_special_template(manifest), encoding="utf-8")
        os.replace(tmp_rep, report_path)
        report_written = True

    return {
        "digest_dir": digest_dir,
        "manifest_path": manifest_path,
        "report_path": report_path,
        "report_written": report_written,
        "manifest": manifest,
        "archive_results": [],
    }


def _estimate_reading_time_min(markdown: str) -> int:
    """Estimate Chinese/English mixed reading time in minutes (~450 CJK chars or ~220 words/min)."""
    text = re.sub(r"```[\s\S]*?```", "", str(markdown or ""))
    cjk_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
    latin_words = len(re.findall(r"[A-Za-z0-9_]+", text))
    mins = (cjk_chars / 450.0) + (latin_words / 220.0)
    return max(1, int(round(mins))) if (cjk_chars or latin_words) else 1


def _extract_report_title_and_summary(markdown: str, fallback_title: str, fallback_summary: str) -> tuple[str, str]:
    title = fallback_title
    summary = fallback_summary
    for line in markdown.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            title = stripped[2:].strip()
            break
    # Extract first substantial paragraph or blockquote summary if available
    quote_lines: list[str] = []
    for line in markdown.splitlines():
        s = line.strip()
        if s.startswith(">"):
            txt = s.lstrip(">").strip()
            if txt:
                quote_lines.append(txt)
        elif quote_lines:
            break
    if quote_lines:
        joined = " ".join(quote_lines)
        if len(joined) >= 20:
            summary = clean_text(joined, max_len=280)
    return title, summary


def list_digests(library_dir: str | Path | None = None) -> dict[str, list[dict[str, Any]]]:
    """Scan library/weekly/*, library/monthly/*, and library/specials/* (newest first)."""
    lib_root = Path(library_dir) if library_dir else DEFAULT_LIBRARY_DIR
    result: dict[str, list[dict[str, Any]]] = {"weekly": [], "monthly": [], "special": []}

    period_dirs = (
        ("weekly", "weekly", "周报"),
        ("monthly", "monthly", "月报"),
        ("special", "specials", "专题"),
    )
    for period, folder_name, period_cn in period_dirs:
        pdir = lib_root / folder_name
        if not pdir.is_dir():
            continue
        entries: list[dict[str, Any]] = []
        for child in sorted(pdir.iterdir(), key=lambda p: p.name, reverse=True):
            if not child.is_dir() or child.name.startswith("."):
                continue
            report_path = child / "REPORT.md"
            manifest_path = child / "manifest.json"
            if not report_path.is_file() and not manifest_path.is_file():
                continue

            manifest: dict[str, Any] = {}
            if manifest_path.is_file():
                try:
                    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    manifest = {}

            markdown = ""
            if report_path.is_file():
                markdown = report_path.read_text(encoding="utf-8")

            key = str(manifest.get("key") or child.name)
            fallback_title = str(manifest.get("title") or f"具身智能与标准动态{period_cn} · {key}")
            fallback_summary = str(manifest.get("summary") or "")
            title, summary = _extract_report_title_and_summary(markdown, fallback_title, fallback_summary)

            headline = str(manifest.get("headline") or title).strip()
            deck = str(manifest.get("deck") or summary).strip()
            default_kicker = (
                "深度专题 · SPECIAL DOSSIER"
                if period == "special"
                else (f"周期周报 · {key}" if period == "weekly" else f"月度复盘 · {key}")
            )
            kicker = str(manifest.get("kicker") or default_kicker).strip()
            anchors = [
                str(a).strip()
                for a in (manifest.get("anchors") or [])
                if str(a).strip()
            ][:6]
            reading_time_min = int(
                manifest.get("reading_time_min") or _estimate_reading_time_min(markdown)
            )
            items = list(manifest.get("items") or [])
            archived_count = int(
                manifest.get("archived_count")
                or sum(1 for it in items if it.get("archive_file"))
            )
            entry: dict[str, Any] = {
                "key": key,
                "period": period,
                "title": title,
                "kicker": kicker,
                "headline": headline,
                "deck": deck,
                "anchors": anchors,
                "reading_time_min": reading_time_min,
                "featured": bool(manifest.get("featured", False)),
                "free_full": bool(manifest.get("free_full", period == "weekly")),
                "date_range": str(manifest.get("date_range") or ""),
                "item_count": int(manifest.get("item_count") or len(items)),
                "archived_count": archived_count,
                "track_counts": dict(manifest.get("track_counts") or {}),
                "summary": summary,
                "markdown": markdown,
                "items": items,
                "generated_at": str(manifest.get("generated_at") or ""),
            }
            entries.append(entry)
        result[period] = entries

    return result

"""Config loading, precision noise filtering, relevance classification, and update orchestration."""

from __future__ import annotations

import concurrent.futures
import functools
import json
import re
import threading
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .adapters import Fetcher, fetch_source, http_fetch
from .exporter import export_all
from .models import (
    AdapterResult,
    NormalizedItem,
    RawItem,
    SourceConfig,
    SourceRunReport,
    StatusChange,
    UpdateReport,
    clean_text,
    compute_project_key,
    dedupe_attachments,
    dedupe_str_list,
    extract_codes_from_text,
    normalize_code,
    normalize_status,
    normalize_title_key,
    now_iso,
    safe_url,
    stage_rank,
)
from .storage import RadarStorage

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "sources.json"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "site" / "data"

TRACK_DEFAULT_STATUS: dict[str, str] = {
    "committee": "标委会动态", "standard": "标准动态", "policy": "政策发布",
    "industry": "产业动态", "tech": "前沿动态",
}

DEFAULT_INDUSTRY_TAG_KEYWORDS: dict[str, list[str]] = {
    "融资": ["融资", "领投", "跟投", "估值", "轮融资", "天使轮", "Pre-A", "A轮", "B轮", "C轮", "raises", "raised", "funding", "series a", "series b", "series c", "seed round", "valuation", "investment", "venture"],
    "并购": ["并购", "收购", "兼并", "acquisition", "acquires", "acquired", "merger", "buyout"],
    "IPO": ["IPO", "上市", "招股书", "挂牌", "港交所", "科创板", "创业板", "纳斯达克", "going public"],
    "量产": ["量产", "下线", "交付", "产线", "年产", "产能", "工厂", "mass production", "manufacturing", "factory", "production line", "ships", "delivery"],
    "商业化": ["商业化", "落地", "订单", "签约", "部署", "合作", "进厂", "试点", "commercial", "commercialization", "deployment", "deploy", "deployed", "partnership", "customer", "contract"],
    "供应链": ["供应链", "减速器", "丝杠", "行星滚柱丝杠", "空心杯", "伺服", "执行器", "力矩传感器", "六维力", "触觉传感器", "电机", "芯片", "supply chain", "actuator", "sensor", "component"],
    "新品发布": ["新品", "发布新一代", "正式发布", "首发", "全新一代", "亮相", "unveils", "unveil", "launches", "introduces", "announces", "new robot", "next-generation"],
}

_ASCII_WORD_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\s\-/._+]*[A-Za-z0-9]$|^[A-Za-z0-9]+$")


@dataclass
class CompiledKeyword:
    raw: str
    pattern: re.Pattern[str] | None
    lower: str

    def matches(self, text: str, text_lower: str) -> bool:
        return (self.pattern.search(text) is not None) if self.pattern is not None else (self.lower in text_lower)


@functools.lru_cache(maxsize=2048)
def _compile_keyword(kw: str) -> CompiledKeyword | None:
    cleaned = kw.strip()
    if not cleaned:
        return None
    if _ASCII_WORD_RE.match(cleaned):
        escaped = re.escape(cleaned).replace(r"\ ", r"\s+")
        plural = "s?" if (len(cleaned) >= 5 and cleaned[-1].isalpha() and cleaned[-1].lower() != "s") else ""
        return CompiledKeyword(cleaned, re.compile(rf"(?<![A-Za-z0-9]){escaped}{plural}(?![A-Za-z0-9])", re.I), cleaned.lower())
    return CompiledKeyword(cleaned, None, cleaned.lower())


@functools.lru_cache(maxsize=512)
def _compile_regex_tuple(patterns: tuple[str, ...]) -> tuple[re.Pattern[str], ...]:
    out: list[re.Pattern[str]] = []
    for p in patterns:
        if p.strip():
            try:
                out.append(re.compile(p, re.I))
            except re.error:
                continue
    return tuple(out)


def _compile_regex_list(patterns: list[str] | None) -> list[re.Pattern[str]]:
    return list(_compile_regex_tuple(tuple(str(p) for p in (patterns or []) if isinstance(p, str))))


@dataclass
class FilteringRules:
    core_keywords: list[CompiledKeyword] = field(default_factory=list)
    related_keywords: list[CompiledKeyword] = field(default_factory=list)
    stage_keywords: list[tuple[str, list[CompiledKeyword]]] = field(default_factory=list)
    industry_tag_keywords: list[tuple[str, list[CompiledKeyword]]] = field(default_factory=list)
    exclude_url_patterns: list[re.Pattern[str]] = field(default_factory=list)
    exclude_title_patterns: list[re.Pattern[str]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> FilteringRules:
        cfg = data or {}
        comp_list = lambda seq: [k for x in (seq or []) if (k := _compile_keyword(str(x)))]
        stage_raw = cfg.get("stage_keywords") or {}
        stage_entries: list[tuple[str, list[CompiledKeyword]]] = []
        if isinstance(stage_raw, dict):
            for label, phrases in sorted(stage_raw.items(), key=lambda kv: stage_rank(kv[0]), reverse=True):
                plist = [phrases] if isinstance(phrases, str) else list(phrases or [])
                if compiled := comp_list(plist):
                    stage_entries.append((normalize_status(label) or str(label), compiled))

        ind_raw = cfg.get("industry_tag_keywords")
        if ind_raw is None:
            ind_raw = cfg.get("capital_keywords")
        if ind_raw is None:
            ind_raw = DEFAULT_INDUSTRY_TAG_KEYWORDS
        industry_entries: list[tuple[str, list[CompiledKeyword]]] = []
        if isinstance(ind_raw, dict):
            for tag_label, phrases in ind_raw.items():
                plist = [phrases] if isinstance(phrases, str) else list(phrases or [])
                if compiled := comp_list(plist):
                    industry_entries.append((str(tag_label).strip(), compiled))

        excl_title_raw = list(cfg.get("exclude_title_patterns") or [])
        if isinstance(cfg.get("anti_fluff_patterns"), list):
            excl_title_raw.extend(cfg["anti_fluff_patterns"])
        return cls(
            core_keywords=comp_list(cfg.get("core_keywords")),
            related_keywords=comp_list(cfg.get("related_keywords")),
            stage_keywords=stage_entries,
            industry_tag_keywords=industry_entries,
            exclude_url_patterns=_compile_regex_list(cfg.get("exclude_url_patterns")),
            exclude_title_patterns=_compile_regex_list(excl_title_raw),
        )


@dataclass
class RadarConfig:
    filtering: FilteringRules
    sources: list[SourceConfig]


def load_config(config_path: str | Path | None = None) -> RadarConfig:
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    if not path.is_file():
        raise FileNotFoundError(f"Sources configuration not found: {path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    return RadarConfig(
        filtering=FilteringRules.from_dict(raw.get("filtering")),
        sources=[SourceConfig.from_dict(s) for s in (raw.get("sources") or [])],
    )


def classify_item(raw: RawItem, source: SourceConfig, rules: FilteringRules) -> NormalizedItem | None:
    url, title = safe_url(raw.url), clean_text(raw.title)
    if not url or len(title) < 4:
        return None

    per_src_url = _compile_regex_tuple(tuple(str(x) for x in (source.params.get("exclude_url_patterns") or []) if isinstance(x, str)))
    per_src_ttl = _compile_regex_tuple(tuple(str(x) for x in (source.params.get("exclude_title_patterns") or []) if isinstance(x, str)))
    if any(p.search(url) for p in rules.exclude_url_patterns) or any(p.search(url) for p in per_src_url):
        return None
    if any(p.search(title) for p in rules.exclude_title_patterns) or any(p.search(title) for p in per_src_ttl):
        return None

    match_blob = " ".join(p for p in (title, raw.summary, raw.extra_text, " ".join(raw.tags)) if p)
    match_blob_lower = match_blob.lower()
    matched_core = [kw.raw for kw in rules.core_keywords if kw.matches(match_blob, match_blob_lower)]
    matched_related = [kw.raw for kw in rules.related_keywords if kw.matches(match_blob, match_blob_lower)]

    if source.require_domain_match:
        if not matched_core and not matched_related:
            return None
        relevance = "core" if matched_core else "related"
    elif matched_core or str(source.params.get("default_relevance") or "").lower() == "core":
        relevance = "core"
    else:
        src_blob = f"{source.name} {source.notes}"
        src_low = src_blob.lower()
        relevance = "core" if any(kw.matches(src_blob, src_low) for kw in rules.core_keywords) else "related"

    if str(source.params.get("min_relevance") or "").strip().lower() == "core" and relevance != "core":
        return None

    req_kw_raw = source.params.get("require_keywords") or source.params.get("must_match_any")
    if isinstance(req_kw_raw, list) and req_kw_raw:
        compiled_req = [k for x in req_kw_raw if (k := _compile_keyword(str(x)))]
        if compiled_req and not any(k.matches(match_blob, match_blob_lower) for k in compiled_req):
            return None

    std_code, plan_code = normalize_code(raw.std_code), normalize_code(raw.plan_code)
    if not std_code or not plan_code:
        ext_std, ext_plan = extract_codes_from_text(f"{title} {raw.summary}")
        std_code = std_code or ext_std
        plan_code = plan_code or ext_plan

    status = normalize_status(raw.status)
    stage_blob = f"{title} {raw.summary}"
    stage_low = stage_blob.lower()
    if not status and source.track in ("standard", "committee", "policy"):
        for stage_label, keywords in rules.stage_keywords:
            if any(kw.matches(stage_blob, stage_low) for kw in keywords):
                status = stage_label
                break
    status = status or normalize_status(source.params.get("default_status")) or TRACK_DEFAULT_STATUS.get(source.track, "动态")

    industry_tags = [
        tag_label for tag_label, keywords in rules.industry_tag_keywords
        if any(kw.matches(stage_blob, stage_low) for kw in keywords)
    ] if (source.track == "industry" and rules.industry_tag_keywords) else []

    return NormalizedItem(
        project_key=compute_project_key(std_code=std_code, plan_code=plan_code, title=title, url=url),
        source_id=source.id, source_name=source.name, track=source.track, relevance=relevance,
        level=clean_text(raw.level) or source.level, std_code=std_code, plan_code=plan_code,
        status=status, title=title, title_norm=normalize_title_key(title),
        summary=clean_text(raw.summary, max_len=400), org=clean_text(raw.org) or source.name,
        drafting_orgs=dedupe_str_list(raw.drafting_orgs), published_at=raw.published_at,
        url=url, attachments=dedupe_attachments(raw.attachments),
        tags=dedupe_str_list(raw.tags + industry_tags + matched_core[:4] + matched_related[:3]),
        raw_payload=raw.raw_payload,
    )


def run_update(
    *,
    config_path: str | Path | None = None,
    db_path: str | Path | None = None,
    output_dir: str | Path | None = DEFAULT_OUTPUT_DIR,
    source_ids: list[str] | None = None,
    enrich_details: bool = False,
    fetcher: Fetcher | None = None,
    max_workers: int = 4,
    export: bool = True,
    feedback_path: str | Path | None = None,
    library_dir: str | Path | None = None,
) -> UpdateReport:
    config = load_config(config_path)
    active_fetcher = fetcher if fetcher is not None else http_fetch
    if source_ids:
        requested = set(source_ids)
        target_sources = [s for s in config.sources if s.id in requested]
        if unknown := (requested - {s.id for s in target_sources}):
            raise ValueError(f"Unknown source id(s): {', '.join(sorted(unknown))}")
    else:
        target_sources = [s for s in config.sources if s.enabled]

    started_at = now_iso()
    results_by_id: dict[str, AdapterResult] = {}
    if max_workers > 1 and len(target_sources) > 1:
        host_sems: dict[str, threading.BoundedSemaphore] = {}
        sem_lock = threading.Lock()

        def _fetch_limited(src: SourceConfig) -> AdapterResult:
            host = (urllib.parse.urlsplit(src.url).hostname or "").lower()
            cap = 1 if host in ("std.miit.gov.cn", "www.miit.gov.cn", "miittc1.caict.ac.cn") else (2 if host.endswith((".samr.gov.cn", ".sac.gov.cn")) else 3)
            with sem_lock:
                sem = host_sems.setdefault(host, threading.BoundedSemaphore(cap))
            with sem:
                return fetch_source(src, fetcher=active_fetcher, enrich_details=enrich_details)

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(max_workers, len(target_sources))) as pool:
            fmap = {pool.submit(_fetch_limited, src): src for src in target_sources}
            for fut in concurrent.futures.as_completed(fmap):
                src = fmap[fut]
                try:
                    results_by_id[src.id] = fut.result()
                except Exception as exc:  # pragma: no cover
                    results_by_id[src.id] = AdapterResult(items=[], http_status=None, latency_ms=0, error=str(exc), fetched_count=0)
    else:
        for src in target_sources:
            results_by_id[src.id] = fetch_source(src, fetcher=active_fetcher, enrich_details=enrich_details)

    source_reports: list[SourceRunReport] = []
    all_status_changes: list[StatusChange] = []
    total_new = 0

    with RadarStorage(db_path) as storage:
        storage.sync_sources(config.sources)
        run_id = storage.start_run(total_sources=len(target_sources), started_at=started_at)
        for src in target_sources:
            res, checked_at = results_by_id[src.id], now_iso()
            kept_count = new_count = 0
            if not res.error:
                for raw_item in res.items:
                    norm = classify_item(raw_item, src, config.filtering)
                    if norm is None:
                        continue
                    kept_count += 1
                    _, is_new, sc = storage.upsert_item(norm, run_id=run_id, seen_at=checked_at, source_adapter=src.adapter)
                    if is_new:
                        new_count += 1
                        total_new += 1
                    if sc is not None:
                        all_status_changes.append(sc)
            source_reports.append(
                storage.record_source_run(
                    run_id, src, http_status=res.http_status, latency_ms=res.latency_ms,
                    fetched_count=res.raw_count, kept_count=kept_count, new_count=new_count,
                    error=res.error, checked_at=checked_at,
                )
            )
        finished_at = now_iso()
        storage.finish_run(
            run_id,
            healthy_sources=sum(1 for r in source_reports if r.status == "ok"),
            degraded_sources=sum(1 for r in source_reports if r.status == "degraded"),
            error_sources=sum(1 for r in source_reports if r.status == "error"),
            new_items_count=total_new,
            status_changes_count=len(all_status_changes),
            finished_at=finished_at,
        )
        exported_dir = None
        if export and output_dir is not None:
            export_all(storage, output_dir, generated_at=finished_at, run_id=run_id, feedback_path=feedback_path, library_dir=library_dir)
            exported_dir = str(Path(output_dir))
        stats = storage.get_stats()

    return UpdateReport(
        run_id=run_id, generated_at=finished_at, source_reports=source_reports,
        new_items_count=total_new, status_changes_count=len(all_status_changes),
        status_changes=all_status_changes, total_projects=stats["total_projects"],
        total_items=stats["total_items"], output_dir=exported_dir,
    )

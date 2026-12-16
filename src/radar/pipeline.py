"""Config loading, precision noise filtering, relevance classification, and update orchestration."""

from __future__ import annotations

import concurrent.futures
import json
import re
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
    "committee": "标委会动态",
    "standard": "标准动态",
    "policy": "政策发布",
    "tech": "前沿动态",
}

_ASCII_WORD_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\s\-/._+]*[A-Za-z0-9]$|^[A-Za-z0-9]+$")


@dataclass
class CompiledKeyword:
    raw: str
    pattern: re.Pattern[str] | None
    lower: str

    def matches(self, text: str, text_lower: str) -> bool:
        if self.pattern is not None:
            return self.pattern.search(text) is not None
        return self.lower in text_lower


def _compile_keyword(kw: str) -> CompiledKeyword | None:
    cleaned = kw.strip()
    if not cleaned:
        return None
    if _ASCII_WORD_RE.match(cleaned):
        # Word-boundary matching prevents short ASCII tokens like "vla" or "ai" from matching substrings.
        # For English words/phrases >= 5 chars ending in a non-'s' letter, allow optional plural 's'.
        escaped = re.escape(cleaned).replace(r"\ ", r"\s+")
        plural_suffix = "s?" if (len(cleaned) >= 5 and cleaned[-1].isalpha() and cleaned[-1].lower() != "s") else ""
        pat = re.compile(rf"(?<![A-Za-z0-9]){escaped}{plural_suffix}(?![A-Za-z0-9])", re.IGNORECASE)
        return CompiledKeyword(raw=cleaned, pattern=pat, lower=cleaned.lower())
    return CompiledKeyword(raw=cleaned, pattern=None, lower=cleaned.lower())


def _compile_regex_list(patterns: list[str] | None) -> list[re.Pattern[str]]:
    compiled: list[re.Pattern[str]] = []
    for p in patterns or []:
        if isinstance(p, str) and p.strip():
            try:
                compiled.append(re.compile(p, re.IGNORECASE))
            except re.error:
                continue
    return compiled


@dataclass
class FilteringRules:
    core_keywords: list[CompiledKeyword] = field(default_factory=list)
    related_keywords: list[CompiledKeyword] = field(default_factory=list)
    stage_keywords: list[tuple[str, list[CompiledKeyword]]] = field(default_factory=list)
    exclude_url_patterns: list[re.Pattern[str]] = field(default_factory=list)
    exclude_title_patterns: list[re.Pattern[str]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> FilteringRules:
        cfg = data or {}
        core = [k for k in (_compile_keyword(str(x)) for x in cfg.get("core_keywords") or []) if k]
        related = [k for k in (_compile_keyword(str(x)) for x in cfg.get("related_keywords") or []) if k]

        stage_raw = cfg.get("stage_keywords") or {}
        stage_entries: list[tuple[str, list[CompiledKeyword]]] = []
        if isinstance(stage_raw, dict):
            # Sort stages by descending lifecycle specificity so e.g. 废止/现行/征求意见 take priority
            ordered = sorted(
                stage_raw.items(),
                key=lambda kv: stage_rank(kv[0]),
                reverse=True,
            )
            for label, phrases in ordered:
                phrase_list = [phrases] if isinstance(phrases, str) else list(phrases or [])
                compiled = [k for k in (_compile_keyword(str(p)) for p in phrase_list) if k]
                if compiled:
                    stage_entries.append((normalize_status(label) or str(label), compiled))

        return cls(
            core_keywords=core,
            related_keywords=related,
            stage_keywords=stage_entries,
            exclude_url_patterns=_compile_regex_list(cfg.get("exclude_url_patterns")),
            exclude_title_patterns=_compile_regex_list(cfg.get("exclude_title_patterns")),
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
    filtering = FilteringRules.from_dict(raw.get("filtering"))
    sources = [SourceConfig.from_dict(s) for s in raw.get("sources") or []]
    return RadarConfig(filtering=filtering, sources=sources)


def classify_item(
    raw: RawItem,
    source: SourceConfig,
    rules: FilteringRules,
) -> NormalizedItem | None:
    """Filter noise, classify relevance (core|related), infer lifecycle stage, and normalize."""
    url = safe_url(raw.url)
    title = clean_text(raw.title)
    if not url or len(title) < 4:
        return None

    # 1. Global + per-source exclusion checks
    per_src_excl_url = _compile_regex_list(source.params.get("exclude_url_patterns"))
    per_src_excl_title = _compile_regex_list(source.params.get("exclude_title_patterns"))

    for pat in rules.exclude_url_patterns + per_src_excl_url:
        if pat.search(url):
            return None
    for pat in rules.exclude_title_patterns + per_src_excl_title:
        if pat.search(title):
            return None

    # 2. Domain relevance matching
    match_blob = " ".join(
        part
        for part in [
            title,
            raw.summary,
            raw.extra_text,
            " ".join(raw.tags),
        ]
        if part
    )
    match_blob_lower = match_blob.lower()

    matched_core = [kw.raw for kw in rules.core_keywords if kw.matches(match_blob, match_blob_lower)]
    matched_related = [
        kw.raw for kw in rules.related_keywords if kw.matches(match_blob, match_blob_lower)
    ]

    if source.require_domain_match:
        if not matched_core and not matched_related:
            return None
        relevance = "core" if matched_core else "related"
    else:
        if matched_core:
            relevance = "core"
        elif str(source.params.get("default_relevance") or "").lower() == "core":
            relevance = "core"
        else:
            # Also check source name/notes for dedicated embodied/humanoid sources
            src_blob = f"{source.name} {source.notes}"
            src_core = any(kw.matches(src_blob, src_blob.lower()) for kw in rules.core_keywords)
            relevance = "core" if src_core else "related"

    # Enforce per-source minimum relevance threshold (e.g., min_relevance="core" on broad tech blogs)
    min_rel = str(source.params.get("min_relevance") or "").strip().lower()
    if min_rel == "core" and relevance != "core":
        return None

    # 3. Extract codes if adapter did not provide them
    std_code = normalize_code(raw.std_code)
    plan_code = normalize_code(raw.plan_code)
    if not std_code or not plan_code:
        ext_std, ext_plan = extract_codes_from_text(f"{title} {raw.summary}")
        if not std_code:
            std_code = ext_std
        if not plan_code:
            plan_code = ext_plan

    # 4. Stage / status classification
    status = normalize_status(raw.status)
    stage_blob = f"{title} {raw.summary}"
    stage_blob_lower = stage_blob.lower()
    if not status:
        for stage_label, keywords in rules.stage_keywords:
            if any(kw.matches(stage_blob, stage_blob_lower) for kw in keywords):
                status = stage_label
                break
    if not status:
        status = (
            normalize_status(source.params.get("default_status"))
            or TRACK_DEFAULT_STATUS.get(source.track, "动态")
        )

    # 5. Compute project identity key and clean fields
    project_key = compute_project_key(
        std_code=std_code,
        plan_code=plan_code,
        title=title,
        url=url,
    )
    title_norm = normalize_title_key(title)
    level = clean_text(raw.level) or source.level
    summary = clean_text(raw.summary, max_len=400)
    org = clean_text(raw.org) or source.name
    drafting_orgs = dedupe_str_list(raw.drafting_orgs)
    attachments = dedupe_attachments(raw.attachments)
    tags = dedupe_str_list(raw.tags + matched_core[:4] + matched_related[:3])

    return NormalizedItem(
        project_key=project_key,
        source_id=source.id,
        source_name=source.name,
        track=source.track,
        relevance=relevance,
        level=level,
        std_code=std_code,
        plan_code=plan_code,
        status=status,
        title=title,
        title_norm=title_norm,
        summary=summary,
        org=org,
        drafting_orgs=drafting_orgs,
        published_at=raw.published_at,
        url=url,
        attachments=attachments,
        tags=tags,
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
) -> UpdateReport:
    """Execute full fetch -> filter -> merge -> SQLite -> static JSON export pipeline."""
    config = load_config(config_path)
    active_fetcher = fetcher if fetcher is not None else http_fetch

    if source_ids:
        requested = set(source_ids)
        target_sources = [s for s in config.sources if s.id in requested]
        unknown = requested - {s.id for s in target_sources}
        if unknown:
            raise ValueError(f"Unknown source id(s): {', '.join(sorted(unknown))}")
    else:
        target_sources = [s for s in config.sources if s.enabled]

    started_at = now_iso()

    # Fetch all target sources (concurrently when >1 worker and >1 source)
    results_by_id: dict[str, AdapterResult] = {}
    if max_workers > 1 and len(target_sources) > 1:
        with concurrent.futures.ThreadPoolExecutor(
            max_workers=min(max_workers, len(target_sources))
        ) as pool:
            future_map = {
                pool.submit(
                    fetch_source,
                    src,
                    fetcher=active_fetcher,
                    enrich_details=enrich_details,
                ): src
                for src in target_sources
            }
            for fut in concurrent.futures.as_completed(future_map):
                src = future_map[fut]
                try:
                    results_by_id[src.id] = fut.result()
                except Exception as exc:  # pragma: no cover
                    results_by_id[src.id] = AdapterResult(
                        items=[], http_status=None, latency_ms=0, error=str(exc), fetched_count=0
                    )
    else:
        for src in target_sources:
            results_by_id[src.id] = fetch_source(
                src, fetcher=active_fetcher, enrich_details=enrich_details
            )

    source_reports: list[SourceRunReport] = []
    all_status_changes: list[StatusChange] = []
    total_new_projects = 0

    with RadarStorage(db_path) as storage:
        storage.sync_sources(config.sources)
        run_id = storage.start_run(total_sources=len(target_sources), started_at=started_at)

        for src in target_sources:
            res = results_by_id[src.id]
            checked_at = now_iso()
            kept_count = 0
            new_count = 0

            if not res.error:
                for raw_item in res.items:
                    norm = classify_item(raw_item, src, config.filtering)
                    if norm is None:
                        continue
                    kept_count += 1
                    _, is_new, status_change = storage.upsert_item(
                        norm,
                        run_id=run_id,
                        seen_at=checked_at,
                        source_adapter=src.adapter,
                    )
                    if is_new:
                        new_count += 1
                        total_new_projects += 1
                    if status_change is not None:
                        all_status_changes.append(status_change)

            report = storage.record_source_run(
                run_id,
                src,
                http_status=res.http_status,
                latency_ms=res.latency_ms,
                fetched_count=res.raw_count,
                kept_count=kept_count,
                new_count=new_count,
                error=res.error,
                checked_at=checked_at,
            )
            source_reports.append(report)

        finished_at = now_iso()
        storage.finish_run(
            run_id,
            healthy_sources=sum(1 for r in source_reports if r.status == "ok"),
            degraded_sources=sum(1 for r in source_reports if r.status == "degraded"),
            error_sources=sum(1 for r in source_reports if r.status == "error"),
            new_items_count=total_new_projects,
            status_changes_count=len(all_status_changes),
            finished_at=finished_at,
        )

        exported_dir: str | None = None
        if export and output_dir is not None:
            export_all(storage, output_dir, generated_at=finished_at, run_id=run_id)
            exported_dir = str(Path(output_dir))

        stats = storage.get_stats()

    return UpdateReport(
        run_id=run_id,
        generated_at=finished_at,
        source_reports=source_reports,
        new_items_count=total_new_projects,
        status_changes_count=len(all_status_changes),
        status_changes=all_status_changes,
        total_projects=stats["total_projects"],
        total_items=stats["total_items"],
        output_dir=exported_dir,
    )

"""Config loading, precision noise filtering, relevance classification, and update orchestration."""
from __future__ import annotations
import concurrent.futures, contextlib, functools, json, re, threading, urllib.parse
from dataclasses import dataclass, field, make_dataclass
from pathlib import Path
from typing import Any
from .adapters import Fetcher, fetch_source, http_fetch
from .models import (AdapterResult, NormalizedItem, RawItem, SourceConfig, UpdateReport, clean_text, compute_project_key,
                     dedupe_attachments, dedupe_str_list, extract_codes_from_text, normalize_code, normalize_status,
                     normalize_title_key, now_iso, safe_url, stage_rank)
from .storage import RadarStorage

PROJECT_ROOT = Path(__file__).resolve().parents[2]; DEFAULT_CONFIG_PATH, DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "config" / "sources.json", PROJECT_ROOT / "site" / "data"
TRACK_DEFAULT_STATUS = {"committee": "标委会动态", "standard": "标准动态", "policy": "政策发布",
                        "industry": "产业动态", "tech": "前沿动态"}
DEFAULT_INDUSTRY_TAG_KEYWORDS: dict[str, list[str]] = {k: v.split("|") for k, v in (
    ("融资", "融资|领投|跟投|估值|轮融资|天使轮|Pre-A|A轮|B轮|C轮|raises|raised"
             "|funding|series a|series b|series c|seed round|valuation|investment|venture"),
    ("并购", "并购|收购|兼并|acquisition|acquires|acquired|merger|buyout"),
    ("IPO", "IPO|上市|招股书|挂牌|港交所|科创板|创业板|纳斯达克|going public"),
    ("量产", "量产|下线|交付|产线|年产|产能|工厂|mass production|manufacturing|factory|production line|ships|delivery"),
    ("商业化", "商业化|落地|订单|签约|部署|合作|进厂|试点|commercial|commercialization|deployment|deploy|deployed|partnership|customer|contract"),
    ("供应链", "供应链|减速器|丝杠|行星滚柱丝杠|空心杯|伺服|执行器|力矩传感器|六维力|触觉传感器|电机|芯片|supply chain|actuator|sensor|component"),
    ("新品发布", "新品|发布新一代|正式发布|首发|全新一代|亮相|unveils|unveil|launches|introduces|announces|new robot|next-generation"),
)}; _ASCII_WORD_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\s\-/._+]*[A-Za-z0-9]$|^[A-Za-z0-9]+$"); CompiledKeyword = make_dataclass(
    "CompiledKeyword", ["raw", "pattern", "lower", ("rx_src", str, "")],
    namespace={"matches": lambda s, txt, low: (s.pattern.search(txt) is not None) if s.pattern else (s.lower in low)},
    module=__name__,
); RadarConfig = make_dataclass("RadarConfig", ["filtering", "sources"], module=__name__)

@functools.lru_cache(maxsize=2048)
def _compile_keyword(kw: str) -> Any:
    if not (c := kw.strip()):
        return None
    if _ASCII_WORD_RE.match(c):
        esc = re.escape(c).replace(r"\ ", r"\s+"); pl = "s?" if (len(c) >= 5 and c[-1].isalpha() and c[-1].lower() != "s") else ""; frag = rf"(?<![A-Za-z0-9]){esc}{pl}(?![A-Za-z0-9])"
        return CompiledKeyword(c, re.compile(frag, re.I), c.lower(), frag)
    return CompiledKeyword(c, None, c.lower(), re.escape(c.lower()))
@functools.lru_cache(maxsize=512)
def _compile_rx_tuple(pats: tuple[str, ...]) -> tuple[re.Pattern[str], ...]:
    out: list[re.Pattern[str]] = []
    for p in (x for x in pats if x.strip()):
        with contextlib.suppress(re.error):
            out.append(re.compile(p, re.I))
    return tuple(out)

@dataclass
class FilteringRules:
    core_keywords: list[Any] = field(default_factory=list); related_keywords: list[Any] = field(default_factory=list)
    stage_keywords: list[tuple[str, list[Any]]] = field(default_factory=list); industry_tag_keywords: list[tuple[str, list[Any]]] = field(default_factory=list)
    exclude_url_patterns: list[re.Pattern[str]] = field(default_factory=list); exclude_title_patterns: list[re.Pattern[str]] = field(default_factory=list)
    _any_core_rx: re.Pattern[str] | None = field(default=None, init=False, repr=False); _any_domain_rx: re.Pattern[str] | None = field(default=None, init=False, repr=False)
    def __post_init__(self) -> None:
        mk = lambda kws: re.compile("|".join(k.rx_src or re.escape(k.lower) for k in kws), re.I) if kws else None
        self._any_core_rx, self._any_domain_rx = mk(self.core_keywords), mk([*self.core_keywords, *self.related_keywords])
    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> FilteringRules:
        cfg = data or {}; comp = lambda s: [k for x in ([s] if isinstance(s, str) else list(s or [])) if (k := _compile_keyword(str(x)))]
        crx = lambda ps: list(_compile_rx_tuple(tuple(str(p) for p in (ps or []) if isinstance(p, str))))
        sr = cfg.get("stage_keywords") if isinstance(cfg.get("stage_keywords"), dict) else {}; stages = [(normalize_status(lb) or str(lb), c)
                  for lb, ph in sorted(sr.items(), key=lambda kv: stage_rank(kv[0]), reverse=True) if (c := comp(ph))]
        isrc = next((x for x in (cfg.get("industry_tag_keywords"), cfg.get("capital_keywords"),
                                 DEFAULT_INDUSTRY_TAG_KEYWORDS) if x is not None), {})
        itags = [(str(lb).strip(), c) for lb, ph in (isrc.items() if isinstance(isrc, dict) else ()) if (c := comp(ph))]
        af = cfg["anti_fluff_patterns"] if isinstance(cfg.get("anti_fluff_patterns"), list) else []
        return cls(comp(cfg.get("core_keywords")), comp(cfg.get("related_keywords")), stages, itags,
                   crx(cfg.get("exclude_url_patterns")), crx([*(cfg.get("exclude_title_patterns") or []), *af]))

def load_config(config_path: str | Path | None = None) -> Any:
    path = Path(config_path or DEFAULT_CONFIG_PATH)
    if not path.is_file():
        raise FileNotFoundError(f"Sources configuration not found: {path}")
    raw = json.loads(path.read_text("utf-8"))
    return RadarConfig(FilteringRules.from_dict(raw.get("filtering")), [SourceConfig.from_dict(s) for s in (raw.get("sources") or [])])

def classify_item(raw: RawItem, source: SourceConfig, rules: FilteringRules) -> NormalizedItem | None:
    url, title = safe_url(raw.url), clean_text(raw.title); srx = lambda k: _compile_rx_tuple(tuple(str(x) for x in (source.params.get(k) or []) if isinstance(x, str)))
    if (not url or len(title) < 4 or any(p.search(url) for p in (*rules.exclude_url_patterns, *srx("exclude_url_patterns")))
            or any(p.search(title) for p in (*rules.exclude_title_patterns, *srx("exclude_title_patterns")))):
        return None
    blob = " ".join(p for p in (title, raw.summary, raw.extra_text, " ".join(raw.tags)) if p); min_core = str(source.params.get("min_relevance") or "").strip().lower() == "core"
    has_any = bool(rules._any_domain_rx and rules._any_domain_rx.search(blob)); has_core = bool(has_any and rules._any_core_rx and rules._any_core_rx.search(blob))
    if source.require_domain_match and (not has_any or (min_core and not has_core)):
        return None
    req_raw = source.params.get("require_keywords") or source.params.get("must_match_any"); low = blob.lower() if (has_any or isinstance(req_raw, list)) else ""
    mc = [k.raw for k in rules.core_keywords if k.matches(blob, low)] if has_core else []; mr = [k.raw for k in rules.related_keywords if k.matches(blob, low)] if has_any else []
    if source.require_domain_match and not (mc or mr):
        return None
    sb = "" if source.require_domain_match else f"{source.name} {source.notes}"; src_c = bool(sb and rules._any_core_rx and rules._any_core_rx.search(sb)
                 and any(k.matches(sb, sb.lower()) for k in rules.core_keywords))
    def_c = not source.require_domain_match and str(source.params.get("default_relevance") or "").lower() == "core"; rel = "core" if (mc or def_c or src_c) else "related"
    req_k = [k for x in req_raw if (k := _compile_keyword(str(x)))] if isinstance(req_raw, list) else []
    if (min_core and rel != "core") or (req_k and not any(k.matches(blob, low) for k in req_k)):
        return None
    sc, pc, sblob = normalize_code(raw.std_code), normalize_code(raw.plan_code), f"{title} {raw.summary}"; es, ep = extract_codes_from_text(sblob) if (not sc or not pc) else ("", "")
    sc, pc, slow, st = (sc or es), (pc or ep), sblob.lower(), normalize_status(raw.status)
    if not st and source.track in ("standard", "committee", "policy"):
        st = next((lb for lb, kws in rules.stage_keywords if any(k.matches(sblob, slow) for k in kws)), "")
    st = st or normalize_status(source.params.get("default_status")) or TRACK_DEFAULT_STATUS.get(source.track, "动态")
    itags = [lb for lb, kws in rules.industry_tag_keywords if any(k.matches(sblob, slow) for k in kws)] if source.track == "industry" else []
    return NormalizedItem(
        compute_project_key(sc, pc, title, url), source.id, source.name, source.track, rel, clean_text(raw.level) or source.level,
        sc, pc, st, title, normalize_title_key(title), clean_text(raw.summary, max_len=400), clean_text(raw.org) or source.name,
        dedupe_str_list(raw.drafting_orgs), raw.published_at, url, dedupe_attachments(raw.attachments),
        dedupe_str_list(raw.tags + itags + mc[:4] + mr[:3]), raw.raw_payload,
    )

def run_update(*, config_path: str | Path | None = None, db_path: str | Path | None = None,
               output_dir: str | Path | None = DEFAULT_OUTPUT_DIR, source_ids: list[str] | None = None,
               enrich_details: bool = False, fetcher: Fetcher | None = None, max_workers: int = 4, export: bool = True,
               feedback_path: str | Path | None = None, library_dir: str | Path | None = None) -> UpdateReport:
    cfg, af = load_config(config_path), (fetcher if fetcher is not None else http_fetch); targets = [s for s in cfg.sources if (s.id in set(source_ids) if source_ids else s.enabled)]
    if source_ids and (unk := (set(source_ids) - {s.id for s in targets})):
        raise ValueError(f"Unknown source id(s): {', '.join(sorted(unk))}")
    started_at, results, sems, lock = now_iso(), {}, {}, threading.Lock()
    def _lim(s: SourceConfig) -> AdapterResult:
        h = (urllib.parse.urlsplit(s.url).hostname or "").lower(); cap = 1 if h in ("std.miit.gov.cn", "www.miit.gov.cn", "miittc1.caict.ac.cn") else (
            2 if h.endswith((".samr.gov.cn", ".sac.gov.cn")) else 3)
        with lock:
            sem = sems.setdefault(h, threading.BoundedSemaphore(cap))
        with sem:
            return fetch_source(s, fetcher=af, enrich_details=enrich_details)
    if max_workers > 1 and len(targets) > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(max_workers, len(targets))) as pool:
            fmap = {pool.submit(_lim, s): s for s in targets}
            for f in concurrent.futures.as_completed(fmap):
                results[fmap[f].id] = AdapterResult([], None, 0, str(e), 0) if (e := f.exception()) else f.result()
    else:
        results = {s.id: fetch_source(s, fetcher=af, enrich_details=enrich_details) for s in targets}
    reports, changes, tot_new = [], [], 0
    with RadarStorage(db_path) as st:
        with st.transaction():
            st.sync_sources(cfg.sources); rid = st.start_run(total_sources=len(targets), started_at=started_at)
            for s in targets:
                res, ts, kept, nc = results[s.id], now_iso(), 0, 0
                for norm in (n for ri in ([] if res.error else res.items) if (n := classify_item(ri, s, cfg.filtering))):
                    kept += 1; _, is_n, sc = st.upsert_item(norm, run_id=rid, seen_at=ts, source_adapter=s.adapter); nc, tot_new = nc + int(is_n), tot_new + int(is_n)
                    changes.extend([sc] if sc is not None else [])
                reports.append(st.record_source_run(rid, s, http_status=res.http_status, latency_ms=res.latency_ms,
                                                    fetched_count=res.raw_count, kept_count=kept, new_count=nc,
                                                    error=res.error, checked_at=ts))
            fin, cnt = now_iso(), lambda k: sum(1 for r in reports if r.status == k)
            st.finish_run(rid, healthy_sources=cnt("ok"), degraded_sources=cnt("degraded"), error_sources=cnt("error"),
                          new_items_count=tot_new, status_changes_count=len(changes), finished_at=fin)
        exp_dir = str(Path(output_dir)) if (export and output_dir is not None) else None
        if exp_dir:
            from .exporter import export_all
            export_all(st, output_dir, generated_at=fin, run_id=rid, feedback_path=feedback_path, library_dir=library_dir)
        stats = st.get_stats()
    return UpdateReport(rid, fin, reports, tot_new, len(changes), changes, stats["total_projects"], stats["total_items"], exp_dir)

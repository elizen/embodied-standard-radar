"""Domain models, URL validation, date/code parsing, and project identity helpers."""
from __future__ import annotations
import contextlib, email.utils, functools, hashlib, html, re, unicodedata, urllib.parse
from dataclasses import field, make_dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

TRACKS, _CST = ("committee", "standard", "policy", "industry", "tech"), timezone(timedelta(hours=8)); STAGE_RANK: dict[str, int] = {
    lb: r for r, g in (
        (0, ""), (1, "前沿动态|动态|标委会动态|标准动态|政策发布|产业动态|融资动态|商业化|新品发布|论文|预印本|版本发布"),
        (2, "立项申报"), (3, "拟立项"), (4, "立项"), (5, "正在起草|起草"), (6, "征求意见"), (7, "正在审查"),
        (8, "报批公示|正在审批|正在批准"), (9, "已发布"), (10, "即将实施"), (11, "现行"), (12, "废止"),
    ) for lb in g.split("|")
}; STATUS_NORMALIZATION: dict[str, str] = {
    a: c for sp in (
        "现行:现行有效|有效", "即将实施", "已发布:批准发布", "正在审批:正在批准|报批|报批公示", "正在审查:审查",
        "征求意见:公开征求意见|正在征求意见", "正在起草:起草", "拟立项:立项公示|下达计划",
        "立项申报", "立项:已立项", "废止:已废止|被代替",
    ) for c, _, rs in [sp.partition(":")] for a in (c, *(rs.split("|") if rs else ()))
}; _STATUS_ORDER = tuple(sorted(STATUS_NORMALIZATION.items(), key=lambda kv: len(kv[0]), reverse=True))
_ZW_RE, _TAG_RE, _WS_RE = re.compile(r"[\u200b\u200c\u200d\ufeff\u00a0]"), re.compile(r"<[^>]+>"), re.compile(r"\s+")
_PUNCT_RE = re.compile(r"[\s《》〈〉「」『』【】\[\]()（）{}<>\"'‘’“”,，。、.;；:：!！?？·—–\-_/\\|]+"); _BAD_URL_RE = re.compile(r"[\x00-\x20\x7f-\xa0\u200b-\u200d\ufeff\\<>\"`]")
_STD_CODE_RE = re.compile(
    r"(?<![A-Za-z0-9])(GB(?:/[TZ])?\s*\d{3,6}(?:\.\d+)?-\d{4}|DB\d{2,4}(?:/[TZ])?\s*\d{2,6}(?:\.\d+)?-\d{4}"
    r"|(?:CNCA|[A-Z]{2,3})(?:/[TZ])?\s*\d{3,6}(?:\.\d+)?-\d{4}|T/[A-Z0-9]{2,12}\s*\d{1,6}(?:\.\d+)?-\d{4}"
    r"|ISO(?:/IEC)?(?:\s+(?:TR|TS|PAS)|/TR|/TS|/PAS)?\s*\d{3,6}(?:-\d+)?(?::\d{4})?"
    r"|IEC\s*\d{4,6}(?:-\d+)?(?::\d{4})?|IEEE(?:\s+Std)?\s*\d{3,5}(?:\.\d+)?(?:-\d{4})?"
    r"|ITU-T\s+[A-Z]\.\d+(?:\.\d+)*)(?![A-Za-z0-9])", re.I,
); _PLAN_CODE_RE = re.compile(
    r"(?<![A-Za-z0-9])(20\d{2}\d{4}-[A-Z]-\d{3}|20\d{2}-\d{3,5}[A-Z]?-[A-Z]{2,4})(?![A-Za-z0-9])", re.I
); _EN_MONTHS = dict(zip("jan feb mar apr may jun jul aug sep oct nov dec".split(), range(1, 13))); _EN_ALT = (
    r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?"
    r"|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
); _DATE_RES: tuple[tuple[re.Pattern[str], int, int, int, bool], ...] = (
    (re.compile(r"(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})"), 1, 2, 3, False),
    (re.compile(r"(20\d{2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日?"), 1, 2, 3, False),
    (re.compile(rf"\b({_EN_ALT})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\s*,?\s*(20\d{{2}})\b", re.I), 3, 1, 2, True),
    (re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({_EN_ALT})\.?\s*,?\s*(20\d{{2}})\b", re.I), 3, 2, 1, True),
    (re.compile(r"/(20[123]\d)/(0?[1-9]|1[0-2])/(\d{1,2})/"), 1, 2, 3, False),
    (re.compile(r"/(20[123]\d)(0[1-9]|1[0-2])/(0?[1-9]|[12]\d|3[01])(?:/|$)"), 1, 2, 3, False),
    (re.compile(r"(?:^|[/_\-t])(20[123]\d)(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?=[/_\-.]|$)"), 1, 2, 3, False),
    (re.compile(r"(?<!\d)(0?[1-9]|1[0-2])/(0?[1-9]|[12]\d|3[01])/(20[123]\d)(?!\d)"), 3, 1, 2, False),
); _DASH_TRANS = str.maketrans({"—": "-", "–": "-", "－": "-", "−": "-"}); _CODE_PREFIX_SPACE_RE = re.compile(
    r"^(GB(?:/[TZ])?|DB\d{2,4}/[TZ]|ISO(?:/IEC)?(?:[\s/](?:TR|TS|PAS))?|IEC|IEEE(?:\s+STD)?|(?:CNCA|[A-Z]{2,3})/[TZ]"
    r"|DB\d{2}(?=\d{2,6}(?:\.\d+)?-\d{4}$)|T/[A-Z]{2,12}(?=\d{1,6}(?:\.\d+)?-\d{4}$)"
    r"|(?:CNCA|(?!DB\d|TC\d)[A-Z]{2,3})(?=\d{3,6}(?:\.\d+)?-\d{4}$))(\d)"
); _lf, _df = lambda: field(default_factory=list), lambda: field(default_factory=dict)

def _src_from_dict(cls: Any, d: dict[str, Any]) -> Any:
    s = lambda k, df="": str(d.get(k) or df).strip()
    return cls(str(d["id"]).strip(), str(d["name"]).strip(), s("track", "standard").lower(), s("adapter", "html_list"),
               s("url"), s("homepage", s("url")), s("level"), bool(d.get("enabled", True)),
               bool(d.get("require_domain_match", True)), dict(d.get("params") or {}), s("cadence", "daily"), s("notes"))

SourceConfig = make_dataclass("SourceConfig", [
    "id", "name", "track", "adapter", "url", ("homepage", str, ""), ("level", str, ""), ("enabled", bool, True),
    ("require_domain_match", bool, True), ("params", dict[str, Any], _df()), ("cadence", str, "daily"), ("notes", str, ""),
], namespace={"from_dict": classmethod(_src_from_dict)}, module=__name__); RawItem = make_dataclass("RawItem", [
    "source_id", "source_name", "track", "title", "url", ("level", str, ""), ("summary", str, ""),
    ("published_at", str | None, None), ("std_code", str, ""), ("plan_code", str, ""), ("status", str, ""),
    ("org", str, ""), ("drafting_orgs", list[str], _lf()), ("attachments", list[dict[str, str]], _lf()),
    ("tags", list[str], _lf()), ("raw_payload", dict[str, Any], _df()), ("extra_text", str, ""),
], module=__name__); AdapterResult = make_dataclass("AdapterResult", [
    ("items", list[Any], _lf()), ("http_status", int | None, None), ("latency_ms", int, 0),
    ("error", str | None, None), ("fetched_count", int | None, None),
], namespace={"raw_count": property(lambda s: s.fetched_count if s.fetched_count is not None else len(s.items))}, module=__name__); NormalizedItem = make_dataclass("NormalizedItem", [
    "project_key", "source_id", "source_name", "track", "relevance", "level", "std_code", "plan_code", "status",
    "title", "title_norm", "summary", "org", "drafting_orgs", "published_at", "url", "attachments", "tags",
    ("raw_payload", dict[str, Any], _df()),
], module=__name__); StatusChange = make_dataclass("StatusChange", ["project_key", "title", "old_status", "new_status", "changed_at", "url"],
                              module=__name__)
SourceRunReport = make_dataclass("SourceRunReport", [
    "source_id", "source_name", "track", "adapter", "url", "homepage", "status", "http_status", "latency_ms",
    "fetched_count", "kept_count", "new_count", "consecutive_failures", "checked_at", "last_success", ("error", str | None, None),
], module=__name__); UpdateReport = make_dataclass("UpdateReport", [
    "run_id", "generated_at", "source_reports", "new_items_count", "status_changes_count",
    "status_changes", "total_projects", "total_items", ("output_dir", str | None, None),
], namespace={
    "healthy_sources": property(lambda s: sum(1 for r in s.source_reports if r.status == "ok")),
    "degraded_sources": property(lambda s: sum(1 for r in s.source_reports if r.status == "degraded")),
    "error_sources": property(lambda s: sum(1 for r in s.source_reports if r.status == "error")),
}, module=__name__); now_iso = lambda: datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

def _scache(n: int = 8192, trim: bool = False) -> Any:
    def _d(fn: Any) -> Any:
        c = functools.lru_cache(maxsize=n)(fn)
        return lambda v: c(str(v).strip() if trim else str(v)) if v else ""
    return _d

@_scache(8192)
def strip_html(raw: str) -> str:
    return _WS_RE.sub(" ", _ZW_RE.sub(" ", html.unescape(_TAG_RE.sub(" ", raw)))).strip()
def clean_text(text: str | None, max_len: int | None = None) -> str:
    c = strip_html(text)
    return (c[: max_len - 1].rstrip() + "…") if (max_len is not None and len(c) > max_len) else c
@_scache(8192, trim=True)
def safe_url(cand: str) -> str:
    if not cand or _BAD_URL_RE.search(cand):
        return ""
    try:
        p = urllib.parse.urlsplit(cand); port, sc, h = p.port, p.scheme.lower(), p.hostname
    except ValueError:
        return ""
    if sc not in ("http", "https") or not p.netloc or "@" in p.netloc or not h or (port is not None and not (0 <= port <= 65535)):
        return ""
    hs = f"[{h.lower()}]" if ":" in h else h.lower(); netloc = hs if (port in (None, 80 if sc == "http" else 443)) else f"{hs}:{port}"
    return urllib.parse.urlunsplit((sc, netloc, p.path or "/", p.query, p.fragment))
@_scache(4096)
def normalize_code(raw: str) -> str:
    t = _WS_RE.sub(" ", unicodedata.normalize("NFKC", strip_html(raw)).translate(_DASH_TRANS)).strip().upper()
    return _CODE_PREFIX_SPACE_RE.sub(r"\1 \2", re.sub(r"^IEEESTD(?=\s|\d)", "IEEE STD", re.sub(r"\s*([/:-])\s*", r"\1", t)))
normalize_title_key = lambda title=None: _PUNCT_RE.sub("", strip_html(title).lower())
@_scache(2048)
def normalize_status(raw: str) -> str:
    t = strip_html(raw)
    return "" if (not t or t.isdigit()) else (STATUS_NORMALIZATION.get(t) or next((c for k, c in _STATUS_ORDER if k in t), t))
stage_rank = lambda status=None: STAGE_RANK.get(normalize_status(status), 1 if status else 0)
def extract_codes_from_text(text: str | None) -> tuple[str, str]:
    c = strip_html(text); sm, pm = (_STD_CODE_RE.search(c), _PLAN_CODE_RE.search(c)) if c else (None, None)
    return (normalize_code(sm.group(1)) if sm else "", normalize_code(pm.group(1)) if pm else "")
def compute_project_key(std_code: str = "", plan_code: str = "", title: str = "", url: str = "") -> str:
    ns, np, tk = normalize_code(std_code), normalize_code(plan_code), normalize_title_key(title); h16 = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]
    return f"std:{ns}" if ns else (f"plan:{np}" if np else (f"title:{h16(tk)}" if tk else f"url:{h16(url or '')}"))
def _ymd(y: int, m: int, d: int) -> str | None:
    if 2000 <= y <= 2035 and 1 <= m <= 12 and 1 <= d <= 31:
        with contextlib.suppress(ValueError):
            return datetime(y, m, d).strftime("%Y-%m-%d")
    return None
def parse_date(value: Any) -> str | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        ts = float(value) / 1000.0 if float(value) > 1e12 else float(value)
        return datetime.fromtimestamp(ts, tz=_CST).strftime("%Y-%m-%d") if 946684800 <= ts <= 2082758400 else None
    if not (t := str(value).strip()):
        return None
    if t.isdigit() and len(t) in (10, 13):
        return parse_date(int(t))
    has_a = any(ch.isalpha() for ch in t)
    if has_a and len(t) >= 12 and not any("\u4e00" <= ch <= "\u9fff" for ch in t[:24]):
        with contextlib.suppress(TypeError, ValueError, IndexError):
            if (dt := email.utils.parsedate_to_datetime(t)) and (v := _ymd(dt.year, dt.month, dt.day)):
                return v
    for rx, yi, mi, di, en_m in _DATE_RES:
        if (not en_m or has_a) and (m := rx.search(t)):
            mo = _EN_MONTHS[m.group(mi)[:3].lower()] if en_m else int(m.group(mi))
            if v := _ymd(int(m.group(yi)), mo, int(m.group(di))):
                return v
    return None
dedupe_str_list = lambda values: list(dict.fromkeys(c for v in values if (c := clean_text(v))))
def dedupe_attachments(attachments: list[dict[str, str]]) -> list[dict[str, str]]:
    seen, out = set(), []
    for a in attachments:
        if (u := safe_url(a.get("url"))) and u not in seen:
            seen.add(u); out.append({"label": clean_text(a.get("label")) or "相关附件", "url": u})
    return out

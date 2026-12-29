"""Domain models, URL validation, date/code parsing, and project identity helpers."""

from __future__ import annotations

import email.utils
import functools
import hashlib
import html
import re
import unicodedata
import urllib.parse
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

TRACKS = ("committee", "standard", "policy", "industry", "tech")

STAGE_RANK: dict[str, int] = {
    "": 0, "前沿动态": 1, "动态": 1, "标委会动态": 1, "标准动态": 1, "政策发布": 1,
    "产业动态": 1, "融资动态": 1, "商业化": 1, "新品发布": 1, "论文": 1, "预印本": 1, "版本发布": 1,
    "立项申报": 2, "拟立项": 3, "立项": 4, "正在起草": 5, "起草": 5, "征求意见": 6,
    "正在审查": 7, "报批公示": 8, "正在审批": 8, "正在批准": 8, "已发布": 9,
    "即将实施": 10, "现行": 11, "废止": 12,
}

STATUS_NORMALIZATION: dict[str, str] = {
    "现行有效": "现行", "现行": "现行", "有效": "现行", "即将实施": "即将实施",
    "已发布": "已发布", "批准发布": "已发布",
    "正在批准": "正在审批", "正在审批": "正在审批", "报批": "正在审批", "报批公示": "正在审批",
    "正在审查": "正在审查", "审查": "正在审查",
    "公开征求意见": "征求意见", "征求意见": "征求意见", "正在征求意见": "征求意见",
    "正在起草": "正在起草", "起草": "正在起草",
    "拟立项": "拟立项", "立项公示": "拟立项", "下达计划": "拟立项", "立项申报": "立项申报",
    "已立项": "立项", "立项": "立项", "废止": "废止", "已废止": "废止", "被代替": "废止",
}
_STATUS_SUBSTR_ORDER: tuple[tuple[str, str], ...] = tuple(
    sorted(STATUS_NORMALIZATION.items(), key=lambda kv: len(kv[0]), reverse=True)
)

_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff\u00a0]")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_PUNCT_STRIP_RE = re.compile(
    r"[\s《》〈〉「」『』【】\[\]()（）{}<>\"'‘’“”,，。、.;；:：!！?？·—–\-_/\\|]+"
)
_UNSAFE_URL_CHARS_RE = re.compile(r"[\x00-\x20\x7f-\xa0\u200b-\u200d\ufeff\\<>\"`]")

_STD_CODE_RE = re.compile(
    r"(?<![A-Za-z0-9])("
    r"GB(?:/[TZ])?\s*\d{3,6}(?:\.\d+)?-\d{4}"
    r"|DB\d{2}(?:/[TZ])?\s*\d{2,6}(?:\.\d+)?-\d{4}"
    r"|[A-Z]{2,3}(?:/[TZ])?\s*\d{3,6}(?:\.\d+)?-\d{4}"
    r"|T/[A-Z0-9]{2,12}\s*\d{1,6}(?:\.\d+)?-\d{4}"
    r"|ISO(?:/IEC)?(?:\s+(?:TR|TS|PAS)|/TR|/TS)?\s*\d{3,6}(?:-\d+)?(?::\d{4})?"
    r"|IEC\s*\d{4,6}(?:-\d+)?(?::\d{4})?"
    r"|IEEE(?:\s+Std)?\s*\d{3,5}(?:\.\d+)?(?:-\d{4})?"
    r"|ITU-T\s+[A-Z]\.\d+(?:\.\d+)*"
    r")(?![A-Za-z0-9])",
    re.IGNORECASE,
)
_PLAN_CODE_RE = re.compile(
    r"(?<![A-Za-z0-9])(20\d{2}\d{4}-[A-Z]-\d{3}|20\d{2}-\d{3,5}[A-Z]?-[A-Z]{2,4})(?![A-Za-z0-9])",
    re.IGNORECASE,
)

_ISO_DATE_RE = re.compile(r"(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})")
_CN_DATE_RE = re.compile(r"(20\d{2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日?")
_EN_MONTHS: dict[str, int] = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_EN_MONTH_ALT = "|".join(sorted(_EN_MONTHS.keys(), key=len, reverse=True))
_EN_MDY_RE = re.compile(rf"\b({_EN_MONTH_ALT})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\s*,?\s*(20\d{{2}})\b", re.I)
_EN_DMY_RE = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({_EN_MONTH_ALT})\.?\s*,?\s*(20\d{{2}})\b", re.I)
_COMPACT_URL_DATE_RE = re.compile(r"(?:^|[/_\-t])(20[123]\d)(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?=[/_\-.]|$)")
_SLASH_YEAR_MONTH_RE = re.compile(r"/(20[123]\d)/(0?[1-9]|1[0-2])/(\d{1,2})/")
_URL_YM_D_RE = re.compile(r"/(20[123]\d)(0[1-9]|1[0-2])/(0?[1-9]|[12]\d|3[01])(?:/|$)")
_US_MDY_RE = re.compile(r"(?<!\d)(0?[1-9]|1[0-2])/(0?[1-9]|[12]\d|3[01])/(20[123]\d)(?!\d)")
_DASH_TRANS = str.maketrans({"—": "-", "–": "-", "－": "-", "−": "-"})
_CODE_PREFIX_SPACE_RE = re.compile(r"^(GB(?:/[TZ])?|ISO(?:/IEC)?(?:/TR|/TS)?|IEC|[A-Z]{2,3}/[TZ])(\d)")


@dataclass
class SourceConfig:
    id: str
    name: str
    track: str
    adapter: str
    url: str
    homepage: str = ""
    level: str = ""
    enabled: bool = True
    require_domain_match: bool = True
    params: dict[str, Any] = field(default_factory=dict)
    cadence: str = "daily"
    notes: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SourceConfig:
        url = str(data.get("url") or "").strip()
        return cls(
            id=str(data["id"]).strip(),
            name=str(data["name"]).strip(),
            track=str(data.get("track") or "standard").strip().lower(),
            adapter=str(data.get("adapter") or "html_list").strip(),
            url=url,
            homepage=str(data.get("homepage") or url).strip(),
            level=str(data.get("level") or "").strip(),
            enabled=bool(data.get("enabled", True)),
            require_domain_match=bool(data.get("require_domain_match", True)),
            params=dict(data.get("params") or {}),
            cadence=str(data.get("cadence") or "daily").strip(),
            notes=str(data.get("notes") or "").strip(),
        )


@dataclass
class RawItem:
    source_id: str
    source_name: str
    track: str
    title: str
    url: str
    level: str = ""
    summary: str = ""
    published_at: str | None = None
    std_code: str = ""
    plan_code: str = ""
    status: str = ""
    org: str = ""
    drafting_orgs: list[str] = field(default_factory=list)
    attachments: list[dict[str, str]] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    raw_payload: dict[str, Any] = field(default_factory=dict)
    extra_text: str = ""


@dataclass
class AdapterResult:
    items: list[RawItem] = field(default_factory=list)
    http_status: int | None = None
    latency_ms: int = 0
    error: str | None = None
    fetched_count: int | None = None

    @property
    def raw_count(self) -> int:
        return self.fetched_count if self.fetched_count is not None else len(self.items)


@dataclass
class NormalizedItem:
    project_key: str
    source_id: str
    source_name: str
    track: str
    relevance: str
    level: str
    std_code: str
    plan_code: str
    status: str
    title: str
    title_norm: str
    summary: str
    org: str
    drafting_orgs: list[str]
    published_at: str | None
    url: str
    attachments: list[dict[str, str]]
    tags: list[str]
    raw_payload: dict[str, Any] = field(default_factory=dict)


@dataclass
class StatusChange:
    project_key: str
    title: str
    old_status: str
    new_status: str
    changed_at: str
    url: str


@dataclass
class SourceRunReport:
    source_id: str
    source_name: str
    track: str
    adapter: str
    url: str
    homepage: str
    status: str
    http_status: int | None
    latency_ms: int
    fetched_count: int
    kept_count: int
    new_count: int
    consecutive_failures: int
    checked_at: str
    last_success: str | None
    error: str | None = None


@dataclass
class UpdateReport:
    run_id: int
    generated_at: str
    source_reports: list[SourceRunReport]
    new_items_count: int
    status_changes_count: int
    status_changes: list[StatusChange]
    total_projects: int
    total_items: int
    output_dir: str | None = None

    @property
    def healthy_sources(self) -> int:
        return sum(1 for r in self.source_reports if r.status == "ok")

    @property
    def degraded_sources(self) -> int:
        return sum(1 for r in self.source_reports if r.status == "degraded")

    @property
    def error_sources(self) -> int:
        return sum(1 for r in self.source_reports if r.status == "error")


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


@functools.lru_cache(maxsize=8192)
def _strip_html_cached(raw: str) -> str:
    cleaned = html.unescape(_HTML_TAG_RE.sub(" ", raw))
    return _WHITESPACE_RE.sub(" ", _ZERO_WIDTH_RE.sub(" ", cleaned)).strip()


def strip_html(text: str | None) -> str:
    return _strip_html_cached(str(text)) if text else ""


def clean_text(text: str | None, max_len: int | None = None) -> str:
    cleaned = strip_html(text)
    if max_len is not None and len(cleaned) > max_len:
        return cleaned[: max_len - 1].rstrip() + "…"
    return cleaned


@functools.lru_cache(maxsize=8192)
def _safe_url_cached(candidate: str) -> str:
    if not candidate or _UNSAFE_URL_CHARS_RE.search(candidate):
        return ""
    try:
        parsed = urllib.parse.urlsplit(candidate)
        port = parsed.port
    except ValueError:
        return ""
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https") or not parsed.netloc or "@" in parsed.netloc:
        return ""
    hostname = parsed.hostname
    if not hostname or (port is not None and not (0 <= port <= 65535)):
        return ""
    host_str = f"[{hostname.lower()}]" if ":" in hostname else hostname.lower()
    default_port = 80 if scheme == "http" else 443
    netloc = host_str if (port is None or port == default_port) else f"{host_str}:{port}"
    return urllib.parse.urlunsplit((scheme, netloc, parsed.path or "/", parsed.query, parsed.fragment))


def safe_url(url: str | None) -> str:
    return _safe_url_cached(str(url).strip()) if url else ""


@functools.lru_cache(maxsize=4096)
def _normalize_code_cached(raw: str) -> str:
    text = unicodedata.normalize("NFKC", _strip_html_cached(raw)).translate(_DASH_TRANS)
    text = _WHITESPACE_RE.sub(" ", text).strip().upper()
    text = re.sub(r"\s*/\s*", "/", text)
    text = re.sub(r"\s*-\s*", "-", text)
    text = re.sub(r"\s*:\s*", ":", text)
    return _CODE_PREFIX_SPACE_RE.sub(r"\1 \2", text)


def normalize_code(code: str | None) -> str:
    return _normalize_code_cached(str(code)) if code else ""


def normalize_title_key(title: str | None) -> str:
    return _PUNCT_STRIP_RE.sub("", strip_html(title).lower())


@functools.lru_cache(maxsize=2048)
def _normalize_status_cached(raw: str) -> str:
    text = _strip_html_cached(raw)
    if not text or text.isdigit():
        return ""
    if text in STATUS_NORMALIZATION:
        return STATUS_NORMALIZATION[text]
    for key, canonical in _STATUS_SUBSTR_ORDER:
        if key in text:
            return canonical
    return text


def normalize_status(status: str | None) -> str:
    return _normalize_status_cached(str(status)) if status else ""


def stage_rank(status: str | None) -> int:
    return STAGE_RANK.get(normalize_status(status), 1 if status else 0)


def extract_codes_from_text(text: str | None) -> tuple[str, str]:
    if not text:
        return "", ""
    cleaned = strip_html(text)
    std_m = _STD_CODE_RE.search(cleaned)
    plan_m = _PLAN_CODE_RE.search(cleaned)
    return (normalize_code(std_m.group(1)) if std_m else "", normalize_code(plan_m.group(1)) if plan_m else "")


def compute_project_key(std_code: str = "", plan_code: str = "", title: str = "", url: str = "") -> str:
    norm_std = normalize_code(std_code)
    if norm_std:
        return f"std:{norm_std}"
    norm_plan = normalize_code(plan_code)
    if norm_plan:
        return f"plan:{norm_plan}"
    title_key = normalize_title_key(title)
    if title_key:
        return f"title:{hashlib.sha1(title_key.encode('utf-8')).hexdigest()[:16]}"
    return f"url:{hashlib.sha1((url or '').encode('utf-8')).hexdigest()[:16]}"


def _valid_ymd(year: int, month: int, day: int) -> str | None:
    if not (2000 <= year <= 2035 and 1 <= month <= 12 and 1 <= day <= 31):
        return None
    try:
        return datetime(year, month, day).strftime("%Y-%m-%d")
    except ValueError:
        return None


def parse_date(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        ts = float(value) / 1000.0 if float(value) > 1e12 else float(value)
        return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d") if 946684800 <= ts <= 2082758400 else None
    text = str(value).strip()
    if not text:
        return None
    if text.isdigit() and len(text) in (10, 13):
        return parse_date(int(text))
    for rx in (_ISO_DATE_RE, _CN_DATE_RE):
        m = rx.search(text)
        if m and (ymd := _valid_ymd(int(m.group(1)), int(m.group(2)), int(m.group(3)))):
            return ymd
    if any(ch.isalpha() for ch in text):
        if len(text) >= 12:
            try:
                dt = email.utils.parsedate_to_datetime(text)
                if dt is not None and (ymd := _valid_ymd(dt.year, dt.month, dt.day)):
                    return ymd
            except (TypeError, ValueError, IndexError):
                pass
        if (m := _EN_MDY_RE.search(text)) and (mo := _EN_MONTHS.get(m.group(1).lower())):
            if ymd := _valid_ymd(int(m.group(3)), mo, int(m.group(2))):
                return ymd
        if (m := _EN_DMY_RE.search(text)) and (mo := _EN_MONTHS.get(m.group(2).lower())):
            if ymd := _valid_ymd(int(m.group(3)), mo, int(m.group(1))):
                return ymd
    for rx in (_SLASH_YEAR_MONTH_RE, _URL_YM_D_RE, _COMPACT_URL_DATE_RE):
        m = rx.search(text)
        if m and (ymd := _valid_ymd(int(m.group(1)), int(m.group(2)), int(m.group(3)))):
            return ymd
    if (m := _US_MDY_RE.search(text)) and (ymd := _valid_ymd(int(m.group(3)), int(m.group(1)), int(m.group(2)))):
        return ymd
    return None


def dedupe_str_list(values: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for v in values:
        if (c := clean_text(v)) and c not in seen:
            seen.add(c)
            out.append(c)
    return out


def dedupe_attachments(attachments: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[str] = set()
    out: list[dict[str, str]] = []
    for att in attachments:
        if (u := safe_url(att.get("url"))) and u not in seen:
            seen.add(u)
            out.append({"label": clean_text(att.get("label")) or "相关附件", "url": u})
    return out

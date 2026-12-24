"""Domain models, URL validation, date/code parsing, and project identity helpers."""

from __future__ import annotations

import email.utils
import hashlib
import html
import re
import urllib.parse
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

TRACKS = ("committee", "standard", "policy", "industry", "tech")

STAGE_RANK: dict[str, int] = {
    "": 0,
    "前沿动态": 1,
    "动态": 1,
    "标委会动态": 1,
    "标准动态": 1,
    "政策发布": 1,
    "产业动态": 1,
    "融资动态": 1,
    "商业化": 1,
    "新品发布": 1,
    "论文": 1,
    "预印本": 1,
    "版本发布": 1,
    "立项申报": 2,
    "拟立项": 3,
    "立项": 4,
    "正在起草": 5,
    "起草": 5,
    "征求意见": 6,
    "正在审查": 7,
    "报批公示": 8,
    "正在审批": 8,
    "正在批准": 8,
    "已发布": 9,
    "即将实施": 10,
    "现行": 11,
    "废止": 12,
}

STATUS_NORMALIZATION: dict[str, str] = {
    "现行有效": "现行",
    "现行": "现行",
    "有效": "现行",
    "即将实施": "即将实施",
    "已发布": "已发布",
    "批准发布": "已发布",
    "正在批准": "正在审批",
    "正在审批": "正在审批",
    "报批": "正在审批",
    "报批公示": "正在审批",
    "正在审查": "正在审查",
    "审查": "正在审查",
    "公开征求意见": "征求意见",
    "征求意见": "征求意见",
    "正在征求意见": "征求意见",
    "正在起草": "正在起草",
    "起草": "正在起草",
    "拟立项": "拟立项",
    "立项公示": "拟立项",
    "下达计划": "拟立项",
    "已立项": "立项",
    "立项": "立项",
    "废止": "废止",
    "已废止": "废止",
    "被代替": "废止",
}

_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff\u00a0]")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_PUNCT_STRIP_RE = re.compile(
    r"[\s《》〈〉「」『』【】\[\]()（）{}<>\"'‘’“”,，。、.;；:：!！?？·—–\-_/\\|]+"
)

# Standard code regexes (GB, GB/T, GB/Z, DBxx/T, YD/T, SJ/T, JB/T, T/XXX, ISO, ISO/IEC, IEC, IEEE, ITU-T)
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

# Chinese GB / HB plan code regexes (e.g., 20263154-T-604, 20250123-Q-339, 2025-1234T-SJ)
_PLAN_CODE_RE = re.compile(
    r"(?<![A-Za-z0-9])("
    r"20\d{2}\d{4}-[A-Z]-\d{3}"
    r"|20\d{2}-\d{3,5}[A-Z]?-[A-Z]{2,4}"
    r")(?![A-Za-z0-9])",
    re.IGNORECASE,
)

# Date parsing patterns
_ISO_DATE_RE = re.compile(r"(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})")
_CN_DATE_RE = re.compile(r"(20\d{2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日?")
_EN_MONTHS: dict[str, int] = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}
_EN_MONTH_ALT = "|".join(sorted(_EN_MONTHS.keys(), key=len, reverse=True))
_EN_MDY_RE = re.compile(
    rf"\b({_EN_MONTH_ALT})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\s*,?\s*(20\d{{2}})\b",
    re.IGNORECASE,
)
_EN_DMY_RE = re.compile(
    rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({_EN_MONTH_ALT})\.?\s*,?\s*(20\d{{2}})\b",
    re.IGNORECASE,
)
_COMPACT_URL_DATE_RE = re.compile(
    r"(?:^|[/_\-t])(20[123]\d)(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?=[/_\-.]|$)"
)
_SLASH_YEAR_MONTH_RE = re.compile(r"/(20[123]\d)/(0?[1-9]|1[0-2])/(\d{1,2})/")
_URL_YM_D_RE = re.compile(r"/(20[123]\d)(0[1-9]|1[0-2])/(0?[1-9]|[12]\d|3[01])(?:/|$)")
_US_MDY_RE = re.compile(r"(?<!\d)(0?[1-9]|1[0-2])/(0?[1-9]|[12]\d|3[01])/(20[123]\d)(?!\d)")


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
        homepage = str(data.get("homepage") or url).strip()
        return cls(
            id=str(data["id"]).strip(),
            name=str(data["name"]).strip(),
            track=str(data.get("track") or "standard").strip().lower(),
            adapter=str(data.get("adapter") or "html_list").strip(),
            url=url,
            homepage=homepage,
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
    status: str  # ok | degraded | error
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
    """Return current local timezone-aware ISO 8601 timestamp (seconds precision)."""
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def strip_html(text: str | None) -> str:
    """Remove HTML tags, unescape entities, and normalize whitespace."""
    if not text:
        return ""
    cleaned = _HTML_TAG_RE.sub(" ", str(text))
    cleaned = html.unescape(cleaned)
    cleaned = _ZERO_WIDTH_RE.sub(" ", cleaned)
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def clean_text(text: str | None, max_len: int | None = None) -> str:
    cleaned = strip_html(text)
    if max_len is not None and len(cleaned) > max_len:
        return cleaned[: max_len - 1].rstrip() + "…"
    return cleaned


def safe_url(url: str | None) -> str:
    """Validate and normalize an external HTTP(S) URL.

    Rejects non-http(s) schemes, control chars, and explicit userinfo (`@` in authority,
    including empty userinfo like `https://@example.com/x`).
    """
    if not url:
        return ""
    candidate = str(url).strip()
    if not candidate or any(ord(ch) < 32 for ch in candidate):
        return ""
    try:
        parsed = urllib.parse.urlsplit(candidate)
    except ValueError:
        return ""
    if parsed.scheme.lower() not in ("http", "https"):
        return ""
    if not parsed.netloc or "@" in parsed.netloc:
        return ""
    hostname = parsed.hostname
    if not hostname:
        return ""
    # Reassemble clean URL preserving path/query/fragment
    return urllib.parse.urlunsplit(
        (parsed.scheme.lower(), parsed.netloc, parsed.path or "/", parsed.query, parsed.fragment)
    )


def normalize_code(code: str | None) -> str:
    """Normalize standard/plan code formatting for consistent identity matching."""
    if not code:
        return ""
    text = strip_html(code)
    # Convert full-width ASCII variants and unicode dashes
    text = text.translate(
        str.maketrans(
            {
                "／": "/",
                "－": "-",
                "—": "-",
                "–": "-",
                "－": "-",
                "：": ":",
                "　": " ",
            }
        )
    )
    text = _WHITESPACE_RE.sub(" ", text).strip().upper()
    # Normalize spacing around slashes/hyphens/colons
    text = re.sub(r"\s*/\s*", "/", text)
    text = re.sub(r"\s*-\s*", "-", text)
    text = re.sub(r"\s*:\s*", ":", text)
    # Ensure standard single space after GB/T or GB or ISO prefix before digits
    text = re.sub(r"^(GB(?:/[TZ])?|ISO(?:/IEC)?(?:/TR|/TS)?|IEC|[A-Z]{2,3}/[TZ])(\d)", r"\1 \2", text)
    return text


def normalize_title_key(title: str | None) -> str:
    """Return punctuation-free lowercase canonical title key for deduplication."""
    text = strip_html(title).lower()
    return _PUNCT_STRIP_RE.sub("", text)


def normalize_status(status: str | None) -> str:
    """Map raw status text to canonical Chinese lifecycle stage label."""
    text = strip_html(status)
    if not text or text.isdigit():
        return ""
    if text in STATUS_NORMALIZATION:
        return STATUS_NORMALIZATION[text]
    for key, canonical in STATUS_NORMALIZATION.items():
        if key in text:
            return canonical
    return text


def stage_rank(status: str | None) -> int:
    return STAGE_RANK.get(normalize_status(status), 1 if status else 0)


def extract_codes_from_text(text: str | None) -> tuple[str, str]:
    """Extract (std_code, plan_code) from text if present."""
    if not text:
        return "", ""
    cleaned = strip_html(text)
    std_match = _STD_CODE_RE.search(cleaned)
    plan_match = _PLAN_CODE_RE.search(cleaned)
    std_code = normalize_code(std_match.group(1)) if std_match else ""
    plan_code = normalize_code(plan_match.group(1)) if plan_match else ""
    return std_code, plan_code


def compute_project_key(
    std_code: str = "",
    plan_code: str = "",
    title: str = "",
    url: str = "",
) -> str:
    """Compute stable canonical project identity key.

    Priority:
      1. Normalized std_code  -> `std:<CODE>`
      2. Normalized plan_code -> `plan:<CODE>`
      3. Normalized title     -> `title:<sha1[:16]>`
      4. Fallback URL hash    -> `url:<sha1[:16]>`
    """
    norm_std = normalize_code(std_code)
    if norm_std:
        return f"std:{norm_std}"
    norm_plan = normalize_code(plan_code)
    if norm_plan:
        return f"plan:{norm_plan}"
    title_key = normalize_title_key(title)
    if title_key:
        digest = hashlib.sha1(title_key.encode("utf-8")).hexdigest()[:16]
        return f"title:{digest}"
    digest = hashlib.sha1((url or "").encode("utf-8")).hexdigest()[:16]
    return f"url:{digest}"


def _valid_ymd(year: int, month: int, day: int) -> str | None:
    if not (2000 <= year <= 2035 and 1 <= month <= 12 and 1 <= day <= 31):
        return None
    try:
        dt = datetime(year, month, day)
    except ValueError:
        return None
    return dt.strftime("%Y-%m-%d")


def parse_date(value: Any) -> str | None:
    """Parse common date formats (ISO, CN, RFC2822, timestamps, URL dates) to YYYY-MM-DD."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        ts = float(value)
        if ts > 1e12:  # milliseconds epoch
            ts /= 1000.0
        if 946684800 <= ts <= 2082758400:  # 2000-01-01 to 2036-01-01
            return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
        return None

    text = str(value).strip()
    if not text:
        return None

    # Pure numeric epoch timestamp string
    if text.isdigit() and len(text) in (10, 13):
        return parse_date(int(text))

    # ISO / dotted / slashed YYYY-MM-DD
    m = _ISO_DATE_RE.search(text)
    if m:
        parsed = _valid_ymd(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if parsed:
            return parsed

    # Chinese date YYYY年M月D日
    m = _CN_DATE_RE.search(text)
    if m:
        parsed = _valid_ymd(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if parsed:
            return parsed

    # RFC 2822 / HTTP / RSS pubDate (e.g., "Mon, 15 Mar 2026 08:00:00 GMT")
    if any(ch.isalpha() for ch in text) and len(text) >= 12:
        try:
            dt = email.utils.parsedate_to_datetime(text)
            if dt is not None:
                parsed = _valid_ymd(dt.year, dt.month, dt.day)
                if parsed:
                    return parsed
        except (TypeError, ValueError, IndexError):
            pass

    # English Month Day, Year (e.g., "December 22, 2026", "Dec. 22, 2026")
    if any(ch.isalpha() for ch in text):
        m = _EN_MDY_RE.search(text)
        if m:
            month = _EN_MONTHS.get(m.group(1).lower())
            if month:
                parsed = _valid_ymd(int(m.group(3)), month, int(m.group(2)))
                if parsed:
                    return parsed
        m = _EN_DMY_RE.search(text)
        if m:
            month = _EN_MONTHS.get(m.group(2).lower())
            if month:
                parsed = _valid_ymd(int(m.group(3)), month, int(m.group(1)))
                if parsed:
                    return parsed

    # Slash URL date /2026/03/15/
    m = _SLASH_YEAR_MONTH_RE.search(text)
    if m:
        parsed = _valid_ymd(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if parsed:
            return parsed

    # Slash URL date /202612/24/
    m = _URL_YM_D_RE.search(text)
    if m:
        parsed = _valid_ymd(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if parsed:
            return parsed

    # US numeric date MM/DD/YYYY (e.g., 12/23/2026)
    m = _US_MDY_RE.search(text)
    if m:
        parsed = _valid_ymd(int(m.group(3)), int(m.group(1)), int(m.group(2)))
        if parsed:
            return parsed

    # Compact YYYYMMDD in URL or filename
    m = _COMPACT_URL_DATE_RE.search(text)
    if m:
        parsed = _valid_ymd(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if parsed:
            return parsed

    return None


def dedupe_str_list(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for v in values:
        cleaned = clean_text(v)
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            result.append(cleaned)
    return result


def dedupe_attachments(attachments: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[str] = set()
    result: list[dict[str, str]] = []
    for att in attachments:
        url = safe_url(att.get("url"))
        if not url or url in seen:
            continue
        seen.add(url)
        label = clean_text(att.get("label")) or "相关附件"
        result.append({"label": label, "url": url})
    return result

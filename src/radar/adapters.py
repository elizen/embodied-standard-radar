"""Pluggable stdlib-only HTTP client and source adapters for Embodied AI & Standard Radar."""

from __future__ import annotations

import gzip
import hashlib
import html
import http.client
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any, Callable

from .models import (
    AdapterResult,
    RawItem,
    SourceConfig,
    clean_text,
    dedupe_attachments,
    dedupe_str_list,
    normalize_code,
    normalize_status,
    parse_date,
    safe_url,
    strip_html,
)

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

RETRYABLE_HTTP_CODES = {429, 500, 502, 503, 504}
_META_CHARSET_RE = re.compile(
    rb"""<meta[^>]+charset\s*=\s*["']?\s*([A-Za-z0-9_\-]+)""", re.IGNORECASE
)
_XML_ENCODING_RE = re.compile(
    rb"""<\?xml[^>]+encoding\s*=\s*["']([A-Za-z0-9_\-]+)["']""", re.IGNORECASE
)
_SAMR_INIT_DATA_RE = re.compile(
    r"var\s+_initDetailedData\s*=\s*(\{.*?\})\s*;", re.DOTALL
)
_SAMR_HEX_ID_RE = re.compile(r"[?&]id=([0-9A-Fa-f]{12,})")


@dataclass
class HttpResponse:
    url: str
    status_code: int
    headers: dict[str, str]
    raw_bytes: bytes
    text: str
    latency_ms: int


class HttpFetchError(Exception):
    def __init__(self, message: str, *, http_status: int | None = None, latency_ms: int = 0) -> None:
        super().__init__(message)
        self.http_status = http_status
        self.latency_ms = latency_ms


Fetcher = Callable[..., HttpResponse]
AdapterFn = Callable[[SourceConfig, Fetcher, bool], AdapterResult]

ADAPTER_REGISTRY: dict[str, AdapterFn] = {}


def register_adapter(name: str) -> Callable[[AdapterFn], AdapterFn]:
    def decorator(fn: AdapterFn) -> AdapterFn:
        ADAPTER_REGISTRY[name] = fn
        return fn

    return decorator


def _decompress_bytes(raw: bytes, content_encoding: str) -> bytes:
    enc = (content_encoding or "").lower().strip()
    if enc == "gzip" or raw.startswith(b"\x1f\x8b"):
        try:
            return gzip.decompress(raw)
        except OSError:
            return raw
    if enc == "deflate":
        for wbits in (zlib.MAX_WBITS, -zlib.MAX_WBITS):
            try:
                return zlib.decompress(raw, wbits)
            except zlib.error:
                continue
    return raw


def _decode_bytes(raw: bytes, header_charset: str | None = None, override: str | None = None) -> str:
    candidates: list[str] = []
    weak_candidates: list[str] = []
    if override:
        candidates.append(override)
    head = raw[:4096]
    xml_m = _XML_ENCODING_RE.search(head[:256])
    if xml_m:
        candidates.append(xml_m.group(1).decode("ascii", errors="ignore"))
    meta_m = _META_CHARSET_RE.search(head)
    if meta_m:
        candidates.append(meta_m.group(1).decode("ascii", errors="ignore"))
    if header_charset:
        hc = header_charset.strip().lower()
        # Many CN gov / legacy servers send default ISO-8859-1 while serving UTF-8 or GB18030
        if hc in ("iso-8859-1", "latin-1", "latin1", "ascii", "us-ascii"):
            weak_candidates.append(hc)
        else:
            candidates.insert(1 if override else 0, hc)

    seen: set[str] = set()
    for enc in candidates:
        norm = enc.strip().lower()
        if not norm or norm in seen:
            continue
        seen.add(norm)
        if norm in ("gb2312", "gbk"):
            norm = "gb18030"
        try:
            return raw.decode(norm)
        except (LookupError, UnicodeDecodeError):
            continue

    # Strict UTF-8 first, then GB18030 (common on CN gov/industry sites), then weak header/lenient UTF-8
    for fallback in ("utf-8", "gb18030", *weak_candidates):
        try:
            return raw.decode(fallback)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", errors="replace")


def _append_query_params(url: str, params: dict[str, Any] | None) -> str:
    if not params:
        return url
    parts = urllib.parse.urlsplit(url)
    existing = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    merged: dict[str, Any] = dict(existing)
    for k, v in params.items():
        if v is not None:
            merged[str(k)] = str(v)
    new_query = urllib.parse.urlencode(merged, doseq=True)
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, new_query, parts.fragment))


def http_fetch(
    url: str,
    *,
    method: str = "GET",
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    timeout: int = 20,
    retries: int = 2,
    backoff: float = 0.8,
    encoding: str | None = None,
) -> HttpResponse:
    """Stdlib HTTP client with gzip/deflate, charset detection, and retry with backoff."""
    full_url = _append_query_params(url, params)
    req_headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.9,*/*;q=0.8",
        "Accept-Encoding": "gzip, deflate",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    if headers:
        req_headers.update({str(k): str(v) for k, v in headers.items()})

    t0 = time.monotonic()
    last_err: Exception | None = None
    last_status: int | None = None

    for attempt in range(retries + 1):
        req = urllib.request.Request(
            full_url,
            data=body,
            headers=req_headers,
            method=method.upper(),
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                status_code = int(getattr(resp, "status", resp.getcode()))
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
                decompressed = _decompress_bytes(raw, resp_headers.get("content-encoding", ""))
                text = _decode_bytes(
                    decompressed,
                    header_charset=resp.headers.get_content_charset(),
                    override=encoding,
                )
                latency_ms = int((time.monotonic() - t0) * 1000)
                return HttpResponse(
                    url=resp.geturl() or full_url,
                    status_code=status_code,
                    headers=resp_headers,
                    raw_bytes=decompressed,
                    text=text,
                    latency_ms=latency_ms,
                )
        except urllib.error.HTTPError as exc:
            last_status = int(exc.code)
            last_err = exc
            if last_status in RETRYABLE_HTTP_CODES and attempt < retries:
                time.sleep(backoff * (2**attempt))
                continue
            latency_ms = int((time.monotonic() - t0) * 1000)
            raise HttpFetchError(
                f"HTTP {last_status}: {exc.reason}",
                http_status=last_status,
                latency_ms=latency_ms,
            ) from exc
        except (
            urllib.error.URLError,
            TimeoutError,
            OSError,
            http.client.HTTPException,
        ) as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(backoff * (2**attempt))
                continue
            latency_ms = int((time.monotonic() - t0) * 1000)
            raise HttpFetchError(
                f"Request failed: {exc}",
                http_status=last_status,
                latency_ms=latency_ms,
            ) from exc

    latency_ms = int((time.monotonic() - t0) * 1000)
    raise HttpFetchError(
        f"Request failed: {last_err}",
        http_status=last_status,
        latency_ms=latency_ms,
    )


# ---------------------------------------------------------------------------
# Generic helpers for JSON / XML / HTML extraction
# ---------------------------------------------------------------------------


def _get_nested(data: Any, path: str | list[str] | None) -> Any:
    """Resolve dot-separated path or list of fallback paths from nested dict/list."""
    if path is None or data is None:
        return None
    if isinstance(path, list):
        for candidate in path:
            val = _get_nested(data, candidate)
            if val not in (None, "", []):
                return val
        return None
    if not isinstance(path, str) or not path:
        return None
    if isinstance(data, dict) and path in data:
        return data[path]
    curr: Any = data
    for part in path.split("."):
        if isinstance(curr, dict):
            curr = curr.get(part)
        elif isinstance(curr, list) and part.isdigit():
            idx = int(part)
            curr = curr[idx] if 0 <= idx < len(curr) else None
        else:
            return None
        if curr is None:
            return None
    return curr


def _find_json_records(payload: Any, items_path: str | None = None) -> list[dict[str, Any]]:
    if items_path:
        node = _get_nested(payload, items_path)
        if isinstance(node, list):
            return [r for r in node if isinstance(r, dict)]
        return []
    if isinstance(payload, list):
        return [r for r in payload if isinstance(r, dict)]
    if isinstance(payload, dict):
        for key in (
            "rows",
            "list",
            "records",
            "items",
            "results",
            "articles",
            "docs",
            "data.rows",
            "data.list",
            "data.records",
            "data.items",
            "data.results",
            "data.articles",
            "result.rows",
            "result.list",
            "result.records",
            "result.data",
            "data",
        ):
            val = _get_nested(payload, key)
            if isinstance(val, list) and (not val or isinstance(val[0], dict)):
                return [r for r in val if isinstance(r, dict)]
    return []


_TEMPLATE_FIELD_RE = re.compile(r"\{([A-Za-z0-9_.-]+)\}")


def _format_template(template: str, record: dict[str, Any]) -> str:
    """Format URL template supporting both flat keys `{id}` and dot-paths `{paper.id}`."""
    def _replace(match: re.Match[str]) -> str:
        key = match.group(1)
        val = _get_nested(record, key)
        if val is None or isinstance(val, (dict, list)):
            return ""
        return str(val).strip()

    rendered = _TEMPLATE_FIELD_RE.sub(_replace, template)
    return rendered


def _format_org_value(val: Any) -> str:
    """Normalize org/authors value (handles str, list of str, or list of author dicts)."""
    if val is None:
        return ""
    if isinstance(val, list):
        names: list[str] = []
        for entry in val:
            if isinstance(entry, dict):
                n = clean_text(entry.get("name") or entry.get("fullname") or entry.get("title") or "")
            else:
                n = clean_text(entry)
            if n:
                names.append(n)
        if not names:
            return ""
        if len(names) > 3:
            return ", ".join(names[:3]) + " et al."
        return ", ".join(names)
    if isinstance(val, dict):
        return clean_text(val.get("name") or val.get("fullname") or val.get("title") or "")
    return clean_text(val)


def _map_json_record(
    record: dict[str, Any],
    source: SourceConfig,
    params: dict[str, Any],
) -> RawItem | None:
    fmap: dict[str, Any] = dict(params.get("field_map") or {})

    title_val = _get_nested(
        record,
        fmap.get("title", ["title", "name", "cnName", "C_C_NAME", "docTitle", "subject"]),
    )
    title = clean_text(title_val)
    if not title:
        return None

    tpl_ctx = dict(record)
    if fmap.get("id"):
        mapped_id = _get_nested(record, fmap["id"])
        if mapped_id is not None:
            tpl_ctx["id"] = mapped_id

    raw_url = _get_nested(
        record,
        fmap.get("url", ["url", "link", "href", "html_url", "docPubUrl", "detailUrl"]),
    )
    url_str = str(raw_url).strip() if raw_url else ""
    url_template = fmap.get("url_template") or params.get("url_template")
    if not url_str and url_template:
        url_str = _format_template(str(url_template), tpl_ctx)
    base_url = str(params.get("base_url") or source.homepage or source.url)
    if url_str:
        url_str = urllib.parse.urljoin(base_url, url_str)
    final_url = safe_url(url_str)
    if not final_url:
        return None

    summary_val = _get_nested(
        record,
        fmap.get("summary", ["summary", "description", "abstract", "digest", "content", "intro"]),
    )
    summary = clean_text(summary_val, max_len=400)
    extra_text = clean_text(summary_val)

    date_val = _get_nested(
        record,
        fmap.get(
            "published_at",
            [
                "published_at",
                "publishedAt",
                "publishTime",
                "publishDate",
                "pubDate",
                "createTime",
                "created_at",
                "updated_at",
                "date",
                "releaseDate",
                "issueDate",
            ],
        ),
    )
    published_at = parse_date(date_val) or parse_date(final_url)

    std_code = normalize_code(
        _get_nested(record, fmap.get("std_code", ["std_code", "stdCode", "C_STD_CODE", "code"]))
    )
    plan_code = normalize_code(
        _get_nested(record, fmap.get("plan_code", ["plan_code", "planCode", "C_PLAN_CODE"]))
    )
    status = normalize_status(
        _get_nested(record, fmap.get("status", ["status", "statusName", "STATE", "STATUS_NAME"]))
    ) or str(params.get("default_status") or "")
    org = (
        _format_org_value(
            _get_nested(
                record,
                fmap.get("org", ["org", "organization", "department", "author", "authors", "source", "CD_NAME"]),
            )
        )
        or str(params.get("default_org") or "")
    )
    level = (
        clean_text(_get_nested(record, fmap.get("level", ["level"])))
        or str(params.get("default_level") or "")
        or source.level
    )

    drafting_raw = _get_nested(
        record, fmap.get("drafting_orgs", ["drafting_orgs", "draftUnitName", "DRAFT_UNIT"])
    )
    drafting_orgs: list[str] = []
    if isinstance(drafting_raw, list):
        drafting_orgs = dedupe_str_list(
            [str(x.get("name") or "") if isinstance(x, dict) else str(x) for x in drafting_raw]
        )
    elif isinstance(drafting_raw, str) and drafting_raw.strip():
        parts = re.split(r"[、,，;；\n\r]+", strip_html(drafting_raw))
        drafting_orgs = dedupe_str_list([p for p in parts if p and p.upper() != "N/A"])

    tags_raw = _get_nested(record, fmap.get("tags", ["tags", "keywords", "category", "ai_keywords"]))
    tags: list[str] = []
    if isinstance(tags_raw, list):
        tags = dedupe_str_list(
            [
                str(t.get("name") or t.get("label") or t.get("term") or "") if isinstance(t, dict) else str(t)
                for t in tags_raw
            ]
        )
    elif isinstance(tags_raw, str) and tags_raw.strip():
        tags = dedupe_str_list(re.split(r"[,，;；、]+", tags_raw))

    attachments: list[dict[str, str]] = []
    att_raw = _get_nested(record, fmap.get("attachments", ["attachments", "files"]))
    if isinstance(att_raw, list):
        for att in att_raw:
            if isinstance(att, dict):
                att_url = urllib.parse.urljoin(base_url, str(att.get("url") or att.get("href") or ""))
                att_label = clean_text(att.get("label") or att.get("name") or att.get("title") or "附件")
                if safe_url(att_url):
                    attachments.append({"label": att_label, "url": safe_url(att_url)})

    pdf_tpl = fmap.get("pdf_url_template") or params.get("pdf_url_template")
    if pdf_tpl:
        pdf_url = safe_url(_format_template(str(pdf_tpl), tpl_ctx))
        if pdf_url:
            attachments.append({"label": str(params.get("pdf_label") or "PDF 原文"), "url": pdf_url})

    return RawItem(
        source_id=source.id,
        source_name=source.name,
        track=source.track,
        level=level,
        title=title,
        url=final_url,
        summary=summary,
        published_at=published_at,
        std_code=std_code,
        plan_code=plan_code,
        status=status,
        org=org,
        drafting_orgs=drafting_orgs,
        attachments=dedupe_attachments(attachments),
        tags=tags,
        raw_payload=record,
        extra_text=extra_text,
    )


def _local_tag(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1].lower()
    return tag.lower()


def _xml_child_text(elem: ET.Element, names: tuple[str, ...]) -> str:
    for child in elem:
        if _local_tag(child.tag) in names:
            txt = "".join(child.itertext()).strip()
            if txt:
                return txt
    return ""


def _xml_children(elem: ET.Element, names: tuple[str, ...]) -> list[ET.Element]:
    return [child for child in elem if _local_tag(child.tag) in names]


# ---------------------------------------------------------------------------
# Adapter 1: samr_gb_api (std.samr.gov.cn national/industry standards API)
# ---------------------------------------------------------------------------


def parse_samr_detail_html(html_text: str, detail_url: str) -> dict[str, Any]:
    """Extract drafting organizations, drafters, and PDF attachment links from std.samr.gov.cn detail HTML."""
    script_data: dict[str, Any] = {}
    m = _SAMR_INIT_DATA_RE.search(html_text)
    if m:
        try:
            script_data = json.loads(m.group(1))
        except json.JSONDecodeError:
            script_data = {}

    drafting_raw = script_data.get("draftUnitName") or script_data.get("draftUnit") or ""
    drafters_raw = script_data.get("drafterName") or ""

    if not drafting_raw:
        td_m = re.search(
            r"主要起草单位\s*</t[dh]>\s*<td[^>]*>(.*?)</td>",
            html_text,
            re.IGNORECASE | re.DOTALL,
        )
        if td_m:
            drafting_raw = strip_html(td_m.group(1))

    if not drafters_raw:
        td_m = re.search(
            r"主要起草人\s*</t[dh]>\s*<td[^>]*>(.*?)</td>",
            html_text,
            re.IGNORECASE | re.DOTALL,
        )
        if td_m:
            drafters_raw = strip_html(td_m.group(1))

    drafting_orgs: list[str] = []
    if isinstance(drafting_raw, list):
        drafting_orgs = dedupe_str_list([str(x) for x in drafting_raw])
    elif isinstance(drafting_raw, str) and drafting_raw.strip():
        parts = re.split(r"[、,，;；\n\r]+", strip_html(drafting_raw))
        drafting_orgs = dedupe_str_list([p for p in parts if p and p.upper() != "N/A"])

    attachments: list[dict[str, str]] = []
    id_m = _SAMR_HEX_ID_RE.search(detail_url)
    if id_m and "std.samr.gov.cn/gb/" in detail_url:
        std_id = id_m.group(1)
        has_down = "downFile" in html_text or "征求意见稿" in html_text or "编制说明" in html_text
        if has_down:
            attachments.append(
                {
                    "label": "征求意见稿/标准草案",
                    "url": f"https://std.samr.gov.cn/gb/search/downFile?id={std_id}&docType=draft",
                }
            )
            attachments.append(
                {
                    "label": "编制说明",
                    "url": f"https://std.samr.gov.cn/gb/search/downFile?id={std_id}&docType=explanation",
                }
            )

    return {
        "drafting_orgs": drafting_orgs,
        "main_drafters": clean_text(drafters_raw),
        "attachments": dedupe_attachments(attachments),
        "script_data": script_data,
    }


def _samr_detail_url(
    record: dict[str, Any],
    tid: Any,
    params: dict[str, Any],
) -> str:
    rec_id = str(record.get("id") or record.get("ID") or record.get("C_ID") or "").strip()
    if not rec_id:
        raw_url = record.get("url") or record.get("detailUrl") or ""
        return safe_url(str(raw_url))

    templates = params.get("detail_url_templates") or {}
    table_name = str(record.get("TABLE_NAME") or record.get("tableName") or "").upper()
    if isinstance(templates, dict):
        for key in (str(tid), table_name, table_name.lower()):
            if key in templates:
                return safe_url(str(templates[key]).format(id=rec_id))
    if params.get("detail_url_template"):
        return safe_url(str(params["detail_url_template"]).format(id=rec_id))

    tid_str = str(tid) if tid is not None else ""
    if tid_str == "3" or "HB" in table_name or "HANG" in table_name:
        return f"https://std.samr.gov.cn/hb/search/stdHBDetailed?id={rec_id}"
    if tid_str == "4" or "DB" in table_name:
        return f"https://std.samr.gov.cn/db/search/stdDBDetailed?id={rec_id}"
    return f"https://std.samr.gov.cn/gb/search/gbDetailed?id={rec_id}"


def _samr_infer_level(record: dict[str, Any], tid: Any, default_level: str) -> str:
    std_code = normalize_code(record.get("C_STD_CODE") or record.get("stdCode"))
    table_name = str(record.get("TABLE_NAME") or "").upper()
    tid_str = str(tid) if tid is not None else ""
    if std_code.startswith("GB"):
        return "国标"
    if std_code.startswith("T/"):
        return "团标"
    if std_code.startswith("DB") or "DB" in table_name or tid_str == "4":
        return "地标"
    if "HB" in table_name or "HANG" in table_name or tid_str == "3":
        return "行标"
    if "GB" in table_name or tid_str in ("1", "2", "5"):
        return "国标"
    return default_level or "国标"


def _split_orgs(raw: Any) -> list[str]:
    if isinstance(raw, list):
        return dedupe_str_list([str(x) for x in raw])
    if isinstance(raw, str) and raw.strip():
        parts = re.split(r"[、,，;；\n\r]+", strip_html(raw))
        return dedupe_str_list([p for p in parts if p and p.upper() != "N/A"])
    return []


def _parse_samr_iso_cards(
    html_text: str,
    source: SourceConfig,
    params: dict[str, Any],
    query_kw: str,
) -> list[RawItem]:
    """Parse ISO standard HTML cards from std.samr.gov.cn/search/isoPage."""
    marker = str(params.get("card_split_marker") or '<div class="panel panel-default post"')
    detail_tpl = str(
        params.get("detail_url_template") or "https://std.samr.gov.cn/gj/search/gjDetailed?id={pid}"
    )
    default_level = str(params.get("default_level") or source.level or "国际")
    default_org = str(params.get("default_org") or source.name)

    parts = html_text.split(marker)
    if len(parts) <= 1:
        return []

    items: list[RawItem] = []
    for card in parts[1:]:
        # Extract pid and standard code from <a tid="..." pid="...">CODE</a>
        link_m = re.search(
            r"""<a\b[^>]*\bpid\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""",
            card,
            re.IGNORECASE | re.DOTALL,
        )
        if not link_m:
            continue
        pid = link_m.group(1).strip()
        std_code = normalize_code(strip_html(link_m.group(2)))
        detail_url = safe_url(detail_tpl.format(pid=pid, id=pid))
        if not detail_url:
            continue

        status_m = re.search(
            r"""<span\b[^>]*class\s*=\s*["'][^"']*s-status[^"']*["'][^>]*>(.*?)</span>""",
            card,
            re.IGNORECASE | re.DOTALL,
        )
        status = normalize_status(strip_html(status_m.group(1))) if status_m else ""

        # Extract structured fields from cleaned card text
        plain = re.sub(r"<(?:br|p|/p|/div|/li|/tr)[^>]*>", "\n", card, flags=re.IGNORECASE)
        plain = html.unescape(_META_TAG_STRIP_RE.sub(" ", plain))
        plain = re.sub(r"[ \t\r\u200b\ufeff\u00a0]+", " ", plain)

        en_m = re.search(r"标准英文名称\s*[：:]?\s*(.+)", plain)
        cn_m = re.search(r"标准中文名称\s*[：:]?\s*(.+)", plain)
        org_m = re.search(r"国际组织机构\s*[：:]?\s*(.+)", plain)
        pub_m = re.search(r"发布于\s*[：:]?\s*([0-9\-/.年月日]+)", plain)

        en_name = clean_text(en_m.group(1).split("\n")[0]) if en_m else ""
        cn_name = clean_text(cn_m.group(1).split("\n")[0]) if cn_m else ""
        # Trim trailing sibling field labels if on same line
        for label in ("国际组织机构", "发布于", "标准英文名称", "标准中文名称", "ICS分类", "CCS分类"):
            if label in en_name:
                en_name = en_name.split(label, 1)[0].strip()
            if label in cn_name:
                cn_name = cn_name.split(label, 1)[0].strip()

        org = clean_text(org_m.group(1).split("\n")[0]) if org_m else default_org
        if "发布于" in org:
            org = org.split("发布于", 1)[0].strip()
        org = org or default_org

        published_at = parse_date(pub_m.group(1)) if pub_m else None

        if cn_name and en_name and cn_name.lower() != en_name.lower():
            title = f"{cn_name} ({en_name})"
        else:
            title = cn_name or en_name or std_code
        if not title:
            continue

        summary_parts = []
        if std_code:
            summary_parts.append(f"标准号：{std_code}")
        if en_name and en_name != title:
            summary_parts.append(en_name)
        if org:
            summary_parts.append(f"国际组织：{org}")
        summary = " | ".join(summary_parts)

        items.append(
            RawItem(
                source_id=source.id,
                source_name=source.name,
                track=source.track,
                level=default_level,
                title=title,
                url=detail_url,
                summary=summary,
                published_at=published_at,
                std_code=std_code,
                status=status or "现行",
                org=org,
                tags=dedupe_str_list([query_kw, default_level, org]),
                raw_payload={"pid": pid, "std_code": std_code, "en_name": en_name, "cn_name": cn_name},
                extra_text=f"{query_kw} {en_name} {cn_name} {org}",
            )
        )
    return items


_META_TAG_STRIP_RE = re.compile(r"<[^>]+>")


@register_adapter("samr_gb_api")
def fetch_samr_gb_api(
    source: SourceConfig,
    fetcher: Fetcher = http_fetch,
    enrich_details: bool = False,
) -> AdapterResult:
    params = source.params
    mode = str(params.get("mode") or "advanced_search").strip().lower()
    method = str(params.get("method") or "GET").upper()
    headers = dict(params.get("headers") or {})
    timeout = int(params.get("timeout", 20))
    page_size = int(params.get("page_size", 50))
    max_pages = int(params.get("max_pages", 2))
    default_level = str(params.get("default_level") or source.level or "国标")
    default_org = str(params.get("default_org") or source.name)

    # Mode: GB proposed-project publicity (std.samr.gov.cn/gb/search/gbSuggestionPlanPage)
    if mode == "suggestion_plan":
        state = str(params.get("state", "0"))
        search_text = str(params.get("search_text") or "")
        headers.setdefault("Referer", f"https://std.samr.gov.cn/gb/gbSuggestionPlan?state={state}")
        headers.setdefault("Accept", "application/json, text/javascript, */*; q=0.01")
        page_size = int(params.get("page_size", 100))
        max_pages = int(params.get("max_pages", 6))

        total_latency = 0
        last_http_status: int | None = None
        items = []
        seen_urls: set[str] = set()
        errors: list[str] = []
        success_calls = 0

        for page_num in range(1, max_pages + 1):
            qp = {
                "searchText": search_text,
                "state": state,
                "pageNumber": page_num,
                "pageSize": page_size,
            }
            try:
                resp = fetcher(source.url, method="GET", params=qp, headers=headers, timeout=timeout)
            except HttpFetchError as exc:
                total_latency += exc.latency_ms
                if exc.http_status is not None:
                    last_http_status = exc.http_status
                errors.append(str(exc))
                break

            total_latency += resp.latency_ms
            last_http_status = resp.status_code
            success_calls += 1

            try:
                payload = json.loads(resp.text)
            except json.JSONDecodeError as exc:
                errors.append(f"Invalid JSON response: {exc}")
                break

            rows = _find_json_records(payload, params.get("items_path"))
            if not rows:
                break

            for row in rows:
                title = clean_text(row.get("C_C_NAME") or row.get("TITLE") or row.get("title"))
                if not title:
                    continue
                rec_id = str(
                    row.get("id") or row.get("DETAIL_ID") or row.get("PLAN_CODE") or ""
                ).strip()
                if not rec_id:
                    rec_id = hashlib.sha1(title.encode("utf-8")).hexdigest()[:12]
                item_url = (
                    f"https://std.samr.gov.cn/gb/gbSuggestionPlan?"
                    f"{urllib.parse.urlencode({'state': state, 'id': rec_id})}"
                )
                if item_url in seen_urls:
                    continue
                seen_urls.add(item_url)

                raw_code = clean_text(row.get("PLAN_CODE") or row.get("PROJECT_ID") or "")
                norm_code = normalize_code(raw_code)
                plan_code = (
                    norm_code
                    if norm_code and _MIIT_OFFICIAL_PLAN_CODE_RE.match(norm_code)
                    else ""
                )
                proposal_code = "" if plan_code else raw_code
                nature = clean_text(row.get("STD_NATURE") or "")
                end_date = parse_date(row.get("END_DATE"))
                summary_bits = ["国标委拟立项公示"]
                if nature:
                    summary_bits.append(f"{nature}国标")
                if end_date:
                    summary_bits.append(f"截止 {end_date}")
                if raw_code:
                    summary_bits.append(f"申报号：{raw_code}")
                tags = dedupe_str_list(
                    ["拟立项公示", f"{nature}国标" if nature else ""]
                )
                raw_meta = dict(row)
                if proposal_code:
                    raw_meta["proposal_code"] = proposal_code

                items.append(
                    RawItem(
                        source_id=source.id,
                        source_name=source.name,
                        track=source.track,
                        level=default_level,
                        title=title,
                        url=item_url,
                        summary="｜".join(summary_bits),
                        published_at=parse_date(row.get("PUBLICITY_START_DATE") or row.get("PUBLISH_DATE")),
                        plan_code=plan_code,
                        status="拟立项",
                        org=default_org,
                        tags=tags,
                        raw_payload=raw_meta,
                    )
                )

            total_count = payload.get("total") if isinstance(payload, dict) else None
            if len(rows) < page_size:
                break
            if isinstance(total_count, int) and page_num * page_size >= total_count:
                break

        if success_calls == 0 and errors:
            return AdapterResult(
                items=[],
                http_status=last_http_status,
                latency_ms=total_latency,
                error="; ".join(errors[:3]),
                fetched_count=0,
            )
        return AdapterResult(
            items=items,
            http_status=last_http_status,
            latency_ms=total_latency,
            error=None,
            fetched_count=len(items),
        )

    # Mode: ISO standards HTML cards mirror on std.samr.gov.cn/search/isoPage
    if mode == "iso_search":
        headers.setdefault("Referer", source.homepage or "https://std.samr.gov.cn/search/iso")
        raw_queries = params.get("queries") or [""]
        query_list = [str(q).strip() for q in raw_queries if str(q).strip()] or [""]

        total_latency = 0
        last_http_status: int | None = None
        items: list[RawItem] = []
        seen_urls: set[str] = set()
        errors: list[str] = []
        success_calls = 0

        for q in query_list:
            qp = {
                "tid": params.get("tid", ""),
                "q": q,
                "pageNumber": 1,
                "pageSize": page_size,
            }
            try:
                resp = fetcher(source.url, method="GET", params=qp, headers=headers, timeout=timeout)
            except HttpFetchError as exc:
                total_latency += exc.latency_ms
                if exc.http_status is not None:
                    last_http_status = exc.http_status
                errors.append(str(exc))
                continue

            total_latency += resp.latency_ms
            last_http_status = resp.status_code
            success_calls += 1

            for item in _parse_samr_iso_cards(resp.text, source, params, q):
                if item.url not in seen_urls:
                    seen_urls.add(item.url)
                    items.append(item)

        if success_calls == 0 and errors:
            return AdapterResult(
                items=[],
                http_status=last_http_status,
                latency_ms=total_latency,
                error="; ".join(errors[:3]),
                fetched_count=0,
            )
        return AdapterResult(
            items=items,
            http_status=last_http_status,
            latency_ms=total_latency,
            error=None,
            fetched_count=len(items),
        )

    # Mode: advanced_search (gbAdvancedSearchPage JSON API, tid=1..5)
    headers.setdefault("Referer", "https://std.samr.gov.cn/gb/search/gbAdvancedSearch")
    headers.setdefault("Accept", "application/json, text/javascript, */*; q=0.01")
    q_param = str(params.get("query_field") or params.get("query_param_name") or "std_p8")
    page_param = str(params.get("page_param") or "pageNumber")
    size_param = str(params.get("size_param") or "pageSize")
    download_prefix = str(
        params.get("download_url_prefix")
        or "https://std.samr.gov.cn/dcpspTools/gbPlan/download?path="
    )

    # Build list of query specs from params (supports string list OR dict list)
    query_specs: list[dict[str, Any]] = []
    base_qp = dict(params.get("query_params") or {})
    if "tid" in params and "tid" not in base_qp:
        base_qp["tid"] = params["tid"]

    if isinstance(params.get("queries"), list) and params["queries"]:
        for q in params["queries"]:
            if isinstance(q, dict):
                spec = dict(base_qp)
                spec.update(q)
                query_specs.append(spec)
            elif isinstance(q, str) and q.strip():
                spec = dict(base_qp)
                spec[q_param] = q.strip()
                query_specs.append(spec)
    else:
        tids = params.get("tids")
        if tids is None:
            tids = [base_qp.get("tid")]
        keywords = params.get("keywords")
        if keywords is None:
            kw = params.get("q") or params.get("keyword") or base_qp.get(q_param)
            keywords = [kw] if kw is not None else [None]
        for t in tids:
            for kw in keywords:
                spec = dict(base_qp)
                if t is not None:
                    spec["tid"] = t
                if kw is not None:
                    spec[q_param] = kw
                query_specs.append(spec)

    if not query_specs:
        query_specs = [base_qp]

    total_latency = 0
    last_http_status: int | None = None
    seen_keys: set[str] = set()
    items = []
    errors = []
    success_calls = 0

    for spec in query_specs:
        tid = spec.get("tid")
        query_kw = str(spec.get(q_param) or spec.get("q") or spec.get("keyword") or "").strip()
        for page_num in range(1, max_pages + 1):
            qp = dict(spec)
            qp.setdefault(size_param, page_size)
            qp[page_param] = page_num
            try:
                if method == "POST":
                    form_bytes = urllib.parse.urlencode(qp).encode("utf-8")
                    post_headers = dict(headers)
                    post_headers.setdefault("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8")
                    resp = fetcher(source.url, method="POST", headers=post_headers, body=form_bytes, timeout=timeout)
                else:
                    resp = fetcher(source.url, method="GET", params=qp, headers=headers, timeout=timeout)
            except HttpFetchError as exc:
                total_latency += exc.latency_ms
                if exc.http_status is not None:
                    last_http_status = exc.http_status
                errors.append(str(exc))
                break

            total_latency += resp.latency_ms
            last_http_status = resp.status_code
            success_calls += 1

            try:
                payload = json.loads(resp.text)
            except json.JSONDecodeError as exc:
                errors.append(f"Invalid JSON response: {exc}")
                break

            records = _find_json_records(payload, params.get("items_path"))
            if not records:
                break

            for rec in records:
                rec_id = str(rec.get("id") or rec.get("ID") or rec.get("C_ID") or "").strip()
                title = clean_text(
                    rec.get("C_C_NAME")
                    or rec.get("cnName")
                    or rec.get("C_PLAN_NAME")
                    or rec.get("planName")
                    or rec.get("title")
                )
                if not title:
                    continue

                std_code = normalize_code(
                    rec.get("C_STD_CODE") or rec.get("stdCode") or rec.get("STD_CODE")
                )
                plan_code = normalize_code(
                    rec.get("C_PLAN_CODE") or rec.get("planCode") or rec.get("PLAN_CODE")
                )
                dedupe_key = rec_id or std_code or plan_code or title
                if dedupe_key in seen_keys:
                    continue
                seen_keys.add(dedupe_key)

                detail_url = _samr_detail_url(rec, tid, params)
                if not detail_url:
                    continue

                raw_status = (
                    rec.get("STATUS_NAME")
                    or rec.get("STATE")
                    or rec.get("STATE2")
                    or rec.get("STATUS")
                    or rec.get("PROJECT_STATE")
                    or rec.get("status")
                )
                status = normalize_status(raw_status) or str(params.get("default_status") or "")
                if not status and str(tid) == "5":
                    status = "拟立项"

                org = (
                    clean_text(
                        rec.get("CD_NAME")
                        or rec.get("TC_NAME")
                        or rec.get("TA_CODE")
                        or rec.get("C_CHARGE_DEPT")
                        or rec.get("CHARGE_DEPT")
                        or rec.get("PROVINCE")
                        or rec.get("ORG_NAME")
                    )
                    or default_org
                )
                # Preferred official date chain: ISSUE_DATE -> SEND_DATE -> ACT_DATE -> SYS_INPUTIME
                pub_date = (
                    parse_date(rec.get("ISSUE_DATE"))
                    or parse_date(rec.get("SEND_DATE"))
                    or parse_date(rec.get("ACT_DATE"))
                    or parse_date(rec.get("PUBLISH_DATE"))
                    or parse_date(rec.get("SYS_INPUTIME"))
                    or parse_date(rec.get("CREATE_TIME"))
                )
                level = _samr_infer_level(rec, tid, default_level)
                drafting_orgs = _split_orgs(
                    rec.get("DRAFT_UNIT") or rec.get("draftUnitName") or rec.get("C_DRAFT_UNIT")
                )

                # Direct PDF download links from SAMR JSON (BUZ_RFCFILE_PATH & BUZ_COIFILE_PATH)
                attachments: list[dict[str, str]] = []
                rfc_path = str(rec.get("BUZ_RFCFILE_PATH") or "").strip()
                coi_path = str(rec.get("BUZ_COIFILE_PATH") or "").strip()
                if rfc_path:
                    att_url = safe_url(download_prefix + urllib.parse.quote(rfc_path, safe=""))
                    if att_url:
                        attachments.append({"label": "征求意见稿 (PDF)", "url": att_url})
                if coi_path:
                    att_url = safe_url(download_prefix + urllib.parse.quote(coi_path, safe=""))
                    if att_url:
                        attachments.append({"label": "编制说明 (PDF)", "url": att_url})

                summary_parts: list[str] = []
                if rec.get("C_E_NAME"):
                    summary_parts.append(clean_text(rec.get("C_E_NAME")))
                if rec.get("TA_CODE"):
                    summary_parts.append(f"归口：{clean_text(rec.get('TA_CODE'))}")
                if rec.get("ISSUE_DATE"):
                    issue_d = parse_date(rec.get("ISSUE_DATE"))
                    if issue_d:
                        summary_parts.append(f"发布日期：{issue_d}")
                if rec.get("ACT_DATE"):
                    act_d = parse_date(rec.get("ACT_DATE"))
                    if act_d:
                        summary_parts.append(f"实施日期：{act_d}")
                if rec.get("DRAFT_STAFF"):
                    summary_parts.append(f"起草人：{clean_text(rec.get('DRAFT_STAFF'))}")
                summary = " | ".join(summary_parts)

                tags = dedupe_str_list(
                    [t for t in [query_kw, level, str(rec.get("TA_CODE") or "").strip()] if t]
                )
                items.append(
                    RawItem(
                        source_id=source.id,
                        source_name=source.name,
                        track=source.track,
                        level=level,
                        title=title,
                        url=detail_url,
                        summary=summary,
                        published_at=pub_date,
                        std_code=std_code,
                        plan_code=plan_code,
                        status=status,
                        org=org,
                        drafting_orgs=drafting_orgs,
                        attachments=dedupe_attachments(attachments),
                        tags=tags,
                        raw_payload=rec,
                        extra_text=f"{query_kw} {rec.get('C_E_NAME') or ''} {org} {rec.get('DRAFT_UNIT') or ''}",
                    )
                )

            total_count = payload.get("total") if isinstance(payload, dict) else None
            if len(records) < page_size:
                break
            if isinstance(total_count, int) and page_num * page_size >= total_count:
                break

    if success_calls == 0 and errors:
        return AdapterResult(
            items=[],
            http_status=last_http_status,
            latency_ms=total_latency,
            error="; ".join(errors[:3]),
            fetched_count=0,
        )

    # Optional detail enrichment (only needed when drafting_orgs/attachments missing in list payload)
    do_enrich = enrich_details or bool(params.get("enrich_details", False))
    if do_enrich and items:
        max_enrich = int(params.get("max_enrich", 20))
        enriched_count = 0
        for item in items:
            if enriched_count >= max_enrich:
                break
            if "std.samr.gov.cn/" not in item.url:
                continue
            if item.drafting_orgs and item.attachments:
                continue
            try:
                d_resp = fetcher(item.url, method="GET", headers={"Referer": "https://std.samr.gov.cn/"}, timeout=timeout)
                total_latency += d_resp.latency_ms
                detail = parse_samr_detail_html(d_resp.text, item.url)
                if detail["drafting_orgs"]:
                    item.drafting_orgs = dedupe_str_list(item.drafting_orgs + detail["drafting_orgs"])
                if detail["attachments"]:
                    item.attachments = dedupe_attachments(item.attachments + detail["attachments"])
                if detail["main_drafters"] and "起草人" not in item.summary:
                    suffix = f"主要起草人：{detail['main_drafters']}"
                    item.summary = f"{item.summary} | {suffix}" if item.summary else suffix
                enriched_count += 1
            except HttpFetchError:
                continue

    return AdapterResult(
        items=items,
        http_status=last_http_status,
        latency_ms=total_latency,
        error=None,
        fetched_count=len(items),
    )


# ---------------------------------------------------------------------------
# Adapter 1b: std_miit_api (MIIT Industry Standard Platform — std.miit.gov.cn)
# ---------------------------------------------------------------------------

_MIIT_OFFICIAL_PLAN_CODE_RE = re.compile(
    r"^(?:20\d{2}\d{4}-[A-Z]-\d{3}|20\d{2}-\d{3,5}[A-Z]?-[A-Z]{2,4})$",
    re.IGNORECASE,
)
_MIIT_ORG_SPLIT_RE = re.compile(r"[、,，;；\n\r]+")


def _miit_extract_records(payload: Any) -> tuple[list[dict[str, Any]], int | None]:
    if not isinstance(payload, dict):
        return [], None
    data = payload.get("data")
    if isinstance(data, list):
        recs = [r for r in data if isinstance(r, dict)]
        return recs, len(recs)
    if isinstance(data, dict):
        total = data.get("total")
        total_int = int(total) if isinstance(total, int) else None
        for key in ("objects", "records", "list", "rows"):
            val = data.get(key)
            if isinstance(val, list):
                return [r for r in val if isinstance(r, dict)], total_int
    return [], None


def _miit_split_drafting_orgs(raw: Any) -> list[str]:
    if not raw:
        return []
    text = clean_text(raw)
    if not text:
        return []
    parts = [clean_text(p) for p in _MIIT_ORG_SPLIT_RE.split(text)]
    return dedupe_str_list([p for p in parts if p and len(p) >= 2])


def _miit_notice_descriptor(notice_type: str, mode: str) -> dict[str, str]:
    nt = (notice_type or "").strip()
    nt_low = nt.lower()
    if nt_low == "bpgs":
        return {
            "status": "正在审批",
            "stage_label": "报批公示",
            "level": "行标",
            "view_path": "/ShowMoreView/3",
            "view_t": "hb",
        }
    if nt_low in ("tgb_bpgs", "qgb_bpgs"):
        return {
            "status": "正在审批",
            "stage_label": "国标报批公示",
            "level": "国标",
            "view_path": "/ShowMoreViewGb/3",
            "view_t": "gb",
        }
    if nt_low == "lxgs":
        return {
            "status": "拟立项",
            "stage_label": "立项公示",
            "level": "行标",
            "view_path": "/ShowMoreView/2",
            "view_t": "hb",
        }
    if nt_low in ("tgb_lxgs", "qgb_lxgs"):
        return {
            "status": "拟立项",
            "stage_label": "国标立项公示",
            "level": "国标",
            "view_path": "/ShowMoreViewGb/2",
            "view_t": "gb",
        }
    if nt == "QGB_ZQYJ":
        return {
            "status": "征求意见",
            "stage_label": "强标草案征求意见",
            "level": "国标",
            "view_path": "/ShowMoreViewGb/2",
            "view_t": "gb",
        }
    if nt in ("HB_FSGS", "QGB_FSGS", "TGB_FSGS"):
        is_gb = nt.startswith(("QGB_", "TGB_"))
        return {
            "status": "正在审查",
            "stage_label": "复审公示",
            "level": "国标" if is_gb else "行标",
            "view_path": "/ShowMoreViewGb/4" if is_gb else "/ShowMoreView/4",
            "view_t": "gb" if is_gb else "hb",
        }
    if nt_low in ("bzlx", "tgb_bzlx", "qgb_bzlx") or mode == "plans":
        is_gb = nt_low.startswith(("tgb_", "qgb_"))
        return {
            "status": "立项",
            "stage_label": "国标计划下达" if is_gb else "计划下达",
            "level": "国标" if is_gb else "行标",
            "view_path": "/ShowMoreViewGb/1" if is_gb else "/ShowMoreView/1",
            "view_t": "gb" if is_gb else "hb",
        }
    if nt_low in ("bzfb", "bzfs", "tgb_bzfb", "qgb_bzfb", "hb_bzfb") or mode == "published":
        is_gb = nt_low.startswith(("tgb_", "qgb_"))
        return {
            "status": "已发布",
            "stage_label": "国标批准发布" if is_gb else "批准发布",
            "level": "国标" if is_gb else "行标",
            "view_path": "/ShowMoreViewGb/4" if is_gb else "/ShowMoreView/4",
            "view_t": "gb" if is_gb else "hb",
        }
    return {
        "status": "",
        "stage_label": "标准动态",
        "level": "行标",
        "view_path": "/ShowMoreView/3",
        "view_t": "hb",
    }


def _miit_build_item_url(
    base_url: str,
    *,
    view_path: str,
    notice_type: str,
    view_t: str,
    notice_id: str,
    item_key: str,
) -> str:
    query = urllib.parse.urlencode(
        {
            "noticeType": notice_type,
            "t": view_t,
            "noticeId": notice_id,
            "code": item_key,
        }
    )
    return f"{base_url.rstrip('/')}/#{view_path}?{query}"


@register_adapter("std_miit_api")
def fetch_std_miit_api(
    source: SourceConfig,
    fetcher: Fetcher = http_fetch,
    enrich_details: bool = False,
) -> AdapterResult:
    """Adapter for MIIT Industry Standard Information Service Platform (std.miit.gov.cn).

    Expands packaged MIIT publicity/plan/publication notices into individual standard records
    so domain matching runs per standard & TC rather than against first-item batch titles.
    """
    del enrich_details
    params = source.params
    mode = str(params.get("mode") or "publicity").strip().lower()
    timeout = int(params.get("timeout", 25))
    max_batches = int(params.get("max_batches", 20 if mode == "publicity" else (6 if mode == "plans" else 8)))
    page_size = int(params.get("page_size", 500 if mode != "published" else 1000))
    max_pages = int(params.get("max_pages", 4))
    batch_delay = float(params.get("batch_delay", 0.15 if fetcher is http_fetch else 0.0))
    default_level = str(params.get("default_level") or source.level or "行标")
    default_org = str(params.get("default_org") or "工业和信息化部")

    default_notice_type = {
        "publicity": "xmgs",
        "plans": "bzlx,qgb_bzlx,tgb_bzlx",
        "published": "bzfb,bzfs,qgb_bzfb,tgb_bzfb",
    }.get(mode, "xmgs")
    notice_type_query = str(params.get("notice_type") or default_notice_type)

    parsed_base = urllib.parse.urlsplit(source.url)
    base_url = f"{parsed_base.scheme}://{parsed_base.netloc}" if parsed_base.netloc else "https://std.miit.gov.cn"

    common_headers = {
        "Accept": "application/json, text/plain, */*",
        "Referer": f"{base_url}/",
        "Origin": base_url,
    }
    if isinstance(params.get("headers"), dict):
        common_headers.update({str(k): str(v) for k, v in params["headers"].items()})
    json_headers = {**common_headers, "Content-Type": "application/json;charset=UTF-8"}
    form_headers = {**common_headers, "Content-Type": "application/x-www-form-urlencoded;charset=utf-8"}

    total_latency = 0
    last_http_status: int | None = None
    errors: list[str] = []
    success_calls = 0

    def _post_json(path: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        nonlocal total_latency, last_http_status, success_calls
        try:
            resp = fetcher(
                f"{base_url}{path}",
                method="POST",
                headers=json_headers,
                body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                timeout=timeout,
            )
        except HttpFetchError as exc:
            total_latency += exc.latency_ms
            if exc.http_status is not None:
                last_http_status = exc.http_status
            errors.append(str(exc))
            return None
        total_latency += resp.latency_ms
        last_http_status = resp.status_code
        success_calls += 1
        try:
            return json.loads(resp.text)
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON from {path}: {exc}")
            return None

    def _post_form(path: str, form_params: dict[str, Any]) -> dict[str, Any] | None:
        nonlocal total_latency, last_http_status, success_calls
        encoded = urllib.parse.urlencode({k: v for k, v in form_params.items() if v is not None}).encode("utf-8")
        try:
            resp = fetcher(
                f"{base_url}{path}",
                method="POST",
                headers=form_headers,
                body=encoded,
                timeout=timeout,
            )
        except HttpFetchError as exc:
            total_latency += exc.latency_ms
            if exc.http_status is not None:
                last_http_status = exc.http_status
            errors.append(str(exc))
            return None
        total_latency += resp.latency_ms
        last_http_status = resp.status_code
        success_calls += 1
        try:
            return json.loads(resp.text)
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON from {path}: {exc}")
            return None

    # Step 1: Fetch batch list
    notice_list_path = str(
        params.get("notice_list_path") or "/kjsStandproject/front/project/notice/queryNoticeByPage"
    )
    list_payload = _post_json(
        notice_list_path,
        {"noticeType": notice_type_query, "pageNo": 1, "pageSize": max_batches},
    )
    if not list_payload or list_payload.get("code") not in (0, "0", None):
        err_msg = (list_payload or {}).get("msg") if isinstance(list_payload, dict) else None
        return AdapterResult(
            items=[],
            http_status=last_http_status,
            latency_ms=total_latency,
            error=err_msg or ("; ".join(errors[:3]) if errors else "Failed to query MIIT notices"),
            fetched_count=0,
        )

    batches, _ = _miit_extract_records(list_payload)
    seen_batches: set[tuple[str, str]] = {
        (str(b.get("noticeId") or "").strip(), str(b.get("noticeType") or "").strip())
        for b in batches
    }

    # Optional: Also fetch MIIT-managed national standard publicity batches (/kjsGbStandproject/)
    gb_notice_types = params.get("gb_notice_types") or []
    gb_max_batches = int(params.get("gb_max_batches", 8))
    if isinstance(gb_notice_types, list) and gb_notice_types:
        gb_list_path = str(
            params.get("gb_notice_list_path")
            or "/kjsGbStandproject/gb/front/project/notice/queryNoticeByPage"
        )
        for gnt in gb_notice_types:
            gnt_str = str(gnt or "").strip()
            if not gnt_str:
                continue
            if batch_delay > 0:
                time.sleep(batch_delay)
            gb_payload = _post_json(
                gb_list_path,
                {"noticeType": gnt_str, "pageNo": 1, "pageSize": gb_max_batches},
            )
            if not gb_payload or gb_payload.get("code") not in (0, "0", None):
                continue
            gb_recs, _ = _miit_extract_records(gb_payload)
            for gb_rec in gb_recs[:gb_max_batches]:
                gid = str(gb_rec.get("noticeId") or "").strip()
                gt = str(gb_rec.get("noticeType") or gnt_str).strip()
                if gid and (gid, gt) not in seen_batches:
                    seen_batches.add((gid, gt))
                    if not gb_rec.get("noticeType"):
                        gb_rec = {**gb_rec, "noticeType": gt}
                    batches.append(gb_rec)

    items: list[RawItem] = []
    seen_urls: set[str] = set()

    # Step 2: Expand each batch into individual standard records
    total_batch_cap = max_batches + (gb_max_batches * len(gb_notice_types) if isinstance(gb_notice_types, list) else 0)
    for b_idx, batch in enumerate(batches[:total_batch_cap]):
        notice_id = str(batch.get("noticeId") or "").strip()
        ntype = str(batch.get("noticeType") or "").strip()
        batch_title = clean_text(batch.get("title") or batch.get("titleJ") or "")
        if not notice_id or not ntype:
            continue

        if b_idx > 0 and batch_delay > 0:
            time.sleep(batch_delay)

        desc = _miit_notice_descriptor(ntype, mode)
        nt_low = ntype.lower()
        pub_date = parse_date(batch.get("displayTime")) or parse_date(batch.get("createTime"))
        end_date = parse_date(batch.get("endTime"))

        # Determine detail endpoint and base form params for this batch subtype
        detail_path = ""
        base_form: dict[str, Any] = {}
        if nt_low == "bpgs":
            detail_path = "/kjsStandproject/front/zxd/gsBatch/queryGsProjectInfoByPage"
            base_form = {
                "noticeId": notice_id,
                "noticeid": notice_id,
                "modelType": "bpgs",
                "searchType": 1,
                "keyword": "",
            }
        elif nt_low in ("tgb_bpgs", "qgb_bpgs"):
            detail_path = "/kjsGbStandproject/front/zxd/gsBatch/queryGsProjectInfoByPage"
            base_form = {
                "noticeId": notice_id,
                "noticeid": notice_id,
                "modelType": ntype,
                "searchType": 1,
                "keyword": "",
            }
        elif nt_low == "lxgs":
            detail_path = "/kjsStandproject/front/gsyj/KjsLxgsyjProject/queryGsProjectInfoByPage"
            base_form = {
                "noticeId": notice_id,
                "modelType": "lxgs",
                "searchType": 1,
                "keyWord": "",
            }
        elif nt_low in ("tgb_lxgs", "qgb_lxgs"):
            detail_path = "/kjsGbStandproject/gb/front/gsyj/KjsLxgsyjProject/queryGsProjectInfoByPage"
            base_form = {
                "noticeId": notice_id,
                "modelType": ntype,
                "searchType": 1,
                "keyWord": "",
            }
        elif ntype in ("HB_FSGS", "QGB_FSGS", "TGB_FSGS", "QGB_ZQYJ", "HB_BZFB", "QGB_BZFB", "TGB_BZFB"):
            detail_path = "/commGs/notice/project/findProjectByPage"
            base_form = {"niId": notice_id}
        elif nt_low == "bzlx":
            info_resp = _post_form(
                "/kjsStandproject/front/gsyj/KjsLxgsyjProject/queryNoticeInfo",
                {"noticeId": notice_id, "noticeType": ntype},
            )
            info_data = (info_resp or {}).get("data") if isinstance(info_resp, dict) else None
            ann_num = ""
            if isinstance(info_data, dict):
                ann_num = str(
                    info_data.get("announcementnumber") or info_data.get("announcementNumber") or ""
                ).strip()
            if not ann_num:
                # Without announcementNumber the API returns all 39k+ historical plans; skip safely
                continue
            detail_path = "/kjsStandproject/front/project/projectRevision/queryGsBaoPiInfoByPage"
            base_form = {
                "noticeId": notice_id,
                "noticeid": notice_id,
                "modelType": "bzlx",
                "announcementNumber": ann_num,
                "searchType": 1,
                "keyword": "",
            }
        elif nt_low in ("tgb_bzlx", "qgb_bzlx"):
            info_resp = _post_form(
                "/kjsGbStandproject/gb/front/gsyj/KjsLxgsyjProject/queryNoticeInfo",
                {"noticeId": notice_id, "noticeType": ntype},
            )
            info_data = (info_resp or {}).get("data") if isinstance(info_resp, dict) else None
            ann_num = ""
            if isinstance(info_data, dict):
                ann_num = str(
                    info_data.get("announcementnumber") or info_data.get("announcementNumber") or ""
                ).strip()
            if not ann_num:
                continue
            detail_path = "/kjsGbStandproject/gb/lxProjectInfo/queryPlanGsInfoByPage"
            base_form = {
                "noticeId": notice_id,
                "noticeid": notice_id,
                "modelType": ntype,
                "announcementNumber": ann_num,
                "searchType": 1,
                "keyword": "",
            }
        elif nt_low in ("bzfb", "bzfs"):
            detail_path = "/kjsStandproject/front/project/projectReview/queryGsReviewInfoByPage"
            base_form = {
                "noticeId": notice_id,
                "modelType": "fsjlgb",
                "searchType": 1,
                "keyword": "",
            }
        elif nt_low in ("tgb_bzfb", "qgb_bzfb"):
            detail_path = "/kjsGbStandproject/front/zxd/gsBatch/queryGgProjectInfoByPage"
            base_form = {
                "noticeid": notice_id,
                "modelType": "fsjlgb",
                "searchType": 1,
                "keyword": "",
            }
        else:
            continue

        batch_records: list[dict[str, Any]] = []
        for page_no in range(1, max_pages + 1):
            page_form = {**base_form, "pageNo": page_no, "pageSize": page_size}
            page_resp = _post_form(detail_path, page_form)
            if not page_resp or page_resp.get("code") not in (0, "0", None):
                break
            recs, total_count = _miit_extract_records(page_resp)
            if not recs:
                break
            batch_records.extend(recs)
            if len(recs) < page_size:
                break
            if total_count is not None and len(batch_records) >= total_count:
                break

        for rec in batch_records:
            title = clean_text(
                rec.get("piStandardname")
                or rec.get("piProjectname")
                or rec.get("fsiName")
                or rec.get("bpiBzm")
                or rec.get("standardName")
                or rec.get("projectName")
            )
            if not title:
                continue

            std_code = normalize_code(
                rec.get("standardNum") or rec.get("bpiBzh") or rec.get("piBzh") or ""
            )
            raw_plan_or_sub = clean_text(
                rec.get("bpiJhno") or rec.get("piProjectcode") or rec.get("projectCode") or ""
            )
            norm_plan_candidate = normalize_code(raw_plan_or_sub)
            plan_code = (
                norm_plan_candidate
                if norm_plan_candidate and _MIIT_OFFICIAL_PLAN_CODE_RE.match(norm_plan_candidate)
                else ""
            )
            submission_code = "" if plan_code else raw_plan_or_sub

            item_key = (
                std_code
                or plan_code
                or submission_code
                or hashlib.sha1(title.encode("utf-8")).hexdigest()[:12]
            )
            item_url = _miit_build_item_url(
                base_url,
                view_path=desc["view_path"],
                notice_type=ntype,
                view_t=desc["view_t"],
                notice_id=notice_id,
                item_key=item_key,
            )
            if item_url in seen_urls:
                continue
            seen_urls.add(item_url)

            tc_org = clean_text(
                rec.get("piTechnicalfocus")
                or rec.get("fsiUnitname")
                or rec.get("piGkdw")
                or rec.get("tcName")
                or ""
            )
            org = tc_org or default_org
            drafting_orgs = _miit_split_drafting_orgs(
                rec.get("piDraftingunit") or rec.get("fsiCyunit") or rec.get("bpiQcdw")
            )
            industry = clean_text(
                rec.get("industryName") or rec.get("piHyname") or rec.get("fsiHy") or ""
            )
            period = clean_text(rec.get("piPeriod") or "")

            # Build factual summary WITHOUT copying arbitrary first-standard publicity batch titles
            # (so unrelated items in a publicity batch never falsely match domain keywords)
            summary_parts: list[str] = []
            if mode == "publicity":
                deadline_note = f"（截止 {end_date}）" if end_date else ""
                summary_parts.append(f"工信部{desc['stage_label']}{deadline_note}")
            elif batch_title:
                summary_parts.append(f"工信部{desc['stage_label']}（{batch_title}）")
            else:
                summary_parts.append(f"工信部{desc['stage_label']}")
            if industry:
                summary_parts.append(f"行业：{industry}")
            if tc_org:
                summary_parts.append(f"归口：{tc_org}")
            if period and period.isdigit() and int(period) <= 120:
                summary_parts.append(f"周期：{period}个月")
            if drafting_orgs:
                summary_parts.append(f"起草单位：{len(drafting_orgs)}家")

            tags = dedupe_str_list([desc["stage_label"], industry])
            raw_meta = {
                "notice_id": notice_id,
                "notice_type": ntype,
                "batch_title": batch_title,
                "end_date": end_date,
                "industry": industry,
                "period": period,
            }
            if submission_code:
                raw_meta["submission_code"] = submission_code

            items.append(
                RawItem(
                    source_id=source.id,
                    source_name=source.name,
                    track=source.track,
                    level=desc["level"] or default_level,
                    title=title,
                    url=item_url,
                    summary="｜".join(summary_parts),
                    published_at=pub_date,
                    std_code=std_code,
                    plan_code=plan_code,
                    status=desc["status"],
                    org=org,
                    drafting_orgs=drafting_orgs,
                    tags=tags,
                    raw_payload=raw_meta,
                    extra_text=tc_org,
                )
            )

    if success_calls == 0 and errors:
        return AdapterResult(
            items=[],
            http_status=last_http_status,
            latency_ms=total_latency,
            error="; ".join(errors[:3]),
            fetched_count=0,
        )

    return AdapterResult(
        items=items,
        http_status=last_http_status,
        latency_ms=total_latency,
        error=None,
        fetched_count=len(items),
    )


# ---------------------------------------------------------------------------
# Adapter 2: arxiv_api (Atom XML)
# ---------------------------------------------------------------------------


@register_adapter("arxiv_api")
def fetch_arxiv_api(
    source: SourceConfig,
    fetcher: Fetcher = http_fetch,
    enrich_details: bool = False,
) -> AdapterResult:
    del enrich_details
    params = source.params
    qp: dict[str, Any] = dict(params.get("query_params") or {})
    for key in ("search_query", "id_list", "start", "max_results", "sortBy", "sortOrder"):
        if key in params and key not in qp:
            qp[key] = params[key]
    timeout = int(params.get("timeout", 25))
    headers = dict(params.get("headers") or {})

    try:
        resp = fetcher(source.url, method="GET", params=qp or None, headers=headers, timeout=timeout)
    except HttpFetchError as exc:
        return AdapterResult(
            items=[],
            http_status=exc.http_status,
            latency_ms=exc.latency_ms,
            error=str(exc),
            fetched_count=0,
        )

    try:
        root = ET.fromstring(resp.text)
    except ET.ParseError as exc:
        return AdapterResult(
            items=[],
            http_status=resp.status_code,
            latency_ms=resp.latency_ms,
            error=f"Invalid arXiv XML: {exc}",
            fetched_count=0,
        )

    items: list[RawItem] = []
    default_status = str(params.get("default_status") or "预印本")
    for entry in _xml_children(root, ("entry",)):
        title = clean_text(_xml_child_text(entry, ("title",)))
        if not title:
            continue

        entry_id = _xml_child_text(entry, ("id",))
        abs_url = ""
        pdf_url = ""
        for link in _xml_children(entry, ("link",)):
            href = (link.attrib.get("href") or "").strip()
            rel = (link.attrib.get("rel") or "").lower()
            ltitle = (link.attrib.get("title") or "").lower()
            ltype = (link.attrib.get("type") or "").lower()
            if ltitle == "pdf" or ltype == "application/pdf":
                pdf_url = href
            elif rel == "alternate" or not abs_url:
                abs_url = href
        raw_url = (abs_url or entry_id).replace("http://arxiv.org/", "https://arxiv.org/")
        final_url = safe_url(raw_url)
        if not final_url:
            continue

        full_summary = clean_text(_xml_child_text(entry, ("summary",)))
        summary = clean_text(full_summary, max_len=400)
        published_at = parse_date(_xml_child_text(entry, ("published", "updated")))

        authors: list[str] = []
        for author_el in _xml_children(entry, ("author",)):
            name = clean_text(_xml_child_text(author_el, ("name",)))
            if name:
                authors.append(name)
        if len(authors) > 3:
            org = ", ".join(authors[:3]) + " et al."
        else:
            org = ", ".join(authors)

        tags: list[str] = []
        for cat in _xml_children(entry, ("category", "primary_category")):
            term = (cat.attrib.get("term") or "").strip()
            if term:
                tags.append(term)
        arxiv_id_m = re.search(r"arxiv\.org/abs/([^\s?#]+)", final_url, re.IGNORECASE)
        if arxiv_id_m:
            tags.append(f"arXiv:{arxiv_id_m.group(1)}")

        attachments: list[dict[str, str]] = []
        if pdf_url:
            clean_pdf = safe_url(pdf_url.replace("http://arxiv.org/", "https://arxiv.org/"))
            if clean_pdf:
                attachments.append({"label": "arXiv PDF 原文", "url": clean_pdf})

        items.append(
            RawItem(
                source_id=source.id,
                source_name=source.name,
                track=source.track,
                level=str(params.get("default_level") or source.level or "论文"),
                title=title,
                url=final_url,
                summary=summary,
                published_at=published_at,
                status=default_status,
                org=org or str(params.get("default_org") or source.name),
                attachments=attachments,
                tags=dedupe_str_list(tags),
                raw_payload={"id": entry_id, "authors": authors, "categories": tags},
                extra_text=full_summary,
            )
        )

    return AdapterResult(
        items=items,
        http_status=resp.status_code,
        latency_ms=resp.latency_ms,
        error=None,
        fetched_count=len(items),
    )


# ---------------------------------------------------------------------------
# Adapter 3: atom_rss (RSS 2.0, RDF, Atom 1.0)
# ---------------------------------------------------------------------------


def parse_feed_xml(xml_text: str, source: SourceConfig, params: dict[str, Any]) -> list[RawItem]:
    """Parse Atom 1.0 or RSS 2.0/RDF XML into RawItems."""
    root = ET.fromstring(xml_text)
    root_tag = _local_tag(root.tag)
    max_items = int(params.get("max_items", 50))
    default_status = str(params.get("default_status") or "")
    items: list[RawItem] = []

    if root_tag == "feed":
        # Atom 1.0
        feed_title = clean_text(_xml_child_text(root, ("title",)))
        for entry in _xml_children(root, ("entry",))[:max_items]:
            title = clean_text(_xml_child_text(entry, ("title",)))
            if not title:
                continue
            link_url = ""
            attachments: list[dict[str, str]] = []
            for link in _xml_children(entry, ("link",)):
                href = (link.attrib.get("href") or "").strip()
                rel = (link.attrib.get("rel") or "alternate").lower()
                if not href:
                    continue
                if rel == "enclosure":
                    abs_att = safe_url(urllib.parse.urljoin(source.url, href))
                    if abs_att:
                        attachments.append({"label": link.attrib.get("title") or "附件", "url": abs_att})
                elif rel == "alternate" or not link_url:
                    link_url = href
            if not link_url:
                link_url = _xml_child_text(entry, ("id",))
            final_url = safe_url(urllib.parse.urljoin(source.url, link_url))
            if not final_url:
                continue

            raw_summary = _xml_child_text(entry, ("summary", "content"))
            summary = clean_text(raw_summary, max_len=400)
            published_at = parse_date(_xml_child_text(entry, ("published", "updated", "date")))
            author_el = _xml_children(entry, ("author",))
            org = clean_text(_xml_child_text(author_el[0], ("name",))) if author_el else ""
            if not org:
                org = str(params.get("default_org") or feed_title or source.name)
            tags = dedupe_str_list(
                [
                    (c.attrib.get("label") or c.attrib.get("term") or "".join(c.itertext())).strip()
                    for c in _xml_children(entry, ("category",))
                ]
            )
            items.append(
                RawItem(
                    source_id=source.id,
                    source_name=source.name,
                    track=source.track,
                    level=str(params.get("default_level") or source.level),
                    title=title,
                    url=final_url,
                    summary=summary,
                    published_at=published_at,
                    status=default_status,
                    org=org,
                    attachments=dedupe_attachments(attachments),
                    tags=tags,
                    raw_payload={"feed": "atom"},
                    extra_text=clean_text(raw_summary),
                )
            )
        return items

    # RSS 2.0 / RDF
    channel = _xml_children(root, ("channel",))
    channel_el = channel[0] if channel else root
    channel_title = clean_text(_xml_child_text(channel_el, ("title",)))
    entries = _xml_children(channel_el, ("item",)) or _xml_children(root, ("item",))
    for entry in entries[:max_items]:
        title = clean_text(_xml_child_text(entry, ("title",)))
        if not title:
            continue
        link_url = _xml_child_text(entry, ("link", "guid"))
        final_url = safe_url(urllib.parse.urljoin(source.url, link_url))
        if not final_url:
            continue
        raw_summary = _xml_child_text(entry, ("description", "encoded", "summary"))
        summary = clean_text(raw_summary, max_len=400)
        published_at = parse_date(_xml_child_text(entry, ("pubdate", "date", "updated")))
        org = (
            clean_text(_xml_child_text(entry, ("creator", "author")))
            or str(params.get("default_org") or channel_title or source.name)
        )
        tags = dedupe_str_list(["".join(c.itertext()).strip() for c in _xml_children(entry, ("category",))])
        attachments: list[dict[str, str]] = []
        for enc in _xml_children(entry, ("enclosure",)):
            href = (enc.attrib.get("url") or "").strip()
            abs_att = safe_url(urllib.parse.urljoin(source.url, href))
            if abs_att:
                attachments.append({"label": "附件", "url": abs_att})

        items.append(
            RawItem(
                source_id=source.id,
                source_name=source.name,
                track=source.track,
                level=str(params.get("default_level") or source.level),
                title=title,
                url=final_url,
                summary=summary,
                published_at=published_at,
                status=default_status,
                org=org,
                attachments=dedupe_attachments(attachments),
                tags=tags,
                raw_payload={"feed": "rss"},
                extra_text=clean_text(raw_summary),
            )
        )
    return items


@register_adapter("atom_rss")
def fetch_atom_rss(
    source: SourceConfig,
    fetcher: Fetcher = http_fetch,
    enrich_details: bool = False,
) -> AdapterResult:
    del enrich_details
    params = source.params
    timeout = int(params.get("timeout", 20))
    headers = dict(params.get("headers") or {})
    qp = params.get("query_params")
    try:
        resp = fetcher(source.url, method="GET", params=qp, headers=headers, timeout=timeout)
    except HttpFetchError as exc:
        return AdapterResult(
            items=[],
            http_status=exc.http_status,
            latency_ms=exc.latency_ms,
            error=str(exc),
            fetched_count=0,
        )

    try:
        items = parse_feed_xml(resp.text, source, params)
    except ET.ParseError as exc:
        return AdapterResult(
            items=[],
            http_status=resp.status_code,
            latency_ms=resp.latency_ms,
            error=f"Invalid RSS/Atom XML: {exc}",
            fetched_count=0,
        )

    return AdapterResult(
        items=items,
        http_status=resp.status_code,
        latency_ms=resp.latency_ms,
        error=None,
        fetched_count=len(items),
    )


# ---------------------------------------------------------------------------
# Adapter 4: github_releases (GitHub Releases Atom or REST JSON API)
# ---------------------------------------------------------------------------


def _extract_repo_from_url(url: str) -> str:
    m = re.search(r"github\.com/(?:repos/)?([^/]+/[^/]+?)(?:/releases|\.atom|$)", url, re.IGNORECASE)
    return m.group(1) if m else ""


@register_adapter("github_releases")
def fetch_github_releases(
    source: SourceConfig,
    fetcher: Fetcher = http_fetch,
    enrich_details: bool = False,
) -> AdapterResult:
    del enrich_details
    params = source.params
    timeout = int(params.get("timeout", 20))
    headers = dict(params.get("headers") or {})
    max_items = int(params.get("max_items", 15))
    default_status = str(params.get("default_status") or "版本发布")

    targets: list[tuple[str, str]] = []
    if isinstance(params.get("repos"), list) and params["repos"]:
        for repo in params["repos"]:
            repo_clean = str(repo).strip().strip("/")
            if repo_clean:
                targets.append((repo_clean, f"https://github.com/{repo_clean}/releases.atom"))
    else:
        targets.append((str(params.get("repo") or _extract_repo_from_url(source.url)), source.url))

    total_latency = 0
    last_http_status: int | None = None
    items: list[RawItem] = []
    errors: list[str] = []
    success_calls = 0

    title_prefix = str(params.get("title_prefix") or "").strip()
    default_level = str(params.get("default_level") or source.level or "开源")
    default_org = str(params.get("default_org") or "")

    for repo_name, target_url in targets:
        try:
            resp = fetcher(target_url, method="GET", headers=headers, timeout=timeout)
        except HttpFetchError as exc:
            total_latency += exc.latency_ms
            if exc.http_status is not None:
                last_http_status = exc.http_status
            errors.append(f"{repo_name or target_url}: {exc}")
            continue

        total_latency += resp.latency_ms
        last_http_status = resp.status_code
        success_calls += 1

        prefix = title_prefix or repo_name
        short_repo = repo_name.split("/")[-1] if repo_name else prefix
        body = resp.text.lstrip()
        if body.startswith("[") or body.startswith("{"):
            # GitHub REST JSON API
            try:
                data = json.loads(body)
            except json.JSONDecodeError as exc:
                errors.append(f"Invalid GitHub JSON: {exc}")
                continue
            releases = data if isinstance(data, list) else [data]
            for rel in releases[:max_items]:
                if not isinstance(rel, dict):
                    continue
                tag_name = clean_text(rel.get("tag_name"))
                raw_name = clean_text(rel.get("name")) or tag_name
                if not raw_name:
                    continue
                if prefix and prefix.lower() not in raw_name.lower() and (
                    not short_repo or short_repo.lower() not in raw_name.lower()
                ):
                    title = f"{prefix} {raw_name}"
                else:
                    title = raw_name
                url = safe_url(rel.get("html_url"))
                if not url:
                    continue
                pub = parse_date(rel.get("published_at") or rel.get("created_at"))
                raw_body = clean_text(rel.get("body"))
                summary = clean_text(raw_body, max_len=360)
                attachments: list[dict[str, str]] = []
                for asset in rel.get("assets") or []:
                    if isinstance(asset, dict) and safe_url(asset.get("browser_download_url")):
                        attachments.append(
                            {
                                "label": clean_text(asset.get("name") or "Release Asset"),
                                "url": safe_url(asset.get("browser_download_url")),
                            }
                        )
                tags = dedupe_str_list([t for t in [repo_name, title_prefix, tag_name] if t])
                items.append(
                    RawItem(
                        source_id=source.id,
                        source_name=source.name,
                        track=source.track,
                        level=default_level,
                        title=title,
                        url=url,
                        summary=summary,
                        published_at=pub,
                        status=default_status,
                        org=default_org or repo_name or source.name,
                        attachments=dedupe_attachments(attachments[:5]),
                        tags=tags,
                        raw_payload={"repo": repo_name, "tag": tag_name},
                        extra_text=raw_body,
                    )
                )
        else:
            # GitHub Releases Atom XML
            try:
                parsed = parse_feed_xml(body, source, {"max_items": max_items, "default_status": default_status})
            except ET.ParseError as exc:
                errors.append(f"Invalid GitHub Atom XML: {exc}")
                continue
            for item in parsed:
                if prefix and prefix.lower() not in item.title.lower() and (
                    not short_repo or short_repo.lower() not in item.title.lower()
                ):
                    item.title = f"{prefix} {item.title}"
                item.level = default_level
                item.status = item.status or default_status
                item.org = default_org or repo_name or item.org
                item.tags = dedupe_str_list([t for t in [repo_name, title_prefix] if t] + item.tags)
                items.append(item)

    if success_calls == 0 and errors:
        return AdapterResult(
            items=[],
            http_status=last_http_status,
            latency_ms=total_latency,
            error="; ".join(errors[:3]),
            fetched_count=0,
        )

    return AdapterResult(
        items=items,
        http_status=last_http_status,
        latency_ms=total_latency,
        error=None,
        fetched_count=len(items),
    )


# ---------------------------------------------------------------------------
# Adapter 5: json_api (Generic configurable JSON endpoint)
# ---------------------------------------------------------------------------


@register_adapter("json_api")
def fetch_json_api(
    source: SourceConfig,
    fetcher: Fetcher = http_fetch,
    enrich_details: bool = False,
) -> AdapterResult:
    del enrich_details
    params = source.params
    method = str(params.get("method") or "GET").upper()
    headers = dict(params.get("headers") or {})
    headers.setdefault("Accept", "application/json, text/plain, */*")
    timeout = int(params.get("timeout", 20))
    max_items = int(params.get("max_items", 100))

    # Support single call or multiple query dicts
    requests_spec: list[dict[str, Any]] = []
    if isinstance(params.get("queries"), list) and params["queries"]:
        for q in params["queries"]:
            if isinstance(q, dict):
                requests_spec.append(q)
    else:
        requests_spec.append({})

    total_latency = 0
    last_http_status: int | None = None
    items: list[RawItem] = []
    seen_urls: set[str] = set()
    errors: list[str] = []
    success_calls = 0

    for spec in requests_spec:
        url = str(spec.get("url") or source.url)
        req_method = str(spec.get("method") or method).upper()
        qp = dict(params.get("query_params") or {})
        if isinstance(spec.get("query_params"), dict):
            qp.update(spec["query_params"])
        req_headers = dict(headers)
        if isinstance(spec.get("headers"), dict):
            req_headers.update(spec["headers"])

        body: bytes | None = None
        json_body = spec.get("json_body", params.get("json_body"))
        form_body = spec.get("form_body", params.get("form_body"))
        if json_body is not None:
            body = json.dumps(json_body, ensure_ascii=False).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/json; charset=UTF-8")
        elif form_body is not None:
            body = urllib.parse.urlencode(form_body).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8")

        try:
            resp = fetcher(
                url,
                method=req_method,
                params=qp or None,
                headers=req_headers,
                body=body,
                timeout=timeout,
                encoding=params.get("encoding"),
            )
        except HttpFetchError as exc:
            total_latency += exc.latency_ms
            if exc.http_status is not None:
                last_http_status = exc.http_status
            errors.append(str(exc))
            continue

        total_latency += resp.latency_ms
        last_http_status = resp.status_code
        success_calls += 1

        try:
            payload = json.loads(resp.text)
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON: {exc}")
            continue

        records = _find_json_records(payload, spec.get("items_path") or params.get("items_path"))
        merged_params = dict(params)
        if isinstance(spec.get("field_map"), dict):
            merged_params["field_map"] = {**dict(params.get("field_map") or {}), **spec["field_map"]}
        if "url_template" in spec:
            merged_params["url_template"] = spec["url_template"]

        for rec in records:
            mapped = _map_json_record(rec, source, merged_params)
            if mapped and mapped.url not in seen_urls:
                seen_urls.add(mapped.url)
                items.append(mapped)
                if len(items) >= max_items:
                    break

    if success_calls == 0 and errors:
        return AdapterResult(
            items=[],
            http_status=last_http_status,
            latency_ms=total_latency,
            error="; ".join(errors[:3]),
            fetched_count=0,
        )

    return AdapterResult(
        items=items,
        http_status=last_http_status,
        latency_ms=total_latency,
        error=None,
        fetched_count=len(items),
    )


# ---------------------------------------------------------------------------
# Adapter 6: html_list (Container-aware HTML list parser with date extraction)
# ---------------------------------------------------------------------------


class _HtmlLinkRecord:
    __slots__ = ("href", "text", "title_attr", "container_text")

    def __init__(self, href: str, text: str, title_attr: str, container_text: str) -> None:
        self.href = href
        self.text = text
        self.title_attr = title_attr
        self.container_text = container_text


class _HtmlListParser(HTMLParser):
    """Extract links along with enclosing list item/row/card/time text for reliable date parsing."""

    CONTAINER_TAGS = {"li", "tr", "article", "dd", "p"}
    CARD_TAGS = {"div", "section"}
    SKIP_TAGS = {"script", "style", "noscript"}

    def __init__(self, extra_containers: set[str] | None = None) -> None:
        super().__init__(convert_charrefs=True)
        self.container_tags = set(self.CONTAINER_TAGS) | (extra_containers or set())
        self.records: list[_HtmlLinkRecord] = []
        self._skip_depth = 0
        self._container_stack: list[dict[str, Any]] = []
        self._card_stack: list[dict[str, Any]] = []
        self._in_anchor = False
        self._anchor_href = ""
        self._anchor_title = ""
        self._anchor_buf: list[str] = []
        self._anchor_time_hints: list[str] = []
        self._last_uncontained: _HtmlLinkRecord | None = None
        self._trailing_budget = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if t == "time":
            dt_val = attr_map.get("datetime", "").strip()
            if dt_val:
                if self._container_stack:
                    self._container_stack[-1]["text"].append(f" {dt_val} ")
                if self._card_stack:
                    self._card_stack[-1]["text"].append(f" {dt_val} ")
                if self._in_anchor:
                    self._anchor_time_hints.append(dt_val)
                elif self._last_uncontained is not None:
                    self._last_uncontained.container_text += f" {dt_val} "
        if t in self.container_tags:
            self._container_stack.append({"tag": t, "text": [], "links": []})
        elif t in self.CARD_TAGS and not self._container_stack:
            self._card_stack.append({"tag": t, "text": [], "links": []})
        if t == "a":
            self._last_uncontained = None
            self._trailing_budget = 0
            href = attr_map.get("href", "").strip()
            if href and not href.lower().startswith(("javascript:", "mailto:", "tel:", "#")):
                self._in_anchor = True
                self._anchor_href = href
                self._anchor_title = attr_map.get("title", "").strip()
                self._anchor_buf = []
                self._anchor_time_hints = []

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._container_stack:
            self._container_stack[-1]["text"].append(data)
        if self._card_stack:
            self._card_stack[-1]["text"].append(data)
        if self._in_anchor:
            self._anchor_buf.append(data)
        elif self._last_uncontained is not None and self._trailing_budget > 0:
            snippet = data[: self._trailing_budget]
            self._last_uncontained.container_text += " " + snippet
            self._trailing_budget -= len(snippet)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return
        if t == "a" and self._in_anchor:
            text = " ".join("".join(self._anchor_buf).split())
            title_attr = " ".join(self._anchor_title.split())
            time_hint = " ".join(self._anchor_time_hints)
            if self._container_stack:
                self._container_stack[-1]["links"].append((self._anchor_href, text, title_attr, time_hint))
            elif self._card_stack:
                self._card_stack[-1]["links"].append((self._anchor_href, text, title_attr, time_hint))
            else:
                ctx_text = f"{text} {time_hint}".strip()
                rec = _HtmlLinkRecord(self._anchor_href, text, title_attr, ctx_text)
                self.records.append(rec)
                self._last_uncontained = rec
                self._trailing_budget = 80
            self._in_anchor = False
            self._anchor_href = ""
            self._anchor_title = ""
            self._anchor_buf = []
            self._anchor_time_hints = []
        if t in self.container_tags and self._container_stack:
            # Pop matching container (tolerates slightly malformed HTML)
            for idx in range(len(self._container_stack) - 1, -1, -1):
                if self._container_stack[idx]["tag"] == t:
                    ctx = self._container_stack.pop(idx)
                    block_text = " ".join("".join(ctx["text"]).split())
                    for href, text, title_attr, time_hint in ctx["links"]:
                        c_text = f"{block_text} {time_hint}".strip() if time_hint else block_text
                        self.records.append(_HtmlLinkRecord(href, text, title_attr, c_text))
                    break
        elif t in self.CARD_TAGS and self._card_stack and not self._container_stack:
            for idx in range(len(self._card_stack) - 1, -1, -1):
                if self._card_stack[idx]["tag"] == t:
                    ctx = self._card_stack.pop(idx)
                    block_text = " ".join("".join(ctx["text"]).split())
                    # Use card text only for compact cards (<= 2 links and <= 800 chars) to avoid mixing dates
                    use_block = len(ctx["links"]) <= 2 and len(block_text) <= 800
                    for href, text, title_attr, time_hint in ctx["links"]:
                        base_ctx = block_text if use_block else text
                        c_text = f"{base_ctx} {time_hint}".strip() if time_hint else base_ctx
                        rec = _HtmlLinkRecord(href, text, title_attr, c_text)
                        self.records.append(rec)
                        if not use_block:
                            self._last_uncontained = rec
                            self._trailing_budget = 80
                    if self._card_stack:
                        self._card_stack[-1]["text"].append(" " + block_text[:400])
                    break

    def flush(self) -> None:
        while self._container_stack:
            ctx = self._container_stack.pop()
            block_text = " ".join("".join(ctx["text"]).split())
            for href, text, title_attr, time_hint in ctx["links"]:
                c_text = f"{block_text} {time_hint}".strip() if time_hint else block_text
                self.records.append(_HtmlLinkRecord(href, text, title_attr, c_text))
        while self._card_stack:
            ctx = self._card_stack.pop()
            block_text = " ".join("".join(ctx["text"]).split())
            use_block = len(ctx["links"]) <= 2 and len(block_text) <= 800
            for href, text, title_attr, time_hint in ctx["links"]:
                base_ctx = block_text if use_block else text
                c_text = f"{base_ctx} {time_hint}".strip() if time_hint else base_ctx
                self.records.append(_HtmlLinkRecord(href, text, title_attr, c_text))


_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


def _choose_anchor_title(text: str, title_attr: str, *, prefer_title_attr: bool = False) -> str:
    clean_visible = clean_text(text)
    clean_attr = clean_text(title_attr)
    if prefer_title_attr and clean_attr and len(clean_attr) >= 4:
        return clean_attr
    if not clean_visible:
        return clean_attr
    if not clean_attr:
        return clean_visible
    # Gov sites commonly truncate visible text with '...' and put full title in title=""
    if (
        clean_visible.endswith(("...", "…"))
        or (len(clean_attr) > len(clean_visible) and clean_visible[:6] in clean_attr)
    ):
        return clean_attr
    return clean_visible


def _compile_patterns(value: Any) -> list[re.Pattern[str]]:
    if not value:
        return []
    raw_list = [value] if isinstance(value, str) else list(value)
    compiled: list[re.Pattern[str]] = []
    for pat in raw_list:
        if isinstance(pat, str) and pat.strip():
            try:
                compiled.append(re.compile(pat, re.IGNORECASE))
            except re.error:
                continue
    return compiled


_BATCH_ATTACH_LINK_RE = re.compile(
    r"""<a[^>]+href=["']([^"']+\.(?:pdf|docx?|xlsx?|zip)(?:\?[^"']*)?)["'][^>]*>(.*?)</a>""",
    re.IGNORECASE | re.DOTALL,
)
_BATCH_NUMBERED_PREFIX_RE = re.compile(r"^\s*(?:\d{1,3}[\.、．)\）]\s*|附件\s*\d+\s*[:：.、]?\s*)")
_BATCH_SUFFIX_STRIP_RE = re.compile(
    r"(?:\.(?:pdf|docx?|xlsx?|zip)|[（(]\s*(?:报批稿|征求意见稿|草案|送审稿|编制说明|附件)\s*[）)])+\s*$",
    re.IGNORECASE,
)
_BATCH_SKIP_ATTACHMENT_RE = re.compile(
    r"(?:意见反馈表|反馈意见表|征求意见表|意见汇总表|汇总表|一览表|编制说明|起草说明|联系表|申报书)",
    re.IGNORECASE,
)


def _extract_batch_detail_standards(
    detail_html: str,
    detail_url: str,
) -> list[tuple[str, str]]:
    """Extract (clean_standard_title, attachment_url) pairs from packaged notice detail HTML."""
    cleaned_html = _HTML_COMMENT_RE.sub("", detail_html)
    results: list[tuple[str, str]] = []
    seen_titles: set[str] = set()

    for m in _BATCH_ATTACH_LINK_RE.finditer(cleaned_html):
        raw_href = html.unescape(m.group(1).strip())
        raw_label = clean_text(m.group(2))
        if not raw_label or _BATCH_SKIP_ATTACHMENT_RE.search(raw_label):
            continue
        title = _BATCH_NUMBERED_PREFIX_RE.sub("", raw_label)
        title = _BATCH_SUFFIX_STRIP_RE.sub("", title)
        title = clean_text(title).strip("《》")
        if len(title) < 4 or title in seen_titles:
            continue
        if _BATCH_SKIP_ATTACHMENT_RE.search(title):
            continue
        abs_att = safe_url(urllib.parse.urljoin(detail_url, raw_href))
        seen_titles.add(title)
        results.append((title, abs_att))

    return results


@register_adapter("html_list")
def fetch_html_list(
    source: SourceConfig,
    fetcher: Fetcher = http_fetch,
    enrich_details: bool = False,
) -> AdapterResult:
    del enrich_details
    params = source.params
    timeout = int(params.get("timeout", 20))
    headers = dict(params.get("headers") or {})
    min_title_len = int(params.get("min_title_len", 6))
    max_items = int(params.get("max_items", 100))
    default_status = str(params.get("default_status") or "")
    default_level = str(params.get("default_level") or source.level)
    default_org = str(params.get("default_org") or source.name)
    same_domain_only = bool(params.get("same_domain_only", False))
    prefer_title_attr = bool(params.get("prefer_title_attr", False))
    json_html_path = params.get("json_html_path")

    allow_res = _compile_patterns(
        params.get("link_include_regex")
        or params.get("allow_url_regex")
        or params.get("url_allow_patterns")
    )
    deny_res = _compile_patterns(
        params.get("link_exclude_regex")
        or params.get("deny_url_regex")
        or params.get("url_deny_patterns")
    )
    date_re_str = params.get("date_regex")
    date_re = re.compile(str(date_re_str)) if date_re_str else None
    item_regex_str = params.get("item_regex")
    embedded_json_regex_str = params.get("embedded_json_regex")

    urls_to_fetch = [source.url]
    extra_urls = params.get("extra_urls") or params.get("pages") or []
    if isinstance(extra_urls, list):
        for u in extra_urls:
            if isinstance(u, str) and u.strip():
                urls_to_fetch.append(u.strip())

    source_host = urllib.parse.urlsplit(source.url).hostname or ""
    total_latency = 0
    last_http_status: int | None = None
    items: list[RawItem] = []
    seen_urls: set[str] = set()
    errors: list[str] = []
    success_calls = 0

    for page_url in urls_to_fetch:
        try:
            resp = fetcher(
                page_url,
                method="GET",
                params=params.get("query_params"),
                headers=headers,
                timeout=timeout,
                encoding=params.get("encoding"),
            )
        except HttpFetchError as exc:
            total_latency += exc.latency_ms
            if exc.http_status is not None:
                last_http_status = exc.http_status
            errors.append(str(exc))
            continue

        total_latency += resp.latency_ms
        last_http_status = resp.status_code
        success_calls += 1
        page_html = resp.text

        # Unwrap JSON-embedded HTML fragment (e.g., MIIT/SAMR/SAC JPAAS "data.html")
        if json_html_path:
            try:
                wrapper = json.loads(page_html)
                extracted = _get_nested(wrapper, str(json_html_path))
                if not isinstance(extracted, str):
                    errors.append(f"Missing string at json_html_path={json_html_path}")
                    continue
                page_html = extracted
            except json.JSONDecodeError as exc:
                errors.append(f"Invalid JPAAS JSON response: {exc}")
                continue

        # Strip HTML comments to avoid duplicate/template links (e.g., Shanghai Gov)
        page_html = _HTML_COMMENT_RE.sub("", page_html)
        base_url = str(params.get("base_url") or resp.url or page_url)

        # Optional Mode A: Embedded JSON inside <script>
        if embedded_json_regex_str:
            m = re.search(str(embedded_json_regex_str), page_html, re.DOTALL)
            if m:
                try:
                    raw_json = m.group(1) if m.lastindex else m.group(0)
                    payload = json.loads(raw_json)
                    for rec in _find_json_records(payload, params.get("items_path")):
                        mapped = _map_json_record(rec, source, params)
                        if mapped and mapped.url not in seen_urls:
                            seen_urls.add(mapped.url)
                            items.append(mapped)
                            if len(items) >= max_items:
                                break
                    continue
                except (json.JSONDecodeError, IndexError):
                    pass

        # Optional Mode B: Custom named-group item_regex (for inline JS lists / special markup)
        if item_regex_str:
            for m in re.finditer(str(item_regex_str), page_html, re.DOTALL | re.IGNORECASE):
                gd = m.groupdict()
                raw_href = html.unescape((gd.get("url") or "").strip())
                title = clean_text(gd.get("title"))
                if not raw_href or len(title) < min_title_len:
                    continue
                abs_url = safe_url(urllib.parse.urljoin(base_url, raw_href))
                if not abs_url or abs_url in seen_urls:
                    continue
                if allow_res and not any(r.search(abs_url) for r in allow_res):
                    continue
                if deny_res and any(r.search(abs_url) for r in deny_res):
                    continue
                pub_date = parse_date(gd.get("date")) or parse_date(abs_url)
                summary = clean_text(gd.get("summary"), max_len=360)
                seen_urls.add(abs_url)
                items.append(
                    RawItem(
                        source_id=source.id,
                        source_name=source.name,
                        track=source.track,
                        level=default_level,
                        title=title,
                        url=abs_url,
                        summary=summary,
                        published_at=pub_date,
                        status=default_status,
                        org=default_org,
                        raw_payload={"matched_via": "item_regex"},
                    )
                )
                if len(items) >= max_items:
                    break
            continue

        # Standard Mode C: Container-aware HTMLParser extraction
        extra_containers = {
            str(tag).strip().lower()
            for tag in (params.get("container_tags") or [])
            if str(tag).strip()
        }
        strip_title_res = _compile_patterns(params.get("strip_title_regex"))
        require_date = bool(params.get("require_date", False))

        parser = _HtmlListParser(extra_containers=extra_containers)
        parser.feed(page_html)
        parser.flush()

        for rec in parser.records:
            title = _choose_anchor_title(rec.text, rec.title_attr, prefer_title_attr=prefer_title_attr)
            for sr in strip_title_res:
                title = clean_text(sr.sub(" ", title))
            if len(title) < min_title_len:
                continue
            abs_url = safe_url(urllib.parse.urljoin(base_url, rec.href))
            if not abs_url or abs_url in seen_urls:
                continue
            if same_domain_only and source_host:
                cand_host = urllib.parse.urlsplit(abs_url).hostname or ""
                if cand_host != source_host and not cand_host.endswith("." + source_host):
                    continue
            if allow_res and not any(r.search(abs_url) for r in allow_res):
                continue
            if deny_res and any(r.search(abs_url) for r in deny_res):
                continue

            pub_date: str | None = None
            if date_re:
                dm = date_re.search(rec.container_text) or date_re.search(abs_url)
                if dm:
                    pub_date = parse_date(dm.group(0))
            if not pub_date:
                pub_date = parse_date(rec.container_text) or parse_date(abs_url)
            if require_date and not pub_date:
                continue

            seen_urls.add(abs_url)
            items.append(
                RawItem(
                    source_id=source.id,
                    source_name=source.name,
                    track=source.track,
                    level=default_level,
                    title=title,
                    url=abs_url,
                    summary="",
                    published_at=pub_date,
                    status=default_status,
                    org=default_org,
                    raw_payload={"container_text": rec.container_text[:300]},
                )
            )
            if len(items) >= max_items:
                break

    if success_calls == 0 and errors:
        return AdapterResult(
            items=[],
            http_status=last_http_status,
            latency_ms=total_latency,
            error="; ".join(errors[:3]),
            fetched_count=0,
        )

    # Optional packaged-notice drill-down: expand "等N项" HTML notices into per-standard items
    expand_batch_re_str = params.get("expand_batch_regex")
    if expand_batch_re_str and items:
        try:
            expand_batch_re = re.compile(str(expand_batch_re_str), re.IGNORECASE)
        except re.error:
            expand_batch_re = None
        if expand_batch_re is not None:
            max_drills = int(params.get("max_batch_drills", 8))
            drill_timeout = int(params.get("batch_drill_timeout", min(timeout, 15)))
            drilled = 0
            expanded_children: list[RawItem] = []
            for parent in list(items):
                if drilled >= max_drills:
                    break
                if not expand_batch_re.search(parent.title):
                    continue
                drilled += 1
                try:
                    d_resp = fetcher(
                        parent.url,
                        method="GET",
                        headers=headers,
                        timeout=drill_timeout,
                        encoding=params.get("encoding"),
                    )
                    total_latency += d_resp.latency_ms
                except HttpFetchError:
                    continue
                extracted = _extract_batch_detail_standards(d_resp.text, d_resp.url or parent.url)
                if not extracted:
                    continue
                # Infer stage from parent notice title without copying unrelated 1st-standard name
                inferred_status = parent.status
                if not inferred_status:
                    if "报批" in parent.title:
                        inferred_status = "正在审批"
                    elif "拟立项" in parent.title or "立项" in parent.title:
                        inferred_status = "拟立项"
                    elif "征求意见" in parent.title:
                        inferred_status = "征求意见"
                for idx, (std_title, att_url) in enumerate(extracted, 1):
                    child_url = safe_url(f"{parent.url}#item-{idx}")
                    if not child_url or child_url in seen_urls:
                        continue
                    seen_urls.add(child_url)
                    attachments = [{"title": f"{std_title}（附件）", "url": att_url}] if att_url else []
                    expanded_children.append(
                        RawItem(
                            source_id=source.id,
                            source_name=source.name,
                            track=source.track,
                            level=parent.level or default_level,
                            title=std_title,
                            url=child_url,
                            summary=f"摘自官方打包公示附件（本批共 {len(extracted)} 项）",
                            published_at=parent.published_at,
                            status=inferred_status,
                            org=parent.org or default_org,
                            attachments=attachments,
                            tags=dedupe_str_list([inferred_status, "打包公示展开"]),
                            raw_payload={
                                "expanded_from": parent.url,
                                "batch_title": parent.title,
                                "batch_size": len(extracted),
                            },
                        )
                    )
            items.extend(expanded_children)

    return AdapterResult(
        items=items,
        http_status=last_http_status,
        latency_ms=total_latency,
        error=None,
        fetched_count=len(items),
    )


_YT_ATOM_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}
_YT_NOISE_TITLE_RE = re.compile(
    r"(?:#shorts\b|\bhappy\s+holidays?\b|\bmerry\s+christmas\b|\bboxing\b|\bcombat\s+competition\b"
    r"|\bgrand\s+prix\b|\bteaser\b|\btrailer\b|\bgiveaway\b|\bmerch\b|\bparade\b|\bces\s+20\d{2}\s*$)",
    re.IGNORECASE,
)
_YT_DESC_CUT_RE = re.compile(
    r"(?:^|\n)\s*(?:sponsors?|timestamps?|chapters?|outline|links?|follow\s+me|subscribe|"
    r"connect\s+with|listen\s+on|podcast\s+links?|00:00|0:00)\b",
    re.IGNORECASE,
)
_YT_URL_RE = re.compile(r"https?://\S+")


def _clean_youtube_description(raw_desc: str, max_len: int = 280) -> str:
    if not raw_desc:
        return ""
    cut = _YT_DESC_CUT_RE.split(raw_desc, maxsplit=1)[0]
    cut = _YT_URL_RE.sub("", cut)
    paragraphs = [clean_text(p) for p in re.split(r"\n\s*\n", cut) if clean_text(p)]
    chosen = " ".join(paragraphs[:2]) if paragraphs else clean_text(cut)
    return clean_text(chosen, max_len=max_len)


@register_adapter("youtube_rss")
def fetch_youtube_rss(
    source: SourceConfig,
    fetcher: Fetcher = http_fetch,
    enrich_details: bool = False,
) -> AdapterResult:
    """Fetch official YouTube channel Atom RSS with Shorts/promo filtering and clean descriptions."""
    params = source.params
    timeout = int(params.get("timeout", 20))
    max_items = int(params.get("max_items", 12))
    video_cat = str(params.get("video_category") or "interview").strip().lower()
    cat_label = str(
        params.get("default_status")
        or {"interview": "大佬访谈", "demo": "真机与系统", "talk": "前沿圆桌"}.get(video_cat, "大佬访谈")
    )
    default_org = str(params.get("default_org") or source.name)

    try:
        resp = fetcher(source.url, method="GET", timeout=timeout)
    except HttpFetchError as exc:
        return AdapterResult(
            items=[],
            http_status=exc.http_status,
            latency_ms=exc.latency_ms,
            error=str(exc),
            fetched_count=0,
        )

    try:
        root = ET.fromstring(resp.raw_bytes)
    except ET.ParseError as exc:
        return AdapterResult(
            items=[],
            http_status=resp.status_code,
            latency_ms=resp.latency_ms,
            error=f"YouTube XML parse error: {exc}",
            fetched_count=0,
        )

    items: list[RawItem] = []
    seen_ids: set[str] = set()
    entries = root.findall("atom:entry", _YT_ATOM_NS)

    for entry in entries:
        vid = (entry.findtext("yt:videoId", "", _YT_ATOM_NS) or "").strip()
        title = clean_text(entry.findtext("atom:title", "", _YT_ATOM_NS))
        link_el = entry.find("atom:link", _YT_ATOM_NS)
        href = (link_el.attrib.get("href") if link_el is not None else "") or ""
        if not vid and href:
            m_vid = re.search(r"[?&]v=([A-Za-z0-9_-]{11})", href)
            if m_vid:
                vid = m_vid.group(1)
        if not vid or vid in seen_ids or not title:
            continue
        # Skip YouTube Shorts and obvious holiday/marketing noise
        if "/shorts/" in href.lower() or _YT_NOISE_TITLE_RE.search(title):
            continue

        watch_url = f"https://www.youtube.com/watch?v={vid}"
        pub_raw = entry.findtext("atom:published", "", _YT_ATOM_NS) or ""
        pub_date = parse_date(pub_raw)
        media_grp = entry.find("media:group", _YT_ATOM_NS)
        raw_desc = ""
        if media_grp is not None:
            raw_desc = media_grp.findtext("media:description", "", _YT_ATOM_NS) or ""
        summary = _clean_youtube_description(raw_desc, max_len=280)
        author_name = clean_text(entry.findtext("atom:author/atom:name", "", _YT_ATOM_NS)) or default_org

        seen_ids.add(vid)
        items.append(
            RawItem(
                source_id=source.id,
                source_name=source.name,
                track=source.track,
                level="视频",
                title=title,
                url=watch_url,
                summary=summary,
                published_at=pub_date,
                status=cat_label,
                org=default_org,
                tags=dedupe_str_list(["视频", cat_label, default_org]),
                extra_text=f"{author_name} {raw_desc[:600]}",
                raw_payload={
                    "media_type": "video",
                    "video_id": vid,
                    "video_category": video_cat,
                    "channel": author_name,
                    "thumbnail_url": f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg",
                },
            )
        )
        if len(items) >= max_items:
            break

    return AdapterResult(
        items=items,
        http_status=resp.status_code,
        latency_ms=resp.latency_ms,
        error=None,
        fetched_count=len(entries),
    )


def fetch_source(
    source: SourceConfig,
    *,
    fetcher: Fetcher | None = None,
    enrich_details: bool = False,
) -> AdapterResult:
    """Dispatch source fetch to the registered adapter."""
    adapter_fn = ADAPTER_REGISTRY.get(source.adapter)
    if adapter_fn is None:
        return AdapterResult(
            items=[],
            http_status=None,
            latency_ms=0,
            error=f"Unknown adapter: {source.adapter}",
            fetched_count=0,
        )
    active_fetcher = fetcher if fetcher is not None else http_fetch
    try:
        return adapter_fn(source, active_fetcher, enrich_details)
    except Exception as exc:  # pragma: no cover - defensive guard
        return AdapterResult(
            items=[],
            http_status=None,
            latency_ms=0,
            error=f"Adapter exception ({source.adapter}): {exc}",
            fetched_count=0,
        )

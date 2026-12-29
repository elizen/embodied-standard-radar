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
    AdapterResult, RawItem, SourceConfig, clean_text, dedupe_attachments,
    dedupe_str_list, normalize_code, normalize_status, parse_date, safe_url, strip_html,
)

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
RETRYABLE_HTTP_CODES = {429, 500, 502, 503, 504}

_META_CHARSET_RE = re.compile(rb"""<meta[^>]+charset\s*=\s*["']?\s*([A-Za-z0-9_\-]+)""", re.I)
_XML_ENCODING_RE = re.compile(rb"""<\?xml[^>]+encoding\s*=\s*["']([A-Za-z0-9_\-]+)["']""", re.I)
_META_TAG_STRIP_RE, _HTML_COMMENT_RE = re.compile(r"<[^>]+>"), re.compile(r"<!--.*?-->", re.DOTALL)
_TEMPLATE_FIELD_RE = re.compile(r"\{([A-Za-z0-9_.-]+)\}")
_ORG_SPLIT_RE, _TAG_SPLIT_RE = re.compile(r"[、,，;；\n\r]+"), re.compile(r"[,，;；、]+")
_SAMR_INIT_DATA_RE, _SAMR_HEX_ID_RE = re.compile(r"var\s+_initDetailedData\s*=\s*(\{.*?\})\s*;", re.DOTALL), re.compile(r"[?&]id=([0-9A-Fa-f]{12,})")
_SAMR_DRAFT_UNIT_TD_RE = re.compile(r"主要起草单位\s*</t[dh]>\s*<td[^>]*>(.*?)</td>", re.I | re.S)
_SAMR_DRAFTER_TD_RE = re.compile(r"主要起草人\s*</t[dh]>\s*<td[^>]*>(.*?)</td>", re.I | re.S)
_ISO_PID_LINK_RE = re.compile(r"""<a\b[^>]*\bpid\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""", re.I | re.S)
_ISO_STATUS_RE = re.compile(r"""<span\b[^>]*class\s*=\s*["'][^"']*s-status[^"']*["'][^>]*>(.*?)</span>""", re.I | re.S)
_ISO_BLOCK_BR_RE, _ISO_SPACE_RE = re.compile(r"<(?:br|p|/p|/div|/li|/tr)[^>]*>", re.I), re.compile(r"[ \t\r\u200b\ufeff\u00a0]+")
_ISO_EN_RE, _ISO_CN_RE = re.compile(r"标准英文名称\s*[：:]?\s*(.+)"), re.compile(r"标准中文名称\s*[：:]?\s*(.+)")
_ISO_ORG_RE, _ISO_PUB_RE = re.compile(r"国际组织机构\s*[：:]?\s*(.+)"), re.compile(r"发布于\s*[：:]?\s*([0-9\-/.年月日]+)")
_MIIT_OFFICIAL_PLAN_CODE_RE = re.compile(r"^(?:20\d{2}\d{4}-[A-Z]-\d{3}|20\d{2}-\d{3,5}[A-Z]?-[A-Z]{2,4})$", re.I)
_ARXIV_ABS_ID_RE, _GH_REPO_URL_RE = re.compile(r"arxiv\.org/abs/([^\s?#]+)", re.I), re.compile(r"github\.com/(?:repos/)?([^/]+/[^/]+?)(?:/releases|\.atom|$)", re.I)
_BATCH_ATTACH_LINK_RE = re.compile(r"""<a[^>]+href=["']([^"']+\.(?:pdf|docx?|xlsx?|zip)(?:\?[^"']*)?)["'][^>]*>(.*?)</a>""", re.I | re.S)
_BATCH_NUMBERED_PREFIX_RE = re.compile(r"^\s*(?:\d{1,3}[\.、．)\）]\s*|附件\s*\d+\s*[:：.、]?\s*)")
_BATCH_SUFFIX_STRIP_RE = re.compile(r"(?:\.(?:pdf|docx?|xlsx?|zip)|[（(]\s*(?:报批稿|征求意见稿|草案|送审稿|编制说明|附件)\s*[）)])+\s*$", re.I)
_BATCH_SKIP_ATTACHMENT_RE = re.compile(r"(?:意见反馈表|反馈意见表|征求意见表|意见汇总表|汇总表|一览表|编制说明|起草说明|联系表|申报书)", re.I)
_YT_ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "media": "http://search.yahoo.com/mrss/"}
_YT_NOISE_TITLE_RE = re.compile(
    r"(?:#shorts\b|\bhappy\s+holidays?\b|\bmerry\s+christmas\b|\bboxing\b|\bcombat\s+competition\b"
    r"|\bgrand\s+prix\b|\bteaser\b|\btrailer\b|\bgiveaway\b|\bmerch\b|\bparade\b|\bces\s+20\d{2}\s*$)", re.I,
)
_YT_DESC_CUT_RE = re.compile(
    r"(?:^|\n)\s*(?:sponsors?|timestamps?|chapters?|outline|links?|follow\s+me|subscribe|connect\s+with|listen\s+on|podcast\s+links?|00:00|0:00)\b", re.I,
)
_YT_URL_RE, _YT_VID_PARAM_RE, _PARA_SPLIT_RE = re.compile(r"https?://\S+"), re.compile(r"[?&]v=([A-Za-z0-9_-]{11})"), re.compile(r"\n\s*\n")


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
    candidates: list[str] = [override] if override else []
    weak: list[str] = []
    head = raw[:4096]
    if xml_m := _XML_ENCODING_RE.search(head[:256]):
        candidates.append(xml_m.group(1).decode("ascii", errors="ignore"))
    if meta_m := _META_CHARSET_RE.search(head):
        candidates.append(meta_m.group(1).decode("ascii", errors="ignore"))
    if header_charset:
        hc = header_charset.strip().lower()
        if hc in ("iso-8859-1", "latin-1", "latin1", "ascii", "us-ascii"):
            weak.append(hc)
        else:
            candidates.insert(1 if override else 0, hc)
    seen: set[str] = set()
    for enc in candidates:
        norm = enc.strip().lower()
        if not norm or norm in seen:
            continue
        seen.add(norm)
        try:
            return raw.decode("gb18030" if norm in ("gb2312", "gbk") else norm)
        except (LookupError, UnicodeDecodeError):
            continue
    for fb in ("utf-8", "gb18030", *weak):
        try:
            return raw.decode(fb)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", errors="replace")


def _append_query_params(url: str, params: dict[str, Any] | None) -> str:
    if not params:
        return url
    parts = urllib.parse.urlsplit(url)
    merged = dict(urllib.parse.parse_qsl(parts.query, keep_blank_values=True))
    merged.update({str(k): str(v) for k, v in params.items() if v is not None})
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(merged, doseq=True), parts.fragment))


def http_fetch(
    url: str, *, method: str = "GET", params: dict[str, Any] | None = None, headers: dict[str, str] | None = None,
    body: bytes | None = None, timeout: int = 20, retries: int = 2, backoff: float = 0.8, encoding: str | None = None,
) -> HttpResponse:
    full_url = _append_query_params(url, params)
    req_headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.9,*/*;q=0.8",
        "Accept-Encoding": "gzip, deflate",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        **({str(k): str(v) for k, v in headers.items()} if headers else {}),
    }
    t0 = time.monotonic()
    elapsed = lambda: int((time.monotonic() - t0) * 1000)
    last_err: Exception | None = None
    last_status: int | None = None

    for attempt in range(retries + 1):
        req = urllib.request.Request(full_url, data=body, headers=req_headers, method=method.upper())
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                status_code = int(getattr(resp, "status", resp.getcode()))
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
                decompressed = _decompress_bytes(raw, resp_headers.get("content-encoding", ""))
                text = _decode_bytes(decompressed, header_charset=resp.headers.get_content_charset(), override=encoding)
                return HttpResponse(resp.geturl() or full_url, status_code, resp_headers, decompressed, text, elapsed())
        except urllib.error.HTTPError as exc:
            last_status, last_err = int(exc.code), exc
            if last_status in RETRYABLE_HTTP_CODES and attempt < retries:
                time.sleep(backoff * (2**attempt))
                continue
            raise HttpFetchError(f"HTTP {last_status}: {exc.reason}", http_status=last_status, latency_ms=elapsed()) from exc
        except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(backoff * (2**attempt))
                continue
            raise HttpFetchError(f"Request failed: {exc}", http_status=last_status, latency_ms=elapsed()) from exc
    raise HttpFetchError(f"Request failed: {last_err}", http_status=last_status, latency_ms=elapsed())


class _FetchTracker:
    """Shared latency, HTTP status, error accumulator, and JSON/XML requester for adapters."""

    def __init__(self, fetcher: Fetcher) -> None:
        self.fetcher = fetcher
        self.latency_ms = 0
        self.http_status: int | None = None
        self.errors: list[str] = []
        self.success_calls = 0

    def request(self, url: str, *, err_prefix: str = "", **kwargs: Any) -> HttpResponse | None:
        try:
            resp = self.fetcher(url, **kwargs)
        except HttpFetchError as exc:
            self.latency_ms += exc.latency_ms
            if exc.http_status is not None:
                self.http_status = exc.http_status
            self.errors.append(f"{err_prefix}{exc}")
            return None
        self.latency_ms += resp.latency_ms
        self.http_status = resp.status_code
        self.success_calls += 1
        return resp

    def request_json(self, url: str, *, err_label: str = "Invalid JSON response", **kwargs: Any) -> Any | None:
        resp = self.request(url, **kwargs)
        if resp is None:
            return None
        try:
            return json.loads(resp.text)
        except json.JSONDecodeError as exc:
            self.errors.append(f"{err_label}: {exc}")
            return None

    def request_xml(self, url: str, *, err_label: str = "Invalid XML", use_bytes: bool = False, **kwargs: Any) -> ET.Element | None:
        resp = self.request(url, **kwargs)
        if resp is None:
            return None
        try:
            return ET.fromstring(resp.raw_bytes if use_bytes else resp.text)
        except ET.ParseError as exc:
            self.success_calls = 0
            self.errors.append(f"{err_label}: {exc}")
            return None

    def to_result(self, items: list[RawItem], *, fetched_count: int | None = None) -> AdapterResult:
        if self.success_calls == 0 and self.errors:
            return AdapterResult([], self.http_status, self.latency_ms, "; ".join(self.errors[:3]), 0)
        return AdapterResult(items, self.http_status, self.latency_ms, None, len(items) if fetched_count is None else fetched_count)


# --- Generic helpers for JSON / XML / HTML extraction ---


def _get_nested(data: Any, path: str | list[str] | None) -> Any:
    if path is None or data is None:
        return None
    if isinstance(path, list):
        return next((v for cand in path if (v := _get_nested(data, cand)) not in (None, "", [])), None)
    if not isinstance(path, str) or not path:
        return None
    if isinstance(data, dict) and path in data:
        return data[path]
    curr: Any = data
    for part in path.split("."):
        if isinstance(curr, dict):
            curr = curr.get(part)
        elif isinstance(curr, list) and part.isdigit() and 0 <= int(part) < len(curr):
            curr = curr[int(part)]
        else:
            return None
        if curr is None:
            return None
    return curr


_JSON_RECORD_PATHS = (
    "rows", "list", "records", "items", "results", "articles", "docs",
    "data.rows", "data.list", "data.records", "data.items", "data.results", "data.articles",
    "result.rows", "result.list", "result.records", "result.data", "data",
)


def _find_json_records(payload: Any, items_path: str | None = None) -> list[dict[str, Any]]:
    if items_path:
        node = _get_nested(payload, items_path)
        return [r for r in node if isinstance(r, dict)] if isinstance(node, list) else []
    if isinstance(payload, list):
        return [r for r in payload if isinstance(r, dict)]
    if isinstance(payload, dict):
        for key in _JSON_RECORD_PATHS:
            val = _get_nested(payload, key)
            if isinstance(val, list) and (not val or isinstance(val[0], dict)):
                return [r for r in val if isinstance(r, dict)]
    return []


def _format_template(template: str, record: dict[str, Any]) -> str:
    return _TEMPLATE_FIELD_RE.sub(
        lambda m: "" if (v := _get_nested(record, m.group(1))) is None or isinstance(v, (dict, list)) else str(v).strip(),
        template,
    )


def _format_org_value(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, list):
        names = [
            n for e in val
            if (n := clean_text((e.get("name") or e.get("fullname") or e.get("title") or "") if isinstance(e, dict) else e))
        ]
        return (", ".join(names[:3]) + " et al.") if len(names) > 3 else ", ".join(names)
    if isinstance(val, dict):
        return clean_text(val.get("name") or val.get("fullname") or val.get("title") or "")
    return clean_text(val)


def _split_orgs(raw: Any, *, min_len: int = 1) -> list[str]:
    if isinstance(raw, list):
        return dedupe_str_list([str(x.get("name") or "") if isinstance(x, dict) else str(x) for x in raw])
    if isinstance(raw, str) and raw.strip():
        parts = [clean_text(p) for p in _ORG_SPLIT_RE.split(strip_html(raw))]
        return dedupe_str_list([p for p in parts if len(p) >= min_len and p.upper() != "N/A"])
    return []


def _make_raw_item(source: SourceConfig, title: str, url: str, **kw: Any) -> RawItem:
    level = kw.pop("level", "") or source.level
    return RawItem(source_id=source.id, source_name=source.name, track=source.track, level=level, title=title, url=url, **kw)


_DEFAULT_FMAP = {
    "title": ["title", "name", "cnName", "C_C_NAME", "docTitle", "subject"],
    "url": ["url", "link", "href", "html_url", "docPubUrl", "detailUrl"],
    "summary": ["summary", "description", "abstract", "digest", "content", "intro"],
    "published_at": ["published_at", "publishedAt", "publishTime", "publishDate", "pubDate", "createTime", "created_at", "updated_at", "date", "releaseDate", "issueDate"],
    "std_code": ["std_code", "stdCode", "C_STD_CODE", "code"],
    "plan_code": ["plan_code", "planCode", "C_PLAN_CODE"],
    "status": ["status", "statusName", "STATE", "STATUS_NAME"],
    "org": ["org", "organization", "department", "author", "authors", "source", "CD_NAME"],
    "drafting_orgs": ["drafting_orgs", "draftUnitName", "DRAFT_UNIT"],
    "tags": ["tags", "keywords", "category", "ai_keywords"],
    "attachments": ["attachments", "files"],
}


def _map_json_record(record: dict[str, Any], source: SourceConfig, params: dict[str, Any]) -> RawItem | None:
    fmap: dict[str, Any] = dict(params.get("field_map") or {})
    get_f = lambda k: _get_nested(record, fmap.get(k, _DEFAULT_FMAP.get(k, [k])))
    if not (title := clean_text(get_f("title"))):
        return None

    tpl_ctx = dict(record)
    if fmap.get("id") and (mapped_id := _get_nested(record, fmap["id"])) is not None:
        tpl_ctx["id"] = mapped_id

    raw_url = get_f("url")
    url_str = str(raw_url).strip() if raw_url else ""
    if not url_str and (url_tpl := fmap.get("url_template") or params.get("url_template")):
        url_str = _format_template(str(url_tpl), tpl_ctx)
    base_url = str(params.get("base_url") or source.homepage or source.url)
    if not (final_url := safe_url(urllib.parse.urljoin(base_url, url_str) if url_str else "")):
        return None

    summary_val = get_f("summary")
    tags_raw = get_f("tags")
    if isinstance(tags_raw, list):
        tags = dedupe_str_list([str(t.get("name") or t.get("label") or t.get("term") or "") if isinstance(t, dict) else str(t) for t in tags_raw])
    elif isinstance(tags_raw, str) and tags_raw.strip():
        tags = dedupe_str_list(_TAG_SPLIT_RE.split(tags_raw))
    else:
        tags = []

    attachments: list[dict[str, str]] = []
    if isinstance(att_raw := get_f("attachments"), list):
        for att in att_raw:
            if isinstance(att, dict) and (att_u := safe_url(urllib.parse.urljoin(base_url, str(att.get("url") or att.get("href") or "")))):
                attachments.append({"label": clean_text(att.get("label") or att.get("name") or att.get("title") or "附件"), "url": att_u})
    if (pdf_tpl := fmap.get("pdf_url_template") or params.get("pdf_url_template")) and (pdf_u := safe_url(_format_template(str(pdf_tpl), tpl_ctx))):
        attachments.append({"label": str(params.get("pdf_label") or "PDF 原文"), "url": pdf_u})

    return _make_raw_item(
        source, title, final_url,
        level=clean_text(get_f("level")) or str(params.get("default_level") or "") or source.level,
        summary=clean_text(summary_val, max_len=400),
        published_at=parse_date(get_f("published_at")) or parse_date(final_url),
        std_code=normalize_code(get_f("std_code")),
        plan_code=normalize_code(get_f("plan_code")),
        status=normalize_status(get_f("status")) or str(params.get("default_status") or ""),
        org=_format_org_value(get_f("org")) or str(params.get("default_org") or ""),
        drafting_orgs=_split_orgs(get_f("drafting_orgs")),
        attachments=dedupe_attachments(attachments),
        tags=tags,
        raw_payload=record,
        extra_text=clean_text(summary_val),
    )


def _local_tag(tag: str) -> str:
    return tag.split("}", 1)[1].lower() if "}" in tag else tag.lower()


def _xml_child_text(elem: ET.Element, names: tuple[str, ...]) -> str:
    return next((txt for c in elem if _local_tag(c.tag) in names and (txt := "".join(c.itertext()).strip())), "")


def _xml_children(elem: ET.Element, names: tuple[str, ...]) -> list[ET.Element]:
    return [c for c in elem if _local_tag(c.tag) in names]


# --- Adapter 1: samr_gb_api (std.samr.gov.cn) ---


def parse_samr_detail_html(html_text: str, detail_url: str) -> dict[str, Any]:
    script_data: dict[str, Any] = {}
    if m := _SAMR_INIT_DATA_RE.search(html_text):
        try:
            script_data = json.loads(m.group(1))
        except json.JSONDecodeError:
            pass
    drafting_raw = script_data.get("draftUnitName") or script_data.get("draftUnit") or ""
    if not drafting_raw and (td_m := _SAMR_DRAFT_UNIT_TD_RE.search(html_text)):
        drafting_raw = strip_html(td_m.group(1))
    drafters_raw = script_data.get("drafterName") or ""
    if not drafters_raw and (td_m := _SAMR_DRAFTER_TD_RE.search(html_text)):
        drafters_raw = strip_html(td_m.group(1))

    attachments: list[dict[str, str]] = []
    if (id_m := _SAMR_HEX_ID_RE.search(detail_url)) and "std.samr.gov.cn/gb/" in detail_url:
        if any(tok in html_text for tok in ("downFile", "征求意见稿", "编制说明")):
            sid = id_m.group(1)
            attachments = [
                {"label": "征求意见稿/标准草案", "url": f"https://std.samr.gov.cn/gb/search/downFile?id={sid}&docType=draft"},
                {"label": "编制说明", "url": f"https://std.samr.gov.cn/gb/search/downFile?id={sid}&docType=explanation"},
            ]
    return {
        "drafting_orgs": _split_orgs(drafting_raw),
        "main_drafters": clean_text(drafters_raw),
        "attachments": dedupe_attachments(attachments),
        "script_data": script_data,
    }


def _samr_detail_url(record: dict[str, Any], tid: Any, params: dict[str, Any]) -> str:
    rec_id = str(record.get("id") or record.get("ID") or record.get("C_ID") or "").strip()
    if not rec_id:
        return safe_url(str(record.get("url") or record.get("detailUrl") or ""))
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
    table_name, tid_str = str(record.get("TABLE_NAME") or "").upper(), (str(tid) if tid is not None else "")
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


def _parse_samr_iso_cards(html_text: str, source: SourceConfig, params: dict[str, Any], query_kw: str) -> list[RawItem]:
    marker = str(params.get("card_split_marker") or '<div class="panel panel-default post"')
    detail_tpl = str(params.get("detail_url_template") or "https://std.samr.gov.cn/gj/search/gjDetailed?id={pid}")
    default_level = str(params.get("default_level") or source.level or "国际")
    default_org = str(params.get("default_org") or source.name)
    parts = html_text.split(marker)
    items: list[RawItem] = []

    for card in parts[1:]:
        if not (link_m := _ISO_PID_LINK_RE.search(card)):
            continue
        pid, std_code = link_m.group(1).strip(), normalize_code(strip_html(link_m.group(2)))
        if not (detail_url := safe_url(detail_tpl.format(pid=pid, id=pid))):
            continue
        status = normalize_status(strip_html(sm.group(1))) if (sm := _ISO_STATUS_RE.search(card)) else ""
        plain = _ISO_SPACE_RE.sub(" ", html.unescape(_META_TAG_STRIP_RE.sub(" ", _ISO_BLOCK_BR_RE.sub("\n", card))))

        en_name = clean_text(m.group(1).split("\n")[0]) if (m := _ISO_EN_RE.search(plain)) else ""
        cn_name = clean_text(m.group(1).split("\n")[0]) if (m := _ISO_CN_RE.search(plain)) else ""
        for lbl in ("国际组织机构", "发布于", "标准英文名称", "标准中文名称", "ICS分类", "CCS分类"):
            en_name = en_name.split(lbl, 1)[0].strip() if lbl in en_name else en_name
            cn_name = cn_name.split(lbl, 1)[0].strip() if lbl in cn_name else cn_name
        org = (clean_text(m.group(1).split("\n")[0]).split("发布于", 1)[0].strip() if (m := _ISO_ORG_RE.search(plain)) else "") or default_org
        pub_at = parse_date(m.group(1)) if (m := _ISO_PUB_RE.search(plain)) else None
        title = f"{cn_name} ({en_name})" if (cn_name and en_name and cn_name.lower() != en_name.lower()) else (cn_name or en_name or std_code)
        if not title:
            continue
        summary_parts = [p for p in (f"标准号：{std_code}" if std_code else "", en_name if (en_name and en_name != title) else "", f"国际组织：{org}" if org else "") if p]
        items.append(_make_raw_item(
            source, title, detail_url, level=default_level, summary=" | ".join(summary_parts),
            published_at=pub_at, std_code=std_code, status=status or "现行", org=org,
            tags=dedupe_str_list([query_kw, default_level, org]),
            raw_payload={"pid": pid, "std_code": std_code, "en_name": en_name, "cn_name": cn_name},
            extra_text=f"{query_kw} {en_name} {cn_name} {org}",
        ))
    return items


@register_adapter("samr_gb_api")
def fetch_samr_gb_api(source: SourceConfig, fetcher: Fetcher = http_fetch, enrich_details: bool = False) -> AdapterResult:
    params = source.params
    mode = str(params.get("mode") or "advanced_search").strip().lower()
    method = str(params.get("method") or "GET").upper()
    headers = dict(params.get("headers") or {})
    timeout = int(params.get("timeout", 20))
    default_level = str(params.get("default_level") or source.level or "国标")
    default_org = str(params.get("default_org") or source.name)
    tr = _FetchTracker(fetcher)
    items: list[RawItem] = []

    if mode == "suggestion_plan":
        state, search_text = str(params.get("state", "0")), str(params.get("search_text") or "")
        headers.setdefault("Referer", f"https://std.samr.gov.cn/gb/gbSuggestionPlan?state={state}")
        headers.setdefault("Accept", "application/json, text/javascript, */*; q=0.01")
        page_size, max_pages, seen_urls = int(params.get("page_size", 100)), int(params.get("max_pages", 6)), set()

        for page_num in range(1, max_pages + 1):
            qp = {"searchText": search_text, "state": state, "pageNumber": page_num, "pageSize": page_size}
            payload = tr.request_json(source.url, method="GET", params=qp, headers=headers, timeout=timeout)
            if payload is None or not (rows := _find_json_records(payload, params.get("items_path"))):
                break
            for row in rows:
                if not (title := clean_text(row.get("C_C_NAME") or row.get("TITLE") or row.get("title"))):
                    continue
                rec_id = str(row.get("id") or row.get("DETAIL_ID") or row.get("PLAN_CODE") or "").strip() or hashlib.sha1(title.encode("utf-8")).hexdigest()[:12]
                item_url = f"https://std.samr.gov.cn/gb/gbSuggestionPlan?{urllib.parse.urlencode({'state': state, 'id': rec_id})}"
                if item_url in seen_urls:
                    continue
                seen_urls.add(item_url)
                raw_code = clean_text(row.get("PLAN_CODE") or row.get("PROJECT_ID") or "")
                norm_c = normalize_code(raw_code)
                plan_code = norm_c if (norm_c and _MIIT_OFFICIAL_PLAN_CODE_RE.match(norm_c)) else ""
                nature, end_d = clean_text(row.get("STD_NATURE") or ""), parse_date(row.get("END_DATE"))
                bits = ["国标委拟立项公示", *( [f"{nature}国标"] if nature else [] ), *( [f"截止 {end_d}"] if end_d else [] ), *( [f"申报号：{raw_code}"] if raw_code else [] )]
                raw_meta = {**row, **({"proposal_code": raw_code} if (raw_code and not plan_code) else {})}
                items.append(_make_raw_item(
                    source, title, item_url, level=default_level, summary="｜".join(bits),
                    published_at=parse_date(row.get("PUBLICITY_START_DATE") or row.get("PUBLISH_DATE")),
                    plan_code=plan_code, status="拟立项", org=default_org,
                    tags=dedupe_str_list(["拟立项公示", f"{nature}国标" if nature else ""]), raw_payload=raw_meta,
                ))
            total_c = payload.get("total") if isinstance(payload, dict) else None
            if len(rows) < page_size or (isinstance(total_c, int) and page_num * page_size >= total_c):
                break
        return tr.to_result(items)

    if mode == "iso_search":
        headers.setdefault("Referer", source.homepage or "https://std.samr.gov.cn/search/iso")
        page_size = int(params.get("page_size", 50))
        query_list = [str(q).strip() for q in (params.get("queries") or [""]) if str(q).strip()] or [""]
        seen_urls = set()
        for q in query_list:
            qp = {"tid": params.get("tid", ""), "q": q, "pageNumber": 1, "pageSize": page_size}
            if resp := tr.request(source.url, method="GET", params=qp, headers=headers, timeout=timeout):
                for item in _parse_samr_iso_cards(resp.text, source, params, q):
                    if item.url not in seen_urls:
                        seen_urls.add(item.url)
                        items.append(item)
        return tr.to_result(items)

    # Mode: advanced_search
    headers.setdefault("Referer", "https://std.samr.gov.cn/gb/search/gbAdvancedSearch")
    headers.setdefault("Accept", "application/json, text/javascript, */*; q=0.01")
    page_size, max_pages = int(params.get("page_size", 50)), int(params.get("max_pages", 2))
    q_param = str(params.get("query_field") or params.get("query_param_name") or "std_p8")
    page_param, size_param = str(params.get("page_param") or "pageNumber"), str(params.get("size_param") or "pageSize")
    dl_prefix = str(params.get("download_url_prefix") or "https://std.samr.gov.cn/dcpspTools/gbPlan/download?path=")

    base_qp = dict(params.get("query_params") or {})
    if "tid" in params and "tid" not in base_qp:
        base_qp["tid"] = params["tid"]
    query_specs: list[dict[str, Any]] = []
    if isinstance(params.get("queries"), list) and params["queries"]:
        for q in params["queries"]:
            if isinstance(q, dict):
                query_specs.append({**base_qp, **q})
            elif isinstance(q, str) and q.strip():
                query_specs.append({**base_qp, q_param: q.strip()})
    else:
        tids = params.get("tids") if params.get("tids") is not None else [base_qp.get("tid")]
        kw_default = params.get("q") or params.get("keyword") or base_qp.get(q_param)
        kws = params.get("keywords") if params.get("keywords") is not None else [kw_default]
        for t in tids:
            for kw in kws:
                spec = dict(base_qp)
                if t is not None:
                    spec["tid"] = t
                if kw is not None:
                    spec[q_param] = kw
                query_specs.append(spec)
    query_specs = query_specs or [base_qp]

    seen_keys: set[str] = set()
    for spec in query_specs:
        tid, query_kw = spec.get("tid"), str(spec.get(q_param) or spec.get("q") or spec.get("keyword") or "").strip()
        for page_num in range(1, max_pages + 1):
            qp = {size_param: page_size, **spec, page_param: page_num}
            if method == "POST":
                p_hdr = {"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", **headers}
                payload = tr.request_json(source.url, method="POST", headers=p_hdr, body=urllib.parse.urlencode(qp).encode("utf-8"), timeout=timeout)
            else:
                payload = tr.request_json(source.url, method="GET", params=qp, headers=headers, timeout=timeout)
            if payload is None or not (records := _find_json_records(payload, params.get("items_path"))):
                break

            for rec in records:
                rec_id = str(rec.get("id") or rec.get("ID") or rec.get("C_ID") or "").strip()
                title = clean_text(rec.get("C_C_NAME") or rec.get("cnName") or rec.get("C_PLAN_NAME") or rec.get("planName") or rec.get("title"))
                if not title:
                    continue
                std_code = normalize_code(rec.get("C_STD_CODE") or rec.get("stdCode") or rec.get("STD_CODE"))
                plan_code = normalize_code(rec.get("C_PLAN_CODE") or rec.get("planCode") or rec.get("PLAN_CODE"))
                dedupe_k = rec_id or std_code or plan_code or title
                if dedupe_k in seen_keys or not (detail_url := _samr_detail_url(rec, tid, params)):
                    continue
                seen_keys.add(dedupe_k)

                status = normalize_status(rec.get("STATUS_NAME") or rec.get("STATE") or rec.get("STATE2") or rec.get("STATUS") or rec.get("PROJECT_STATE") or rec.get("status")) or str(params.get("default_status") or ("拟立项" if str(tid) == "5" else ""))
                org = clean_text(rec.get("CD_NAME") or rec.get("TC_NAME") or rec.get("TA_CODE") or rec.get("C_CHARGE_DEPT") or rec.get("CHARGE_DEPT") or rec.get("PROVINCE") or rec.get("ORG_NAME")) or default_org
                pub_date = next((d for k in ("ISSUE_DATE", "SEND_DATE", "ACT_DATE", "PUBLISH_DATE", "SYS_INPUTIME", "CREATE_TIME") if (d := parse_date(rec.get(k)))), None)
                level = _samr_infer_level(rec, tid, default_level)
                attachments = [
                    {"label": lbl, "url": u}
                    for fk, lbl in (("BUZ_RFCFILE_PATH", "征求意见稿 (PDF)"), ("BUZ_COIFILE_PATH", "编制说明 (PDF)"))
                    if (fp := str(rec.get(fk) or "").strip()) and (u := safe_url(dl_prefix + urllib.parse.quote(fp, safe="")))
                ]
                sp = [
                    *( [clean_text(rec["C_E_NAME"])] if rec.get("C_E_NAME") else [] ),
                    *( [f"归口：{clean_text(rec['TA_CODE'])}"] if rec.get("TA_CODE") else [] ),
                    *( [f"发布日期：{d}"] if (d := parse_date(rec.get("ISSUE_DATE"))) else [] ),
                    *( [f"实施日期：{d}"] if (d := parse_date(rec.get("ACT_DATE"))) else [] ),
                    *( [f"起草人：{clean_text(rec['DRAFT_STAFF'])}"] if rec.get("DRAFT_STAFF") else [] ),
                ]

                items.append(_make_raw_item(
                    source, title, detail_url, level=level, summary=" | ".join(sp), published_at=pub_date,
                    std_code=std_code, plan_code=plan_code, status=status, org=org,
                    drafting_orgs=_split_orgs(rec.get("DRAFT_UNIT") or rec.get("draftUnitName") or rec.get("C_DRAFT_UNIT")),
                    attachments=dedupe_attachments(attachments),
                    tags=dedupe_str_list([t for t in (query_kw, level, str(rec.get("TA_CODE") or "").strip()) if t]),
                    raw_payload=rec, extra_text=f"{query_kw} {rec.get('C_E_NAME') or ''} {org} {rec.get('DRAFT_UNIT') or ''}",
                ))
            total_c = payload.get("total") if isinstance(payload, dict) else None
            if len(records) < page_size or (isinstance(total_c, int) and page_num * page_size >= total_c):
                break

    if tr.success_calls == 0 and tr.errors:
        return tr.to_result([])

    if (enrich_details or bool(params.get("enrich_details", False))) and items:
        max_enrich, enriched = int(params.get("max_enrich", 20)), 0
        for item in items:
            if enriched >= max_enrich:
                break
            if "std.samr.gov.cn/" not in item.url or (item.drafting_orgs and item.attachments):
                continue
            try:
                d_resp = fetcher(item.url, method="GET", headers={"Referer": "https://std.samr.gov.cn/"}, timeout=timeout)
                tr.latency_ms += d_resp.latency_ms
                detail = parse_samr_detail_html(d_resp.text, item.url)
                if detail["drafting_orgs"]:
                    item.drafting_orgs = dedupe_str_list(item.drafting_orgs + detail["drafting_orgs"])
                if detail["attachments"]:
                    item.attachments = dedupe_attachments(item.attachments + detail["attachments"])
                if detail["main_drafters"] and "起草人" not in item.summary:
                    sfx = f"主要起草人：{detail['main_drafters']}"
                    item.summary = f"{item.summary} | {sfx}" if item.summary else sfx
                enriched += 1
            except HttpFetchError:
                continue
    return tr.to_result(items)


# --- Adapter 1b: std_miit_api (std.miit.gov.cn) ---

_MIIT_DESC_MAP: dict[str, tuple[str, str, str, str, str]] = {
    "bpgs": ("正在审批", "报批公示", "行标", "/ShowMoreView/3", "hb"),
    "tgb_bpgs": ("正在审批", "国标报批公示", "国标", "/ShowMoreViewGb/3", "gb"),
    "qgb_bpgs": ("正在审批", "国标报批公示", "国标", "/ShowMoreViewGb/3", "gb"),
    "lxgs": ("拟立项", "立项公示", "行标", "/ShowMoreView/2", "hb"),
    "tgb_lxgs": ("拟立项", "国标立项公示", "国标", "/ShowMoreViewGb/2", "gb"),
    "qgb_lxgs": ("拟立项", "国标立项公示", "国标", "/ShowMoreViewGb/2", "gb"),
    "bzlx": ("立项", "计划下达", "行标", "/ShowMoreView/1", "hb"),
    "tgb_bzlx": ("立项", "国标计划下达", "国标", "/ShowMoreViewGb/1", "gb"),
    "qgb_bzlx": ("立项", "国标计划下达", "国标", "/ShowMoreViewGb/1", "gb"),
    "bzfb": ("已发布", "批准发布", "行标", "/ShowMoreView/4", "hb"),
    "bzfs": ("已发布", "批准发布", "行标", "/ShowMoreView/4", "hb"),
    "hb_bzfb": ("已发布", "批准发布", "行标", "/ShowMoreView/4", "hb"),
    "tgb_bzfb": ("已发布", "国标批准发布", "国标", "/ShowMoreViewGb/4", "gb"),
    "qgb_bzfb": ("已发布", "国标批准发布", "国标", "/ShowMoreViewGb/4", "gb"),
}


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
            if isinstance(val := data.get(key), list):
                return [r for r in val if isinstance(r, dict)], total_int
    return [], None


def _miit_notice_descriptor(notice_type: str, mode: str) -> dict[str, str]:
    nt = (notice_type or "").strip()
    nt_low = nt.lower()
    if nt == "QGB_ZQYJ":
        t = ("征求意见", "强标草案征求意见", "国标", "/ShowMoreViewGb/2", "gb")
    elif nt in ("HB_FSGS", "QGB_FSGS", "TGB_FSGS"):
        is_gb = nt.startswith(("QGB_", "TGB_"))
        t = ("正在审查", "复审公示", "国标" if is_gb else "行标", "/ShowMoreViewGb/4" if is_gb else "/ShowMoreView/4", "gb" if is_gb else "hb")
    elif nt_low in _MIIT_DESC_MAP:
        t = _MIIT_DESC_MAP[nt_low]
    elif mode == "plans":
        t = _MIIT_DESC_MAP["bzlx"]
    elif mode == "published":
        t = _MIIT_DESC_MAP["bzfb"]
    else:
        t = ("", "标准动态", "行标", "/ShowMoreView/3", "hb")
    return dict(zip(("status", "stage_label", "level", "view_path", "view_t"), t))


@register_adapter("std_miit_api")
def fetch_std_miit_api(source: SourceConfig, fetcher: Fetcher = http_fetch, enrich_details: bool = False) -> AdapterResult:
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
    default_nt = {"publicity": "xmgs", "plans": "bzlx,qgb_bzlx,tgb_bzlx", "published": "bzfb,bzfs,qgb_bzfb,tgb_bzfb"}.get(mode, "xmgs")
    notice_type_query = str(params.get("notice_type") or default_nt)

    parsed_base = urllib.parse.urlsplit(source.url)
    base_url = f"{parsed_base.scheme}://{parsed_base.netloc}" if parsed_base.netloc else "https://std.miit.gov.cn"
    common_hdr = {
        "Accept": "application/json, text/plain, */*", "Referer": f"{base_url}/", "Origin": base_url,
        **({str(k): str(v) for k, v in params["headers"].items()} if isinstance(params.get("headers"), dict) else {}),
    }
    json_hdr = {**common_hdr, "Content-Type": "application/json;charset=UTF-8"}
    form_hdr = {**common_hdr, "Content-Type": "application/x-www-form-urlencoded;charset=utf-8"}
    tr = _FetchTracker(fetcher)

    post_json = lambda path, obj: tr.request_json(f"{base_url}{path}", err_label=f"Invalid JSON from {path}", method="POST", headers=json_hdr, body=json.dumps(obj, ensure_ascii=False).encode("utf-8"), timeout=timeout)
    post_form = lambda path, frm: tr.request_json(f"{base_url}{path}", err_label=f"Invalid JSON from {path}", method="POST", headers=form_hdr, body=urllib.parse.urlencode({k: v for k, v in frm.items() if v is not None}).encode("utf-8"), timeout=timeout)

    notice_list_path = str(params.get("notice_list_path") or "/kjsStandproject/front/project/notice/queryNoticeByPage")
    list_payload = post_json(notice_list_path, {"noticeType": notice_type_query, "pageNo": 1, "pageSize": max_batches})
    if not list_payload or list_payload.get("code") not in (0, "0", None):
        err_msg = (list_payload or {}).get("msg") if isinstance(list_payload, dict) else None
        return AdapterResult([], tr.http_status, tr.latency_ms, err_msg or ("; ".join(tr.errors[:3]) if tr.errors else "Failed to query MIIT notices"), 0)

    batches, _ = _miit_extract_records(list_payload)
    seen_batches = {(str(b.get("noticeId") or "").strip(), str(b.get("noticeType") or "").strip()) for b in batches}

    gb_notice_types, gb_max = (params.get("gb_notice_types") or []), int(params.get("gb_max_batches", 8))
    if isinstance(gb_notice_types, list) and gb_notice_types:
        gb_list_path = str(params.get("gb_notice_list_path") or "/kjsGbStandproject/gb/front/project/notice/queryNoticeByPage")
        for gnt in (str(g or "").strip() for g in gb_notice_types if str(g or "").strip()):
            if batch_delay > 0:
                time.sleep(batch_delay)
            gb_payload = post_json(gb_list_path, {"noticeType": gnt, "pageNo": 1, "pageSize": gb_max})
            if gb_payload and gb_payload.get("code") in (0, "0", None):
                for gb_rec in _miit_extract_records(gb_payload)[0][:gb_max]:
                    gid, gt = str(gb_rec.get("noticeId") or "").strip(), str(gb_rec.get("noticeType") or gnt).strip()
                    if gid and (gid, gt) not in seen_batches:
                        seen_batches.add((gid, gt))
                        batches.append(gb_rec if gb_rec.get("noticeType") else {**gb_rec, "noticeType": gt})

    items: list[RawItem] = []
    seen_urls: set[str] = set()
    total_cap = max_batches + (gb_max * len(gb_notice_types) if isinstance(gb_notice_types, list) else 0)

    for b_idx, batch in enumerate(batches[:total_cap]):
        nid, ntype = str(batch.get("noticeId") or "").strip(), str(batch.get("noticeType") or "").strip()
        if not nid or not ntype:
            continue
        if b_idx > 0 and batch_delay > 0:
            time.sleep(batch_delay)

        batch_title = clean_text(batch.get("title") or batch.get("titleJ") or "")
        desc, nt_low = _miit_notice_descriptor(ntype, mode), ntype.lower()
        pub_date = parse_date(batch.get("displayTime")) or parse_date(batch.get("createTime"))
        end_date = parse_date(batch.get("endTime"))

        if nt_low in ("bpgs", "tgb_bpgs", "qgb_bpgs"):
            detail_path = "/kjsStandproject/front/zxd/gsBatch/queryGsProjectInfoByPage" if nt_low == "bpgs" else "/kjsGbStandproject/front/zxd/gsBatch/queryGsProjectInfoByPage"
            base_form: dict[str, Any] = {"noticeId": nid, "noticeid": nid, "modelType": "bpgs" if nt_low == "bpgs" else ntype, "searchType": 1, "keyword": ""}
        elif nt_low in ("lxgs", "tgb_lxgs", "qgb_lxgs"):
            detail_path = "/kjsStandproject/front/gsyj/KjsLxgsyjProject/queryGsProjectInfoByPage" if nt_low == "lxgs" else "/kjsGbStandproject/gb/front/gsyj/KjsLxgsyjProject/queryGsProjectInfoByPage"
            base_form = {"noticeId": nid, "modelType": "lxgs" if nt_low == "lxgs" else ntype, "searchType": 1, "keyWord": ""}
        elif ntype in ("HB_FSGS", "QGB_FSGS", "TGB_FSGS", "QGB_ZQYJ", "HB_BZFB", "QGB_BZFB", "TGB_BZFB"):
            detail_path, base_form = "/commGs/notice/project/findProjectByPage", {"niId": nid}
        elif nt_low in ("bzlx", "tgb_bzlx", "qgb_bzlx"):
            is_hb = nt_low == "bzlx"
            info_p = "/kjsStandproject/front/gsyj/KjsLxgsyjProject/queryNoticeInfo" if is_hb else "/kjsGbStandproject/gb/front/gsyj/KjsLxgsyjProject/queryNoticeInfo"
            info_data = (post_form(info_p, {"noticeId": nid, "noticeType": ntype}) or {}).get("data")
            ann_num = str((info_data.get("announcementnumber") or info_data.get("announcementNumber") or "") if isinstance(info_data, dict) else "").strip()
            if not ann_num:
                continue
            detail_path = "/kjsStandproject/front/project/projectRevision/queryGsBaoPiInfoByPage" if is_hb else "/kjsGbStandproject/gb/lxProjectInfo/queryPlanGsInfoByPage"
            base_form = {"noticeId": nid, "noticeid": nid, "modelType": "bzlx" if is_hb else ntype, "announcementNumber": ann_num, "searchType": 1, "keyword": ""}
        elif nt_low in ("bzfb", "bzfs"):
            detail_path, base_form = "/kjsStandproject/front/project/projectReview/queryGsReviewInfoByPage", {"noticeId": nid, "modelType": "fsjlgb", "searchType": 1, "keyword": ""}
        elif nt_low in ("tgb_bzfb", "qgb_bzfb"):
            detail_path, base_form = "/kjsGbStandproject/front/zxd/gsBatch/queryGgProjectInfoByPage", {"noticeid": nid, "modelType": "fsjlgb", "searchType": 1, "keyword": ""}
        else:
            continue

        batch_records: list[dict[str, Any]] = []
        for page_no in range(1, max_pages + 1):
            page_resp = post_form(detail_path, {**base_form, "pageNo": page_no, "pageSize": page_size})
            if not page_resp or page_resp.get("code") not in (0, "0", None):
                break
            recs, total_c = _miit_extract_records(page_resp)
            if not recs:
                break
            batch_records.extend(recs)
            if len(recs) < page_size or (total_c is not None and len(batch_records) >= total_c):
                break

        for rec in batch_records:
            title = clean_text(rec.get("piStandardname") or rec.get("piProjectname") or rec.get("fsiName") or rec.get("bpiBzm") or rec.get("standardName") or rec.get("projectName"))
            if not title:
                continue
            std_code = normalize_code(rec.get("standardNum") or rec.get("bpiBzh") or rec.get("piBzh") or "")
            raw_plan = clean_text(rec.get("bpiJhno") or rec.get("piProjectcode") or rec.get("projectCode") or "")
            norm_plan = normalize_code(raw_plan)
            plan_code = norm_plan if (norm_plan and _MIIT_OFFICIAL_PLAN_CODE_RE.match(norm_plan)) else ""
            sub_code = "" if plan_code else raw_plan
            item_key = std_code or plan_code or sub_code or hashlib.sha1(title.encode("utf-8")).hexdigest()[:12]
            qs = urllib.parse.urlencode({"noticeType": ntype, "t": desc["view_t"], "noticeId": nid, "code": item_key})
            item_url = f"{base_url.rstrip('/')}/#{desc['view_path']}?{qs}"
            if item_url in seen_urls:
                continue
            seen_urls.add(item_url)

            tc_org = clean_text(rec.get("piTechnicalfocus") or rec.get("fsiUnitname") or rec.get("piGkdw") or rec.get("tcName") or "")
            drafting_orgs = _split_orgs(rec.get("piDraftingunit") or rec.get("fsiCyunit") or rec.get("bpiQcdw"), min_len=2)
            industry, period = clean_text(rec.get("industryName") or rec.get("piHyname") or rec.get("fsiHy") or ""), clean_text(rec.get("piPeriod") or "")

            head = f"工信部{desc['stage_label']}" + (f"（截止 {end_date}）" if (mode == "publicity" and end_date) else (f"（{batch_title}）" if (mode != "publicity" and batch_title) else ""))
            sp = [
                head,
                *( [f"行业：{industry}"] if industry else [] ),
                *( [f"归口：{tc_org}"] if tc_org else [] ),
                *( [f"周期：{period}个月"] if (period.isdigit() and int(period) <= 120) else [] ),
                *( [f"起草单位：{len(drafting_orgs)}家"] if drafting_orgs else [] ),
            ]
            raw_meta = {"notice_id": nid, "notice_type": ntype, "batch_title": batch_title, "end_date": end_date, "industry": industry, "period": period, **({"submission_code": sub_code} if sub_code else {})}
            items.append(_make_raw_item(
                source, title, item_url, level=desc["level"] or default_level, summary="｜".join(sp),
                published_at=pub_date, std_code=std_code, plan_code=plan_code, status=desc["status"],
                org=tc_org or default_org, drafting_orgs=drafting_orgs,
                tags=dedupe_str_list([desc["stage_label"], industry]), raw_payload=raw_meta, extra_text=tc_org,
            ))
    return tr.to_result(items)


# --- Adapter 2: arxiv_api & Adapter 3: atom_rss ---


@register_adapter("arxiv_api")
def fetch_arxiv_api(source: SourceConfig, fetcher: Fetcher = http_fetch, enrich_details: bool = False) -> AdapterResult:
    del enrich_details
    params = source.params
    qp = {**{k: params[k] for k in ("search_query", "id_list", "start", "max_results", "sortBy", "sortOrder") if k in params}, **dict(params.get("query_params") or {})}
    tr = _FetchTracker(fetcher)
    root = tr.request_xml(source.url, err_label="Invalid arXiv XML", method="GET", params=qp or None, headers=dict(params.get("headers") or {}), timeout=int(params.get("timeout", 25)))
    if root is None:
        return tr.to_result([])

    items: list[RawItem] = []
    default_status, default_level = str(params.get("default_status") or "预印本"), str(params.get("default_level") or source.level or "论文")
    for entry in _xml_children(root, ("entry",)):
        if not (title := clean_text(_xml_child_text(entry, ("title",)))):
            continue
        entry_id, abs_url, pdf_url = _xml_child_text(entry, ("id",)), "", ""
        for link in _xml_children(entry, ("link",)):
            href = (link.attrib.get("href") or "").strip()
            if (link.attrib.get("title") or "").lower() == "pdf" or (link.attrib.get("type") or "").lower() == "application/pdf":
                pdf_url = href
            elif (link.attrib.get("rel") or "").lower() == "alternate" or not abs_url:
                abs_url = href
        if not (final_url := safe_url((abs_url or entry_id).replace("http://arxiv.org/", "https://arxiv.org/"))):
            continue
        full_summary = clean_text(_xml_child_text(entry, ("summary",)))
        authors = [n for a in _xml_children(entry, ("author",)) if (n := clean_text(_xml_child_text(a, ("name",))))]
        tags = [t for c in _xml_children(entry, ("category", "primary_category")) if (t := (c.attrib.get("term") or "").strip())]
        if id_m := _ARXIV_ABS_ID_RE.search(final_url):
            tags.append(f"arXiv:{id_m.group(1)}")
        atts = [{"label": "arXiv PDF 原文", "url": cu}] if (pdf_url and (cu := safe_url(pdf_url.replace("http://arxiv.org/", "https://arxiv.org/")))) else []
        items.append(_make_raw_item(
            source, title, final_url, level=default_level, summary=clean_text(full_summary, max_len=400),
            published_at=parse_date(_xml_child_text(entry, ("published", "updated"))), status=default_status,
            org=_format_org_value(authors) or str(params.get("default_org") or source.name),
            attachments=atts, tags=dedupe_str_list(tags), raw_payload={"id": entry_id, "authors": authors, "categories": tags}, extra_text=full_summary,
        ))
    return tr.to_result(items)


def parse_feed_xml(xml_text: str | ET.Element, source: SourceConfig, params: dict[str, Any]) -> list[RawItem]:
    root = ET.fromstring(xml_text) if isinstance(xml_text, str) else xml_text
    max_items = int(params.get("max_items", 50))
    default_status, default_level = str(params.get("default_status") or ""), str(params.get("default_level") or source.level)
    items: list[RawItem] = []

    def _add(title: str, link_raw: str, raw_sum: str, pub_raw: str, org: str, tags: list[str], atts: list[dict[str, str]], kind: str) -> None:
        if title and (final_url := safe_url(urllib.parse.urljoin(source.url, link_raw))):
            items.append(_make_raw_item(
                source, title, final_url, level=default_level, summary=clean_text(raw_sum, max_len=400),
                published_at=parse_date(pub_raw), status=default_status, org=org,
                attachments=dedupe_attachments(atts), tags=dedupe_str_list(tags),
                raw_payload={"feed": kind}, extra_text=clean_text(raw_sum),
            ))

    if _local_tag(root.tag) == "feed":
        feed_title = clean_text(_xml_child_text(root, ("title",)))
        for entry in _xml_children(root, ("entry",))[:max_items]:
            link_url, atts = "", []
            for link in _xml_children(entry, ("link",)):
                href, rel = (link.attrib.get("href") or "").strip(), (link.attrib.get("rel") or "alternate").lower()
                if href and rel == "enclosure" and (abs_att := safe_url(urllib.parse.urljoin(source.url, href))):
                    atts.append({"label": link.attrib.get("title") or "附件", "url": abs_att})
                elif href and (rel == "alternate" or not link_url):
                    link_url = href
            auth_el = _xml_children(entry, ("author",))
            org = (clean_text(_xml_child_text(auth_el[0], ("name",))) if auth_el else "") or str(params.get("default_org") or feed_title or source.name)
            tags = [(c.attrib.get("label") or c.attrib.get("term") or "".join(c.itertext())).strip() for c in _xml_children(entry, ("category",))]
            _add(clean_text(_xml_child_text(entry, ("title",))), link_url or _xml_child_text(entry, ("id",)), _xml_child_text(entry, ("summary", "content")), _xml_child_text(entry, ("published", "updated", "date")), org, tags, atts, "atom")
        return items

    ch_list = _xml_children(root, ("channel",))
    channel_el = ch_list[0] if ch_list else root
    channel_title = clean_text(_xml_child_text(channel_el, ("title",)))
    for entry in (_xml_children(channel_el, ("item",)) or _xml_children(root, ("item",)))[:max_items]:
        org = clean_text(_xml_child_text(entry, ("creator", "author"))) or str(params.get("default_org") or channel_title or source.name)
        tags = ["".join(c.itertext()).strip() for c in _xml_children(entry, ("category",))]
        atts = [{"label": "附件", "url": u} for enc in _xml_children(entry, ("enclosure",)) if (u := safe_url(urllib.parse.urljoin(source.url, (enc.attrib.get("url") or "").strip())))]
        _add(clean_text(_xml_child_text(entry, ("title",))), _xml_child_text(entry, ("link", "guid")), _xml_child_text(entry, ("description", "encoded", "summary")), _xml_child_text(entry, ("pubdate", "date", "updated")), org, tags, atts, "rss")
    return items


@register_adapter("atom_rss")
def fetch_atom_rss(source: SourceConfig, fetcher: Fetcher = http_fetch, enrich_details: bool = False) -> AdapterResult:
    del enrich_details
    params = source.params
    tr = _FetchTracker(fetcher)
    root = tr.request_xml(source.url, err_label="Invalid RSS/Atom XML", method="GET", params=params.get("query_params"), headers=dict(params.get("headers") or {}), timeout=int(params.get("timeout", 20)))
    return tr.to_result(parse_feed_xml(root, source, params) if root is not None else [])


# --- Adapter 4: github_releases & Adapter 5: json_api ---


def _prefix_release_title(raw_title: str, prefix: str, short_repo: str) -> str:
    low = raw_title.lower()
    if prefix and prefix.lower() not in low and (not short_repo or short_repo.lower() not in low):
        return f"{prefix} {raw_title}"
    return raw_title


@register_adapter("github_releases")
def fetch_github_releases(source: SourceConfig, fetcher: Fetcher = http_fetch, enrich_details: bool = False) -> AdapterResult:
    del enrich_details
    params = source.params
    timeout, max_items = int(params.get("timeout", 20)), int(params.get("max_items", 15))
    headers = dict(params.get("headers") or {})
    default_status = str(params.get("default_status") or "版本发布")
    title_prefix = str(params.get("title_prefix") or "").strip()
    default_level = str(params.get("default_level") or source.level or "开源")
    default_org = str(params.get("default_org") or "")

    if isinstance(params.get("repos"), list) and params["repos"]:
        targets = [(rc, f"https://github.com/{rc}/releases.atom") for r in params["repos"] if (rc := str(r).strip().strip("/"))]
    else:
        inferred = m.group(1) if (m := _GH_REPO_URL_RE.search(source.url)) else ""
        targets = [(str(params.get("repo") or inferred), source.url)]

    tr = _FetchTracker(fetcher)
    items: list[RawItem] = []
    for repo_name, target_url in targets:
        resp = tr.request(target_url, err_prefix=f"{repo_name or target_url}: ", method="GET", headers=headers, timeout=timeout)
        if resp is None:
            continue
        prefix = title_prefix or repo_name
        short_repo = repo_name.split("/")[-1] if repo_name else prefix
        body = resp.text.lstrip()

        if body.startswith(("[", "{")):
            try:
                data = json.loads(body)
            except json.JSONDecodeError as exc:
                tr.errors.append(f"Invalid GitHub JSON: {exc}")
                continue
            for rel in (data if isinstance(data, list) else [data])[:max_items]:
                if not isinstance(rel, dict):
                    continue
                tag_name = clean_text(rel.get("tag_name"))
                raw_name = clean_text(rel.get("name")) or tag_name
                if not raw_name or not (url := safe_url(rel.get("html_url"))):
                    continue
                raw_body = clean_text(rel.get("body"))
                atts = [
                    {"label": clean_text(a.get("name") or "Release Asset"), "url": u}
                    for a in (rel.get("assets") or []) if isinstance(a, dict) and (u := safe_url(a.get("browser_download_url")))
                ]
                items.append(_make_raw_item(
                    source, _prefix_release_title(raw_name, prefix, short_repo), url,
                    level=default_level, summary=clean_text(raw_body, max_len=360),
                    published_at=parse_date(rel.get("published_at") or rel.get("created_at")),
                    status=default_status, org=default_org or repo_name or source.name,
                    attachments=dedupe_attachments(atts[:5]),
                    tags=dedupe_str_list([t for t in (repo_name, title_prefix, tag_name) if t]),
                    raw_payload={"repo": repo_name, "tag": tag_name}, extra_text=raw_body,
                ))
        else:
            try:
                parsed = parse_feed_xml(body, source, {"max_items": max_items, "default_status": default_status})
            except ET.ParseError as exc:
                tr.errors.append(f"Invalid GitHub Atom XML: {exc}")
                continue
            for item in parsed:
                item.title = _prefix_release_title(item.title, prefix, short_repo)
                item.level = default_level
                item.status = item.status or default_status
                item.org = default_org or repo_name or item.org
                item.tags = dedupe_str_list([t for t in (repo_name, title_prefix) if t] + item.tags)
                items.append(item)
    return tr.to_result(items)


@register_adapter("json_api")
def fetch_json_api(source: SourceConfig, fetcher: Fetcher = http_fetch, enrich_details: bool = False) -> AdapterResult:
    del enrich_details
    params = source.params
    method = str(params.get("method") or "GET").upper()
    headers = {"Accept": "application/json, text/plain, */*", **dict(params.get("headers") or {})}
    timeout, max_items = int(params.get("timeout", 20)), int(params.get("max_items", 100))
    specs = [q for q in params["queries"] if isinstance(q, dict)] if (isinstance(params.get("queries"), list) and params["queries"]) else [{}]

    tr = _FetchTracker(fetcher)
    items, seen_urls = [], set()
    for spec in specs:
        url, req_method = str(spec.get("url") or source.url), str(spec.get("method") or method).upper()
        qp = {**dict(params.get("query_params") or {}), **(spec["query_params"] if isinstance(spec.get("query_params"), dict) else {})}
        req_hdr = {**headers, **(spec["headers"] if isinstance(spec.get("headers"), dict) else {})}
        body: bytes | None = None
        if (jb := spec.get("json_body", params.get("json_body"))) is not None:
            body = json.dumps(jb, ensure_ascii=False).encode("utf-8")
            req_hdr.setdefault("Content-Type", "application/json; charset=UTF-8")
        elif (fb := spec.get("form_body", params.get("form_body"))) is not None:
            body = urllib.parse.urlencode(fb).encode("utf-8")
            req_hdr.setdefault("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8")

        payload = tr.request_json(url, err_label="Invalid JSON", method=req_method, params=qp or None, headers=req_hdr, body=body, timeout=timeout, encoding=params.get("encoding"))
        if payload is None:
            continue
        merged_params = dict(params)
        if isinstance(spec.get("field_map"), dict):
            merged_params["field_map"] = {**dict(params.get("field_map") or {}), **spec["field_map"]}
        if "url_template" in spec:
            merged_params["url_template"] = spec["url_template"]

        for rec in _find_json_records(payload, spec.get("items_path") or params.get("items_path")):
            if (mapped := _map_json_record(rec, source, merged_params)) and mapped.url not in seen_urls:
                seen_urls.add(mapped.url)
                items.append(mapped)
                if len(items) >= max_items:
                    break
    return tr.to_result(items)


# --- Adapter 6: html_list & Adapter 7: youtube_rss ---


class _HtmlLinkRecord:
    __slots__ = ("href", "text", "title_attr", "container_text")

    def __init__(self, href: str, text: str, title_attr: str, container_text: str) -> None:
        self.href, self.text, self.title_attr, self.container_text = href, text, title_attr, container_text


class _HtmlListParser(HTMLParser):
    CONTAINER_TAGS = {"li", "tr", "article", "dd", "p"}
    CARD_TAGS = {"div", "section"}
    SKIP_TAGS = {"script", "style", "noscript"}

    def __init__(self, extra_containers: set[str] | None = None) -> None:
        super().__init__(convert_charrefs=True)
        self.container_tags = set(self.CONTAINER_TAGS) | (extra_containers or set())
        self.records: list[_HtmlLinkRecord] = []
        self._skip_depth = self._trailing_budget = 0
        self._container_stack: list[dict[str, Any]] = []
        self._card_stack: list[dict[str, Any]] = []
        self._in_anchor = False
        self._anchor_href = self._anchor_title = ""
        self._anchor_buf: list[str] = []
        self._anchor_time_hints: list[str] = []
        self._last_uncontained: _HtmlLinkRecord | None = None

    def _push_text(self, s: str) -> None:
        if self._container_stack:
            self._container_stack[-1]["text"].append(s)
        if self._card_stack:
            self._card_stack[-1]["text"].append(s)

    def _pop_matching(self, stack: list[dict[str, Any]], tag: str) -> dict[str, Any] | None:
        idx = next((i for i in range(len(stack) - 1, -1, -1) if stack[i]["tag"] == tag), None)
        return stack.pop(idx) if idx is not None else None

    def _emit_ctx(self, ctx: dict[str, Any], *, is_card: bool = False, track_uncontained: bool = False) -> str:
        block_text = " ".join("".join(ctx["text"]).split())
        use_block = (not is_card) or (len(ctx["links"]) <= 2 and len(block_text) <= 800)
        for href, text, title_attr, time_hint in ctx["links"]:
            base_ctx = block_text if use_block else text
            rec = _HtmlLinkRecord(href, text, title_attr, f"{base_ctx} {time_hint}".strip() if time_hint else base_ctx)
            self.records.append(rec)
            if track_uncontained and not use_block:
                self._last_uncontained, self._trailing_budget = rec, 80
        return block_text

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS or self._skip_depth > 0:
            self._skip_depth += int(t in self.SKIP_TAGS)
            return
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if t == "time" and (dt_val := attr_map.get("datetime", "").strip()):
            self._push_text(f" {dt_val} ")
            if self._in_anchor:
                self._anchor_time_hints.append(dt_val)
            elif self._last_uncontained is not None:
                self._last_uncontained.container_text += f" {dt_val} "
        if t in self.container_tags:
            self._container_stack.append({"tag": t, "text": [], "links": []})
        elif t in self.CARD_TAGS and not self._container_stack:
            self._card_stack.append({"tag": t, "text": [], "links": []})
        if t == "a":
            self._last_uncontained, self._trailing_budget = None, 0
            href = attr_map.get("href", "").strip()
            if href and not href.lower().startswith(("javascript:", "mailto:", "tel:", "#")):
                self._in_anchor, self._anchor_href, self._anchor_title = True, href, attr_map.get("title", "").strip()
                self._anchor_buf, self._anchor_time_hints = [], []

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        self._push_text(data)
        if self._in_anchor:
            self._anchor_buf.append(data)
        elif self._last_uncontained is not None and self._trailing_budget > 0:
            snippet = data[: self._trailing_budget]
            self._last_uncontained.container_text += " " + snippet
            self._trailing_budget -= len(snippet)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS or self._skip_depth > 0:
            self._skip_depth = max(0, self._skip_depth - int(t in self.SKIP_TAGS))
            return
        if t == "a" and self._in_anchor:
            text, title_attr, time_hint = " ".join("".join(self._anchor_buf).split()), " ".join(self._anchor_title.split()), " ".join(self._anchor_time_hints)
            target_stack = self._container_stack or self._card_stack
            if target_stack:
                target_stack[-1]["links"].append((self._anchor_href, text, title_attr, time_hint))
            else:
                rec = _HtmlLinkRecord(self._anchor_href, text, title_attr, f"{text} {time_hint}".strip())
                self.records.append(rec)
                self._last_uncontained, self._trailing_budget = rec, 80
            self._in_anchor, self._anchor_href, self._anchor_title, self._anchor_buf, self._anchor_time_hints = False, "", "", [], []
        if t in self.container_tags and (ctx := self._pop_matching(self._container_stack, t)):
            self._emit_ctx(ctx)
        elif t in self.CARD_TAGS and not self._container_stack and (ctx := self._pop_matching(self._card_stack, t)):
            block_text = self._emit_ctx(ctx, is_card=True, track_uncontained=True)
            if self._card_stack:
                self._card_stack[-1]["text"].append(" " + block_text[:400])

    def flush(self) -> None:
        while self._container_stack:
            self._emit_ctx(self._container_stack.pop())
        while self._card_stack:
            self._emit_ctx(self._card_stack.pop(), is_card=True)


def _choose_anchor_title(text: str, title_attr: str, *, prefer_title_attr: bool = False) -> str:
    vis, attr = clean_text(text), clean_text(title_attr)
    if (prefer_title_attr and len(attr) >= 4) or not vis:
        return attr
    if not attr:
        return vis
    return attr if (vis.endswith(("...", "…")) or (len(attr) > len(vis) and vis[:6] in attr)) else vis


def _compile_patterns(value: Any) -> list[re.Pattern[str]]:
    if not value:
        return []
    out: list[re.Pattern[str]] = []
    for pat in ([value] if isinstance(value, str) else list(value)):
        if isinstance(pat, str) and pat.strip():
            try:
                out.append(re.compile(pat, re.IGNORECASE))
            except re.error:
                continue
    return out


def _extract_batch_detail_standards(detail_html: str, detail_url: str) -> list[tuple[str, str]]:
    results, seen = [], set()
    for m in _BATCH_ATTACH_LINK_RE.finditer(_HTML_COMMENT_RE.sub("", detail_html)):
        raw_href, raw_label = html.unescape(m.group(1).strip()), clean_text(m.group(2))
        if not raw_label or _BATCH_SKIP_ATTACHMENT_RE.search(raw_label):
            continue
        title = clean_text(_BATCH_SUFFIX_STRIP_RE.sub("", _BATCH_NUMBERED_PREFIX_RE.sub("", raw_label))).strip("《》")
        if len(title) >= 4 and title not in seen and not _BATCH_SKIP_ATTACHMENT_RE.search(title):
            seen.add(title)
            results.append((title, safe_url(urllib.parse.urljoin(detail_url, raw_href))))
    return results


@register_adapter("html_list")
def fetch_html_list(source: SourceConfig, fetcher: Fetcher = http_fetch, enrich_details: bool = False) -> AdapterResult:
    del enrich_details
    params = source.params
    timeout, min_title_len, max_items = int(params.get("timeout", 20)), int(params.get("min_title_len", 6)), int(params.get("max_items", 100))
    headers = dict(params.get("headers") or {})
    default_status = str(params.get("default_status") or "")
    default_level = str(params.get("default_level") or source.level)
    default_org = str(params.get("default_org") or source.name)
    same_domain_only, prefer_title_attr = bool(params.get("same_domain_only", False)), bool(params.get("prefer_title_attr", False))
    allow_res = _compile_patterns(params.get("link_include_regex") or params.get("allow_url_regex") or params.get("url_allow_patterns"))
    deny_res = _compile_patterns(params.get("link_exclude_regex") or params.get("deny_url_regex") or params.get("url_deny_patterns"))
    date_re = re.compile(str(params["date_regex"])) if params.get("date_regex") else None
    url_allowed = lambda u: (not allow_res or any(r.search(u) for r in allow_res)) and not (deny_res and any(r.search(u) for r in deny_res))

    extra_urls = params.get("extra_urls") or params.get("pages") or []
    urls_to_fetch = [source.url, *(u.strip() for u in (extra_urls if isinstance(extra_urls, list) else []) if isinstance(u, str) and u.strip())]
    source_host = urllib.parse.urlsplit(source.url).hostname or ""
    tr = _FetchTracker(fetcher)
    items, seen_urls = [], set()

    for page_url in urls_to_fetch:
        resp = tr.request(page_url, method="GET", params=params.get("query_params"), headers=headers, timeout=timeout, encoding=params.get("encoding"))
        if resp is None:
            continue
        page_html = resp.text
        if json_html_path := params.get("json_html_path"):
            try:
                extracted = _get_nested(json.loads(page_html), str(json_html_path))
                if not isinstance(extracted, str):
                    tr.errors.append(f"Missing string at json_html_path={json_html_path}")
                    continue
                page_html = extracted
            except json.JSONDecodeError as exc:
                tr.errors.append(f"Invalid JPAAS JSON response: {exc}")
                continue

        page_html = _HTML_COMMENT_RE.sub("", page_html)
        base_url = str(params.get("base_url") or resp.url or page_url)

        if (emb_re := params.get("embedded_json_regex")) and (m := re.search(str(emb_re), page_html, re.DOTALL)):
            try:
                payload = json.loads(m.group(1) if m.lastindex else m.group(0))
                for rec in _find_json_records(payload, params.get("items_path")):
                    if (mapped := _map_json_record(rec, source, params)) and mapped.url not in seen_urls:
                        seen_urls.add(mapped.url)
                        items.append(mapped)
                        if len(items) >= max_items:
                            break
                continue
            except (json.JSONDecodeError, IndexError):
                pass

        if item_re := params.get("item_regex"):
            for m in re.finditer(str(item_re), page_html, re.DOTALL | re.IGNORECASE):
                gd = m.groupdict()
                raw_href, title = html.unescape((gd.get("url") or "").strip()), clean_text(gd.get("title"))
                abs_url = safe_url(urllib.parse.urljoin(base_url, raw_href)) if raw_href else ""
                if not abs_url or len(title) < min_title_len or abs_url in seen_urls or not url_allowed(abs_url):
                    continue
                seen_urls.add(abs_url)
                items.append(_make_raw_item(
                    source, title, abs_url, level=default_level, summary=clean_text(gd.get("summary"), max_len=360),
                    published_at=parse_date(gd.get("date")) or parse_date(abs_url),
                    status=default_status, org=default_org, raw_payload={"matched_via": "item_regex"},
                ))
                if len(items) >= max_items:
                    break
            continue

        extra_c = {str(t).strip().lower() for t in (params.get("container_tags") or []) if str(t).strip()}
        strip_res, require_date = _compile_patterns(params.get("strip_title_regex")), bool(params.get("require_date", False))
        parser = _HtmlListParser(extra_containers=extra_c)
        parser.feed(page_html)
        parser.flush()

        for rec in parser.records:
            title = _choose_anchor_title(rec.text, rec.title_attr, prefer_title_attr=prefer_title_attr)
            for sr in strip_res:
                title = clean_text(sr.sub(" ", title))
            if len(title) < min_title_len or not (abs_url := safe_url(urllib.parse.urljoin(base_url, rec.href))) or abs_url in seen_urls:
                continue
            if same_domain_only and source_host:
                cand_host = urllib.parse.urlsplit(abs_url).hostname or ""
                if cand_host != source_host and not cand_host.endswith("." + source_host):
                    continue
            if not url_allowed(abs_url):
                continue
            pub_date = parse_date(dm.group(0)) if (date_re and (dm := date_re.search(rec.container_text) or date_re.search(abs_url))) else None
            pub_date = pub_date or parse_date(rec.container_text) or parse_date(abs_url)
            if require_date and not pub_date:
                continue
            seen_urls.add(abs_url)
            items.append(_make_raw_item(
                source, title, abs_url, level=default_level, summary="", published_at=pub_date,
                status=default_status, org=default_org, raw_payload={"container_text": rec.container_text[:300]},
            ))
            if len(items) >= max_items:
                break

    if tr.success_calls == 0 and tr.errors:
        return tr.to_result([])

    if (expand_re_str := params.get("expand_batch_regex")) and items:
        try:
            expand_re = re.compile(str(expand_re_str), re.IGNORECASE)
        except re.error:
            expand_re = None
        if expand_re is not None:
            max_drills, drill_to, drilled = int(params.get("max_batch_drills", 8)), int(params.get("batch_drill_timeout", min(timeout, 15))), 0
            children: list[RawItem] = []
            for parent in list(items):
                if drilled >= max_drills:
                    break
                if not expand_re.search(parent.title):
                    continue
                drilled += 1
                try:
                    d_resp = fetcher(parent.url, method="GET", headers=headers, timeout=drill_to, encoding=params.get("encoding"))
                    tr.latency_ms += d_resp.latency_ms
                except HttpFetchError:
                    continue
                if not (extracted := _extract_batch_detail_standards(d_resp.text, d_resp.url or parent.url)):
                    continue
                st = parent.status or ("正在审批" if "报批" in parent.title else ("拟立项" if ("拟立项" in parent.title or "立项" in parent.title) else ("征求意见" if "征求意见" in parent.title else "")))
                for idx, (std_title, att_url) in enumerate(extracted, 1):
                    if (child_url := safe_url(f"{parent.url}#item-{idx}")) and child_url not in seen_urls:
                        seen_urls.add(child_url)
                        children.append(_make_raw_item(
                            source, std_title, child_url, level=parent.level or default_level,
                            summary=f"摘自官方打包公示附件（本批共 {len(extracted)} 项）",
                            published_at=parent.published_at, status=st, org=parent.org or default_org,
                            attachments=[{"title": f"{std_title}（附件）", "url": att_url}] if att_url else [],
                            tags=dedupe_str_list([st, "打包公示展开"]),
                            raw_payload={"expanded_from": parent.url, "batch_title": parent.title, "batch_size": len(extracted)},
                        ))
            items.extend(children)
    return tr.to_result(items)


def _clean_youtube_description(raw_desc: str, max_len: int = 280) -> str:
    if not raw_desc:
        return ""
    cut = _YT_URL_RE.sub("", _YT_DESC_CUT_RE.split(raw_desc, maxsplit=1)[0])
    paras = [p for raw_p in _PARA_SPLIT_RE.split(cut) if (p := clean_text(raw_p))]
    return clean_text(" ".join(paras[:2]) if paras else cut, max_len=max_len)


@register_adapter("youtube_rss")
def fetch_youtube_rss(source: SourceConfig, fetcher: Fetcher = http_fetch, enrich_details: bool = False) -> AdapterResult:
    del enrich_details
    params = source.params
    timeout, max_items = int(params.get("timeout", 20)), int(params.get("max_items", 12))
    video_cat = str(params.get("video_category") or "interview").strip().lower()
    cat_label = str(params.get("default_status") or {"interview": "大佬访谈", "demo": "真机与系统", "talk": "前沿圆桌"}.get(video_cat, "大佬访谈"))
    default_org = str(params.get("default_org") or source.name)

    tr = _FetchTracker(fetcher)
    root = tr.request_xml(source.url, err_label="YouTube XML parse error", use_bytes=True, method="GET", timeout=timeout)
    if root is None:
        return tr.to_result([])

    items, seen_ids = [], set()
    entries = root.findall("atom:entry", _YT_ATOM_NS)
    for entry in entries:
        vid = (entry.findtext("yt:videoId", "", _YT_ATOM_NS) or "").strip()
        title = clean_text(entry.findtext("atom:title", "", _YT_ATOM_NS))
        link_el = entry.find("atom:link", _YT_ATOM_NS)
        href = (link_el.attrib.get("href") if link_el is not None else "") or ""
        if not vid and href and (m_vid := _YT_VID_PARAM_RE.search(href)):
            vid = m_vid.group(1)
        if not vid or vid in seen_ids or not title or "/shorts/" in href.lower() or _YT_NOISE_TITLE_RE.search(title):
            continue
        media_grp = entry.find("media:group", _YT_ATOM_NS)
        raw_desc = (media_grp.findtext("media:description", "", _YT_ATOM_NS) or "") if media_grp is not None else ""
        author_name = clean_text(entry.findtext("atom:author/atom:name", "", _YT_ATOM_NS)) or default_org
        seen_ids.add(vid)
        items.append(_make_raw_item(
            source, title, f"https://www.youtube.com/watch?v={vid}", level="视频",
            summary=_clean_youtube_description(raw_desc, max_len=280),
            published_at=parse_date(entry.findtext("atom:published", "", _YT_ATOM_NS) or ""),
            status=cat_label, org=default_org, tags=dedupe_str_list(["视频", cat_label, default_org]),
            extra_text=f"{author_name} {raw_desc[:600]}",
            raw_payload={"media_type": "video", "video_id": vid, "video_category": video_cat, "channel": author_name, "thumbnail_url": f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg"},
        ))
        if len(items) >= max_items:
            break
    return tr.to_result(items, fetched_count=len(entries))


def fetch_source(source: SourceConfig, *, fetcher: Fetcher | None = None, enrich_details: bool = False) -> AdapterResult:
    adapter_fn = ADAPTER_REGISTRY.get(source.adapter)
    if adapter_fn is None:
        return AdapterResult([], None, 0, f"Unknown adapter: {source.adapter}", 0)
    try:
        return adapter_fn(source, fetcher if fetcher is not None else http_fetch, enrich_details)
    except Exception as exc:  # pragma: no cover - defensive guard
        return AdapterResult([], None, 0, f"Adapter exception ({source.adapter}): {exc}", 0)

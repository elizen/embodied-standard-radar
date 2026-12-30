"""Pluggable stdlib-only HTTP client and source adapters for Embodied AI & Standard Radar."""
from __future__ import annotations; import contextlib, gzip, hashlib, html, http.client, json, re, time
import urllib.error, urllib.parse, urllib.request, xml.etree.ElementTree as ET, zlib; from dataclasses import make_dataclass; from html.parser import HTMLParser
from typing import Any, Callable
from .models import (AdapterResult, RawItem, SourceConfig, clean_text, dedupe_attachments,
                     dedupe_str_list, normalize_code, normalize_status, parse_date, safe_url, strip_html)
DEFAULT_USER_AGENT = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
RETRYABLE_HTTP_CODES, _SAMR = {429, 500, 502, 503, 504}, "https://std.samr.gov.cn"
_META_CS_RE = re.compile(rb"""<meta[^>]+charset\s*=\s*["']?\s*([A-Za-z0-9_\-]+)""", re.I)
_XML_ENC_RE = re.compile(rb"""<\?xml[^>]+encoding\s*=\s*["']([A-Za-z0-9_\-]+)["']""", re.I)
_TAG_RE, _COMMENT_RE = re.compile(r"<[^>]+>"), re.compile(r"<!--.*?-->", re.S)
_TPL_RE, _ORG_RE, _TSPLIT_RE = re.compile(r"\{([A-Za-z0-9_.-]+)\}"), re.compile(r"[、,，;；\n\r]+"), re.compile(r"[,，;；、]+")
_SAMR_INIT_RE = re.compile(r"var\s+_initDetailedData\s*=\s*(\{.*?\})\s*;", re.S); _SAMR_ID_RE = re.compile(r"[?&]id=([0-9A-Fa-f]{12,})")
_SAMR_UNIT_RE = re.compile(r"主要起草单位\s*</t[dh]>\s*<td[^>]*>(.*?)</td>", re.I | re.S); _SAMR_STAFF_RE = re.compile(r"主要起草人\s*</t[dh]>\s*<td[^>]*>(.*?)</td>", re.I | re.S)
_ISO_LINK_RE = re.compile(r"""<a\b[^>]*\bpid\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""", re.I | re.S)
_ISO_ST_RE = re.compile(r"""<span\b[^>]*class\s*=\s*["'][^"']*s-status[^"']*["'][^>]*>(.*?)</span>""", re.I | re.S)
_ISO_BR_RE, _ISO_SP_RE = re.compile(r"<(?:br|p|/p|/div|/li|/tr)[^>]*>", re.I), re.compile(r"[ \t\r\u200b\ufeff\u00a0]+")
_ISO_EN_RE, _ISO_CN_RE = re.compile(r"标准英文名称\s*[：:]?\s*(.+)"), re.compile(r"标准中文名称\s*[：:]?\s*(.+)")
_ISO_ORG_RE, _ISO_PUB_RE = re.compile(r"国际组织机构\s*[：:]?\s*(.+)"), re.compile(r"发布于\s*[：:]?\s*([0-9\-/.年月日]+)")
_MIIT_PLAN_RE = re.compile(r"^(?:20\d{2}\d{4}-[A-Z]-\d{3}|20\d{2}-\d{3,5}[A-Z]?-[A-Z]{2,4})$", re.I); _ARXIV_ID_RE = re.compile(r"arxiv\.org/abs/([^\s?#]+)", re.I)
_GH_REPO_RE = re.compile(r"github\.com/(?:repos/)?([^/]+/[^/]+?)(?:/releases|\.atom|$)", re.I)
_BATCH_LINK_RE = re.compile(r"""<a[^>]+href=["']([^"']+\.(?:pdf|docx?|xlsx?|zip)(?:\?[^"']*)?)["'][^>]*>(.*?)</a>""", re.I | re.S)
_BATCH_PFX_RE = re.compile(r"^\s*(?:\d{1,3}[\.、．)\）]\s*|附件\s*\d+\s*[:：.、]?\s*)")
_BATCH_SFX_RE = re.compile(r"(?:\.(?:pdf|docx?|xlsx?|zip)|[（(]\s*(?:报批稿|征求意见稿|草案|送审稿|编制说明|附件)\s*[）)])+\s*$", re.I)
_BATCH_SKIP_RE = re.compile(r"(?:意见反馈表|反馈意见表|征求意见表|意见汇总表|汇总表|一览表|编制说明|起草说明|联系表|申报书)", re.I)
_YT_NOISE_RE = re.compile(r"(?:#shorts\b|\bhappy\s+holidays?\b|\bmerry\s+christmas\b|\bboxing\b|\bcombat\s+competition\b"
                          r"|\bgrand\s+prix\b|\bteaser\b|\btrailer\b|\bgiveaway\b|\bmerch\b|\bparade\b|\bces\s+20\d{2}\s*$)", re.I)
_YT_CUT_RE = re.compile(r"(?:^|\n)\s*(?:sponsors?|timestamps?|chapters?|outline|links?|follow\s+me"
                        r"|subscribe|connect\s+with|listen\s+on|podcast\s+links?|00:00|0:00)\b", re.I)
_YT_URL_RE, _YT_VID_RE, _PARA_RE = re.compile(r"https?://\S+"), re.compile(r"[?&]v=([A-Za-z0-9_-]{11})"), re.compile(r"\n\s*\n")
HttpResponse = make_dataclass("HttpResponse", ["url", "status_code", "headers", "raw_bytes", "text", "latency_ms"], module=__name__)
class HttpFetchError(Exception):
    def __init__(self, message: str, *, http_status: int | None = None, latency_ms: int = 0) -> None:
        super().__init__(message); self.http_status, self.latency_ms = http_status, latency_ms
Fetcher = Callable[..., Any]; AdapterFn = Callable[[SourceConfig, Fetcher, bool], AdapterResult]; ADAPTER_REGISTRY: dict[str, AdapterFn] = {}
def register_adapter(name: str) -> Callable[[AdapterFn], AdapterFn]:
    def _dec(fn: AdapterFn) -> AdapterFn:
        ADAPTER_REGISTRY[name] = fn
        return fn
    return _dec
def _decompress_bytes(raw: bytes, content_encoding: str) -> bytes:
    enc = (content_encoding or "").lower().strip()
    if enc == "gzip" or raw.startswith(b"\x1f\x8b"):
        with contextlib.suppress(OSError):
            return gzip.decompress(raw)
    elif enc == "deflate":
        for wb in (zlib.MAX_WBITS, -zlib.MAX_WBITS):
            with contextlib.suppress(zlib.error):
                return zlib.decompress(raw, wb)
    return raw
def _decode_bytes(raw: bytes, header_charset: str | None = None, override: str | None = None) -> str:
    cands, weak, head = ([override] if override else []), [], raw[:4096]
    for rx, sl in ((_XML_ENC_RE, head[:256]), (_META_CS_RE, head)):
        if m := rx.search(sl):
            cands.append(m.group(1).decode("ascii", errors="ignore"))
    if header_charset:
        hc = header_charset.strip().lower(); weak.append(hc) if hc in ("iso-8859-1", "latin-1", "latin1", "ascii", "us-ascii") else cands.insert(int(bool(override)), hc)
    seen: set[str] = set()
    for enc in (*cands, "utf-8", "gb18030", *weak):
        if (n := enc.strip().lower()) and n not in seen:
            seen.add(n)
            with contextlib.suppress(LookupError, UnicodeDecodeError):
                return raw.decode("gb18030" if n in ("gb2312", "gbk") else n)
    return raw.decode("utf-8", errors="replace")
def http_fetch(url: str, *, method: str = "GET", params: dict[str, Any] | None = None, headers: dict[str, str] | None = None,
               body: bytes | None = None, timeout: int = 20, retries: int = 2, backoff: float = 0.8,
               encoding: str | None = None) -> Any:
    if params:
        p = urllib.parse.urlsplit(url); q = {**dict(urllib.parse.parse_qsl(p.query, keep_blank_values=True)), **{str(k): str(v) for k, v in params.items() if v is not None}}
        url = urllib.parse.urlunsplit((p.scheme, p.netloc, p.path, urllib.parse.urlencode(q, doseq=True), p.fragment))
    hdrs = {"User-Agent": DEFAULT_USER_AGENT, "Accept-Encoding": "gzip, deflate", "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.9,*/*;q=0.8",
            **({str(k): str(v) for k, v in headers.items()} if headers else {})}
    t0, last_err, last_st = time.monotonic(), None, None; ms = lambda: int((time.monotonic() - t0) * 1000)
    for att in range(retries + 1):
        try:
            req = urllib.request.Request(url, data=body, headers=hdrs, method=method.upper())
            with urllib.request.urlopen(req, timeout=timeout) as r:
                rh = {k.lower(): v for k, v in r.headers.items()}; dec = _decompress_bytes(r.read(), rh.get("content-encoding", "")); st = int(getattr(r, "status", r.getcode()))
                return HttpResponse(r.geturl() or url, st, rh, dec, _decode_bytes(dec, r.headers.get_content_charset(), encoding), ms())
        except urllib.error.HTTPError as exc:
            last_st, last_err = int(exc.code), exc
            if last_st not in RETRYABLE_HTTP_CODES or att >= retries:
                raise HttpFetchError(f"HTTP {last_st}: {exc.reason}", http_status=last_st, latency_ms=ms()) from exc
        except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as exc:
            last_err = exc
            if att >= retries:
                raise HttpFetchError(f"Request failed: {exc}", http_status=last_st, latency_ms=ms()) from exc
        time.sleep(backoff * (2**att))
    raise HttpFetchError(f"Request failed: {last_err}", http_status=last_st, latency_ms=ms())
class _FetchTracker:
    def __init__(self, fetcher: Fetcher) -> None:
        self.fetcher, self.latency_ms, self.http_status, self.errors, self.ok = fetcher, 0, None, [], 0
    def request(self, url: str, *, err_prefix: str = "", **kw: Any) -> Any | None:
        try:
            r = self.fetcher(url, **kw); self.latency_ms, self.http_status, self.ok = self.latency_ms + r.latency_ms, r.status_code, self.ok + 1
            return r
        except HttpFetchError as exc:
            self.latency_ms += exc.latency_ms; self.http_status = exc.http_status if exc.http_status is not None else self.http_status; self.errors.append(f"{err_prefix}{exc}")
            return None
    def request_json(self, url: str, *, err_label: str = "Invalid JSON", **kw: Any) -> Any | None:
        if (r := self.request(url, **kw)) is not None:
            try:
                return json.loads(r.text)
            except json.JSONDecodeError as exc:
                self.errors.append(f"{err_label}: {exc}")
        return None
    def request_xml(self, url: str, *, err_label: str = "Invalid XML", use_bytes: bool = False, **kw: Any) -> ET.Element | None:
        if (r := self.request(url, **kw)) is not None:
            try:
                return ET.fromstring(r.raw_bytes if use_bytes else r.text)
            except ET.ParseError as exc:
                self.ok = 0; self.errors.append(f"{err_label}: {exc}")
        return None
    def to_result(self, items: list[Any], *, fetched_count: int | None = None) -> AdapterResult:
        if self.ok == 0 and self.errors:
            return AdapterResult([], self.http_status, self.latency_ms, "; ".join(self.errors[:3]), 0)
        return AdapterResult(items, self.http_status, self.latency_ms, None, len(items) if fetched_count is None else fetched_count)
def _get_nested(data: Any, path: str | list[str] | None) -> Any:
    if path is None or data is None:
        return None
    if isinstance(path, list):
        return next((v for c in path if (v := _get_nested(data, c)) not in (None, "", [])), None)
    if not isinstance(path, str) or not path:
        return None
    if isinstance(data, dict) and path in data:
        return data[path]
    cur = data
    for p in path.split("."):
        cur = (cur.get(p) if isinstance(cur, dict) else (cur[int(p)] if isinstance(cur, list) and p.isdigit() and 0 <= int(p) < len(cur) else None))
        if cur is None:
            return None
    return cur
_JSON_PATHS = ("rows", "list", "records", "items", "results", "articles", "docs", "data.rows", "data.list",
               "data.records", "data.items", "data.results", "data.articles", "result.rows", "result.list",
               "result.records", "result.data", "data")
def _find_json_records(payload: Any, items_path: str | None = None) -> list[dict[str, Any]]:
    if items_path:
        return [r for r in n if isinstance(r, dict)] if isinstance(n := _get_nested(payload, items_path), list) else []
    if isinstance(payload, list):
        return [r for r in payload if isinstance(r, dict)]
    if isinstance(payload, dict):
        for k in _JSON_PATHS:
            if isinstance(v := _get_nested(payload, k), list) and (not v or isinstance(v[0], dict)):
                return [r for r in v if isinstance(r, dict)]
    return []
_fmt_tpl = lambda tpl, rec: _TPL_RE.sub(lambda m: "" if (v := _get_nested(rec, m.group(1))) is None or isinstance(v, (dict, list)) else str(v).strip(), tpl)
def _fmt_org(val: Any) -> str:
    ex = lambda e: clean_text((e.get("name") or e.get("fullname") or e.get("title") or "") if isinstance(e, dict) else (e or ""))
    if isinstance(val, list):
        ns = [n for e in val if (n := ex(e))]
        return (", ".join(ns[:3]) + " et al.") if len(ns) > 3 else ", ".join(ns)
    return ex(val)
def _split_orgs(raw: Any, *, min_len: int = 1) -> list[str]:
    if isinstance(raw, list):
        return dedupe_str_list([str(x.get("name") or "") if isinstance(x, dict) else str(x) for x in raw])
    if isinstance(raw, str) and raw.strip():
        return dedupe_str_list([p for s in _ORG_RE.split(strip_html(raw)) if len(p := clean_text(s)) >= min_len and p.upper() != "N/A"])
    return []
_item = lambda src, ttl, u, **kw: RawItem(src.id, src.name, src.track, ttl, u, level=kw.pop("level", "") or src.level, **kw)
_DEF_FMAP = {k: v.split("|") for k, v in (("title", "title|name|cnName|C_C_NAME|docTitle|subject"), ("url", "url|link|href|html_url|docPubUrl|detailUrl"),
    ("summary", "summary|description|abstract|digest|content|intro"),
    ("published_at", "published_at|publishedAt|publishTime|publishDate|pubDate|createTime|created_at|updated_at|date|releaseDate|issueDate"),
    ("std_code", "std_code|stdCode|C_STD_CODE|code"), ("plan_code", "plan_code|planCode|C_PLAN_CODE"),
    ("status", "status|statusName|STATE|STATUS_NAME"), ("org", "org|organization|department|author|authors|source|CD_NAME"),
    ("drafting_orgs", "drafting_orgs|draftUnitName|DRAFT_UNIT"), ("tags", "tags|keywords|category|ai_keywords"),
    ("attachments", "attachments|files"),
)}
def _map_json_record(rec: dict[str, Any], src: SourceConfig, params: dict[str, Any]) -> Any | None:
    fmap = dict(params.get("field_map") or {}); gf = lambda k: _get_nested(rec, fmap.get(k, _DEF_FMAP.get(k, [k])))
    if not (title := clean_text(gf("title"))):
        return None
    ctx = {**rec, **({"id": mid} if fmap.get("id") and (mid := _get_nested(rec, fmap["id"])) is not None else {})}; ut = fmap.get("url_template") or params.get("url_template")
    ustr = str(ru).strip() if (ru := gf("url")) else (_fmt_tpl(str(ut), ctx) if ut else ""); base = str(params.get("base_url") or src.homepage or src.url)
    if not (furl := safe_url(urllib.parse.urljoin(base, ustr) if ustr else "")):
        return None
    tr = gf("tags"); tags = (dedupe_str_list([str(t.get("name") or t.get("label") or t.get("term") or "") if isinstance(t, dict) else str(t) for t in tr])
            if isinstance(tr, list) else (dedupe_str_list(_TSPLIT_RE.split(tr)) if isinstance(tr, str) and tr.strip() else []))
    atts = [{"label": clean_text(a.get("label") or a.get("name") or a.get("title") or "附件"), "url": au}
            for a in (gf("attachments") if isinstance(gf("attachments"), list) else [])
            if isinstance(a, dict) and (au := safe_url(urllib.parse.urljoin(base, str(a.get("url") or a.get("href") or ""))))]
    if (pt := fmap.get("pdf_url_template") or params.get("pdf_url_template")) and (pu := safe_url(_fmt_tpl(str(pt), ctx))):
        atts.append({"label": str(params.get("pdf_label") or "PDF 原文"), "url": pu})
    sv = gf("summary")
    return _item(src, title, furl, level=clean_text(gf("level")) or str(params.get("default_level") or "") or src.level,
                 summary=clean_text(sv, max_len=400), published_at=parse_date(gf("published_at")) or parse_date(furl),
                 std_code=normalize_code(gf("std_code")), plan_code=normalize_code(gf("plan_code")),
                 status=normalize_status(gf("status")) or str(params.get("default_status") or ""),
                 org=_fmt_org(gf("org")) or str(params.get("default_org") or ""), drafting_orgs=_split_orgs(gf("drafting_orgs")),
                 attachments=dedupe_attachments(atts), tags=tags, raw_payload=rec, extra_text=clean_text(sv))
_ltag = lambda tag: tag.split("}", 1)[1].lower() if "}" in tag else tag.lower(); _xkids = lambda el, *ns: [c for c in el if _ltag(c.tag) in ns]
_xtxt = lambda el, *ns: next((t for c in el if _ltag(c.tag) in ns and (t := "".join(c.itertext()).strip())), "")
def parse_samr_detail_html(html_text: str, detail_url: str) -> dict[str, Any]:
    sd: dict[str, Any] = {}
    if m := _SAMR_INIT_RE.search(html_text):
        with contextlib.suppress(json.JSONDecodeError):
            sd = json.loads(m.group(1))
    du = sd.get("draftUnitName") or sd.get("draftUnit") or (strip_html(tm.group(1)) if (tm := _SAMR_UNIT_RE.search(html_text)) else "")
    dr = sd.get("drafterName") or (strip_html(tm.group(1)) if (tm := _SAMR_STAFF_RE.search(html_text)) else "")
    has_f = (im := _SAMR_ID_RE.search(detail_url)) and "std.samr.gov.cn/gb/" in detail_url and any(k in html_text for k in ("downFile", "征求意见稿", "编制说明"))
    atts = [{"label": lb, "url": f"{_SAMR}/gb/search/downFile?id={im.group(1)}&docType={dt}"}
            for lb, dt in (("征求意见稿/标准草案", "draft"), ("编制说明", "explanation"))] if has_f and im else []
    return {"drafting_orgs": _split_orgs(du), "main_drafters": clean_text(dr), "attachments": dedupe_attachments(atts), "script_data": sd}
def _samr_url_and_level(rec: dict[str, Any], tid: Any, params: dict[str, Any], def_lvl: str) -> tuple[str, str]:
    rid = str(rec.get("id") or rec.get("ID") or rec.get("C_ID") or "").strip()
    tbl, ts = str(rec.get("TABLE_NAME") or rec.get("tableName") or "").upper(), (str(tid) if tid is not None else "")
    tpls = params.get("detail_url_templates") if isinstance(params.get("detail_url_templates"), dict) else {}
    if not rid:
        u = safe_url(str(rec.get("url") or rec.get("detailUrl") or ""))
    elif hit := next((tpls[k] for k in (ts, tbl, tbl.lower()) if k in tpls), params.get("detail_url_template")):
        u = safe_url(str(hit).format(id=rid))
    else:
        sub = ("hb/search/stdHBDetailed" if (ts == "3" or "HB" in tbl or "HANG" in tbl)
               else "db/search/stdDBDetailed" if (ts == "4" or "DB" in tbl) else "gb/search/gbDetailed")
        u = f"{_SAMR}/{sub}?id={rid}"
    sc = normalize_code(rec.get("C_STD_CODE") or rec.get("stdCode"))
    lvl = ("国标" if sc.startswith("GB") else "团标" if sc.startswith("T/") else "地标" if (sc.startswith("DB") or "DB" in tbl or ts == "4")
           else "行标" if ("HB" in tbl or "HANG" in tbl or ts == "3")
           else "国标" if ("GB" in tbl or ts in ("1", "2", "5")) else (def_lvl or "国标"))
    return u, lvl
def _parse_samr_iso_cards(html_text: str, src: SourceConfig, params: dict[str, Any], qkw: str) -> list[Any]:
    marker = str(params.get("card_split_marker") or '<div class="panel panel-default post"'); dtpl = str(params.get("detail_url_template") or f"{_SAMR}/gj/search/gjDetailed?id={{pid}}")
    dlvl, dorg, out = str(params.get("default_level") or src.level or "国际"), str(params.get("default_org") or src.name), []
    for card in html_text.split(marker)[1:]:
        if not (lm := _ISO_LINK_RE.search(card)) or not (durl := safe_url(dtpl.format(pid=lm.group(1).strip(), id=lm.group(1).strip()))):
            continue
        pid, sc = lm.group(1).strip(), normalize_code(strip_html(lm.group(2))); st = normalize_status(strip_html(sm.group(1))) if (sm := _ISO_ST_RE.search(card)) else ""
        plain = _ISO_SP_RE.sub(" ", html.unescape(_TAG_RE.sub(" ", _ISO_BR_RE.sub("\n", card)))); en = clean_text(m.group(1).split("\n")[0]) if (m := _ISO_EN_RE.search(plain)) else ""
        cn = clean_text(m.group(1).split("\n")[0]) if (m := _ISO_CN_RE.search(plain)) else ""
        for lb in ("国际组织机构", "发布于", "标准英文名称", "标准中文名称", "ICS分类", "CCS分类"):
            en, cn = (en.split(lb, 1)[0].strip() if lb in en else en), (cn.split(lb, 1)[0].strip() if lb in cn else cn)
        org = (clean_text(m.group(1).split("\n")[0]).split("发布于", 1)[0].strip() if (m := _ISO_ORG_RE.search(plain)) else "") or dorg
        if title := (f"{cn} ({en})" if (cn and en and cn.lower() != en.lower()) else (cn or en or sc)):
            sp = list(filter(None, (f"标准号：{sc}" if sc else "", en if (en and en != title) else "", f"国际组织：{org}" if org else "")))
            pub = parse_date(m.group(1)) if (m := _ISO_PUB_RE.search(plain)) else None
            out.append(_item(src, title, durl, level=dlvl, summary=" | ".join(sp), published_at=pub, std_code=sc, status=st or "现行",
                             org=org, tags=dedupe_str_list([qkw, dlvl, org]),
                             raw_payload={"pid": pid, "std_code": sc, "en_name": en, "cn_name": cn}, extra_text=f"{qkw} {en} {cn} {org}"))
    return out
def _iter_paged(mp: int, ps: int, ipath: str | None, req_fn: Callable[[int], Any]) -> Any:
    for pg in range(1, mp + 1):
        if (pl := req_fn(pg)) is None or not (rows := _find_json_records(pl, ipath)):
            break
        yield from rows
        if len(rows) < ps or (isinstance(pl, dict) and isinstance(pl.get("total"), int) and pg * ps >= pl["total"]):
            break
@register_adapter("samr_gb_api")
def fetch_samr_gb_api(source: SourceConfig, fetcher: Fetcher = http_fetch, enrich_details: bool = False) -> AdapterResult:
    p = source.params; mode, method = str(p.get("mode") or "advanced_search").strip().lower(), str(p.get("method") or "GET").upper()
    hdrs, to = dict(p.get("headers") or {}), int(p.get("timeout", 20))
    dlvl, dorg = str(p.get("default_level") or source.level or "国标"), str(p.get("default_org") or source.name); tr, items = _FetchTracker(fetcher), []
    if mode == "suggestion_plan":
        st, stxt, ps, mp = str(p.get("state", "0")), str(p.get("search_text") or ""), int(p.get("page_size", 100)), int(p.get("max_pages", 6))
        hdrs.setdefault("Referer", f"{_SAMR}/gb/gbSuggestionPlan?state={st}"); hdrs.setdefault("Accept", "application/json, text/javascript, */*; q=0.01"); seen: set[str] = set()
        req = lambda pg: tr.request_json(source.url, method="GET", headers=hdrs, timeout=to, params={"searchText": stxt, "state": st, "pageNumber": pg, "pageSize": ps})
        for row in _iter_paged(mp, ps, p.get("items_path"), req):
            if not (ttl := clean_text(row.get("C_C_NAME") or row.get("TITLE") or row.get("title"))):
                continue
            rid = (str(row.get("id") or row.get("DETAIL_ID") or row.get("PLAN_CODE") or "").strip() or hashlib.sha1(ttl.encode("utf-8")).hexdigest()[:12])
            if (u := f"{_SAMR}/gb/gbSuggestionPlan?{urllib.parse.urlencode({'state': st, 'id': rid})}") in seen:
                continue
            seen.add(u); rc, nat = clean_text(row.get("PLAN_CODE") or row.get("PROJECT_ID") or ""), clean_text(row.get("STD_NATURE") or "")
            ed, nc = parse_date(row.get("END_DATE")), normalize_code(rc); pc = nc if (nc and _MIIT_PLAN_RE.match(nc)) else ""
            bits = list(filter(None, ("国标委拟立项公示", f"{nat}国标" if nat else "", f"截止 {ed}" if ed else "", f"申报号：{rc}" if rc else "")))
            items.append(_item(source, ttl, u, level=dlvl, summary="｜".join(bits), published_at=parse_date(row.get("PUBLICITY_START_DATE") or row.get("PUBLISH_DATE")),
                               plan_code=pc, status="拟立项", org=dorg, tags=dedupe_str_list(["拟立项公示", f"{nat}国标" if nat else ""]),
                               raw_payload={**row, **({"proposal_code": rc} if rc and not pc else {})}))
        return tr.to_result(items)
    if mode == "iso_search":
        hdrs.setdefault("Referer", source.homepage or f"{_SAMR}/search/iso"); seen = set()
        for q in ([str(x).strip() for x in (p.get("queries") or [""]) if str(x).strip()] or [""]):
            qp = {"tid": p.get("tid", ""), "q": q, "pageNumber": 1, "pageSize": int(p.get("page_size", 50))}
            if resp := tr.request(source.url, method="GET", params=qp, headers=hdrs, timeout=to):
                items.extend(it for it in _parse_samr_iso_cards(resp.text, source, p, q) if not (it.url in seen or seen.add(it.url)))  # type: ignore[func-returns-value]
        return tr.to_result(items)
    hdrs.setdefault("Referer", f"{_SAMR}/gb/search/gbAdvancedSearch"); hdrs.setdefault("Accept", "application/json, text/javascript, */*; q=0.01")
    ps, mp = int(p.get("page_size", 50)), int(p.get("max_pages", 2)); qf = str(p.get("query_field") or p.get("query_param_name") or "std_p8")
    pg_p, sz_p = str(p.get("page_param") or "pageNumber"), str(p.get("size_param") or "pageSize"); dlp = str(p.get("download_url_prefix") or f"{_SAMR}/dcpspTools/gbPlan/download?path=")
    bqp = {**({"tid": p["tid"]} if "tid" in p else {}), **dict(p.get("query_params") or {})}
    if isinstance(p.get("queries"), list) and p["queries"]:
        specs = [{**bqp, **q} if isinstance(q, dict) else {**bqp, qf: str(q).strip()} for q in p["queries"] if isinstance(q, dict) or str(q).strip()]
    else:
        tids = p["tids"] if p.get("tids") is not None else [bqp.get("tid")]; kws = p["keywords"] if p.get("keywords") is not None else [p.get("q") or p.get("keyword") or bqp.get(qf)]
        specs = [{**bqp, **({"tid": t} if t is not None else {}), **({qf: k} if k is not None else {})} for t in tids for k in kws]
    seen_k: set[str] = set()
    for sp in (specs or [bqp]):
        tid, qkw = sp.get("tid"), str(sp.get(qf) or sp.get("q") or sp.get("keyword") or "").strip()
        def _req_adv(pg: int, _sp: dict[str, Any] = sp) -> Any:
            qp = {sz_p: ps, **_sp, pg_p: pg}
            if method == "POST":
                ph = {"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", **hdrs}
                return tr.request_json(source.url, method="POST", headers=ph, body=urllib.parse.urlencode(qp).encode("utf-8"), timeout=to)
            return tr.request_json(source.url, method="GET", params=qp, headers=hdrs, timeout=to)
        for rec in _iter_paged(mp, ps, p.get("items_path"), _req_adv):
            ttl = clean_text(rec.get("C_C_NAME") or rec.get("cnName") or rec.get("C_PLAN_NAME") or rec.get("planName") or rec.get("title"))
            if not ttl:
                continue
            rid = str(rec.get("id") or rec.get("ID") or rec.get("C_ID") or "").strip(); sc = normalize_code(rec.get("C_STD_CODE") or rec.get("stdCode") or rec.get("STD_CODE"))
            pc = normalize_code(rec.get("C_PLAN_CODE") or rec.get("planCode") or rec.get("PLAN_CODE"))
            dk, (durl, lvl) = (rid or sc or pc or ttl), _samr_url_and_level(rec, tid, p, dlvl)
            if dk in seen_k or not durl:
                continue
            seen_k.add(dk); rst = rec.get("STATUS_NAME") or rec.get("STATE") or rec.get("STATE2") or rec.get("STATUS") or rec.get("PROJECT_STATE") or rec.get("status")
            st = normalize_status(rst) or str(p.get("default_status") or ("拟立项" if str(tid) == "5" else ""))
            org = clean_text(rec.get("CD_NAME") or rec.get("TC_NAME") or rec.get("TA_CODE") or rec.get("C_CHARGE_DEPT")
                             or rec.get("CHARGE_DEPT") or rec.get("PROVINCE") or rec.get("ORG_NAME")) or dorg
            pub = next((d for k in ("ISSUE_DATE", "SEND_DATE", "ACT_DATE", "PUBLISH_DATE", "SYS_INPUTIME", "CREATE_TIME") if (d := parse_date(rec.get(k)))), None)
            atts = [{"label": lb, "url": u} for fk, lb in (("BUZ_RFCFILE_PATH", "征求意见稿 (PDF)"), ("BUZ_COIFILE_PATH", "编制说明 (PDF)"))
                    if (fp := str(rec.get(fk) or "").strip()) and (u := safe_url(dlp + urllib.parse.quote(fp, safe="")))]
            id_d, ad_d = parse_date(rec.get("ISSUE_DATE")), parse_date(rec.get("ACT_DATE"))
            sb = list(filter(None, (clean_text(rec["C_E_NAME"]) if rec.get("C_E_NAME") else "", f"归口：{clean_text(rec['TA_CODE'])}" if rec.get("TA_CODE") else "",
                                    f"发布日期：{id_d}" if id_d else "", f"实施日期：{ad_d}" if ad_d else "",
                                    f"起草人：{clean_text(rec['DRAFT_STAFF'])}" if rec.get("DRAFT_STAFF") else "")))
            dorgs = _split_orgs(rec.get("DRAFT_UNIT") or rec.get("draftUnitName") or rec.get("C_DRAFT_UNIT"))
            items.append(_item(source, ttl, durl, level=lvl, summary=" | ".join(sb), published_at=pub, std_code=sc, plan_code=pc,
                               status=st, org=org, drafting_orgs=dorgs, attachments=dedupe_attachments(atts),
                               tags=dedupe_str_list(list(filter(None, (qkw, lvl, str(rec.get("TA_CODE") or "").strip())))),
                               raw_payload=rec, extra_text=f"{qkw} {rec.get('C_E_NAME') or ''} {org} {rec.get('DRAFT_UNIT') or ''}"))
    if tr.ok > 0 and (enrich_details or bool(p.get("enrich_details", False))):
        enr, cap = 0, int(p.get("max_enrich", 20))
        for it in items:
            if enr >= cap:
                break
            if "std.samr.gov.cn/" in it.url and not (it.drafting_orgs and it.attachments):
                with contextlib.suppress(HttpFetchError):
                    dr = fetcher(it.url, method="GET", headers={"Referer": f"{_SAMR}/"}, timeout=to); tr.latency_ms += dr.latency_ms; det = parse_samr_detail_html(dr.text, it.url)
                    if det["drafting_orgs"]:
                        it.drafting_orgs = dedupe_str_list(it.drafting_orgs + det["drafting_orgs"])
                    if det["attachments"]:
                        it.attachments = dedupe_attachments(it.attachments + det["attachments"])
                    if det["main_drafters"] and "起草人" not in it.summary:
                        sfx = f"主要起草人：{det['main_drafters']}"; it.summary = f"{it.summary} | {sfx}" if it.summary else sfx
                    enr += 1
    return tr.to_result(items)
_KP, _KG = "/kjsStandproject/front", "/kjsGbStandproject"
_MIIT_BASE = {"bpgs": ("正在审批", "报批公示", "3"), "lxgs": ("拟立项", "立项公示", "2"), "bzlx": ("立项", "计划下达", "1"), "bzfb": ("已发布", "批准发布", "4"), "bzfs": ("已发布", "批准发布", "4")}
def _miit_desc(nt: str, mode: str) -> tuple[str, str, str, str, str]:
    ntl, ig = nt.lower(), nt.lower().startswith(("qgb_", "tgb_"))
    if nt == "QGB_ZQYJ":
        return ("征求意见", "强标草案征求意见", "国标", "/ShowMoreViewGb/2", "gb")
    if nt in ("HB_FSGS", "QGB_FSGS", "TGB_FSGS"):
        return ("正在审查", "复审公示", "国标" if ig else "行标", f"/ShowMoreView{'Gb' if ig else ''}/4", "gb" if ig else "hb")
    sfx = ntl.split("_", 1)[1] if ntl.startswith(("qgb_", "tgb_", "hb_")) else ntl
    if b := _MIIT_BASE.get(sfx):
        return (b[0], f"{'国标' if ig else ''}{b[1]}", "国标" if ig else "行标", f"/ShowMoreView{'Gb' if ig else ''}/{b[2]}", "gb" if ig else "hb")
    return (("立项", "计划下达", "行标", "/ShowMoreView/1", "hb") if mode == "plans" else ("已发布", "批准发布", "行标", "/ShowMoreView/4", "hb") if mode == "published"
            else ("", "标准动态", "行标", "/ShowMoreView/3", "hb"))
def _miit_recs(payload: Any) -> tuple[list[dict[str, Any]], int | None]:
    d = payload.get("data") if isinstance(payload, dict) else None
    if isinstance(d, list):
        rs = [r for r in d if isinstance(r, dict)]
        return rs, len(rs)
    if isinstance(d, dict):
        tot = int(d["total"]) if isinstance(d.get("total"), int) else None
        return next(([r for r in v if isinstance(r, dict)] for k in ("objects", "records", "list", "rows") if isinstance(v := d.get(k), list)), []), tot
    return [], None
@register_adapter("std_miit_api")
def fetch_std_miit_api(source: SourceConfig, fetcher: Fetcher = http_fetch, enrich_details: bool = False) -> AdapterResult:
    del enrich_details; p = source.params; mode, to = str(p.get("mode") or "publicity").strip().lower(), int(p.get("timeout", 25))
    max_b = int(p.get("max_batches", 20 if mode == "publicity" else (6 if mode == "plans" else 8)))
    ps, mp = int(p.get("page_size", 500 if mode != "published" else 1000)), int(p.get("max_pages", 4)); delay = float(p.get("batch_delay", 0.15 if fetcher is http_fetch else 0.0))
    dlvl, dorg = str(p.get("default_level") or source.level or "行标"), str(p.get("default_org") or "工业和信息化部")
    nt_map = {"publicity": "xmgs", "plans": "bzlx,qgb_bzlx,tgb_bzlx", "published": "bzfb,bzfs,qgb_bzfb,tgb_bzfb"}; ub = urllib.parse.urlsplit(source.url)
    base = f"{ub.scheme}://{ub.netloc}" if ub.netloc else "https://std.miit.gov.cn"; chdr = {"Accept": "application/json, text/plain, */*", "Referer": f"{base}/", "Origin": base,
            **({str(k): str(v) for k, v in p["headers"].items()} if isinstance(p.get("headers"), dict) else {})}
    tr = _FetchTracker(fetcher); pjson = lambda pt, obj: tr.request_json(f"{base}{pt}", method="POST", timeout=to, headers={**chdr, "Content-Type": "application/json;charset=UTF-8"},
                                            body=json.dumps(obj, ensure_ascii=False).encode("utf-8"))
    pform = lambda pt, frm: tr.request_json(f"{base}{pt}", method="POST", timeout=to, headers={**chdr, "Content-Type": "application/x-www-form-urlencoded;charset=utf-8"},
                                            body=urllib.parse.urlencode({k: v for k, v in frm.items() if v is not None}).encode("utf-8"))
    lp = pjson(str(p.get("notice_list_path") or f"{_KP}/project/notice/queryNoticeByPage"),
               {"noticeType": str(p.get("notice_type") or nt_map.get(mode, "xmgs")), "pageNo": 1, "pageSize": max_b})
    if not lp or lp.get("code") not in (0, "0", None):
        err = (lp.get("msg") if isinstance(lp, dict) else None) or ("; ".join(tr.errors[:3]) if tr.errors else "Failed to query MIIT notices")
        return AdapterResult([], tr.http_status, tr.latency_ms, err, 0)
    batches, _ = _miit_recs(lp); seen_b = {(str(b.get("noticeId") or "").strip(), str(b.get("noticeType") or "").strip()) for b in batches}
    gb_nts, gb_max = (p.get("gb_notice_types") or []), int(p.get("gb_max_batches", 8))
    if isinstance(gb_nts, list) and gb_nts:
        gb_pt = str(p.get("gb_notice_list_path") or f"{_KG}/gb/front/project/notice/queryNoticeByPage")
        for gnt in (str(g or "").strip() for g in gb_nts if str(g or "").strip()):
            if delay > 0:
                time.sleep(delay)
            if (gp := pjson(gb_pt, {"noticeType": gnt, "pageNo": 1, "pageSize": gb_max})) and gp.get("code") in (0, "0", None):
                for gr in _miit_recs(gp)[0][:gb_max]:
                    gid, gt = str(gr.get("noticeId") or "").strip(), str(gr.get("noticeType") or gnt).strip()
                    if gid and (gid, gt) not in seen_b:
                        seen_b.add((gid, gt)); batches.append(gr if gr.get("noticeType") else {**gr, "noticeType": gt})
    items, seen_u = [], set()
    for idx, b in enumerate(batches[: max_b + (gb_max * len(gb_nts) if isinstance(gb_nts, list) else 0)]):
        nid, nt = str(b.get("noticeId") or "").strip(), str(b.get("noticeType") or "").strip()
        if not (nid and nt):
            continue
        if idx > 0 and delay > 0:
            time.sleep(delay)
        ntl, bttl = nt.lower(), clean_text(b.get("title") or b.get("titleJ") or "")
        pub, end_d = (parse_date(b.get("displayTime")) or parse_date(b.get("createTime"))), parse_date(b.get("endTime")); st, slbl, lvl, vp, vt = _miit_desc(nt, mode)
        if ntl in ("bpgs", "tgb_bpgs", "qgb_bpgs"):
            dp = f"{_KP if ntl == 'bpgs' else _KG + '/front'}/zxd/gsBatch/queryGsProjectInfoByPage"
            bf: dict[str, Any] = {"noticeId": nid, "noticeid": nid, "modelType": "bpgs" if ntl == "bpgs" else nt, "searchType": 1, "keyword": ""}
        elif ntl in ("lxgs", "tgb_lxgs", "qgb_lxgs"):
            dp = f"{_KP if ntl == 'lxgs' else _KG + '/gb/front'}/gsyj/KjsLxgsyjProject/queryGsProjectInfoByPage"
            bf = {"noticeId": nid, "modelType": "lxgs" if ntl == "lxgs" else nt, "searchType": 1, "keyWord": ""}
        elif nt in ("HB_FSGS", "QGB_FSGS", "TGB_FSGS", "QGB_ZQYJ", "HB_BZFB", "QGB_BZFB", "TGB_BZFB"):
            dp, bf = "/commGs/notice/project/findProjectByPage", {"niId": nid}
        elif ntl in ("bzlx", "tgb_bzlx", "qgb_bzlx"):
            ih = ntl == "bzlx"; ip = f"{_KP if ih else _KG + '/gb/front'}/gsyj/KjsLxgsyjProject/queryNoticeInfo"
            inf = (pform(ip, {"noticeId": nid, "noticeType": nt}) or {}).get("data")
            if not (ann := str((inf.get("announcementnumber") or inf.get("announcementNumber") or "") if isinstance(inf, dict) else "").strip()):
                continue
            dp = f"{_KP}/project/projectRevision/queryGsBaoPiInfoByPage" if ih else f"{_KG}/gb/lxProjectInfo/queryPlanGsInfoByPage"
            bf = {"noticeId": nid, "noticeid": nid, "modelType": "bzlx" if ih else nt, "announcementNumber": ann, "searchType": 1, "keyword": ""}
        elif ntl in ("bzfb", "bzfs"):
            dp, bf = f"{_KP}/project/projectReview/queryGsReviewInfoByPage", {"noticeId": nid, "modelType": "fsjlgb", "searchType": 1, "keyword": ""}
        elif ntl in ("tgb_bzfb", "qgb_bzfb"):
            dp, bf = f"{_KG}/front/zxd/gsBatch/queryGgProjectInfoByPage", {"noticeid": nid, "modelType": "fsjlgb", "searchType": 1, "keyword": ""}
        else:
            continue
        brecs: list[dict[str, Any]] = []
        for pno in range(1, mp + 1):
            pr = pform(dp, {**bf, "pageNo": pno, "pageSize": ps})
            if not pr or pr.get("code") not in (0, "0", None) or not (rs := _miit_recs(pr))[0]:
                break
            brecs.extend(rs[0])
            if len(rs[0]) < ps or (rs[1] is not None and len(brecs) >= rs[1]):
                break
        for rec in brecs:
            ttl = clean_text(rec.get("piStandardname") or rec.get("piProjectname") or rec.get("fsiName")
                             or rec.get("bpiBzm") or rec.get("standardName") or rec.get("projectName"))
            if not ttl:
                continue
            sc = normalize_code(rec.get("standardNum") or rec.get("bpiBzh") or rec.get("piBzh") or "")
            rp = clean_text(rec.get("bpiJhno") or rec.get("piProjectcode") or rec.get("projectCode") or ""); np = normalize_code(rp)
            pc = np if (np and _MIIT_PLAN_RE.match(np)) else ""; subc = "" if pc else rp; ik = sc or pc or subc or hashlib.sha1(ttl.encode("utf-8")).hexdigest()[:12]
            if (u := f"{base.rstrip('/')}/#{vp}?{urllib.parse.urlencode({'noticeType': nt, 't': vt, 'noticeId': nid, 'code': ik})}") in seen_u:
                continue
            seen_u.add(u); tc = clean_text(rec.get("piTechnicalfocus") or rec.get("fsiUnitname") or rec.get("piGkdw") or rec.get("tcName") or "")
            dorgs = _split_orgs(rec.get("piDraftingunit") or rec.get("fsiCyunit") or rec.get("bpiQcdw"), min_len=2)
            ind, per = clean_text(rec.get("industryName") or rec.get("piHyname") or rec.get("fsiHy") or ""), clean_text(rec.get("piPeriod") or "")
            hd = f"工信部{slbl}" + (f"（截止 {end_d}）" if (mode == "publicity" and end_d) else (f"（{bttl}）" if (mode != "publicity" and bttl) else ""))
            sp = list(filter(None, (hd, f"行业：{ind}" if ind else "", f"归口：{tc}" if tc else "",
                                    f"周期：{per}个月" if (per.isdigit() and int(per) <= 120) else "", f"起草单位：{len(dorgs)}家" if dorgs else "")))
            meta = {"notice_id": nid, "notice_type": nt, "batch_title": bttl, "end_date": end_d, "industry": ind, "period": per, **({"submission_code": subc} if subc else {})}
            items.append(_item(source, ttl, u, level=lvl or dlvl, summary="｜".join(sp), published_at=pub, std_code=sc, plan_code=pc,
                               status=st, org=tc or dorg, drafting_orgs=dorgs, tags=dedupe_str_list([slbl, ind]), raw_payload=meta, extra_text=tc))
    return tr.to_result(items)
@register_adapter("arxiv_api")
def fetch_arxiv_api(source: SourceConfig, fetcher: Fetcher = http_fetch, enrich_details: bool = False) -> AdapterResult:
    del enrich_details; p, tr = source.params, _FetchTracker(fetcher)
    qp = {**{k: p[k] for k in ("search_query", "id_list", "start", "max_results", "sortBy", "sortOrder") if k in p}, **dict(p.get("query_params") or {})}
    root = tr.request_xml(source.url, err_label="Invalid arXiv XML", method="GET", params=qp or None, headers=dict(p.get("headers") or {}), timeout=int(p.get("timeout", 25)))
    if root is None:
        return tr.to_result([])
    dst, dlvl, items = str(p.get("default_status") or "预印本"), str(p.get("default_level") or source.level or "论文"), []
    for e in _xkids(root, "entry"):
        if not (ttl := clean_text(_xtxt(e, "title"))):
            continue
        eid, absu, pdfu = _xtxt(e, "id"), "", ""
        for lk in _xkids(e, "link"):
            h = (lk.attrib.get("href") or "").strip()
            if (lk.attrib.get("title") or "").lower() == "pdf" or (lk.attrib.get("type") or "").lower() == "application/pdf":
                pdfu = h
            elif (lk.attrib.get("rel") or "").lower() == "alternate" or not absu:
                absu = h
        if not (furl := safe_url((absu or eid).replace("http://arxiv.org/", "https://arxiv.org/"))):
            continue
        fsum, auths = clean_text(_xtxt(e, "summary")), [n for a in _xkids(e, "author") if (n := clean_text(_xtxt(a, "name")))]
        tags = [t for c in _xkids(e, "category", "primary_category") if (t := (c.attrib.get("term") or "").strip())]
        if im := _ARXIV_ID_RE.search(furl):
            tags.append(f"arXiv:{im.group(1)}")
        cu = safe_url(pdfu.replace("http://arxiv.org/", "https://arxiv.org/")) if pdfu else ""
        items.append(_item(source, ttl, furl, level=dlvl, summary=clean_text(fsum, max_len=400), published_at=parse_date(_xtxt(e, "published", "updated")), status=dst,
                           org=_fmt_org(auths) or str(p.get("default_org") or source.name),
                           attachments=[{"label": "arXiv PDF 原文", "url": cu}] if cu else [], tags=dedupe_str_list(tags),
                           raw_payload={"id": eid, "authors": auths, "categories": tags}, extra_text=fsum))
    return tr.to_result(items)
def parse_feed_xml(xml_text: str | ET.Element, source: SourceConfig, params: dict[str, Any]) -> list[Any]:
    root = ET.fromstring(xml_text) if isinstance(xml_text, str) else xml_text; cap = int(params.get("max_items", 50))
    dst, dlvl, items = str(params.get("default_status") or ""), str(params.get("default_level") or source.level), []; mk = lambda ttl, u, rsum, pub, org, atts, tags, fk: _item(
        source, ttl, u, level=dlvl, summary=clean_text(rsum, max_len=400), published_at=parse_date(pub), status=dst, org=org,
        attachments=dedupe_attachments(atts), tags=dedupe_str_list(tags), raw_payload={"feed": fk}, extra_text=clean_text(rsum))
    if _ltag(root.tag) == "feed":
        fttl = clean_text(_xtxt(root, "title"))
        for e in _xkids(root, "entry")[:cap]:
            lu, atts = "", []
            for lk in _xkids(e, "link"):
                h, rel = (lk.attrib.get("href") or "").strip(), (lk.attrib.get("rel") or "alternate").lower()
                if h and rel == "enclosure" and (au := safe_url(urllib.parse.urljoin(source.url, h))):
                    atts.append({"label": lk.attrib.get("title") or "附件", "url": au})
                elif h and (rel == "alternate" or not lu):
                    lu = h
            if (ttl := clean_text(_xtxt(e, "title"))) and (fu := safe_url(urllib.parse.urljoin(source.url, lu or _xtxt(e, "id")))):
                au_el = _xkids(e, "author"); org = (clean_text(_xtxt(au_el[0], "name")) if au_el else "") or str(params.get("default_org") or fttl or source.name)
                tags = [(c.attrib.get("label") or c.attrib.get("term") or "".join(c.itertext())).strip() for c in _xkids(e, "category")]
                items.append(mk(ttl, fu, _xtxt(e, "summary", "content"), _xtxt(e, "published", "updated", "date"), org, atts, tags, "atom"))
        return items
    ch = (_xkids(root, "channel") or [root])[0]; cttl = clean_text(_xtxt(ch, "title"))
    for e in (_xkids(ch, "item") or _xkids(root, "item"))[:cap]:
        if (ttl := clean_text(_xtxt(e, "title"))) and (fu := safe_url(urllib.parse.urljoin(source.url, _xtxt(e, "link", "guid")))):
            org = clean_text(_xtxt(e, "creator", "author")) or str(params.get("default_org") or cttl or source.name)
            atts = [{"label": "附件", "url": u} for enc in _xkids(e, "enclosure") if (u := safe_url(urllib.parse.urljoin(source.url, (enc.attrib.get("url") or "").strip())))]
            tags = ["".join(c.itertext()).strip() for c in _xkids(e, "category")]
            items.append(mk(ttl, fu, _xtxt(e, "description", "encoded", "summary"), _xtxt(e, "pubdate", "date", "updated"), org, atts, tags, "rss"))
    return items
@register_adapter("atom_rss")
def fetch_atom_rss(source: SourceConfig, fetcher: Fetcher = http_fetch, enrich_details: bool = False) -> AdapterResult:
    del enrich_details; p, tr = source.params, _FetchTracker(fetcher); root = tr.request_xml(source.url, err_label="Invalid RSS/Atom XML", method="GET", params=p.get("query_params"),
                          headers=dict(p.get("headers") or {}), timeout=int(p.get("timeout", 20)))
    return tr.to_result(parse_feed_xml(root, source, p) if root is not None else [])
@register_adapter("github_releases")
def fetch_github_releases(source: SourceConfig, fetcher: Fetcher = http_fetch, enrich_details: bool = False) -> AdapterResult:
    del enrich_details; p = source.params; to, cap, hdrs = int(p.get("timeout", 20)), int(p.get("max_items", 15)), dict(p.get("headers") or {})
    dst, tpfx = str(p.get("default_status") or "版本发布"), str(p.get("title_prefix") or "").strip()
    dlvl, dorg = str(p.get("default_level") or source.level or "开源"), str(p.get("default_org") or "")
    targets = ([(rc, f"https://github.com/{rc}/releases.atom") for r in p["repos"] if (rc := str(r).strip().strip("/"))] if isinstance(p.get("repos"), list) and p["repos"]
               else [(str(p.get("repo") or (m.group(1) if (m := _GH_REPO_RE.search(source.url)) else "")), source.url)])
    pfx_ttl = lambda rt, px, sr: f"{px} {rt}" if (px and px.lower() not in rt.lower() and (not sr or sr.lower() not in rt.lower())) else rt; tr, items = _FetchTracker(fetcher), []
    for repo, turl in targets:
        if (resp := tr.request(turl, err_prefix=f"{repo or turl}: ", method="GET", headers=hdrs, timeout=to)) is None:
            continue
        pfx, srepo, body = tpfx or repo, (repo.split("/")[-1] if repo else tpfx), resp.text.lstrip()
        if body.startswith(("[", "{")):
            try:
                data = json.loads(body)
            except json.JSONDecodeError as exc:
                tr.errors.append(f"Invalid GitHub JSON: {exc}")
                continue
            for rel in (x for x in (data if isinstance(data, list) else [data])[:cap] if isinstance(x, dict)):
                tag = clean_text(rel.get("tag_name"))
                if (rname := clean_text(rel.get("name")) or tag) and (u := safe_url(rel.get("html_url"))):
                    rb = clean_text(rel.get("body")); atts = [{"label": clean_text(a.get("name") or "Release Asset"), "url": au}
                            for a in (rel.get("assets") or []) if isinstance(a, dict) and (au := safe_url(a.get("browser_download_url")))]
                    items.append(_item(source, pfx_ttl(rname, pfx, srepo), u, level=dlvl, summary=clean_text(rb, max_len=360),
                                       published_at=parse_date(rel.get("published_at") or rel.get("created_at")), status=dst,
                                       org=dorg or repo or source.name, attachments=dedupe_attachments(atts[:5]),
                                       tags=dedupe_str_list(list(filter(None, (repo, tpfx, tag)))),
                                       raw_payload={"repo": repo, "tag": tag}, extra_text=rb))
        else:
            try:
                for it in parse_feed_xml(body, source, {"max_items": cap, "default_status": dst}):
                    it.title, it.level, it.status, it.org = pfx_ttl(it.title, pfx, srepo), dlvl, (it.status or dst), (dorg or repo or it.org)
                    it.tags = dedupe_str_list(list(filter(None, (repo, tpfx))) + it.tags); items.append(it)
            except ET.ParseError as exc:
                tr.errors.append(f"Invalid GitHub Atom XML: {exc}")
    return tr.to_result(items)
@register_adapter("json_api")
def fetch_json_api(source: SourceConfig, fetcher: Fetcher = http_fetch, enrich_details: bool = False) -> AdapterResult:
    del enrich_details; p = source.params; method, to, cap = str(p.get("method") or "GET").upper(), int(p.get("timeout", 20)), int(p.get("max_items", 100))
    hdrs = {"Accept": "application/json, text/plain, */*", **dict(p.get("headers") or {})}
    specs = [q for q in p["queries"] if isinstance(q, dict)] if (isinstance(p.get("queries"), list) and p["queries"]) else [{}]; tr, items, seen = _FetchTracker(fetcher), [], set()
    for sp in specs:
        u, m = str(sp.get("url") or source.url), str(sp.get("method") or method).upper()
        qp = {**dict(p.get("query_params") or {}), **(sp["query_params"] if isinstance(sp.get("query_params"), dict) else {})}
        rh, body = {**hdrs, **(sp["headers"] if isinstance(sp.get("headers"), dict) else {})}, None
        if (jb := sp.get("json_body", p.get("json_body"))) is not None:
            body, _ = json.dumps(jb, ensure_ascii=False).encode("utf-8"), rh.setdefault("Content-Type", "application/json; charset=UTF-8")
        elif (fb := sp.get("form_body", p.get("form_body"))) is not None:
            body, _ = urllib.parse.urlencode(fb).encode("utf-8"), rh.setdefault("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8")
        if (pl := tr.request_json(u, method=m, params=qp or None, headers=rh, body=body, timeout=to, encoding=p.get("encoding"))) is None:
            continue
        fm_ov = {"field_map": {**dict(p.get("field_map") or {}), **sp["field_map"]}} if isinstance(sp.get("field_map"), dict) else {}
        mp = {**p, **fm_ov, **({"url_template": sp["url_template"]} if "url_template" in sp else {})}
        for rec in _find_json_records(pl, sp.get("items_path") or p.get("items_path")):
            if (mapped := _map_json_record(rec, source, mp)) and mapped.url not in seen:
                seen.add(mapped.url); items.append(mapped)
                if len(items) >= cap:
                    break
    return tr.to_result(items)
class _HtmlListParser(HTMLParser):
    CONTAINERS, CARDS, SKIP = {"li", "tr", "article", "dd", "p"}, {"div", "section"}, {"script", "style", "noscript"}
    def __init__(self, extra: set[str] | None = None) -> None:
        super().__init__(convert_charrefs=True); self.ctags, self.records, self._skip, self._tbud = (self.CONTAINERS | (extra or set())), [], 0, 0
        self._cstk, self._kstk, self._abuf, self._thints = [], [], [], []; self._in_a, self._href, self._atitle, self._uncont = False, "", "", None
    def _ptxt(self, s: str) -> None:
        for stk in (self._cstk, self._kstk):
            if stk:
                stk[-1][1].append(s)
    def _emit(self, ctx: list[Any], *, card: bool = False, track_u: bool = False) -> str:
        bt = " ".join("".join(ctx[1]).split()); use_b = (not card) or (len(ctx[2]) <= 2 and len(bt) <= 800)
        for href, txt, ta, th in ctx[2]:
            base_t = bt if use_b else txt; rec = [href, txt, ta, f"{base_t} {th}".strip() if th else base_t]; self.records.append(rec)
            if track_u and not use_b:
                self._uncont, self._tbud = rec, 80
        return bt
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self.SKIP or self._skip > 0:
            self._skip += int(t in self.SKIP); return
        am = {k.lower(): (v or "") for k, v in attrs}
        if t == "time" and (dt := am.get("datetime", "").strip()):
            self._ptxt(f" {dt} ")
            if self._in_a:
                self._thints.append(dt)
            elif self._uncont:
                self._uncont[3] += f" {dt} "
        if t in self.ctags:
            self._cstk.append([t, [], []])
        elif t in self.CARDS and not self._cstk:
            self._kstk.append([t, [], []])
        if t == "a":
            self._uncont, self._tbud, href = None, 0, am.get("href", "").strip()
            if href and not href.lower().startswith(("javascript:", "mailto:", "tel:", "#")):
                self._in_a, self._href, self._atitle, self._abuf, self._thints = True, href, am.get("title", "").strip(), [], []
    def handle_data(self, data: str) -> None:
        if self._skip == 0:
            self._ptxt(data)
            if self._in_a:
                self._abuf.append(data)
            elif self._uncont is not None and self._tbud > 0:
                sn = data[: self._tbud]; self._uncont[3] += " " + sn; self._tbud -= len(sn)
    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self.SKIP or self._skip > 0:
            self._skip = max(0, self._skip - int(t in self.SKIP)); return
        if t == "a" and self._in_a:
            txt, ta, th = " ".join("".join(self._abuf).split()), " ".join(self._atitle.split()), " ".join(self._thints)
            if stk := (self._cstk or self._kstk):
                stk[-1][2].append((self._href, txt, ta, th))
            else:
                self.records.append(rec := [self._href, txt, ta, f"{txt} {th}".strip()]); self._uncont, self._tbud = rec, 80
            self._in_a, self._href, self._atitle, self._abuf, self._thints = False, "", "", [], []
        pop = lambda s: s.pop(i) if (i := next((j for j in range(len(s) - 1, -1, -1) if s[j][0] == t), None)) is not None else None
        if t in self.ctags and (ctx := pop(self._cstk)):
            self._emit(ctx)
        elif t in self.CARDS and not self._cstk and (ctx := pop(self._kstk)):
            bt = self._emit(ctx, card=True, track_u=True)
            if self._kstk:
                self._kstk[-1][1].append(" " + bt[:400])
    def flush(self) -> None:
        while self._cstk:
            self._emit(self._cstk.pop())
        while self._kstk:
            self._emit(self._kstk.pop(), card=True)
def _compile_pats(val: Any) -> list[re.Pattern[str]]:
    out: list[re.Pattern[str]] = []
    for pat in ([val] if isinstance(val, str) else list(val or [])):
        if isinstance(pat, str) and pat.strip():
            with contextlib.suppress(re.error):
                out.append(re.compile(pat, re.I))
    return out
@register_adapter("html_list")
def fetch_html_list(source: SourceConfig, fetcher: Fetcher = http_fetch, enrich_details: bool = False) -> AdapterResult:
    del enrich_details; p = source.params; to, min_l, cap, hdrs = int(p.get("timeout", 20)), int(p.get("min_title_len", 6)), int(p.get("max_items", 100)), dict(p.get("headers") or {})
    dst, dlvl, dorg = str(p.get("default_status") or ""), str(p.get("default_level") or source.level), str(p.get("default_org") or source.name)
    same_dom, pref_ta = bool(p.get("same_domain_only", False)), bool(p.get("prefer_title_attr", False))
    allow_r = _compile_pats(p.get("link_include_regex") or p.get("allow_url_regex") or p.get("url_allow_patterns"))
    deny_r = _compile_pats(p.get("link_exclude_regex") or p.get("deny_url_regex") or p.get("url_deny_patterns"))
    date_r = re.compile(str(p["date_regex"])) if p.get("date_regex") else None
    u_ok = lambda u: (not allow_r or any(r.search(u) for r in allow_r)) and not (deny_r and any(r.search(u) for r in deny_r))
    ex_u = p.get("extra_urls") or p.get("pages") or []; urls = [source.url, *(u.strip() for u in (ex_u if isinstance(ex_u, list) else []) if isinstance(u, str) and u.strip())]
    shost = urllib.parse.urlsplit(source.url).hostname or ""; tr, items, seen = _FetchTracker(fetcher), [], set()
    for purl in urls:
        resp = tr.request(purl, method="GET", params=p.get("query_params"), headers=hdrs, timeout=to, encoding=p.get("encoding"))
        if resp is None:
            continue
        phtml = resp.text
        if jhp := p.get("json_html_path"):
            try:
                if not isinstance(ext := _get_nested(json.loads(phtml), str(jhp)), str):
                    tr.errors.append(f"Missing string at json_html_path={jhp}")
                    continue
                phtml = ext
            except json.JSONDecodeError as exc:
                tr.errors.append(f"Invalid JPAAS JSON response: {exc}")
                continue
        phtml, base = _COMMENT_RE.sub("", phtml), str(p.get("base_url") or resp.url or purl)
        if (ere := p.get("embedded_json_regex")) and (m := re.search(str(ere), phtml, re.S)):
            with contextlib.suppress(json.JSONDecodeError, IndexError):
                for rec in _find_json_records(json.loads(m.group(1) if m.lastindex else m.group(0)), p.get("items_path")):
                    if (mp := _map_json_record(rec, source, p)) and mp.url not in seen:
                        seen.add(mp.url); items.append(mp)
                        if len(items) >= cap:
                            break
                continue
        if ire := p.get("item_regex"):
            for m in re.finditer(str(ire), phtml, re.S | re.I):
                gd = m.groupdict(); rh, ttl = html.unescape((gd.get("url") or "").strip()), clean_text(gd.get("title"))
                if (au := safe_url(urllib.parse.urljoin(base, rh)) if rh else "") and len(ttl) >= min_l and au not in seen and u_ok(au):
                    seen.add(au); items.append(_item(source, ttl, au, level=dlvl, summary=clean_text(gd.get("summary"), max_len=360),
                                       published_at=parse_date(gd.get("date")) or parse_date(au), status=dst, org=dorg,
                                       raw_payload={"matched_via": "item_regex"}))
                    if len(items) >= cap:
                        break
            continue
        strip_r, req_d = _compile_pats(p.get("strip_title_regex")), bool(p.get("require_date", False))
        psr = _HtmlListParser({str(t).strip().lower() for t in (p.get("container_tags") or []) if str(t).strip()}); psr.feed(phtml); psr.flush()
        for href, txt, ta, ctxt in psr.records:
            vis, attr = clean_text(txt), clean_text(ta)
            ttl = (attr if ((pref_ta and len(attr) >= 4) or not vis or (attr and (vis.endswith(("...", "…")) or (len(attr) > len(vis) and vis[:6] in attr)))) else vis)
            for sr in strip_r:
                ttl = clean_text(sr.sub(" ", ttl))
            if len(ttl) < min_l or not (au := safe_url(urllib.parse.urljoin(base, href))) or au in seen or not u_ok(au):
                continue
            if same_dom and shost and (ch := (urllib.parse.urlsplit(au).hostname or "")) != shost and not ch.endswith("." + shost):
                continue
            dm = (date_r.search(ctxt) or date_r.search(au)) if date_r else None; pub = (parse_date(dm.group(0)) if dm else None) or parse_date(ctxt) or parse_date(au)
            if req_d and not pub:
                continue
            seen.add(au); items.append(_item(source, ttl, au, level=dlvl, summary="", published_at=pub, status=dst, org=dorg, raw_payload={"container_text": ctxt[:300]}))
            if len(items) >= cap:
                break
    if tr.ok > 0 and (exs := p.get("expand_batch_regex")) and items:
        with contextlib.suppress(re.error):
            ex_re, max_d, dto, drilled, kids = re.compile(str(exs), re.I), int(p.get("max_batch_drills", 8)), int(p.get("batch_drill_timeout", min(to, 15))), 0, []
            for par in list(items):
                if drilled >= max_d:
                    break
                if not ex_re.search(par.title):
                    continue
                drilled += 1
                try:
                    dr = fetcher(par.url, method="GET", headers=hdrs, timeout=dto, encoding=p.get("encoding")); tr.latency_ms += dr.latency_ms
                except HttpFetchError:
                    continue
                ext, s_ttls = [], set()
                for m in _BATCH_LINK_RE.finditer(_COMMENT_RE.sub("", dr.text)):
                    rh, rl = html.unescape(m.group(1).strip()), clean_text(m.group(2))
                    if rl and not _BATCH_SKIP_RE.search(rl):
                        sttl = clean_text(_BATCH_SFX_RE.sub("", _BATCH_PFX_RE.sub("", rl))).strip("《》")
                        if len(sttl) >= 4 and sttl not in s_ttls and not _BATCH_SKIP_RE.search(sttl):
                            s_ttls.add(sttl); ext.append((sttl, safe_url(urllib.parse.urljoin(dr.url or par.url, rh))))
                st = par.status or ("正在审批" if "报批" in par.title else "拟立项" if "立项" in par.title else "征求意见" if "征求意见" in par.title else "")
                for idx, (sttl, attu) in enumerate(ext, 1):
                    if (cu := safe_url(f"{par.url}#item-{idx}")) and cu not in seen:
                        seen.add(cu); kids.append(_item(source, sttl, cu, level=par.level or dlvl, summary=f"摘自官方打包公示附件（本批共 {len(ext)} 项）", published_at=par.published_at,
                                          status=st, org=par.org or dorg,
                                          attachments=[{"label": f"{sttl}（附件）", "url": attu}] if attu else [],
                                          tags=dedupe_str_list([st, "打包公示展开"]),
                                          raw_payload={"expanded_from": par.url, "batch_title": par.title, "batch_size": len(ext)}))
            items.extend(kids)
    return tr.to_result(items)
@register_adapter("youtube_rss")
def fetch_youtube_rss(source: SourceConfig, fetcher: Fetcher = http_fetch, enrich_details: bool = False) -> AdapterResult:
    del enrich_details; p, tr = source.params, _FetchTracker(fetcher)
    to, cap, vcat = int(p.get("timeout", 20)), int(p.get("max_items", 12)), str(p.get("video_category") or "interview").strip().lower()
    clbl = str(p.get("default_status") or {"interview": "大佬访谈", "demo": "真机与系统", "talk": "前沿圆桌"}.get(vcat, "大佬访谈")); dorg = str(p.get("default_org") or source.name)
    if (root := tr.request_xml(source.url, err_label="YouTube XML parse error", use_bytes=True, method="GET", timeout=to)) is None:
        return tr.to_result([])
    entries, items, seen = _xkids(root, "entry"), [], set()
    for e in entries:
        lks = _xkids(e, "link"); href = (lks[0].attrib.get("href") if lks else "") or ""
        vid = _xtxt(e, "videoid") or (mv.group(1) if (href and (mv := _YT_VID_RE.search(href))) else ""); ttl = clean_text(_xtxt(e, "title"))
        if not vid or vid in seen or not ttl or "/shorts/" in href.lower() or _YT_NOISE_RE.search(ttl):
            continue
        seen.add(vid); mg, au = _xkids(e, "group"), _xkids(e, "author"); rdesc = _xtxt(mg[0], "description") if mg else ""
        cut = _YT_URL_RE.sub("", _YT_CUT_RE.split(rdesc, maxsplit=1)[0]) if rdesc else ""; paras = [q for rp in _PARA_RE.split(cut) if (q := clean_text(rp))] if cut else []
        aname = (clean_text(_xtxt(au[0], "name")) if au else "") or dorg
        meta = {"media_type": "video", "video_id": vid, "video_category": vcat, "channel": aname, "thumbnail_url": f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg"}
        items.append(_item(source, ttl, f"https://www.youtube.com/watch?v={vid}", level="视频", summary=clean_text(" ".join(paras[:2]) if paras else cut, max_len=280),
                           published_at=parse_date(_xtxt(e, "published")), status=clbl, org=dorg,
                           tags=dedupe_str_list(["视频", clbl, dorg]), extra_text=f"{aname} {rdesc[:600]}", raw_payload=meta))
        if len(items) >= cap:
            break
    return tr.to_result(items, fetched_count=len(entries))
def fetch_source(source: SourceConfig, *, fetcher: Fetcher | None = None, enrich_details: bool = False) -> AdapterResult:
    if (fn := ADAPTER_REGISTRY.get(source.adapter)) is None:
        return AdapterResult([], None, 0, f"Unknown adapter: {source.adapter}", 0)
    try:
        return fn(source, fetcher if fetcher is not None else http_fetch, enrich_details)
    except Exception as exc:  # pragma: no cover
        return AdapterResult([], None, 0, f"Adapter exception ({source.adapter}): {exc}", 0)

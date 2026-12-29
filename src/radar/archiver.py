"""AI-first full-text Markdown & PDF archiver (Python 3 stdlib only)."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.parse
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from .adapters import DEFAULT_USER_AGENT, Fetcher, HttpFetchError, http_fetch, parse_samr_detail_html
from .models import clean_text, dedupe_attachments, dedupe_str_list, now_iso, safe_url, strip_html

MIN_CONTENT_CHARS, MAX_BODY_CHARS, MAX_PDF_BYTES = 200, 120_000, 15 * 1024 * 1024

_BLOCKED_WALL_PATTERNS = (
    "just a moment...", "attention required! | cloudflare", "verify you are human",
    "enable javascript and cookies to continue", "please complete the security check",
    "warning: target url returned error 403", "warning: target url returned error 404",
    "warning: target url returned error 5", "target url returned error 403",
    "target url returned error 429", "403 forbidden", "429 too many requests",
    "access denied", "robot check", "checking if the site connection is secure",
)
_SLUG_BAD_RE = re.compile(r"[^\u4e00-\u9fffA-Za-z0-9_-]+")
_MULTI_DASH_RE = re.compile(r"-{2,}")
_WS_RE = re.compile(r"[ \t\r\n]+")
_MULTI_NL_RE = re.compile(r"\n{3,}")
_ARXIV_ID_RE = re.compile(r"arxiv\.org/(?:abs|pdf|html)/([0-9]{4}\.[0-9]{4,5}(?:v\d+)?)", re.IGNORECASE)
_MAIN_REGION_RES = (re.compile(r"<article\b[^>]*>(.*?)</article>", re.I | re.S), re.compile(r"<main\b[^>]*>(.*?)</main>", re.I | re.S))
_BODY_RE = re.compile(r"<body\b[^>]*>(.*?)</body>", re.I | re.S)
_SAMR_KV_RE = re.compile(r"<(?:t[hd]|dt)[^>]*>(.*?)</(?:t[hd]|dt)>\s*<(?:td|dd)[^>]*>(.*?)</(?:td|dd)>", re.I | re.S)
_ARXIV_FIELD_RES = {
    "abstract": re.compile(r"""<blockquote\b[^>]*class\s*=\s*["'][^"']*abstract[^"']*["'][^>]*>(.*?)</blockquote>""", re.I | re.S),
    "authors": re.compile(r"""<div\b[^>]*class\s*=\s*["'][^"']*authors[^"']*["'][^>]*>(.*?)</div>""", re.I | re.S),
    "subjects": re.compile(r"""<td\b[^>]*class\s*=\s*["'][^"']*tablecell\s+subjects[^"']*["'][^>]*>(.*?)</td>""", re.I | re.S),
    "comments": re.compile(r"""<td\b[^>]*class\s*=\s*["'][^"']*tablecell\s+comments[^"']*["'][^>]*>(.*?)</td>""", re.I | re.S),
}
_SAMR_META_SPEC = (
    ("标准号", "stdCode", "std_code"), ("计划号", "planCode", "plan_code"), ("中文名称", "cnName", "title"),
    ("英文名称", "enName", ""), ("当前状态", "stateName", "status"), ("发布日期", "issueDate", "published_at"),
    ("实施日期", "actDate", ""), ("归口单位", "tcName", "org"), ("主管部门", "chargeDept", ""),
    ("ICS 分类", "ics", ""), ("CCS 分类", "ccs", ""),
)
_FRONTMATTER_SCALARS = (
    "title", "project_key", "track", "level", "std_code", "plan_code", "status",
    "org", "source_name", "published_at", "url", "pdf_url", "fetched_via", "archived_at",
)


@dataclass
class ArchiveResult:
    project_key: str
    title: str
    url: str
    archive_path: Path
    relative_path: str
    fetched_via: str
    local_attachments: list[str] = field(default_factory=list)
    pdf_url: str = ""
    skipped_existing: bool = False
    error: str | None = None


def _atomic_write(path: Path, data: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp.write_bytes(data) if isinstance(data, bytes) else tmp.write_text(data, encoding="utf-8")
    os.replace(tmp, path)


def safe_slug(text: str, max_len: int = 44) -> str:
    slug = _MULTI_DASH_RE.sub("-", _SLUG_BAD_RE.sub("-", clean_text(text)).strip("-_"))
    return (slug[:max_len].rstrip("-_") if len(slug) > max_len else slug) or "item"


def _is_blocked_or_short(text: str | None, min_chars: int = MIN_CONTENT_CHARS) -> bool:
    stripped = (text or "").strip()
    return len(stripped) < min_chars or any(p in stripped[:1600].lower() for p in _BLOCKED_WALL_PATTERNS)


class _HtmlToMarkdownParser(HTMLParser):
    SKIP_TAGS = {"script", "style", "noscript", "svg", "iframe", "nav", "footer", "aside", "form", "button"}
    START_TOKENS = {"p": "\n\n", "br": "\n", "hr": "\n\n---\n\n", "li": "\n- ", "blockquote": "\n\n> "}

    def __init__(self, base_url: str = "") -> None:
        super().__init__(convert_charrefs=True)
        self.base_url, self._skip_depth, self._a_href = base_url, 0, ""
        self._buf, self._a_text, self._row_cells, self._cell_buf = [], [], [], []
        self._in_pre = self._in_code = self._in_a = self._in_cell = False

    def _emit(self, text: str) -> None:
        (self._cell_buf if self._in_cell else (self._a_text if self._in_a else self._buf)).append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS or self._skip_depth > 0:
            self._skip_depth += int(t in self.SKIP_TAGS)
            return
        if len(t) == 2 and t[0] == "h" and t[1] in "123456":
            self._emit(f"\n\n{'#' * min(int(t[1]), 4)} ")
        elif t in self.START_TOKENS:
            self._emit(self.START_TOKENS[t])
        elif t == "pre":
            self._in_pre = True
            self._emit("\n\n```\n")
        elif t == "code" and not self._in_pre:
            self._in_code = True
            self._emit("`")
        elif t == "a":
            href = dict((k.lower(), v or "") for k, v in attrs).get("href", "").strip()
            if href and not href.lower().startswith(("javascript:", "mailto:", "#")):
                if abs_href := (safe_url(urllib.parse.urljoin(self.base_url, href)) if self.base_url else safe_url(href)):
                    self._in_a, self._a_href, self._a_text = True, abs_href, []
        elif t == "tr":
            self._row_cells = []
        elif t in ("td", "th"):
            self._in_cell, self._cell_buf = True, []

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0 and (text := (data if self._in_pre else _WS_RE.sub(" ", data))):
            self._emit(text)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
        elif self._skip_depth > 0:
            return
        elif t in ("h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "section", "article", "blockquote"):
            self._emit("\n\n")
        elif t == "pre":
            self._in_pre = False
            self._emit("\n```\n\n")
        elif t == "code" and self._in_code:
            self._in_code = False
            self._emit("`")
        elif t == "a" and self._in_a:
            label, href = clean_text("".join(self._a_text)), self._a_href
            self._in_a, self._a_href, self._a_text = False, "", []
            if label:
                self._emit(f"[{label}]({href})" if href else label)
        elif t in ("td", "th") and self._in_cell:
            self._row_cells.append(clean_text("".join(self._cell_buf)))
            self._in_cell, self._cell_buf = False, []
        elif t == "tr" and self._row_cells:
            if any(self._row_cells):
                self._buf.append("\n| " + " | ".join(self._row_cells) + " |")
            self._row_cells = []

    def get_markdown(self) -> str:
        return _MULTI_NL_RE.sub("\n\n", "\n".join(ln.rstrip() for ln in "".join(self._buf).splitlines())).strip()


def html_to_markdown(html_text: str, base_url: str = "") -> str:
    if not html_text:
        return ""
    region = next((m.group(1) for rx in _MAIN_REGION_RES if (m := rx.search(html_text)) and len(strip_html(m.group(1))) >= 240), None)
    if region is None:
        region = bm.group(1) if (bm := _BODY_RE.search(html_text)) else html_text

    def _run(chunk: str) -> str:
        p = _HtmlToMarkdownParser(base_url=base_url)
        p.feed(chunk)
        return p.get_markdown()

    md = _run(region)
    if len(md) < MIN_CONTENT_CHARS and region is not html_text and len(full_md := _run(html_text)) > len(md):
        md = full_md
    return md[:MAX_BODY_CHARS]


def _format_samr_markdown(item: dict[str, Any], detail_html: str, detail_url: str) -> tuple[str, dict[str, Any]]:
    parsed = parse_samr_detail_html(detail_html, detail_url)
    sd = parsed.get("script_data") or {}
    rows = [(lbl, clean_text(sd.get(sk) or (item.get(ik) if ik else ""))) for lbl, sk, ik in _SAMR_META_SPEC]
    for m in _SAMR_KV_RE.finditer(detail_html):
        k, v = clean_text(m.group(1)).rstrip("：:"), clean_text(m.group(2))
        if k and v and len(k) <= 24 and len(v) <= 800 and v not in ("-", "无", "N/A"):
            rows.append((k, v))
    lines = [f"# {clean_text(item.get('title'))}", "", "## 标准官方元数据（std.samr.gov.cn）", "", "| 字段 | 内容 |", "| :--- | :--- |"]
    seen: set[str] = set()
    for lbl, val in rows:
        if val and lbl not in seen:
            seen.add(lbl)
            lines.append(f"| {lbl} | {val} |")
    if drafting := dedupe_str_list(list(item.get("drafting_orgs") or []) + list(parsed.get("drafting_orgs") or [])):
        lines.extend(["", "## 主要起草单位", "", *(f"- {o}" for o in drafting)])
    for h, val in (("主要起草人", parsed.get("main_drafters")), ("标准范围 / 简介", sd.get("scope") or sd.get("stdScope")), ("雷达摘要", item.get("summary"))):
        if txt := clean_text(val or ""):
            lines.extend(["", f"## {h}", "", txt])
    if len(body_md := html_to_markdown(detail_html, base_url=detail_url)) >= 120:
        lines.extend(["", "## 详情页提取正文", "", body_md[:12000]])
    return "\n".join(lines).strip(), parsed


def _download_samr_pdfs(attachments: list[dict[str, str]], sources_dir: Path, file_prefix: str, fetcher: Fetcher, timeout: int = 25) -> list[str]:
    downloaded, seen_urls, idx = [], set(), 0
    for att in dedupe_attachments(attachments):
        att_url = att.get("url") or ""
        if not att_url or att_url in seen_urls:
            continue
        seen_urls.add(att_url)
        label, low_url = clean_text(att.get("label") or "attachment"), att_url.lower()
        if "征求意见" in label or "draft" in low_url or "rfc" in low_url:
            suffix = "draft"
        elif "编制说明" in label or "explanation" in low_url or "coi" in low_url:
            suffix = "explanation"
        else:
            idx += 1
            suffix = f"att{idx}"
        filename, out_path = f"{file_prefix}_{suffix}.pdf", sources_dir / f"{file_prefix}_{suffix}.pdf"
        if out_path.is_file() and out_path.stat().st_size > 500:
            downloaded.append(filename)
            continue
        try:
            resp = fetcher(att_url, method="GET", timeout=timeout, retries=1, headers={"Referer": "https://std.samr.gov.cn/", "Accept": "application/pdf,application/octet-stream,*/*;q=0.8"})
        except HttpFetchError:
            continue
        raw, ctype = resp.raw_bytes, (resp.headers.get("content-type") or "").lower()
        if (raw.startswith(b"%PDF") or ("application/pdf" in ctype and len(raw) > 500)) and len(raw) <= MAX_PDF_BYTES:
            _atomic_write(out_path, raw)
            downloaded.append(filename)
    return downloaded


def _extract_arxiv_markdown(html_text: str, url: str, pdf_url: str, item: dict[str, Any]) -> str:
    grab = lambda k: clean_text(m.group(1)) if (m := _ARXIV_FIELD_RES[k].search(html_text)) else ""
    abstract = re.sub(r"^Abstract:\s*", "", grab("abstract"), flags=re.I)
    authors = re.sub(r"^Authors:\s*", "", grab("authors") or clean_text(item.get("org")), flags=re.I)
    lines = [f"# {clean_text(item.get('title'))}", "", f"- **arXiv 页面**：{url}", f"- **PDF 链接**：{pdf_url}"]
    lines.extend(f"- **{lbl}**：{v}" for lbl, v in (("作者", authors), ("学科分类", grab("subjects")), ("备注", grab("comments"))) if v)
    lines.extend(["", "## Abstract", "", abstract or clean_text(item.get("summary")) or "(摘要提取为空)"])
    return "\n".join(lines).strip()


def _render_frontmatter(meta: dict[str, Any]) -> str:
    q = lambda v: json.dumps(str("" if v is None else v), ensure_ascii=False)
    lines = ["---", *(f"{k}: {q(meta.get(k) or '')}" for k in _FRONTMATTER_SCALARS if not (k == "pdf_url" and not meta.get(k)))]
    for lk in ("tags", "local_attachments"):
        vals = meta.get(lk) or []
        lines.extend([f"{lk}: []"] if not vals else [f"{lk}:", *(f"  - {q(v)}" for v in vals)])
    return "\n".join([*lines, "---"])


def parse_frontmatter_quick(md_text: str) -> dict[str, Any]:
    result: dict[str, Any] = {"fetched_via": "", "local_attachments": [], "pdf_url": ""}
    if not md_text.startswith("---\n") or (end := md_text.find("\n---\n", 4)) == -1:
        return result
    def _val(s: str) -> str:
        try:
            return str(json.loads(s))
        except json.JSONDecodeError:
            return s.strip("\"'")

    cur_list: str | None = None
    for line in md_text[4:end].splitlines():
        if line.startswith("  - ") and cur_list:
            result.setdefault(cur_list, []).append(_val(line[4:].strip()))
        elif ":" in line:
            cur_list = None
            k, raw_v = (p.strip() for p in line.split(":", 1))
            if raw_v == "":
                cur_list = k
                result.setdefault(k, [])
            else:
                result[k] = [] if raw_v == "[]" else _val(raw_v)
    return result


def _fetch_proxy_md(prefix: str, url: str, fetcher: Fetcher, timeout: int, retries: int, token: str = "") -> str | None:
    headers = {"User-Agent": DEFAULT_USER_AGENT, "Accept": "text/markdown, text/plain;q=0.9, */*;q=0.8"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        resp = fetcher(f"{prefix}{url}", method="GET", headers=headers, timeout=timeout, retries=retries)
    except HttpFetchError:
        return None
    return None if (resp.status_code != 200 or _is_blocked_or_short(resp.text)) else resp.text.strip()[:MAX_BODY_CHARS]


def _build_metadata_fallback_body(item: dict[str, Any], pdf_url: str = "") -> str:
    pairs = [
        ("来源", clean_text(item.get("source_name"))), ("赛道", clean_text(item.get("track"))),
        ("发布日期", clean_text(item.get("published_at") or str(item.get("first_seen") or "")[:10])),
        ("状态", clean_text(item.get("status"))), ("归口/机构", clean_text(item.get("org"))), ("原始链接", clean_text(item.get("url"))),
    ]
    for lbl, val in (("标准号", item.get("std_code")), ("计划号", item.get("plan_code")), ("PDF 链接", pdf_url)):
        if val:
            pairs.append((lbl, clean_text(val) if lbl != "PDF 链接" else val))
    if item.get("drafting_orgs"):
        pairs.append(("起草单位", "、".join(str(x) for x in item["drafting_orgs"])))
    lines = [f"# {clean_text(item.get('title'))}", "", "> 原文抓取受限或页面内容较短，以下保留权威元数据与雷达摘要。", "", *(f"- **{k}**：{v}" for k, v in pairs)]
    if item.get("summary"):
        lines.extend(["", "## 摘要", "", clean_text(item["summary"])])
    return "\n".join(lines).strip()


def archive_item(
    item: dict[str, Any], sources_dir: str | Path, *, rank: int = 1, fetcher: Fetcher = http_fetch,
    force: bool = False, jina_delay: float = 1.0, timeout: int = 25, _last_jina_ts: list[float] | None = None,
) -> ArchiveResult:
    sdir = Path(sources_dir)
    sdir.mkdir(parents=True, exist_ok=True)
    project_key = str(item.get("project_key") or item.get("id") or f"item-{rank}")
    title, url = clean_text(item.get("title") or project_key), safe_url(item.get("url"))
    file_prefix = f"{rank:02d}_{safe_slug(title)}"
    out_path, rel_path = sdir / f"{file_prefix}.md", f"sources/{file_prefix}.md"

    pdf_url, arxiv_m = "", _ARXIV_ID_RE.search(url)
    if arxiv_m:
        pdf_url, url = f"https://arxiv.org/pdf/{arxiv_m.group(1)}", f"https://arxiv.org/abs/{arxiv_m.group(1)}"
    else:
        pdf_url = next((safe_url(a.get("url")) for a in (item.get("attachments") or []) if isinstance(a, dict) and str(a.get("url") or "").lower().endswith(".pdf")), "")

    if not force and out_path.is_file() and out_path.stat().st_size > 150:
        meta = parse_frontmatter_quick(out_path.read_text(encoding="utf-8", errors="replace"))
        return ArchiveResult(project_key, title, url, out_path, rel_path, str(meta.get("fetched_via") or "cached"), list(meta.get("local_attachments") or []), str(meta.get("pdf_url") or pdf_url), True)

    body_md, fetched_via, local_attachments, err_msg = "", "metadata_fallback", [], None
    if "std.samr.gov.cn" in (urllib.parse.urlsplit(url).hostname or "").lower():
        all_atts = list(item.get("attachments") or [])
        try:
            d_resp = fetcher(url, method="GET", headers={"Referer": "https://std.samr.gov.cn/"}, timeout=timeout, retries=1)
            if d_resp.status_code == 200 and d_resp.text:
                samr_md, parsed = _format_samr_markdown(item, d_resp.text, url)
                all_atts = dedupe_attachments(all_atts + list(parsed.get("attachments") or []))
                if parsed.get("drafting_orgs"):
                    item = {**item, "drafting_orgs": dedupe_str_list(list(item.get("drafting_orgs") or []) + list(parsed["drafting_orgs"]))}
                if len(samr_md) >= 120:
                    body_md, fetched_via = samr_md, "samr_detail"
        except HttpFetchError as exc:
            err_msg = str(exc)
        if all_atts:
            local_attachments = _download_samr_pdfs(all_atts, sdir, file_prefix, fetcher=fetcher, timeout=timeout)

    if not body_md and url:
        if _last_jina_ts is not None:
            if jina_delay > 0 and _last_jina_ts[0] > 0 and (elapsed := time.monotonic() - _last_jina_ts[0]) < jina_delay:
                time.sleep(jina_delay - elapsed)
            _last_jina_ts[0] = time.monotonic()
        if jina_md := _fetch_proxy_md("https://r.jina.ai/", url, fetcher, timeout, 1, os.environ.get("JINA_API_KEY", "").strip()):
            body_md, fetched_via = jina_md, "jina"
        elif defuddle_md := _fetch_proxy_md("https://defuddle.md/", url, fetcher, min(timeout, 10), 0):
            body_md, fetched_via = defuddle_md, "defuddle"
        else:
            try:
                resp = fetcher(url, method="GET", timeout=min(timeout, 20), retries=1)
                raw_html = resp.text if resp.status_code == 200 else ""
            except HttpFetchError:
                raw_html = ""
            if arxiv_m and raw_html:
                body_md, fetched_via = _extract_arxiv_markdown(raw_html, url, pdf_url, item), "direct_html"
            elif raw_html and not _is_blocked_or_short(direct_md := html_to_markdown(raw_html, base_url=resp.url or url), min_chars=140):
                body_md, fetched_via = direct_md, "direct_html"

    if not body_md:
        body_md, fetched_via = _build_metadata_fallback_body(item, pdf_url=pdf_url), "metadata_fallback"
    elif arxiv_m and pdf_url and pdf_url not in body_md:
        body_md = f"> arXiv PDF: {pdf_url}\n\n{body_md}"

    fm = _render_frontmatter({
        **{k: item.get(k) or "" for k in ("track", "level", "std_code", "plan_code", "status", "org", "source_name", "published_at")},
        "title": title, "project_key": project_key, "url": url, "pdf_url": pdf_url, "fetched_via": fetched_via,
        "archived_at": now_iso(), "tags": list(item.get("tags") or []), "local_attachments": local_attachments,
    })
    _atomic_write(out_path, f"{fm}\n\n{body_md.strip()}\n")
    return ArchiveResult(project_key, title, url, out_path, rel_path, fetched_via, local_attachments, pdf_url, False, err_msg)


def archive_items(
    items: list[dict[str, Any]], sources_dir: str | Path, *, fetcher: Fetcher = http_fetch,
    force: bool = False, jina_delay: float = 1.0, timeout: int = 25,
) -> list[ArchiveResult]:
    last_jina_ts = [0.0]
    return [
        archive_item(it, sources_dir, rank=int(it.get("rank") or idx), fetcher=fetcher, force=force, jina_delay=jina_delay, timeout=timeout, _last_jina_ts=last_jina_ts)
        for idx, it in enumerate(items, start=1)
    ]

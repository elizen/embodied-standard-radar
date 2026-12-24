"""AI-first full-text Markdown & PDF archiver (Python 3 stdlib only).

Cascade:
  1. Primary:    Jina Reader (https://r.jina.ai/{url}) with gentle pacing
  2. Fallback 1: defuddle.md (https://defuddle.md/{url})
  3. Fallback 2: Direct HTTP fetch + stdlib HTML-to-Markdown extraction
  + Special enhancements for std.samr.gov.cn (_initDetailedData + PDF download)
    and arxiv.org (clean abstract extraction + PDF URL recording).
"""

from __future__ import annotations

import html
import json
import os
import re
import time
import urllib.parse
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from .adapters import (
    DEFAULT_USER_AGENT,
    Fetcher,
    HttpFetchError,
    http_fetch,
    parse_samr_detail_html,
)
from .models import clean_text, dedupe_attachments, dedupe_str_list, now_iso, safe_url, strip_html

MIN_CONTENT_CHARS = 200
MAX_BODY_CHARS = 120_000
MAX_PDF_BYTES = 15 * 1024 * 1024

_BLOCKED_WALL_PATTERNS = (
    "just a moment...",
    "attention required! | cloudflare",
    "verify you are human",
    "enable javascript and cookies to continue",
    "please complete the security check",
    "warning: target url returned error 403",
    "warning: target url returned error 404",
    "warning: target url returned error 5",
    "target url returned error 403",
    "target url returned error 429",
    "403 forbidden",
    "429 too many requests",
    "access denied",
    "robot check",
    "checking if the site connection is secure",
)

_SLUG_BAD_RE = re.compile(r"[^\u4e00-\u9fffA-Za-z0-9_-]+")
_ARXIV_ID_RE = re.compile(r"arxiv\.org/(?:abs|pdf|html)/([0-9]{4}\.[0-9]{4,5}(?:v\d+)?)", re.IGNORECASE)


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


def safe_slug(text: str, max_len: int = 44) -> str:
    """Create a filesystem-safe, readable slug supporting CJK and ASCII."""
    cleaned = clean_text(text)
    slug = _SLUG_BAD_RE.sub("-", cleaned).strip("-_")
    slug = re.sub(r"-{2,}", "-", slug)
    if not slug:
        slug = "item"
    if len(slug) > max_len:
        slug = slug[:max_len].rstrip("-_")
    return slug or "item"


def _is_blocked_or_short(text: str | None, min_chars: int = MIN_CONTENT_CHARS) -> bool:
    if not text:
        return True
    stripped = text.strip()
    if len(stripped) < min_chars:
        return True
    head_lower = stripped[:1600].lower()
    for pat in _BLOCKED_WALL_PATTERNS:
        if pat in head_lower:
            return True
    return False


# ---------------------------------------------------------------------------
# Pure-stdlib HTML -> Clean Markdown converter
# ---------------------------------------------------------------------------


class _HtmlToMarkdownParser(HTMLParser):
    SKIP_TAGS = {"script", "style", "noscript", "svg", "iframe", "nav", "footer", "aside", "form", "button"}
    BLOCK_TAGS = {"p", "div", "section", "article", "main", "header", "hr", "br", "tr"}

    def __init__(self, base_url: str = "") -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self._skip_depth = 0
        self._buf: list[str] = []
        self._in_pre = False
        self._in_code = False
        self._in_a = False
        self._a_href = ""
        self._a_text: list[str] = []
        self._in_blockquote = False
        self._table_row_cells: list[str] = []
        self._in_cell = False
        self._cell_buf: list[str] = []

    def _emit(self, text: str) -> None:
        if self._in_cell:
            self._cell_buf.append(text)
        elif self._in_a:
            self._a_text.append(text)
        else:
            self._buf.append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if t in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = min(int(t[1]), 4)
            self._emit(f"\n\n{'#' * level} ")
        elif t == "p":
            self._emit("\n\n")
        elif t == "br":
            self._emit("\n")
        elif t == "hr":
            self._emit("\n\n---\n\n")
        elif t == "li":
            self._emit("\n- ")
        elif t == "blockquote":
            self._in_blockquote = True
            self._emit("\n\n> ")
        elif t == "pre":
            self._in_pre = True
            self._emit("\n\n```\n")
        elif t == "code" and not self._in_pre:
            self._in_code = True
            self._emit("`")
        elif t == "a":
            href = attr_map.get("href", "").strip()
            if href and not href.lower().startswith(("javascript:", "mailto:", "#")):
                abs_href = safe_url(urllib.parse.urljoin(self.base_url, href)) if self.base_url else safe_url(href)
                if abs_href:
                    self._in_a = True
                    self._a_href = abs_href
                    self._a_text = []
        elif t == "tr":
            self._table_row_cells = []
        elif t in ("td", "th"):
            self._in_cell = True
            self._cell_buf = []

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_pre:
            self._emit(data)
            return
        text = re.sub(r"[ \t\r\n]+", " ", data)
        if text:
            self._emit(text)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return
        if t in ("h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "section", "article"):
            self._emit("\n\n")
        elif t == "blockquote":
            self._in_blockquote = False
            self._emit("\n\n")
        elif t == "pre":
            self._in_pre = False
            self._emit("\n```\n\n")
        elif t == "code" and self._in_code:
            self._in_code = False
            self._emit("`")
        elif t == "a" and self._in_a:
            label = clean_text("".join(self._a_text))
            href = self._a_href
            self._in_a = False
            self._a_href = ""
            self._a_text = []
            if label and href:
                self._emit(f"[{label}]({href})")
            elif label:
                self._emit(label)
        elif t in ("td", "th") and self._in_cell:
            cell_txt = clean_text("".join(self._cell_buf))
            self._table_row_cells.append(cell_txt)
            self._in_cell = False
            self._cell_buf = []
        elif t == "tr" and self._table_row_cells:
            non_empty = [c for c in self._table_row_cells if c]
            if non_empty:
                self._buf.append("\n| " + " | ".join(self._table_row_cells) + " |")
            self._table_row_cells = []

    def get_markdown(self) -> str:
        raw = "".join(self._buf)
        lines = [line.rstrip() for line in raw.splitlines()]
        cleaned = "\n".join(lines)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
        return cleaned


def _extract_main_html_region(html_text: str) -> str:
    """Prefer <article> or <main> HTML slice when substantial to reduce boilerplate."""
    for tag in ("article", "main"):
        m = re.search(rf"<{tag}\b[^>]*>(.*?)</{tag}>", html_text, re.IGNORECASE | re.DOTALL)
        if m:
            candidate = m.group(1)
            if len(strip_html(candidate)) >= 240:
                return candidate
    body_m = re.search(r"<body\b[^>]*>(.*?)</body>", html_text, re.IGNORECASE | re.DOTALL)
    return body_m.group(1) if body_m else html_text


def html_to_markdown(html_text: str, base_url: str = "") -> str:
    """Convert raw HTML to clean Markdown using Python 3 stdlib only."""
    if not html_text:
        return ""
    region = _extract_main_html_region(html_text)
    parser = _HtmlToMarkdownParser(base_url=base_url)
    parser.feed(region)
    md = parser.get_markdown()
    if len(md) < MIN_CONTENT_CHARS and region is not html_text:
        # Retry full HTML if <article>/<main> was unexpectedly thin
        parser_full = _HtmlToMarkdownParser(base_url=base_url)
        parser_full.feed(html_text)
        full_md = parser_full.get_markdown()
        if len(full_md) > len(md):
            md = full_md
    return md[:MAX_BODY_CHARS]


# ---------------------------------------------------------------------------
# Special handlers: std.samr.gov.cn & arxiv.org
# ---------------------------------------------------------------------------


def _format_samr_markdown(item: dict[str, Any], detail_html: str, detail_url: str) -> tuple[str, dict[str, Any]]:
    """Build rich Markdown from std.samr.gov.cn detail page (_initDetailedData + tables)."""
    parsed = parse_samr_detail_html(detail_html, detail_url)
    sd = parsed.get("script_data") or {}

    # Also extract HTML key-value table rows or definition pairs
    kv_pairs: list[tuple[str, str]] = []
    for m in re.finditer(
        r"<t[hd][^>]*>(.*?)</t[hd]>\s*<td[^>]*>(.*?)</td>",
        detail_html,
        re.IGNORECASE | re.DOTALL,
    ):
        k = clean_text(m.group(1)).rstrip("：:")
        v = clean_text(m.group(2))
        if k and v and len(k) <= 24 and len(v) <= 800:
            kv_pairs.append((k, v))

    # Extract <dt>/<dd> metadata used by gbDetailed pages
    for m in re.finditer(
        r"<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>",
        detail_html,
        re.IGNORECASE | re.DOTALL,
    ):
        k = clean_text(m.group(1)).rstrip("：:")
        v = clean_text(m.group(2))
        if k and v and len(k) <= 24 and len(v) <= 800:
            kv_pairs.append((k, v))

    lines: list[str] = [f"# {clean_text(item.get('title'))}", ""]
    lines.append("## 标准官方元数据（std.samr.gov.cn）")
    lines.append("")
    meta_rows = [
        ("标准号", clean_text(sd.get("stdCode") or item.get("std_code"))),
        ("计划号", clean_text(sd.get("planCode") or item.get("plan_code"))),
        ("中文名称", clean_text(sd.get("cnName") or item.get("title"))),
        ("英文名称", clean_text(sd.get("enName") or "")),
        ("当前状态", clean_text(sd.get("stateName") or item.get("status"))),
        ("发布日期", clean_text(sd.get("issueDate") or item.get("published_at"))),
        ("实施日期", clean_text(sd.get("actDate") or "")),
        ("归口单位", clean_text(sd.get("tcName") or item.get("org"))),
        ("主管部门", clean_text(sd.get("chargeDept") or "")),
        ("ICS 分类", clean_text(sd.get("ics") or "")),
        ("CCS 分类", clean_text(sd.get("ccs") or "")),
    ]
    lines.append("| 字段 | 内容 |")
    lines.append("| :--- | :--- |")
    seen_labels: set[str] = set()
    for label, val in meta_rows:
        if val:
            seen_labels.add(label)
            lines.append(f"| {label} | {val} |")
    for label, val in kv_pairs:
        if label not in seen_labels and val not in ("-", "无", "N/A"):
            seen_labels.add(label)
            lines.append(f"| {label} | {val} |")

    drafting = dedupe_str_list(list(item.get("drafting_orgs") or []) + list(parsed.get("drafting_orgs") or []))
    if drafting:
        lines.extend(["", "## 主要起草单位", ""])
        for org in drafting:
            lines.append(f"- {org}")

    drafters = clean_text(parsed.get("main_drafters"))
    if drafters:
        lines.extend(["", "## 主要起草人", "", drafters])

    scope = clean_text(sd.get("scope") or sd.get("stdScope") or "")
    if scope:
        lines.extend(["", "## 标准范围 / 简介", "", scope])

    if item.get("summary"):
        lines.extend(["", "## 雷达摘要", "", clean_text(item["summary"])])

    body_md = html_to_markdown(detail_html, base_url=detail_url)
    if body_md and len(body_md) >= 120:
        lines.extend(["", "## 详情页提取正文", "", body_md[:12000]])

    return "\n".join(lines).strip(), parsed


def _download_samr_pdfs(
    attachments: list[dict[str, str]],
    sources_dir: Path,
    file_prefix: str,
    fetcher: Fetcher,
    timeout: int = 25,
) -> list[str]:
    """Download valid PDF attachments into sources_dir; return relative filenames."""
    downloaded: list[str] = []
    seen_urls: set[str] = set()
    idx = 0
    for att in dedupe_attachments(attachments):
        att_url = att.get("url") or ""
        if not att_url or att_url in seen_urls:
            continue
        seen_urls.add(att_url)
        label = clean_text(att.get("label") or "attachment")
        # Identify suffix (draft / explanation / pdf)
        if "征求意见" in label or "draft" in att_url.lower() or "rfc" in att_url.lower():
            suffix = "draft"
        elif "编制说明" in label or "explanation" in att_url.lower() or "coi" in att_url.lower():
            suffix = "explanation"
        else:
            idx += 1
            suffix = f"att{idx}"

        filename = f"{file_prefix}_{suffix}.pdf"
        out_path = sources_dir / filename
        if out_path.is_file() and out_path.stat().st_size > 500:
            downloaded.append(filename)
            continue

        try:
            resp = fetcher(
                att_url,
                method="GET",
                headers={
                    "Referer": "https://std.samr.gov.cn/",
                    "Accept": "application/pdf,application/octet-stream,*/*;q=0.8",
                },
                timeout=timeout,
                retries=1,
            )
        except HttpFetchError:
            continue

        raw = resp.raw_bytes
        ctype = (resp.headers.get("content-type") or "").lower()
        is_pdf = raw.startswith(b"%PDF") or ("application/pdf" in ctype and len(raw) > 500)
        if not is_pdf or len(raw) > MAX_PDF_BYTES:
            continue

        sources_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = out_path.with_name(f".{out_path.name}.tmp.{os.getpid()}")
        tmp_path.write_bytes(raw)
        os.replace(tmp_path, out_path)
        downloaded.append(filename)

    return downloaded


def _extract_arxiv_markdown(html_text: str, url: str, pdf_url: str, item: dict[str, Any]) -> str:
    """Cleanly parse an arXiv /abs/ HTML page into structured Markdown."""
    abs_m = re.search(
        r"""<blockquote\b[^>]*class\s*=\s*["'][^"']*abstract[^"']*["'][^>]*>(.*?)</blockquote>""",
        html_text,
        re.IGNORECASE | re.DOTALL,
    )
    abstract = clean_text(abs_m.group(1)) if abs_m else ""
    abstract = re.sub(r"^Abstract:\s*", "", abstract, flags=re.IGNORECASE)

    auth_m = re.search(
        r"""<div\b[^>]*class\s*=\s*["'][^"']*authors[^"']*["'][^>]*>(.*?)</div>""",
        html_text,
        re.IGNORECASE | re.DOTALL,
    )
    authors = clean_text(auth_m.group(1)) if auth_m else clean_text(item.get("org"))
    authors = re.sub(r"^Authors:\s*", "", authors, flags=re.IGNORECASE)

    subj_m = re.search(
        r"""<td\b[^>]*class\s*=\s*["'][^"']*tablecell\s+subjects[^"']*["'][^>]*>(.*?)</td>""",
        html_text,
        re.IGNORECASE | re.DOTALL,
    )
    subjects = clean_text(subj_m.group(1)) if subj_m else ""

    comm_m = re.search(
        r"""<td\b[^>]*class\s*=\s*["'][^"']*tablecell\s+comments[^"']*["'][^>]*>(.*?)</td>""",
        html_text,
        re.IGNORECASE | re.DOTALL,
    )
    comments = clean_text(comm_m.group(1)) if comm_m else ""

    lines = [
        f"# {clean_text(item.get('title'))}",
        "",
        f"- **arXiv 页面**：{url}",
        f"- **PDF 链接**：{pdf_url}",
    ]
    if authors:
        lines.append(f"- **作者**：{authors}")
    if subjects:
        lines.append(f"- **学科分类**：{subjects}")
    if comments:
        lines.append(f"- **备注**：{comments}")
    lines.append("")
    lines.append("## Abstract")
    lines.append("")
    lines.append(abstract or clean_text(item.get("summary")) or "(摘要提取为空)")
    return "\n".join(lines).strip()


# ---------------------------------------------------------------------------
# YAML frontmatter builder & parser (zero external YAML deps)
# ---------------------------------------------------------------------------


def _yaml_scalar(value: Any) -> str:
    if value is None:
        return '""'
    return json.dumps(str(value), ensure_ascii=False)


def _render_frontmatter(meta: dict[str, Any]) -> str:
    lines = ["---"]
    scalar_keys = (
        "title",
        "project_key",
        "track",
        "level",
        "std_code",
        "plan_code",
        "status",
        "org",
        "source_name",
        "published_at",
        "url",
        "pdf_url",
        "fetched_via",
        "archived_at",
    )
    for k in scalar_keys:
        val = meta.get(k)
        if k == "pdf_url" and not val:
            continue
        lines.append(f"{k}: {_yaml_scalar(val or '')}")

    for list_key in ("tags", "local_attachments"):
        vals = meta.get(list_key) or []
        if not vals:
            lines.append(f"{list_key}: []")
        else:
            lines.append(f"{list_key}:")
            for v in vals:
                lines.append(f"  - {_yaml_scalar(v)}")
    lines.append("---")
    return "\n".join(lines)


def parse_frontmatter_quick(md_text: str) -> dict[str, Any]:
    """Quickly parse our own generated YAML frontmatter for idempotent skips."""
    result: dict[str, Any] = {"fetched_via": "", "local_attachments": [], "pdf_url": ""}
    if not md_text.startswith("---\n"):
        return result
    end = md_text.find("\n---\n", 4)
    if end == -1:
        return result
    block = md_text[4:end]
    current_list_key: str | None = None
    for line in block.splitlines():
        if line.startswith("  - ") and current_list_key:
            raw_v = line[4:].strip()
            try:
                val = json.loads(raw_v)
            except json.JSONDecodeError:
                val = raw_v.strip("\"'")
            result.setdefault(current_list_key, []).append(str(val))
            continue
        current_list_key = None
        if ":" not in line:
            continue
        k, raw_v = line.split(":", 1)
        k = k.strip()
        raw_v = raw_v.strip()
        if raw_v == "":
            current_list_key = k
            result.setdefault(k, [])
        elif raw_v == "[]":
            result[k] = []
        else:
            try:
                result[k] = json.loads(raw_v)
            except json.JSONDecodeError:
                result[k] = raw_v.strip("\"'")
    return result


# ---------------------------------------------------------------------------
# Core archiving API
# ---------------------------------------------------------------------------


def _fetch_via_jina(url: str, fetcher: Fetcher, timeout: int = 25) -> str | None:
    jina_url = f"https://r.jina.ai/{url}"
    headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "text/markdown, text/plain;q=0.9, */*;q=0.8",
    }
    api_key = os.environ.get("JINA_API_KEY", "").strip()
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    try:
        resp = fetcher(jina_url, method="GET", headers=headers, timeout=timeout, retries=1)
    except HttpFetchError:
        return None
    if resp.status_code != 200 or _is_blocked_or_short(resp.text):
        return None
    return resp.text.strip()[:MAX_BODY_CHARS]


def _fetch_via_defuddle(url: str, fetcher: Fetcher, timeout: int = 10) -> str | None:
    defuddle_url = f"https://defuddle.md/{url}"
    headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "text/markdown, text/plain;q=0.9, */*;q=0.8",
    }
    try:
        resp = fetcher(defuddle_url, method="GET", headers=headers, timeout=timeout, retries=0)
    except HttpFetchError:
        return None
    if resp.status_code != 200 or _is_blocked_or_short(resp.text):
        return None
    return resp.text.strip()[:MAX_BODY_CHARS]


def _fetch_via_direct(url: str, fetcher: Fetcher, timeout: int = 20) -> tuple[str | None, str]:
    try:
        resp = fetcher(url, method="GET", timeout=timeout, retries=1)
    except HttpFetchError:
        return None, ""
    if resp.status_code != 200 or not resp.text:
        return None, ""
    md = html_to_markdown(resp.text, base_url=resp.url or url)
    if _is_blocked_or_short(md, min_chars=140):
        return None, resp.text
    return md, resp.text


def _build_metadata_fallback_body(item: dict[str, Any], pdf_url: str = "") -> str:
    lines = [
        f"# {clean_text(item.get('title'))}",
        "",
        "> 原文抓取受限或页面内容较短，以下保留权威元数据与雷达摘要。",
        "",
        f"- **来源**：{clean_text(item.get('source_name'))}",
        f"- **赛道**：{clean_text(item.get('track'))}",
        f"- **发布日期**：{clean_text(item.get('published_at') or str(item.get('first_seen') or '')[:10])}",
        f"- **状态**：{clean_text(item.get('status'))}",
        f"- **归口/机构**：{clean_text(item.get('org'))}",
        f"- **原始链接**：{clean_text(item.get('url'))}",
    ]
    if item.get("std_code"):
        lines.append(f"- **标准号**：{clean_text(item['std_code'])}")
    if item.get("plan_code"):
        lines.append(f"- **计划号**：{clean_text(item['plan_code'])}")
    if pdf_url:
        lines.append(f"- **PDF 链接**：{pdf_url}")
    if item.get("drafting_orgs"):
        lines.append(f"- **起草单位**：{'、'.join(str(x) for x in item['drafting_orgs'])}")
    if item.get("summary"):
        lines.extend(["", "## 摘要", "", clean_text(item["summary"])])
    return "\n".join(lines).strip()


def archive_item(
    item: dict[str, Any],
    sources_dir: str | Path,
    *,
    rank: int = 1,
    fetcher: Fetcher = http_fetch,
    force: bool = False,
    jina_delay: float = 1.0,
    timeout: int = 25,
    _last_jina_ts: list[float] | None = None,
) -> ArchiveResult:
    """Archive a single radar item to `<sources_dir>/<rank:02d>_<safe_slug>.md` (+ PDFs)."""
    sdir = Path(sources_dir)
    sdir.mkdir(parents=True, exist_ok=True)

    project_key = str(item.get("project_key") or item.get("id") or f"item-{rank}")
    title = clean_text(item.get("title") or project_key)
    url = safe_url(item.get("url"))
    slug = safe_slug(title)
    file_prefix = f"{rank:02d}_{slug}"
    filename = f"{file_prefix}.md"
    out_path = sdir / filename
    rel_path = f"sources/{filename}"

    # Detect arXiv PDF URL upfront
    pdf_url = ""
    arxiv_m = _ARXIV_ID_RE.search(url)
    if arxiv_m:
        arxiv_id = arxiv_m.group(1)
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}"
        url = f"https://arxiv.org/abs/{arxiv_id}"
    else:
        for att in item.get("attachments") or []:
            if isinstance(att, dict) and str(att.get("url") or "").lower().endswith(".pdf"):
                pdf_url = safe_url(att.get("url"))
                break

    # Idempotent skip if non-empty archive already exists
    if not force and out_path.is_file() and out_path.stat().st_size > 150:
        existing_meta = parse_frontmatter_quick(out_path.read_text(encoding="utf-8", errors="replace"))
        return ArchiveResult(
            project_key=project_key,
            title=title,
            url=url,
            archive_path=out_path,
            relative_path=rel_path,
            fetched_via=str(existing_meta.get("fetched_via") or "cached"),
            local_attachments=list(existing_meta.get("local_attachments") or []),
            pdf_url=str(existing_meta.get("pdf_url") or pdf_url),
            skipped_existing=True,
        )

    body_md = ""
    fetched_via = "metadata_fallback"
    local_attachments: list[str] = []
    err_msg: str | None = None

    host = (urllib.parse.urlsplit(url).hostname or "").lower()

    # Special Case 1: std.samr.gov.cn (official detail metadata + PDF downloads)
    if "std.samr.gov.cn" in host:
        all_attachments = list(item.get("attachments") or [])
        samr_md = ""
        try:
            d_resp = fetcher(
                url,
                method="GET",
                headers={"Referer": "https://std.samr.gov.cn/"},
                timeout=timeout,
                retries=1,
            )
            if d_resp.status_code == 200 and d_resp.text:
                samr_md, parsed_detail = _format_samr_markdown(item, d_resp.text, url)
                all_attachments = dedupe_attachments(all_attachments + list(parsed_detail.get("attachments") or []))
                if parsed_detail.get("drafting_orgs"):
                    item = dict(item)
                    item["drafting_orgs"] = dedupe_str_list(
                        list(item.get("drafting_orgs") or []) + list(parsed_detail["drafting_orgs"])
                    )
        except HttpFetchError as exc:
            err_msg = str(exc)

        if all_attachments:
            local_attachments = _download_samr_pdfs(
                all_attachments, sdir, file_prefix, fetcher=fetcher, timeout=timeout
            )

        if samr_md and len(samr_md) >= 120:
            body_md = samr_md
            fetched_via = "samr_detail"
        else:
            # Try Jina as secondary for SAMR if direct detail fetch failed
            if _last_jina_ts is not None and jina_delay > 0:
                elapsed = time.monotonic() - _last_jina_ts[0]
                if elapsed < jina_delay:
                    time.sleep(jina_delay - elapsed)
            if _last_jina_ts is not None:
                _last_jina_ts[0] = time.monotonic()
            jina_md = _fetch_via_jina(url, fetcher, timeout=timeout)
            if jina_md:
                body_md = jina_md
                fetched_via = "jina"

    # Special Case 2 & General Cascade: Jina -> defuddle -> direct HTML (+ arXiv structured parser)
    if not body_md and url:
        if _last_jina_ts is not None and jina_delay > 0 and _last_jina_ts[0] > 0:
            elapsed = time.monotonic() - _last_jina_ts[0]
            if elapsed < jina_delay:
                time.sleep(jina_delay - elapsed)
        if _last_jina_ts is not None:
            _last_jina_ts[0] = time.monotonic()

        jina_md = _fetch_via_jina(url, fetcher, timeout=timeout)
        if jina_md:
            body_md = jina_md
            fetched_via = "jina"
        else:
            defuddle_md = _fetch_via_defuddle(url, fetcher, timeout=min(timeout, 10))
            if defuddle_md:
                body_md = defuddle_md
                fetched_via = "defuddle"
            else:
                direct_md, raw_html = _fetch_via_direct(url, fetcher, timeout=min(timeout, 20))
                if arxiv_m and raw_html:
                    body_md = _extract_arxiv_markdown(raw_html, url, pdf_url, item)
                    fetched_via = "direct_html"
                elif direct_md:
                    body_md = direct_md
                    fetched_via = "direct_html"

    if not body_md:
        body_md = _build_metadata_fallback_body(item, pdf_url=pdf_url)
        fetched_via = "metadata_fallback"
    elif arxiv_m and pdf_url and pdf_url not in body_md:
        body_md = f"> arXiv PDF: {pdf_url}\n\n{body_md}"

    frontmatter = _render_frontmatter(
        {
            "title": title,
            "project_key": project_key,
            "track": item.get("track") or "",
            "level": item.get("level") or "",
            "std_code": item.get("std_code") or "",
            "plan_code": item.get("plan_code") or "",
            "status": item.get("status") or "",
            "org": item.get("org") or "",
            "source_name": item.get("source_name") or "",
            "published_at": item.get("published_at") or "",
            "url": url,
            "pdf_url": pdf_url,
            "fetched_via": fetched_via,
            "archived_at": now_iso(),
            "tags": list(item.get("tags") or []),
            "local_attachments": local_attachments,
        }
    )

    full_doc = f"{frontmatter}\n\n{body_md.strip()}\n"
    tmp_path = out_path.with_name(f".{out_path.name}.tmp.{os.getpid()}")
    tmp_path.write_text(full_doc, encoding="utf-8")
    os.replace(tmp_path, out_path)

    return ArchiveResult(
        project_key=project_key,
        title=title,
        url=url,
        archive_path=out_path,
        relative_path=rel_path,
        fetched_via=fetched_via,
        local_attachments=local_attachments,
        pdf_url=pdf_url,
        skipped_existing=False,
        error=err_msg,
    )


def archive_items(
    items: list[dict[str, Any]],
    sources_dir: str | Path,
    *,
    fetcher: Fetcher = http_fetch,
    force: bool = False,
    jina_delay: float = 1.0,
    timeout: int = 25,
) -> list[ArchiveResult]:
    """Archive a ranked list of items sequentially with gentle Jina pacing."""
    last_jina_ts = [0.0]
    results: list[ArchiveResult] = []
    for idx, item in enumerate(items, start=1):
        rank = int(item.get("rank") or idx)
        res = archive_item(
            item,
            sources_dir,
            rank=rank,
            fetcher=fetcher,
            force=force,
            jina_delay=jina_delay,
            timeout=timeout,
            _last_jina_ts=last_jina_ts,
        )
        results.append(res)
    return results

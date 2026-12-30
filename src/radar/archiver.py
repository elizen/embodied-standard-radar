"""AI-first full-text Markdown & PDF archiver (Python 3 stdlib only)."""
from __future__ import annotations; import contextlib, html, json, os, re, time, urllib.parse; from dataclasses import field, make_dataclass; from pathlib import Path
from typing import Any; from .adapters import DEFAULT_USER_AGENT, Fetcher, HttpFetchError, http_fetch, parse_samr_detail_html
from .models import clean_text, dedupe_attachments, dedupe_str_list, now_iso, safe_url, strip_html
MIN_CONTENT_CHARS, MAX_BODY_CHARS, MAX_PDF_BYTES = 200, 120_000, 15 * 1024 * 1024
_BLOCKED = tuple(("just a moment...|attention required! | cloudflare|verify you are human|enable javascript and cookies to continue"
                  "|please complete the security check|warning: target url returned error 403|warning: target url returned error 404"
                  "|warning: target url returned error 5|target url returned error 403|target url returned error 429|403 forbidden"
                  "|429 too many requests|access denied|robot check|checking if the site connection is secure").split("|"))
_SLUG_RE, _DASH_RE = re.compile(r"[^\u4e00-\u9fffA-Za-z0-9_-]+"), re.compile(r"-{2,}"); _ARXIV_ID_RE = re.compile(r"arxiv\.org/(?:abs|pdf|html)/([0-9]{4}\.[0-9]{4,5}(?:v\d+)?)", re.I)
_MAIN_RES = (re.compile(r"<article\b[^>]*>(.*?)</article>", re.I | re.S), re.compile(r"<main\b[^>]*>(.*?)</main>", re.I | re.S))
_BODY_RE = re.compile(r"<body\b[^>]*>(.*?)</body>", re.I | re.S)
_SKIP_EL_RE = re.compile(r"<(script|style|noscript|svg|iframe|nav|footer|aside|form|button)\b[^>]*>.*?</\1>|<!--.*?-->", re.I | re.S)
_SAMR_KV_RE = re.compile(r"<(?:t[hd]|dt)[^>]*>(.*?)</(?:t[hd]|dt)>\s*<(?:td|dd)[^>]*>(.*?)</(?:td|dd)>", re.I | re.S)
_ARXIV_RES = {k: re.compile(rf"""<{tg}\b[^>]*class\s*=\s*["'][^"']*{cl}[^"']*["'][^>]*>(.*?)</{tg}>""", re.I | re.S)
              for k, tg, cl in (("abstract", "blockquote", "abstract"), ("authors", "div", "authors"),
                                ("subjects", "td", r"tablecell\s+subjects"), ("comments", "td", r"tablecell\s+comments"))}
_SAMR_META = (("标准号", "stdCode", "std_code"), ("计划号", "planCode", "plan_code"), ("中文名称", "cnName", "title"),
              ("英文名称", "enName", ""), ("当前状态", "stateName", "status"), ("发布日期", "issueDate", "published_at"),
              ("实施日期", "actDate", ""), ("归口单位", "tcName", "org"), ("主管部门", "chargeDept", ""), ("ICS 分类", "ics", ""), ("CCS 分类", "ccs", ""))
_FM_KEYS = ("title", "project_key", "track", "level", "std_code", "plan_code", "status", "org", "source_name", "published_at", "url", "pdf_url", "fetched_via", "archived_at")
ArchiveResult = make_dataclass("ArchiveResult", ["project_key", "title", "url", "archive_path", "relative_path", "fetched_via",
    ("local_attachments", list[str], field(default_factory=list)), ("pdf_url", str, ""),
    ("skipped_existing", bool, False), ("error", str | None, None),
], module=__name__)
def _atomic_write(path: Path, data: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True); tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp.write_bytes(data) if isinstance(data, bytes) else tmp.write_text(data, encoding="utf-8"); os.replace(tmp, path)
def safe_slug(text: str, max_len: int = 44) -> str:
    s = _DASH_RE.sub("-", _SLUG_RE.sub("-", clean_text(text)).strip("-_"))
    return (s[:max_len].rstrip("-_") if len(s) > max_len else s) or "item"
_blocked = lambda txt, mc=MIN_CONTENT_CHARS: len(s := (txt or "").strip()) < mc or any(p in s[:1600].lower() for p in _BLOCKED)
def _chunk_to_md(chunk: str, base_url: str) -> str:
    def _lnk(m: re.Match[str]) -> str:
        h, lb = html.unescape(m.group(1).strip()), clean_text(m.group(2))
        u = "" if (not lb or h.lower().startswith(("javascript:", "mailto:", "#"))) else safe_url(urllib.parse.urljoin(base_url, h) if base_url else h)
        return f"[{lb}]({u})" if u else lb
    cells = lambda h: [clean_text(c) for c in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", h, re.I | re.S)]; s = _SKIP_EL_RE.sub("", chunk)
    for pat, rep in ((r"<pre\b[^>]*>(.*?)</pre>", lambda m: f"\n\n```\n{html.unescape(re.sub(r'<[^>]+>', '', m.group(1))).strip()}\n```\n\n"),
        (r"<code\b[^>]*>(.*?)</code>", lambda m: f"`{clean_text(m.group(1))}`"),
        (r"""<a\b[^>]*\bhref\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""", _lnk),
        (r"<tr\b[^>]*>(.*?)</tr>", lambda m: ("\n| " + " | ".join(cs) + " |") if any(cs := cells(m.group(1))) else ""),
        (r"<h([1-6])\b[^>]*>(.*?)</h\1>", lambda m: f"\n\n{'#' * min(int(m.group(1)), 4)} {clean_text(m.group(2))}\n\n"),
        (r"<li\b[^>]*>", "\n- "), (r"<blockquote\b[^>]*>", "\n\n> "), (r"<hr\b[^>]*>", "\n\n---\n\n"),
        (r"<br\b[^>]*>", "\n"), (r"</?(?:p|div|section|article|blockquote)\b[^>]*>", "\n\n"),
    ):
        s = re.sub(pat, rep, s, flags=re.I | re.S)
    lines = (re.sub(r"[ \t]+", " ", ln).strip() for ln in html.unescape(re.sub(r"<[^>]+>", " ", s)).splitlines())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
def html_to_markdown(html_text: str, base_url: str = "") -> str:
    if not html_text:
        return ""
    reg = next((m.group(1) for rx in _MAIN_RES if (m := rx.search(html_text)) and len(strip_html(m.group(1))) >= 240), None)
    reg = reg if reg is not None else (bm.group(1) if (bm := _BODY_RE.search(html_text)) else html_text); md = _chunk_to_md(reg, base_url)
    use_f = len(md) < MIN_CONTENT_CHARS and reg is not html_text and len(full := _chunk_to_md(html_text, base_url)) > len(md)
    return (full if use_f else md)[:MAX_BODY_CHARS]
def _format_samr_md(item: dict[str, Any], dhtml: str, durl: str) -> tuple[str, dict[str, Any]]:
    parsed = parse_samr_detail_html(dhtml, durl); sd, seen = (parsed.get("script_data") or {}), set()
    rows = [(lb, clean_text(sd.get(sk) or (item.get(ik) if ik else ""))) for lb, sk, ik in _SAMR_META]
    rows += [(k, v) for m in _SAMR_KV_RE.finditer(dhtml) for k, v in [(clean_text(m.group(1)).rstrip("：:"), clean_text(m.group(2)))]
             if k and v and len(k) <= 24 and len(v) <= 800 and v not in ("-", "无", "N/A")]
    lines = [f"# {clean_text(item.get('title'))}", "", "## 标准官方元数据（std.samr.gov.cn）", "", "| 字段 | 内容 |", "| :--- | :--- |",
             *(f"| {k} | {v} |" for k, v in rows if v and not (k in seen or seen.add(k)))]  # type: ignore[func-returns-value]
    if dr := dedupe_str_list(list(item.get("drafting_orgs") or []) + list(parsed.get("drafting_orgs") or [])):
        lines.extend(["", "## 主要起草单位", "", *(f"- {o}" for o in dr)])
    for h, v in (("主要起草人", parsed.get("main_drafters")), ("标准范围 / 简介", sd.get("scope") or sd.get("stdScope")), ("雷达摘要", item.get("summary"))):
        if txt := clean_text(v or ""):
            lines.extend(["", f"## {h}", "", txt])
    if len(b := html_to_markdown(dhtml, base_url=durl)) >= 120:
        lines.extend(["", "## 详情页提取正文", "", b[:12000]])
    return "\n".join(lines).strip(), parsed
def _download_pdfs(atts: list[dict[str, str]], sdir: Path, pfx: str, fetcher: Fetcher, to: int) -> list[str]:
    out, seen, idx = [], set(), 0; hdrs = {"Referer": "https://std.samr.gov.cn/", "Accept": "application/pdf,application/octet-stream,*/*;q=0.8"}
    for att in dedupe_attachments(atts):
        if not (u := att.get("url") or "") or u in seen:
            continue
        seen.add(u); lb, low = clean_text(att.get("label") or ""), u.lower(); sfx = ("draft" if ("征求意见" in lb or "draft" in low or "rfc" in low)
               else "explanation" if ("编制说明" in lb or "explanation" in low or "coi" in low) else "")
        if not sfx:
            idx, sfx = idx + 1, f"att{idx + 1}"
        fn, fp = f"{pfx}_{sfx}.pdf", sdir / f"{pfx}_{sfx}.pdf"
        if fp.is_file() and fp.stat().st_size > 500:
            out.append(fn)
            continue
        with contextlib.suppress(HttpFetchError):
            r = fetcher(u, method="GET", timeout=to, retries=1, headers=hdrs); ct = (r.headers.get("content-type") or "").lower()
            if (r.raw_bytes.startswith(b"%PDF") or ("application/pdf" in ct and len(r.raw_bytes) > 500)) and len(r.raw_bytes) <= MAX_PDF_BYTES:
                _atomic_write(fp, r.raw_bytes); out.append(fn)
    return out
def parse_frontmatter_quick(md_text: str) -> dict[str, Any]:
    res: dict[str, Any] = {"fetched_via": "", "local_attachments": [], "pdf_url": ""}
    if not md_text.startswith("---\n") or (end := md_text.find("\n---\n", 4)) == -1:
        return res
    vo, cur = (lambda s: str(json.loads(s)) if s.startswith('"') else s.strip("\"'")), None
    for ln in md_text[4:end].splitlines():
        if ln.startswith("  - ") and cur:
            res.setdefault(cur, []).append(vo(ln[4:].strip()))
        elif ":" in ln:
            k, rv = (p.strip() for p in ln.split(":", 1)); cur, res[k] = (k if rv == "" else None), ([] if rv in ("", "[]") else vo(rv))
    return res
def _proxy_md(pfx: str, u: str, fetcher: Fetcher, to: int, ret: int, tok: str = "") -> str | None:
    hdrs = {"User-Agent": DEFAULT_USER_AGENT, "Accept": "text/markdown, text/plain;q=0.9, */*;q=0.8",
            **({"Authorization": f"Bearer {tok}"} if tok else {})}
    with contextlib.suppress(HttpFetchError):
        r = fetcher(f"{pfx}{u}", method="GET", headers=hdrs, timeout=to, retries=ret)
        return None if (r.status_code != 200 or _blocked(r.text)) else r.text.strip()[:MAX_BODY_CHARS]
    return None
def archive_item(item: dict[str, Any], sources_dir: str | Path, *, rank: int = 1, fetcher: Fetcher = http_fetch,
                 force: bool = False, jina_delay: float = 1.0, timeout: int = 25, _last_jina_ts: list[float] | None = None) -> Any:
    sdir, pk = Path(sources_dir), str(item.get("project_key") or item.get("id") or f"item-{rank}"); sdir.mkdir(parents=True, exist_ok=True)
    title, url = clean_text(item.get("title") or pk), safe_url(item.get("url")); pfx = f"{rank:02d}_{safe_slug(title)}"; out_p, rel_p = sdir / f"{pfx}.md", f"sources/{pfx}.md"
    if ax := _ARXIV_ID_RE.search(url):
        pdf_u, url = f"https://arxiv.org/pdf/{ax.group(1)}", f"https://arxiv.org/abs/{ax.group(1)}"
    else:
        pdf_u = next((safe_url(a.get("url")) for a in (item.get("attachments") or [])
                      if isinstance(a, dict) and str(a.get("url") or "").lower().endswith(".pdf")), "")
    if not force and out_p.is_file() and out_p.stat().st_size > 150:
        m = parse_frontmatter_quick(out_p.read_text("utf-8", errors="replace"))
        return ArchiveResult(pk, title, url, out_p, rel_p, str(m.get("fetched_via") or "cached"),
                             list(m.get("local_attachments") or []), str(m.get("pdf_url") or pdf_u), True)
    body, via, latts, err = "", "metadata_fallback", [], None
    if "std.samr.gov.cn" in (urllib.parse.urlsplit(url).hostname or "").lower():
        atts = list(item.get("attachments") or [])
        try:
            dr = fetcher(url, method="GET", headers={"Referer": "https://std.samr.gov.cn/"}, timeout=timeout, retries=1)
            if dr.status_code == 200 and dr.text:
                smd, parsed = _format_samr_md(item, dr.text, url); atts = dedupe_attachments(atts + list(parsed.get("attachments") or []))
                body, via = (smd, "samr_detail") if len(smd) >= 120 else (body, via)
        except HttpFetchError as exc:
            err = str(exc)
        latts = _download_pdfs(atts, sdir, pfx, fetcher, timeout) if atts else []
    if not body and url:
        if _last_jina_ts is not None:
            if jina_delay > 0 and _last_jina_ts[0] > 0 and (el := time.monotonic() - _last_jina_ts[0]) < jina_delay:
                time.sleep(jina_delay - el)
            _last_jina_ts[0] = time.monotonic()
        if jmd := _proxy_md("https://r.jina.ai/", url, fetcher, timeout, 1, os.environ.get("JINA_API_KEY", "").strip()):
            body, via = jmd, "jina"
        elif dmd := _proxy_md("https://defuddle.md/", url, fetcher, min(timeout, 10), 0):
            body, via = dmd, "defuddle"
        else:
            r, rh = None, ""
            with contextlib.suppress(HttpFetchError):
                r = fetcher(url, method="GET", timeout=min(timeout, 20), retries=1); rh = r.text if r.status_code == 200 else ""
            if ax and rh:
                gr = lambda k: clean_text(m.group(1)) if (m := _ARXIV_RES[k].search(rh)) else ""
                ab = re.sub(r"^Abstract:\s*", "", gr("abstract"), flags=re.I) or clean_text(item.get("summary")) or "(摘要提取为空)"
                au = re.sub(r"^Authors:\s*", "", gr("authors") or clean_text(item.get("org")), flags=re.I)
                ps = (("arXiv 页面", url), ("PDF 链接", pdf_u), ("作者", au), ("学科分类", gr("subjects")), ("备注", gr("comments")))
                body, via = "\n".join([f"# {title}", "", *(f"- **{k}**：{v}" for k, v in ps if v), "", "## Abstract", "", ab]), "direct_html"
            elif rh and not _blocked(d_md := html_to_markdown(rh, base_url=(r.url if r else "") or url), 140):
                body, via = d_md, "direct_html"
    if not body:
        pub_s = clean_text(item.get("published_at") or str(item.get("first_seen") or "")[:10])
        ps = [("来源", clean_text(item.get("source_name"))), ("赛道", clean_text(item.get("track"))), ("发布日期", pub_s),
              ("状态", clean_text(item.get("status"))), ("归口/机构", clean_text(item.get("org"))), ("原始链接", url),
              *((k, clean_text(v) if k != "PDF 链接" else v) for k, v in
                (("标准号", item.get("std_code")), ("计划号", item.get("plan_code")), ("PDF 链接", pdf_u)) if v),
              *((("起草单位", "、".join(str(x) for x in item["drafting_orgs"])),) if item.get("drafting_orgs") else ())]
        sl = ["", "## 摘要", "", clean_text(item["summary"])] if item.get("summary") else []; hdr = "> 原文抓取受限或页面内容较短，以下保留权威元数据与雷达摘要。"
        body, via = "\n".join([f"# {title}", "", hdr, "", *(f"- **{k}**：{v}" for k, v in ps), *sl]), "metadata_fallback"
    elif ax and pdf_u and pdf_u not in body:
        body = f"> arXiv PDF: {pdf_u}\n\n{body}"
    meta = {**{k: item.get(k) or "" for k in ("track", "level", "std_code", "plan_code", "status", "org", "source_name", "published_at")},
            "title": title, "project_key": pk, "url": url, "pdf_url": pdf_u, "fetched_via": via, "archived_at": now_iso(),
            "tags": list(item.get("tags") or []), "local_attachments": latts}
    q = lambda v: json.dumps(str("" if v is None else v), ensure_ascii=False)
    fml = ["---", *(f"{k}: {q(meta.get(k) or '')}" for k in _FM_KEYS if not (k == "pdf_url" and not meta.get(k))),
           *(ln for lk in ("tags", "local_attachments")
             for ln in ([f"{lk}: []"] if not meta[lk] else [f"{lk}:", *(f"  - {q(v)}" for v in meta[lk])]))]
    _atomic_write(out_p, "\n".join([*fml, "---", "", body.strip()]) + "\n")
    return ArchiveResult(pk, title, url, out_p, rel_p, via, latts, pdf_u, False, err)
def archive_items(items: list[dict[str, Any]], sources_dir: str | Path, *, fetcher: Fetcher = http_fetch,
                  force: bool = False, jina_delay: float = 1.0, timeout: int = 25) -> list[Any]:
    ts = [0.0]
    return [archive_item(it, sources_dir, rank=int(it.get("rank") or i), fetcher=fetcher, force=force,
                         jina_delay=jina_delay, timeout=timeout, _last_jina_ts=ts) for i, it in enumerate(items, 1)]

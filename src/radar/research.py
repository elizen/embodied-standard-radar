"""Deep research utilities for Embodied AI & Standard Radar (pure Python 3 stdlib)."""
from __future__ import annotations; import contextlib, html, json, re, shutil, subprocess, tempfile, xml.etree.ElementTree as ET; from datetime import datetime
from pathlib import Path; from typing import Any; from .adapters import DEFAULT_USER_AGENT, Fetcher, HttpFetchError, http_fetch
from .archiver import MAX_PDF_BYTES, _atomic_write, safe_slug; from .models import clean_text, now_iso, safe_url; PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LIBRARY_DIR = PROJECT_ROOT / "library"; DEFAULT_RESEARCH_SOURCES_DIR = DEFAULT_LIBRARY_DIR / "research" / "sources"
DEFAULT_THESES_PATH = DEFAULT_LIBRARY_DIR / "dossiers" / "theses.json"
_YT_BARE_RE, _ARXIV_ID_RE = re.compile(r"[A-Za-z0-9_-]{11}"), re.compile(r"([0-9]{4}\.[0-9]{4,5}(?:v\d+)?)", re.I)
_YT_ID_RE = re.compile(r"(?:youtube\.com/(?:watch\?v=|embed/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})")
_VTT_RE = re.compile(r"^(?:(\d{2}):)?(\d{2}):(\d{2})\.(\d{3})\s*-->\s*(?:(\d{2}):)?(\d{2}):(\d{2})\.(\d{3})")
_TAG_RE, _WS_RE, _NL_RE = re.compile(r"<[^>]+>"), re.compile(r"\s+"), re.compile(r"\n{3,}")
_HTML_TTL_RE, _YT_SFX_RE = re.compile(r"<title>(.*?)</title>", re.I | re.S), re.compile(r"\s*-\s*YouTube\s*$")
_CITE_RE, _PROSE_RE = re.compile(r"\[\d+\]"), re.compile(r"^\s*results\s+(?:on|in|for|of|show|indicate)\b", re.I)
_ARXIV_H1_RE, _HPFX = re.compile(r'<h1[^>]*class="[^"]*title[^"]*"[^>]*>(.*?)</h1>', re.I | re.S), r"^\s*(?:\d+(?:\.\d+)*|[IVX]+)?[\.\s]*"
_SEC_RULES = tuple((k, re.compile(p, re.I)) for k, p in (
    ("abstract", r"^\s*abstract\s*$"),
    ("method", _HPFX + r"(?:method(?:ology|s)?|approach|framework|system\s+(?:design|overview)|architecture|problem\s+formulation|design|implementation)\b"),
    ("experiments", _HPFX + r"(?:experiments?|experimental\s+(?:setup|results)|evaluation|empirical\s+(?:study|results)|results|ablations?|ablation\s+study|real-?world\s+experiments?)\b"),
    ("limitations", _HPFX + r"(?:limitations?|discussion|failure\s+(?:modes|cases|analysis)|challenges|threats\s+to\s+validity)\b"),
    ("conclusion", _HPFX + r"(?:conclusions?|concluding\s+remarks|summary\s+and\s+(?:conclusion|future\s+work))\b"),
    ("stop", _HPFX + r"(?:references|bibliography|acknowledg(?:e)?ments?|appendix)\b"),
)); _LENS_MAP = {a: r for r in (("agi", "agi_to_ceiling", "AI 与大模型"), ("tech_industry", "tech_to_industry", "技术与量产"),
                            ("market", "market_to_reality", "出货与融资"), ("standard_policy", "standard_to_policy", "政策与标准"))
             for a in (r[0], r[1])}
extract_youtube_id = lambda u: s if _YT_BARE_RE.fullmatch(s := str(u or "").strip()) else (m.group(1) if (m := _YT_ID_RE.search(s)) else "")
extract_arxiv_id = lambda u: m.group(1) if (m := _ARXIV_ID_RE.search(str(u or "").strip())) else ""
_fmt_ts = lambda sec: f"{sec // 3600:02d}:{(sec % 3600) // 60:02d}:{sec % 60:02d}" if sec >= 3600 else f"{sec // 60:02d}:{sec % 60:02d}"
def _merge_segs(chunks: list[tuple[int, str]], win: int, *, dedupe_tail: bool = False) -> list[dict[str, Any]]:
    if win <= 0:
        return [{"start_sec": s, "timestamp": _fmt_ts(s), "text": t} for s, t in chunks]
    out: list[dict[str, Any]] = []
    for s, txt in chunks:
        if not out or (s - out[-1]["start_sec"]) >= win:
            out.append({"start_sec": s, "timestamp": _fmt_ts(s), "text": txt})
        elif not (dedupe_tail and out[-1]["text"].endswith(txt)):
            out[-1]["text"] = f"{out[-1]['text']} {txt}".strip()
    return out
def parse_vtt_transcript(vtt_text: str, *, merge_window_sec: int = 30) -> list[dict[str, Any]]:
    cues, lines = [], (vtt_text or "").replace("\r\n", "\n").replace("\r", "\n").splitlines(); i, n = 0, len(lines)
    while i < n:
        if not (tm := _VTT_RE.match(lines[i].strip())):
            i += 1
            continue
        sec, i, buf = int(tm.group(1) or 0) * 3600 + int(tm.group(2) or 0) * 60 + int(tm.group(3) or 0), i + 1, []
        while i < n and lines[i].strip():
            if (c := html.unescape(_TAG_RE.sub("", lines[i])).strip()) and not c.startswith("NOTE"):
                buf.append(c)
            i += 1
        cues.extend([(sec, txt)] if (txt := _WS_RE.sub(" ", " ".join(buf)).strip()) else [])
    deduped, prev = [], ""
    for sec, cue in cues:
        if cue != prev:
            pw, cw = prev.split(), cue.split(); ov = 0 if (not prev or cue.startswith(prev)) else next((k for k in range(min(len(pw), len(cw), 18), 0, -1) if pw[-k:] == cw[:k]), 0)
            delta = cue[len(prev):].strip() if (prev and cue.startswith(prev)) else (" ".join(cw[ov:]).strip() if ov else cue); prev = cue
            deduped.extend([(sec, delta)] if delta else [])
    return _merge_segs(deduped, merge_window_sec)
def parse_timedtext_xml(xml_text: str, *, merge_window_sec: int = 30) -> list[dict[str, Any]]:
    if not xml_text or ("<transcript" not in xml_text and "<timedtext" not in xml_text):
        return []
    with contextlib.suppress(ET.ParseError):
        raw = [(int(v / 1000) if tag == "p" else int(v), txt)
               for node in ET.fromstring(xml_text).iter() if (tag := node.tag.split("}")[-1].lower()) in ("text", "p")
               if (rs := (node.attrib.get("start") or node.attrib.get("t") or "0")).replace(".", "", 1).isdigit()
               for v in [float(rs)] if (txt := _WS_RE.sub(" ", html.unescape("".join(node.itertext()))).strip())]
        return _merge_segs(raw, merge_window_sec, dedupe_tail=True)
    return []
def _extract_caption_tracks_from_html(watch_html: str) -> list[dict[str, Any]]:
    idx = watch_html.find('"captionTracks":'); start = watch_html.find("[", idx + 16) if idx != -1 else -1
    with contextlib.suppress(json.JSONDecodeError):
        if start != -1 and isinstance(trs := json.JSONDecoder().raw_decode(watch_html, start)[0], list):
            return [t for t in trs if isinstance(t, dict) and t.get("baseUrl")]
    return []
def _yaml_fm(meta: dict[str, Any]) -> str:
    q = lambda v: json.dumps(str(v or ""), ensure_ascii=False); rows = [ln for k, v in meta.items()
            for ln in (([f"{k}: []"] if not v else [f"{k}:", *(f"  - {q(x)}" for x in v)]) if isinstance(v, list) else [f"{k}: {q(v)}"])]
    return "\n".join(["---", *rows, "---"])
def fetch_youtube_transcript(url_or_id: str, *, output_dir: str | Path | None = None, title: str = "", published_at: str = "",
                             langs: tuple[str, ...] = ("en", "zh-Hans", "zh"), fetcher: Fetcher = http_fetch,
                             use_ytdlp: bool = True, timeout: int = 90) -> dict[str, Any]:
    if not (vid := extract_youtube_id(url_or_id)):
        raise ValueError(f"无法识别有效的 YouTube 视频链接或 ID: {url_or_id}")
    wurl, segs, via, lang, err, ttl = f"https://www.youtube.com/watch?v={vid}", [], "", "", "", clean_text(title)
    if use_ytdlp and (ytbin := shutil.which("yt-dlp")):
        with tempfile.TemporaryDirectory(prefix="radar_ytdlp_") as td, contextlib.suppress(subprocess.TimeoutExpired, OSError):
            tp = Path(td); p = subprocess.run([ytbin, "--no-warnings", "--skip-download", "--write-sub", "--write-auto-sub",
                                "--sub-lang", ",".join(langs), "--sub-format", "vtt", "--write-info-json",
                                "-o", str(tp / "%(id)s.%(ext)s"), wurl], capture_output=True, text=True, timeout=timeout, check=False)
            if (inf := tp / f"{vid}.info.json").is_file():
                with contextlib.suppress(OSError, json.JSONDecodeError):
                    d = json.loads(inf.read_text("utf-8")); ttl, ud = (ttl or clean_text(d.get("title") or "")), str(d.get("upload_date") or "")
                    published_at = published_at or (f"{ud[:4]}-{ud[4:6]}-{ud[6:8]}" if len(ud) == 8 and ud.isdigit() else "")
            vtts = sorted(tp.glob(f"{vid}*.vtt")); fb = (vtts[0], vtts[0].name.split(".")[-2] if len(vtts[0].name.split(".")) >= 3 else "unknown") if vtts else (None, "")
            vf, lang = next(((f, lg) for lg in langs for f in vtts if f".{lg}." in f.name), fb)
            if vf and (segs := parse_vtt_transcript(vf.read_text("utf-8", errors="replace"))):
                via = "yt-dlp"
            elif p.returncode != 0:
                err = (p.stderr or p.stdout or "").strip()[:300]
    if not segs:
        try:
            hdrs = {"User-Agent": DEFAULT_USER_AGENT, "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8"}; r = fetcher(wurl, method="GET", timeout=25, retries=1, headers=hdrs)
            if r.status_code == 200 and r.text:
                ttl = ttl or (clean_text(_YT_SFX_RE.sub("", html.unescape(tm.group(1)))) if (tm := _HTML_TTL_RE.search(r.text)) else ""); trs = _extract_caption_tracks_from_html(r.text)
                tr = next((t for lg in langs for m in (1, 0) for t in trs
                           if str(t.get("languageCode") or "").lower() == lg.lower() and (not m or t.get("kind") != "asr")),
                          trs[0] if trs else None)
                if tr and (ttr := fetcher(str(tr["baseUrl"]).replace("\\u0026", "&"), method="GET", timeout=20, retries=1)).status_code == 200:
                    if segs := parse_timedtext_xml(ttr.text):
                        lang, via = str(tr.get("languageCode") or "unknown"), "caption_tracks_xml"
        except HttpFetchError as exc:
            err = err or str(exc)
    fttl, dpfx = (ttl or vid), (published_at[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", published_at or "") else datetime.now().strftime("%Y-%m-%d"))
    out_p = (Path(output_dir) if output_dir else (DEFAULT_RESEARCH_SOURCES_DIR / "transcripts")) / f"{dpfx}_{vid}_{safe_slug(fttl, 36)}.md"; chars = sum(len(s["text"]) for s in segs)
    if segs:
        ml, tot = [], 0
        for s in segs:
            tot += len(ln := f"**[{s['timestamp']}]** {s['text']}") + 2
            if tot > 180_000:
                ml.append("\n... (transcript truncated at safety limit)")
                break
            ml.extend([ln, ""])
        fm = _yaml_fm({"title": fttl, "video_id": vid, "url": wurl, "published_at": published_at or dpfx, "language": lang,
                       "fetched_via": via, "segments": len(segs), "chars": chars, "extracted_at": now_iso()})
        ms = f"- **视频链接**：{wurl}\n- **字幕语言**：{lang or '-'}（通道：`{via}`）\n- **段落数**：{len(segs)} | **正文字数**：{chars}"
        _atomic_write(out_p, f"{fm}\n\n# {fttl}\n\n{ms}\n\n## 字幕全文\n\n{chr(10).join(ml).strip()}\n")
    return {"ok": bool(segs), "video_id": vid, "title": fttl, "url": wurl, "published_at": published_at or dpfx,
            "language": lang, "fetched_via": via or "failed", "segments_count": len(segs), "chars": chars,
            "output_path": str(out_p) if segs else "", "error": "" if segs else (err or "未找到可用字幕")}
def parse_paper_sections(full_text: str) -> dict[str, str]:
    secs: dict[str, list[str]] = {k: [] for k in ("abstract", "method", "experiments", "limitations", "conclusion")}; cur: str | None = None
    for rl in (full_text or "").replace("\r\n", "\n").replace("\r", "\n").splitlines():
        if not (s := rl.strip()):
            secs[cur].extend([""] if (cur and secs[cur]) else [])
        elif len(s) <= 90 and not s.endswith(".") and not _CITE_RE.search(s) and (
            m := next((k for k, pat in _SEC_RULES if pat.match(s) and not (k == "experiments" and _PROSE_RE.match(s))), None)
        ):
            cur = None if m == "stop" else m
            if cur:
                secs[cur].append(f"### {s}")
        elif cur:
            secs[cur].append(s)
    return {k: _NL_RE.sub("\n\n", "\n".join(b)).strip()[:18_000] for k, b in secs.items()}
def extract_arxiv_pdf_sections(arxiv_url_or_id: str, *, output_dir: str | Path | None = None, title: str = "",
                               fetcher: Fetcher = http_fetch, timeout: int = 45) -> dict[str, Any]:
    if not (aid := extract_arxiv_id(arxiv_url_or_id)):
        raise ValueError(f"无法识别有效的 arXiv 链接或编号: {arxiv_url_or_id}")
    abs_u, pdf_u, ttl = f"https://arxiv.org/abs/{aid}", f"https://arxiv.org/pdf/{aid}.pdf", clean_text(title)
    if not ttl:
        with contextlib.suppress(HttpFetchError):
            if (ar := fetcher(abs_u, method="GET", timeout=20, retries=1)).status_code == 200 and (tm := _ARXIV_H1_RE.search(ar.text or "")):
                ttl = clean_text(re.sub(r"^Title:\s*", "", _TAG_RE.sub(" ", html.unescape(tm.group(1)))))
    fttl = ttl or aid; fail = lambda e: {"ok": False, "arxiv_id": aid, "title": fttl, "abs_url": abs_u, "pdf_url": pdf_u,
                      "sections": {}, "output_path": "", "error": e}
    if not (pbin := shutil.which("pdftotext")):
        return fail("系统未安装 pdftotext（poppler），跳过 PDF 全文解析")
    try:
        r = fetcher(pdf_u, method="GET", headers={"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/pdf,*/*;q=0.8"},
                    timeout=timeout, retries=1)
    except HttpFetchError as exc:
        return fail(f"PDF 下载失败: {exc}")
    if not r.raw_bytes.startswith(b"%PDF") or len(r.raw_bytes) > MAX_PDF_BYTES:
        return fail(f"响应不是有效 PDF 或超出体积上限 ({len(r.raw_bytes)} bytes)")
    with tempfile.TemporaryDirectory(prefix="radar_arxiv_") as td:
        (pp := Path(td) / f"{aid}.pdf").write_bytes(r.raw_bytes)
        run_p = lambda *fl: subprocess.run([pbin, *fl, str(pp), "-"], capture_output=True, text=True, timeout=timeout, check=False)
        try:
            p = run_p()
        except (subprocess.TimeoutExpired, OSError) as exc:
            return fail(f"pdftotext 执行失败: {exc}")
        if p.returncode != 0 or len((txt := p.stdout or "").strip()) < 200:
            return fail((p.stderr or "PDF 文本提取为空").strip()[:240])
        secs, rich = parse_paper_sections(txt), lambda d: sum(1 for v in d.values() if len(v) > 200)
        if rich(secs) < 2:
            with contextlib.suppress(subprocess.TimeoutExpired, OSError):
                if (pl := run_p("-layout")).returncode == 0 and pl.stdout and rich(ls := parse_paper_sections(pl.stdout)) > rich(secs):
                    secs, txt = ls, pl.stdout
    out_p = (Path(output_dir) if output_dir else (DEFAULT_RESEARCH_SOURCES_DIR / "papers")) / f"{aid}_{safe_slug(fttl, 36)}.md"
    fm = _yaml_fm({"title": fttl, "arxiv_id": aid, "abs_url": abs_u, "pdf_url": pdf_u,
                   "pdf_bytes": len(r.raw_bytes), "total_chars": len(txt), "extracted_at": now_iso()})
    sh = (("abstract", "Abstract"), ("method", "Method / Architecture"), ("experiments", "Experiments & Ablation"),
          ("limitations", "Limitations & Discussion"), ("conclusion", "Conclusion"))
    ls = [fm, "", f"# {fttl}", "", f"- **arXiv 页面**：{abs_u}", f"- **PDF 链接**：{pdf_u}", f"- **全文提取字符数**：{len(txt)}", "",
          *(x for k, lb in sh if (b := secs.get(k)) for x in (f"## {lb}", "", b, ""))]
    _atomic_write(out_p, "\n".join(ls).strip() + "\n")
    return {"ok": True, "arxiv_id": aid, "title": fttl, "abs_url": abs_u, "pdf_url": pdf_u,
            "total_chars": len(txt), "sections": {k: len(v) for k, v in secs.items()}, "output_path": str(out_p), "error": ""}
resolve_theses_path = lambda library_dir=None: (Path(library_dir) / "dossiers" / "theses.json") if library_dir else DEFAULT_THESES_PATH
def load_theses(library_dir: str | Path | None = None) -> dict[str, Any]:
    path, empty = resolve_theses_path(library_dir), {"version": 1, "updated_at": "", "theses": []}
    with contextlib.suppress(OSError, json.JSONDecodeError):
        if path.is_file() and isinstance(raw := json.loads(path.read_text("utf-8")), dict):
            cs = lambda vs: [c for x in (vs or []) if (c := clean_text(x))]; ce = lambda ls: [{"claim": cl, "source": clean_text(i.get("source") or ""),
                              "date": clean_text(i.get("date") or ""), "url": safe_url(i.get("url") or "")}
                             for i in (ls if isinstance(ls, list) else []) if isinstance(i, dict) and (cl := clean_text(i.get("claim") or ""))]
            out = []
            for e in (x for x in (raw.get("theses") or []) if isinstance(x, dict)):
                tid, ttl = clean_text(e.get("id") or e.get("slug") or ""), clean_text(e.get("title") or "")
                if not (tid and ttl):
                    continue
                cat, rlbl = clean_text(e.get("category") or "行业分歧"), clean_text(e.get("lens_label") or ""); hit = next((_LENS_MAP[k] for k in (clean_text(e.get("lens") or "").lower(),
                                                   clean_text(e.get("chain_id") or "").lower()) if k in _LENS_MAP), None)
                hay = f"{cat} {ttl}"; lk = ("standard_policy" if any(w in hay for w in ("标准", "合规", "OTA", "审计", "政策", "法规", "准入"))
                      else "market" if any(w in hay for w in ("商业", "ROI", "出货", "订单", "资本", "融资", "账本", "交付", "RaaS"))
                      else "tech_industry" if any(w in hay for w in ("硬件", "形态", "算力", "触觉", "灵巧手", "部组件", "供应链", "电芯", "自由度"))
                      else "agi")
                base = hit or _LENS_MAP[lk]; out.append({"id": tid, "slug": clean_text(e.get("slug") or tid), "lens": base[0],
                            "chain_id": (clean_text(e.get("chain_id") or "") or base[1]) if hit else base[1],
                            "lens_label": rlbl or base[2], "category": cat, "title": ttl,
                            **{k: clean_text(e.get(k) or df) for k, df in (("core_question", ""), ("verdict", ""), ("confidence", "中等"))},
                            "pro_evidence": ce(e.get("pro_evidence")), "counter_evidence": ce(e.get("counter_evidence")),
                            **{k: cs(e.get(k)) for k in ("open_questions", "watch_metrics", "related_standards")},
                            "updated_at": clean_text(e.get("updated_at") or raw.get("updated_at") or "")})
            return {"version": int(raw.get("version") or 1), "updated_at": clean_text(raw.get("updated_at") or ""), "theses": out}
    return empty
def save_theses(payload: dict[str, Any], library_dir: str | Path | None = None) -> Path:
    path = resolve_theses_path(library_dir); doc = {"version": int(payload.get("version") or 1),
           "updated_at": clean_text(payload.get("updated_at") or now_iso()[:10]), "theses": list(payload.get("theses") or [])}
    _atomic_write(path, json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    return path

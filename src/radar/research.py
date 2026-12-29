"""Deep research utilities for Embodied AI & Standard Radar (pure Python 3 stdlib)."""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any

from .adapters import DEFAULT_USER_AGENT, Fetcher, HttpFetchError, http_fetch
from .archiver import MAX_PDF_BYTES, safe_slug
from .models import clean_text, now_iso, safe_url

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LIBRARY_DIR = PROJECT_ROOT / "library"
DEFAULT_RESEARCH_SOURCES_DIR = DEFAULT_LIBRARY_DIR / "research" / "sources"
DEFAULT_THESES_PATH = DEFAULT_LIBRARY_DIR / "dossiers" / "theses.json"

_YT_BARE_ID_RE = re.compile(r"[A-Za-z0-9_-]{11}")
_YT_ID_RE = re.compile(r"(?:youtube\.com/(?:watch\?v=|embed/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})")
_ARXIV_ID_RE = re.compile(r"([0-9]{4}\.[0-9]{4,5}(?:v\d+)?)", re.IGNORECASE)
_VTT_TIME_RE = re.compile(r"^(?:(\d{2}):)?(\d{2}):(\d{2})\.(\d{3})\s*-->\s*(?:(\d{2}):)?(\d{2}):(\d{2})\.(\d{3})")
_TAG_RE, _WS_RE, _MULTI_NL_RE = re.compile(r"<[^>]+>"), re.compile(r"\s+"), re.compile(r"\n{3,}")
_HTML_TITLE_RE, _YT_SUFFIX_RE = re.compile(r"<title>(.*?)</title>", re.I | re.S), re.compile(r"\s*-\s*YouTube\s*$")
_ISO_DATE_PREFIX_RE, _CITE_BRACKET_RE = re.compile(r"^\d{4}-\d{2}-\d{2}"), re.compile(r"\[\d+\]")
_RESULTS_PROSE_RE = re.compile(r"^\s*results\s+(?:on|in|for|of|show|indicate)\b", re.I)
_ARXIV_H1_RE, _TITLE_PFX_RE = re.compile(r'<h1[^>]*class="[^"]*title[^"]*"[^>]*>(.*?)</h1>', re.I | re.S), re.compile(r"^Title:\s*")
_MAX_TRANSCRIPT_CHARS, _MAX_PAPER_SECTION_CHARS = 180_000, 18_000

_HEADING_PFX = r"^\s*(?:\d+(?:\.\d+)*|[IVX]+)?[\.\s]*"
_SECTION_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("abstract", re.compile(r"^\s*abstract\s*$", re.I)),
    ("method", re.compile(_HEADING_PFX + r"(?:method(?:ology|s)?|approach|framework|system\s+(?:design|overview)|architecture|problem\s+formulation|design|implementation)\b", re.I)),
    ("experiments", re.compile(_HEADING_PFX + r"(?:experiments?|experimental\s+(?:setup|results)|evaluation|empirical\s+(?:study|results)|results|ablations?|ablation\s+study|real-?world\s+experiments?)\b", re.I)),
    ("limitations", re.compile(_HEADING_PFX + r"(?:limitations?|discussion|failure\s+(?:modes|cases|analysis)|challenges|threats\s+to\s+validity)\b", re.I)),
    ("conclusion", re.compile(_HEADING_PFX + r"(?:conclusions?|concluding\s+remarks|summary\s+and\s+(?:conclusion|future\s+work))\b", re.I)),
    ("stop", re.compile(_HEADING_PFX + r"(?:references|bibliography|acknowledg(?:e)?ments?|appendix)\b", re.I)),
)
_LENS_BASE = (
    ("agi", "agi_to_ceiling", "AI 与大模型"),
    ("tech_industry", "tech_to_industry", "技术与量产"),
    ("market", "market_to_reality", "出货与融资"),
    ("standard_policy", "standard_to_policy", "政策与标准"),
)
_THESIS_LENS_CANONICAL = {alias: row for row in _LENS_BASE for alias in (row[0], row[1])}


def _write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def extract_youtube_id(url_or_id: str) -> str:
    raw = str(url_or_id or "").strip()
    return raw if _YT_BARE_ID_RE.fullmatch(raw) else (m.group(1) if (m := _YT_ID_RE.search(raw)) else "")


def extract_arxiv_id(url_or_id: str) -> str:
    return m.group(1) if (m := _ARXIV_ID_RE.search(str(url_or_id or "").strip())) else ""


def _format_ts(sec: int) -> str:
    hh, rem = divmod(sec, 3600)
    mm, ss = divmod(rem, 60)
    return f"{hh:02d}:{mm:02d}:{ss:02d}" if hh > 0 else f"{mm:02d}:{ss:02d}"


def _merge_segments(chunks: list[tuple[int, str]], window_sec: int, *, dedupe_tail: bool = False) -> list[dict[str, Any]]:
    if window_sec <= 0:
        return [{"start_sec": s, "timestamp": _format_ts(s), "text": t} for s, t in chunks]
    merged: list[dict[str, Any]] = []
    for s, txt in chunks:
        if not merged or (s - merged[-1]["start_sec"]) >= window_sec:
            merged.append({"start_sec": s, "timestamp": _format_ts(s), "text": txt})
        elif not (dedupe_tail and merged[-1]["text"].endswith(txt)):
            merged[-1]["text"] = f"{merged[-1]['text']} {txt}".strip()
    return merged


def parse_vtt_transcript(vtt_text: str, *, merge_window_sec: int = 30) -> list[dict[str, Any]]:
    if not vtt_text:
        return []
    raw_cues: list[tuple[int, str]] = []
    lines = vtt_text.replace("\r\n", "\n").replace("\r", "\n").splitlines()
    i, n = 0, len(lines)
    while i < n:
        tm = _VTT_TIME_RE.match(lines[i].strip())
        if not tm:
            i += 1
            continue
        start_sec = int(tm.group(1) or 0) * 3600 + int(tm.group(2) or 0) * 60 + int(tm.group(3) or 0)
        i += 1
        buf: list[str] = []
        while i < n and lines[i].strip():
            if (cleaned := html.unescape(_TAG_RE.sub("", lines[i])).strip()) and not cleaned.startswith("NOTE"):
                buf.append(cleaned)
            i += 1
        if text := _WS_RE.sub(" ", " ".join(buf)).strip():
            raw_cues.append((start_sec, text))

    deduped, prev_full = [], ""
    for start_sec, cue in raw_cues:
        if cue == prev_full:
            continue
        if prev_full and cue.startswith(prev_full):
            delta = cue[len(prev_full):].strip()
        elif prev_full:
            pw, cw = prev_full.split(), cue.split()
            overlap = next((k for k in range(min(len(pw), len(cw), 18), 0, -1) if pw[-k:] == cw[:k]), 0)
            delta = " ".join(cw[overlap:]).strip() if overlap else cue
        else:
            delta = cue
        prev_full = cue
        if delta:
            deduped.append((start_sec, delta))
    return _merge_segments(deduped, merge_window_sec)


def parse_timedtext_xml(xml_text: str, *, merge_window_sec: int = 30) -> list[dict[str, Any]]:
    if not xml_text or ("<transcript" not in xml_text and "<timedtext" not in xml_text):
        return []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    raw_items: list[tuple[int, str]] = []
    for node in root.iter():
        tag = node.tag.split("}")[-1].lower()
        if tag in ("text", "p"):
            try:
                val = float(node.attrib.get("start") or node.attrib.get("t") or "0")
                start_sec = int(val / 1000) if tag == "p" else int(val)
            except ValueError:
                start_sec = 0
            if txt := _WS_RE.sub(" ", html.unescape("".join(node.itertext()))).strip():
                raw_items.append((start_sec, txt))
    return _merge_segments(raw_items, merge_window_sec, dedupe_tail=True)


def _extract_caption_tracks_from_html(watch_html: str) -> list[dict[str, Any]]:
    idx = watch_html.find('"captionTracks":')
    start = watch_html.find("[", idx + 16) if idx != -1 else -1
    if start == -1:
        return []
    try:
        tracks, _ = json.JSONDecoder().raw_decode(watch_html, start)
    except json.JSONDecodeError:
        return []
    return [t for t in tracks if isinstance(t, dict) and t.get("baseUrl")] if isinstance(tracks, list) else []


def _choose_caption_track(tracks: list[dict[str, Any]], langs: tuple[str, ...]) -> dict[str, Any] | None:
    for lang in langs:
        low = lang.lower()
        for manual in (True, False):
            for t in tracks:
                if str(t.get("languageCode") or "").lower() == low and (not manual or t.get("kind") != "asr"):
                    return t
    return tracks[0] if tracks else None


def _render_yaml_frontmatter(meta: dict[str, Any]) -> str:
    q = lambda v: json.dumps(str(v or ""), ensure_ascii=False)
    lines = ["---"]
    for k, v in meta.items():
        lines.extend(([f"{k}: []"] if not v else [f"{k}:", *(f"  - {q(x)}" for x in v)]) if isinstance(v, list) else [f"{k}: {q(v)}"])
    return "\n".join([*lines, "---"])


def fetch_youtube_transcript(
    url_or_id: str, *, output_dir: str | Path | None = None, title: str = "", published_at: str = "",
    langs: tuple[str, ...] = ("en", "zh-Hans", "zh"), fetcher: Fetcher = http_fetch, use_ytdlp: bool = True, timeout: int = 90,
) -> dict[str, Any]:
    video_id = extract_youtube_id(url_or_id)
    if not video_id:
        raise ValueError(f"无法识别有效的 YouTube 视频链接或 ID: {url_or_id}")
    watch_url = f"https://www.youtube.com/watch?v={video_id}"
    segments, fetched_via, detected_lang, last_error, detected_title = [], "", "", "", clean_text(title)
    yt_dlp_bin = shutil.which("yt-dlp") if use_ytdlp else None

    if yt_dlp_bin:
        with tempfile.TemporaryDirectory(prefix="radar_ytdlp_") as tmpdir:
            tmp_path = Path(tmpdir)
            cmd = [yt_dlp_bin, "--no-warnings", "--skip-download", "--write-sub", "--write-auto-sub", "--sub-lang", ",".join(langs), "--sub-format", "vtt", "--write-info-json", "-o", str(tmp_path / "%(id)s.%(ext)s"), watch_url]
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
                if (info_file := tmp_path / f"{video_id}.info.json").is_file():
                    try:
                        info = json.loads(info_file.read_text(encoding="utf-8"))
                        detected_title = detected_title or clean_text(info.get("title") or "")
                        ud = str(info.get("upload_date") or "")
                        if not published_at and len(ud) == 8 and ud.isdigit():
                            published_at = f"{ud[:4]}-{ud[4:6]}-{ud[6:8]}"
                    except (OSError, json.JSONDecodeError):
                        pass
                vtts = sorted(tmp_path.glob(f"{video_id}*.vtt"))
                chosen_vtt, detected_lang = next(
                    ((vf, lang) for lang in langs for vf in vtts if f".{lang}." in vf.name),
                    (vtts[0], vtts[0].name.split(".")[-2] if len(vtts[0].name.split(".")) >= 3 else "unknown") if vtts else (None, ""),
                )
                if chosen_vtt is not None:
                    if segments := parse_vtt_transcript(chosen_vtt.read_text(encoding="utf-8", errors="replace")):
                        fetched_via = "yt-dlp"
                elif proc.returncode != 0:
                    last_error = (proc.stderr or proc.stdout or "").strip()[:300]
            except (subprocess.TimeoutExpired, OSError) as exc:
                last_error = str(exc)

    if not segments:
        try:
            resp = fetcher(watch_url, method="GET", timeout=25, retries=1, headers={"User-Agent": DEFAULT_USER_AGENT, "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8"})
            if resp.status_code == 200 and resp.text:
                if not detected_title and (tm := _HTML_TITLE_RE.search(resp.text)):
                    detected_title = clean_text(_YT_SUFFIX_RE.sub("", html.unescape(tm.group(1))))
                if chosen := _choose_caption_track(_extract_caption_tracks_from_html(resp.text), langs):
                    detected_lang = str(chosen.get("languageCode") or "unknown")
                    tt_resp = fetcher(str(chosen["baseUrl"]).replace("\\u0026", "&"), method="GET", timeout=20, retries=1)
                    if tt_resp.status_code == 200 and tt_resp.text and (segments := parse_timedtext_xml(tt_resp.text)):
                        fetched_via = "caption_tracks_xml"
        except HttpFetchError as exc:
            last_error = last_error or str(exc)

    final_title = detected_title or video_id
    date_prefix = published_at[:10] if (published_at and _ISO_DATE_PREFIX_RE.match(published_at)) else datetime.now().strftime("%Y-%m-%d")
    out_root = Path(output_dir) if output_dir else (DEFAULT_RESEARCH_SOURCES_DIR / "transcripts")
    out_root.mkdir(parents=True, exist_ok=True)
    out_path = out_root / f"{date_prefix}_{video_id}_{safe_slug(final_title, max_len=36)}.md"
    char_count = sum(len(s["text"]) for s in segments)

    if segments:
        md_lines, total_c = [], 0
        for seg in segments:
            line = f"**[{seg['timestamp']}]** {seg['text']}"
            total_c += len(line) + 2
            if total_c > _MAX_TRANSCRIPT_CHARS:
                md_lines.append("\n... (transcript truncated at safety limit)")
                break
            md_lines.extend([line, ""])
        fm = _render_yaml_frontmatter({"title": final_title, "video_id": video_id, "url": watch_url, "published_at": published_at or date_prefix, "language": detected_lang, "fetched_via": fetched_via, "segments": len(segments), "chars": char_count, "extracted_at": now_iso()})
        _write_text_atomic(out_path, f"{fm}\n\n# {final_title}\n\n- **视频链接**：{watch_url}\n- **字幕语言**：{detected_lang or '-'}（通道：`{fetched_via}`）\n- **段落数**：{len(segments)} | **正文字数**：{char_count}\n\n## 字幕全文\n\n{chr(10).join(md_lines).strip()}\n")

    return {
        "ok": bool(segments), "video_id": video_id, "title": final_title, "url": watch_url, "published_at": published_at or date_prefix,
        "language": detected_lang, "fetched_via": fetched_via or "failed", "segments_count": len(segments),
        "chars": char_count, "output_path": str(out_path) if segments else "", "error": "" if segments else (last_error or "未找到可用字幕"),
    }


def parse_paper_sections(full_text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {k: [] for k in ("abstract", "method", "experiments", "limitations", "conclusion")}
    if not full_text:
        return {k: "" for k in sections}
    current: str | None = None
    for raw_line in full_text.replace("\r\n", "\n").replace("\r", "\n").splitlines():
        stripped = raw_line.strip()
        if not stripped:
            if current and sections[current]:
                sections[current].append("")
            continue
        if len(stripped) <= 90 and not stripped.endswith(".") and not _CITE_BRACKET_RE.search(stripped):
            matched = next((k for k, pat in _SECTION_RULES if pat.match(stripped) and not (k == "experiments" and _RESULTS_PROSE_RE.match(stripped))), None)
            if matched == "stop":
                current = None
                continue
            if matched is not None:
                current = matched
                sections[current].append(f"### {stripped}")
                continue
        if current:
            sections[current].append(stripped)
    return {k: _MULTI_NL_RE.sub("\n\n", "\n".join(buf)).strip()[:_MAX_PAPER_SECTION_CHARS] for k, buf in sections.items()}


def extract_arxiv_pdf_sections(
    arxiv_url_or_id: str, *, output_dir: str | Path | None = None, title: str = "", fetcher: Fetcher = http_fetch, timeout: int = 45,
) -> dict[str, Any]:
    arxiv_id = extract_arxiv_id(arxiv_url_or_id)
    if not arxiv_id:
        raise ValueError(f"无法识别有效的 arXiv 链接或编号: {arxiv_url_or_id}")
    abs_url, pdf_url, detected_title = f"https://arxiv.org/abs/{arxiv_id}", f"https://arxiv.org/pdf/{arxiv_id}.pdf", clean_text(title)
    if not detected_title:
        try:
            a_resp = fetcher(abs_url, method="GET", timeout=20, retries=1)
            if a_resp.status_code == 200 and (tm := _ARXIV_H1_RE.search(a_resp.text or "")):
                detected_title = clean_text(_TITLE_PFX_RE.sub("", _TAG_RE.sub(" ", html.unescape(tm.group(1)))))
        except HttpFetchError:
            pass
    final_title = detected_title or arxiv_id
    fail = lambda err: {"ok": False, "arxiv_id": arxiv_id, "title": final_title, "abs_url": abs_url, "pdf_url": pdf_url, "sections": {}, "output_path": "", "error": err}

    if not (pdftotext_bin := shutil.which("pdftotext")):
        return fail("系统未安装 pdftotext（poppler），跳过 PDF 全文解析")
    try:
        resp = fetcher(pdf_url, method="GET", headers={"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/pdf,*/*;q=0.8"}, timeout=timeout, retries=1)
    except HttpFetchError as exc:
        return fail(f"PDF 下载失败: {exc}")
    raw = resp.raw_bytes
    if not raw.startswith(b"%PDF") or len(raw) > MAX_PDF_BYTES:
        return fail(f"响应不是有效 PDF 或超出体积上限 ({len(raw)} bytes)")

    with tempfile.TemporaryDirectory(prefix="radar_arxiv_") as tmpdir:
        pdf_path = Path(tmpdir) / f"{arxiv_id}.pdf"
        pdf_path.write_bytes(raw)
        try:
            proc = subprocess.run([pdftotext_bin, str(pdf_path), "-"], capture_output=True, text=True, timeout=timeout, check=False)
        except (subprocess.TimeoutExpired, OSError) as exc:
            return fail(f"pdftotext 执行失败: {exc}")
        full_text = proc.stdout or ""
        if proc.returncode != 0 or len(full_text.strip()) < 200:
            return fail((proc.stderr or "PDF 文本提取为空").strip()[:240])
        sections = parse_paper_sections(full_text)
        rich_cnt = lambda d: sum(1 for v in d.values() if len(v) > 200)
        if rich_cnt(sections) < 2:
            try:
                p_lay = subprocess.run([pdftotext_bin, "-layout", str(pdf_path), "-"], capture_output=True, text=True, timeout=timeout, check=False)
                if p_lay.returncode == 0 and p_lay.stdout and rich_cnt(lay_sec := parse_paper_sections(p_lay.stdout)) > rich_cnt(sections):
                    sections, full_text = lay_sec, p_lay.stdout
            except (subprocess.TimeoutExpired, OSError):
                pass

    out_root = Path(output_dir) if output_dir else (DEFAULT_RESEARCH_SOURCES_DIR / "papers")
    out_root.mkdir(parents=True, exist_ok=True)
    out_path = out_root / f"{arxiv_id}_{safe_slug(final_title, max_len=36)}.md"
    fm = _render_yaml_frontmatter({"title": final_title, "arxiv_id": arxiv_id, "abs_url": abs_url, "pdf_url": pdf_url, "pdf_bytes": len(raw), "total_chars": len(full_text), "extracted_at": now_iso()})
    doc_lines = [fm, "", f"# {final_title}", "", f"- **arXiv 页面**：{abs_url}", f"- **PDF 链接**：{pdf_url}", f"- **全文提取字符数**：{len(full_text)}", ""]
    for key, label in (("abstract", "Abstract"), ("method", "Method / Architecture"), ("experiments", "Experiments & Ablation"), ("limitations", "Limitations & Discussion"), ("conclusion", "Conclusion")):
        if body := sections.get(key):
            doc_lines.extend([f"## {label}", "", body, ""])
    _write_text_atomic(out_path, "\n".join(doc_lines).strip() + "\n")
    return {"ok": True, "arxiv_id": arxiv_id, "title": final_title, "abs_url": abs_url, "pdf_url": pdf_url, "total_chars": len(full_text), "sections": {k: len(v) for k, v in sections.items()}, "output_path": str(out_path), "error": ""}


def _clean_evidence_list(raw_list: Any) -> list[dict[str, str]]:
    return [
        {"claim": claim, "source": clean_text(it.get("source") or ""), "date": clean_text(it.get("date") or ""), "url": safe_url(it.get("url") or "")}
        for it in (raw_list if isinstance(raw_list, list) else []) if isinstance(it, dict) and (claim := clean_text(it.get("claim") or ""))
    ]


def _resolve_thesis_lens(entry: dict[str, Any], category: str, title_txt: str) -> tuple[str, str, str]:
    raw_label = clean_text(entry.get("lens_label") or "")
    for key in (clean_text(entry.get("lens") or "").lower(), clean_text(entry.get("chain_id") or "").lower()):
        if key in _THESIS_LENS_CANONICAL:
            c_lens, c_chain, c_label = _THESIS_LENS_CANONICAL[key]
            return c_lens, (clean_text(entry.get("chain_id") or "") or c_chain), (raw_label or c_label)
    hay = f"{category} {title_txt}"
    key = (
        "standard_policy" if any(k in hay for k in ("标准", "合规", "OTA", "审计", "政策", "法规", "准入"))
        else "market" if any(k in hay for k in ("商业", "ROI", "出货", "订单", "资本", "融资", "账本", "交付", "RaaS"))
        else "tech_industry" if any(k in hay for k in ("硬件", "形态", "算力", "触觉", "灵巧手", "部组件", "供应链", "电芯", "自由度"))
        else "agi"
    )
    c_lens, c_chain, c_label = _THESIS_LENS_CANONICAL[key]
    return c_lens, c_chain, (raw_label or c_label)


def resolve_theses_path(library_dir: str | Path | None = None) -> Path:
    return (Path(library_dir) / "dossiers" / "theses.json") if library_dir else DEFAULT_THESES_PATH


def load_theses(library_dir: str | Path | None = None) -> dict[str, Any]:
    path, empty = resolve_theses_path(library_dir), {"version": 1, "updated_at": "", "theses": []}
    if not path.is_file():
        return empty
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty
    if not isinstance(raw, dict):
        return empty

    clean_strs = lambda vals: [c for x in (vals or []) if (c := clean_text(x))]
    theses_out: list[dict[str, Any]] = []
    for entry in raw.get("theses") or []:
        if not isinstance(entry, dict):
            continue
        tid, title = clean_text(entry.get("id") or entry.get("slug") or ""), clean_text(entry.get("title") or "")
        if not tid or not title:
            continue
        category = clean_text(entry.get("category") or "行业分歧")
        lens, chain_id, lens_label = _resolve_thesis_lens(entry, category, title)
        theses_out.append({
            "id": tid, "slug": clean_text(entry.get("slug") or tid), "lens": lens, "chain_id": chain_id, "lens_label": lens_label,
            "category": category, "title": title, "core_question": clean_text(entry.get("core_question") or ""),
            "verdict": clean_text(entry.get("verdict") or ""), "confidence": clean_text(entry.get("confidence") or "中等"),
            "pro_evidence": _clean_evidence_list(entry.get("pro_evidence")), "counter_evidence": _clean_evidence_list(entry.get("counter_evidence")),
            "open_questions": clean_strs(entry.get("open_questions")), "watch_metrics": clean_strs(entry.get("watch_metrics")),
            "related_standards": clean_strs(entry.get("related_standards")), "updated_at": clean_text(entry.get("updated_at") or raw.get("updated_at") or ""),
        })
    return {"version": int(raw.get("version") or 1), "updated_at": clean_text(raw.get("updated_at") or ""), "theses": theses_out}


def save_theses(payload: dict[str, Any], library_dir: str | Path | None = None) -> Path:
    path = resolve_theses_path(library_dir)
    doc = {"version": int(payload.get("version") or 1), "updated_at": clean_text(payload.get("updated_at") or now_iso()[:10]), "theses": list(payload.get("theses") or [])}
    _write_text_atomic(path, json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    return path

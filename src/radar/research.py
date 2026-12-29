"""Deep research utilities for Embodied AI & Standard Radar (pure Python 3 stdlib).

Capabilities:
  1. YouTube transcript extraction (`yt-dlp` VTT primary path + stdlib `captionTracks` fallback)
     saved under `library/research/sources/transcripts/` (gitignored).
  2. arXiv PDF deep-section extraction (`pdftotext -layout` via subprocess) capturing
     Abstract, Method, Experiments/Ablation, Limitations/Discussion, and Conclusion,
     saved under `library/research/sources/papers/` (gitignored).
  3. Cross-period Thesis & Debate Dossier Bank persisted at `library/dossiers/theses.json`
     (git-tracked structured editorial evidence).
"""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.parse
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

_YT_ID_RE = re.compile(
    r"(?:youtube\.com/(?:watch\?v=|embed/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})"
)
_ARXIV_ID_RE = re.compile(
    r"([0-9]{4}\.[0-9]{4,5}(?:v\d+)?)", re.IGNORECASE
)
_VTT_TIME_RE = re.compile(
    r"^(?:(\d{2}):)?(\d{2}):(\d{2})\.(\d{3})\s*-->\s*(?:(\d{2}):)?(\d{2}):(\d{2})\.(\d{3})"
)
_VTT_TAG_RE = re.compile(r"<[^>]+>")
_MAX_TRANSCRIPT_CHARS = 180_000
_MAX_PAPER_SECTION_CHARS = 18_000


def _write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp_path.write_text(text, encoding="utf-8")
    os.replace(tmp_path, path)


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    _write_text_atomic(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def extract_youtube_id(url_or_id: str) -> str:
    """Extract an 11-character YouTube video ID from a URL or bare ID."""
    raw = str(url_or_id or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", raw):
        return raw
    m = _YT_ID_RE.search(raw)
    return m.group(1) if m else ""


def extract_arxiv_id(url_or_id: str) -> str:
    """Extract a normalized arXiv identifier (e.g. '2612.41454' or '2612.41454v1')."""
    raw = str(url_or_id or "").strip()
    m = _ARXIV_ID_RE.search(raw)
    return m.group(1) if m else ""


# ---------------------------------------------------------------------------
# VTT & Timedtext Transcript Parsing
# ---------------------------------------------------------------------------


def _format_ts(hours: int, minutes: int, seconds: int) -> str:
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def parse_vtt_transcript(vtt_text: str, *, merge_window_sec: int = 30) -> list[dict[str, Any]]:
    """Parse WebVTT subtitles into deduplicated, rolling-caption-free timestamped segments."""
    if not vtt_text:
        return []

    raw_cues: list[tuple[int, str, str]] = []
    lines = vtt_text.replace("\r\n", "\n").replace("\r", "\n").splitlines()
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i].strip()
        tm = _VTT_TIME_RE.match(line)
        if not tm:
            i += 1
            continue
        hh = int(tm.group(1) or 0)
        mm = int(tm.group(2) or 0)
        ss = int(tm.group(3) or 0)
        start_sec = hh * 3600 + mm * 60 + ss
        ts_label = _format_ts(hh, mm, ss)
        i += 1
        buf: list[str] = []
        while i < n and lines[i].strip() != "":
            cleaned = html.unescape(_VTT_TAG_RE.sub("", lines[i])).strip()
            if cleaned and not cleaned.startswith("NOTE"):
                buf.append(cleaned)
            i += 1
        text = re.sub(r"\s+", " ", " ".join(buf)).strip()
        if text:
            raw_cues.append((start_sec, ts_label, text))

    # Deduplicate YouTube rolling auto-captions (overlapping cue lines)
    deduped_chunks: list[tuple[int, str, str]] = []
    prev_full = ""
    for start_sec, ts_label, cue in raw_cues:
        if cue == prev_full:
            continue
        if prev_full and cue.startswith(prev_full):
            delta = cue[len(prev_full) :].strip()
            prev_full = cue
            if delta:
                deduped_chunks.append((start_sec, ts_label, delta))
            continue
        # Handle suffix/prefix overlap between consecutive rolling lines
        overlap_len = 0
        if prev_full:
            prev_words = prev_full.split()
            cue_words = cue.split()
            max_k = min(len(prev_words), len(cue_words), 18)
            for k in range(max_k, 0, -1):
                if prev_words[-k:] == cue_words[:k]:
                    overlap_len = k
                    break
            if overlap_len > 0:
                delta = " ".join(cue_words[overlap_len:]).strip()
                prev_full = cue
                if delta:
                    deduped_chunks.append((start_sec, ts_label, delta))
                continue
        prev_full = cue
        deduped_chunks.append((start_sec, ts_label, cue))

    # Group into readable ~merge_window_sec paragraphs
    if merge_window_sec <= 0:
        return [
            {"start_sec": s, "timestamp": ts, "text": txt}
            for s, ts, txt in deduped_chunks
        ]

    merged: list[dict[str, Any]] = []
    for start_sec, ts_label, txt in deduped_chunks:
        if not merged or (start_sec - merged[-1]["start_sec"]) >= merge_window_sec:
            merged.append({"start_sec": start_sec, "timestamp": ts_label, "text": txt})
        else:
            merged[-1]["text"] = f"{merged[-1]['text']} {txt}".strip()
    return merged


def parse_timedtext_xml(xml_text: str, *, merge_window_sec: int = 30) -> list[dict[str, Any]]:
    """Parse YouTube timedtext XML (srv1/classic) into timestamped segments."""
    if not xml_text or "<transcript" not in xml_text and "<timedtext" not in xml_text:
        return []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []

    raw_items: list[tuple[int, str]] = []
    for node in root.iter():
        tag = node.tag.split("}")[-1].lower()
        if tag in ("text", "p"):
            raw_start = node.attrib.get("start") or node.attrib.get("t") or "0"
            try:
                val = float(raw_start)
                start_sec = int(val / 1000) if tag == "p" else int(val)
            except ValueError:
                start_sec = 0
            txt = html.unescape("".join(node.itertext()))
            txt = re.sub(r"\s+", " ", txt).strip()
            if txt:
                raw_items.append((start_sec, txt))

    merged: list[dict[str, Any]] = []
    for start_sec, txt in raw_items:
        hh, rem = divmod(start_sec, 3600)
        mm, ss = divmod(rem, 60)
        ts_label = _format_ts(hh, mm, ss)
        if not merged or (start_sec - merged[-1]["start_sec"]) >= merge_window_sec:
            merged.append({"start_sec": start_sec, "timestamp": ts_label, "text": txt})
        else:
            if not merged[-1]["text"].endswith(txt):
                merged[-1]["text"] = f"{merged[-1]['text']} {txt}".strip()
    return merged


def _extract_caption_tracks_from_html(watch_html: str) -> list[dict[str, Any]]:
    """Extract captionTracks JSON array from a YouTube watch page HTML."""
    marker = '"captionTracks":'
    idx = watch_html.find(marker)
    if idx == -1:
        return []
    start = watch_html.find("[", idx + len(marker))
    if start == -1:
        return []
    depth = 0
    in_str = False
    escaped = False
    end = -1
    for pos in range(start, min(len(watch_html), start + 80_000)):
        ch = watch_html[pos]
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                end = pos + 1
                break
    if end == -1:
        return []
    try:
        tracks = json.loads(watch_html[start:end])
        return [t for t in tracks if isinstance(t, dict) and t.get("baseUrl")]
    except json.JSONDecodeError:
        return []


def _choose_caption_track(tracks: list[dict[str, Any]], langs: tuple[str, ...]) -> dict[str, Any] | None:
    if not tracks:
        return None
    for lang in langs:
        for t in tracks:
            if str(t.get("languageCode") or "").lower() == lang.lower() and t.get("kind") != "asr":
                return t
        for t in tracks:
            if str(t.get("languageCode") or "").lower() == lang.lower():
                return t
    return tracks[0]


def _render_yaml_frontmatter(meta: dict[str, Any]) -> str:
    lines = ["---"]
    for k, v in meta.items():
        if isinstance(v, list):
            if not v:
                lines.append(f"{k}: []")
            else:
                lines.append(f"{k}:")
                for item in v:
                    lines.append(f"  - {json.dumps(str(item), ensure_ascii=False)}")
        else:
            lines.append(f"{k}: {json.dumps(str(v or ''), ensure_ascii=False)}")
    lines.append("---")
    return "\n".join(lines)


def _segments_to_markdown(segments: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    total_chars = 0
    for seg in segments:
        line = f"**[{seg['timestamp']}]** {seg['text']}"
        total_chars += len(line) + 2
        if total_chars > _MAX_TRANSCRIPT_CHARS:
            lines.append("\n... (transcript truncated at safety limit)")
            break
        lines.append(line)
        lines.append("")
    return "\n".join(lines).strip()


def fetch_youtube_transcript(
    url_or_id: str,
    *,
    output_dir: str | Path | None = None,
    title: str = "",
    published_at: str = "",
    langs: tuple[str, ...] = ("en", "zh-Hans", "zh"),
    fetcher: Fetcher = http_fetch,
    use_ytdlp: bool = True,
    timeout: int = 90,
) -> dict[str, Any]:
    """Fetch and clean a YouTube video's transcript into a gitignored Markdown file."""
    video_id = extract_youtube_id(url_or_id)
    if not video_id:
        raise ValueError(f"无法识别有效的 YouTube 视频链接或 ID: {url_or_id}")
    watch_url = f"https://www.youtube.com/watch?v={video_id}"

    segments: list[dict[str, Any]] = []
    fetched_via = ""
    detected_title = clean_text(title)
    detected_lang = ""
    yt_dlp_bin = shutil.which("yt-dlp") if use_ytdlp else None
    last_error = ""

    # 1. Primary path: yt-dlp subtitle extraction
    if yt_dlp_bin:
        with tempfile.TemporaryDirectory(prefix="radar_ytdlp_") as tmpdir:
            tmp_path = Path(tmpdir)
            cmd = [
                yt_dlp_bin,
                "--no-warnings",
                "--skip-download",
                "--write-sub",
                "--write-auto-sub",
                "--sub-lang",
                ",".join(langs),
                "--sub-format",
                "vtt",
                "--write-info-json",
                "-o",
                str(tmp_path / "%(id)s.%(ext)s"),
                watch_url,
            ]
            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    check=False,
                )
                info_file = tmp_path / f"{video_id}.info.json"
                if info_file.is_file():
                    try:
                        info = json.loads(info_file.read_text(encoding="utf-8"))
                        if not detected_title:
                            detected_title = clean_text(info.get("title") or "")
                        if not published_at and info.get("upload_date"):
                            ud = str(info["upload_date"])
                            if len(ud) == 8 and ud.isdigit():
                                published_at = f"{ud[:4]}-{ud[4:6]}-{ud[6:8]}"
                    except (OSError, json.JSONDecodeError):
                        pass

                vtt_candidates = sorted(tmp_path.glob(f"{video_id}*.vtt"))
                chosen_vtt: Path | None = None
                for lang in langs:
                    for vf in vtt_candidates:
                        if f".{lang}." in vf.name:
                            chosen_vtt = vf
                            detected_lang = lang
                            break
                    if chosen_vtt:
                        break
                if chosen_vtt is None and vtt_candidates:
                    chosen_vtt = vtt_candidates[0]
                    parts = chosen_vtt.name.split(".")
                    detected_lang = parts[-2] if len(parts) >= 3 else "unknown"

                if chosen_vtt is not None:
                    vtt_text = chosen_vtt.read_text(encoding="utf-8", errors="replace")
                    segments = parse_vtt_transcript(vtt_text)
                    if segments:
                        fetched_via = "yt-dlp"
                elif proc.returncode != 0:
                    last_error = (proc.stderr or proc.stdout or "").strip()[:300]
            except (subprocess.TimeoutExpired, OSError) as exc:
                last_error = str(exc)

    # 2. Pure-stdlib fallback: YouTube watch HTML captionTracks -> timedtext XML
    if not segments:
        try:
            resp = fetcher(
                watch_url,
                method="GET",
                headers={
                    "User-Agent": DEFAULT_USER_AGENT,
                    "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
                },
                timeout=25,
                retries=1,
            )
            if resp.status_code == 200 and resp.text:
                if not detected_title:
                    tm = re.search(r"<title>(.*?)</title>", resp.text, re.I | re.S)
                    if tm:
                        detected_title = clean_text(
                            re.sub(r"\s*-\s*YouTube\s*$", "", html.unescape(tm.group(1)))
                        )
                tracks = _extract_caption_tracks_from_html(resp.text)
                chosen = _choose_caption_track(tracks, langs)
                if chosen:
                    detected_lang = str(chosen.get("languageCode") or "unknown")
                    base_url = str(chosen["baseUrl"]).replace("\\u0026", "&")
                    tt_resp = fetcher(base_url, method="GET", timeout=20, retries=1)
                    if tt_resp.status_code == 200 and tt_resp.text:
                        segments = parse_timedtext_xml(tt_resp.text)
                        if segments:
                            fetched_via = "caption_tracks_xml"
        except HttpFetchError as exc:
            if not last_error:
                last_error = str(exc)

    final_title = detected_title or video_id
    date_prefix = published_at[:10] if published_at and re.match(r"^\d{4}-\d{2}-\d{2}", published_at) else datetime.now().strftime("%Y-%m-%d")
    out_root = Path(output_dir) if output_dir else (DEFAULT_RESEARCH_SOURCES_DIR / "transcripts")
    out_root.mkdir(parents=True, exist_ok=True)
    filename = f"{date_prefix}_{video_id}_{safe_slug(final_title, max_len=36)}.md"
    out_path = out_root / filename

    transcript_md = _segments_to_markdown(segments) if segments else ""
    char_count = sum(len(s["text"]) for s in segments)
    if segments:
        doc = "\n".join(
            [
                _render_yaml_frontmatter(
                    {
                        "title": final_title,
                        "video_id": video_id,
                        "url": watch_url,
                        "published_at": published_at or date_prefix,
                        "language": detected_lang,
                        "fetched_via": fetched_via,
                        "segments": len(segments),
                        "chars": char_count,
                        "extracted_at": now_iso(),
                    }
                ),
                "",
                f"# {final_title}",
                "",
                f"- **视频链接**：{watch_url}",
                f"- **字幕语言**：{detected_lang or '-'}（通道：`{fetched_via}`）",
                f"- **段落数**：{len(segments)} | **正文字数**：{char_count}",
                "",
                "## 字幕全文",
                "",
                transcript_md,
                "",
            ]
        )
        _write_text_atomic(out_path, doc)

    return {
        "ok": bool(segments),
        "video_id": video_id,
        "title": final_title,
        "url": watch_url,
        "published_at": published_at or date_prefix,
        "language": detected_lang,
        "fetched_via": fetched_via or "failed",
        "segments_count": len(segments),
        "chars": char_count,
        "output_path": str(out_path) if segments else "",
        "error": "" if segments else (last_error or "未找到可用字幕"),
    }


# ---------------------------------------------------------------------------
# arXiv PDF Deep-Section Extraction
# ---------------------------------------------------------------------------

_SECTION_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("abstract", re.compile(r"^\s*abstract\s*$", re.I)),
    (
        "method",
        re.compile(
            r"^\s*(?:\d+(?:\.\d+)*|[IVX]+)?[\.\s]*(?:method(?:ology|s)?|approach|framework|system\s+(?:design|overview)|architecture|problem\s+formulation|design|implementation)\b",
            re.I,
        ),
    ),
    (
        "experiments",
        re.compile(
            r"^\s*(?:\d+(?:\.\d+)*|[IVX]+)?[\.\s]*(?:experiments?|experimental\s+(?:setup|results)|evaluation|empirical\s+(?:study|results)|results|ablations?|ablation\s+study|real-?world\s+experiments?)\b",
            re.I,
        ),
    ),
    (
        "limitations",
        re.compile(
            r"^\s*(?:\d+(?:\.\d+)*|[IVX]+)?[\.\s]*(?:limitations?|discussion|failure\s+(?:modes|cases|analysis)|challenges|threats\s+to\s+validity)\b",
            re.I,
        ),
    ),
    (
        "conclusion",
        re.compile(
            r"^\s*(?:\d+(?:\.\d+)*|[IVX]+)?[\.\s]*(?:conclusions?|concluding\s+remarks|summary\s+and\s+(?:conclusion|future\s+work))\b",
            re.I,
        ),
    ),
    (
        "stop",
        re.compile(
            r"^\s*(?:\d+(?:\.\d+)*|[IVX]+)?[\.\s]*(?:references|bibliography|acknowledg(?:e)?ments?|appendix)\b",
            re.I,
        ),
    ),
)


def parse_paper_sections(full_text: str) -> dict[str, str]:
    """Segment extracted paper plain text into Abstract, Method, Experiments, Limitations, Conclusion."""
    sections: dict[str, list[str]] = {
        "abstract": [],
        "method": [],
        "experiments": [],
        "limitations": [],
        "conclusion": [],
    }
    if not full_text:
        return {k: "" for k in sections}

    current: str | None = None
    lines = full_text.replace("\r\n", "\n").replace("\r", "\n").splitlines()
    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped:
            if current and current in sections and sections[current]:
                sections[current].append("")
            continue
        # Only treat short lines as section headings to avoid false matches in prose
        if len(stripped) <= 90 and not stripped.endswith(".") and not re.search(r"\[\d+\]", stripped):
            matched_key: str | None = None
            for key, pat in _SECTION_RULES:
                if pat.match(stripped):
                    # Avoid matching prose lines that merely start with "results on ..."
                    if key == "experiments" and re.match(r"^\s*results\s+(?:on|in|for|of|show|indicate)\b", stripped, re.I):
                        continue
                    matched_key = key
                    break
            if matched_key == "stop":
                current = None
                continue
            if matched_key is not None:
                current = matched_key
                sections[current].append(f"### {stripped}")
                continue
        if current and current in sections:
            sections[current].append(stripped)

    result: dict[str, str] = {}
    for k, buf in sections.items():
        text = re.sub(r"\n{3,}", "\n\n", "\n".join(buf)).strip()
        result[k] = text[:_MAX_PAPER_SECTION_CHARS]
    return result


def extract_arxiv_pdf_sections(
    arxiv_url_or_id: str,
    *,
    output_dir: str | Path | None = None,
    title: str = "",
    fetcher: Fetcher = http_fetch,
    timeout: int = 45,
) -> dict[str, Any]:
    """Download an arXiv PDF, extract text with `pdftotext -layout`, and save key sections."""
    arxiv_id = extract_arxiv_id(arxiv_url_or_id)
    if not arxiv_id:
        raise ValueError(f"无法识别有效的 arXiv 链接或编号: {arxiv_url_or_id}")
    abs_url = f"https://arxiv.org/abs/{arxiv_id}"
    pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
    pdftotext_bin = shutil.which("pdftotext")

    detected_title = clean_text(title)
    if not detected_title:
        try:
            a_resp = fetcher(abs_url, method="GET", timeout=20, retries=1)
            if a_resp.status_code == 200 and a_resp.text:
                tm = re.search(
                    r'<h1[^>]*class="[^"]*title[^"]*"[^>]*>(.*?)</h1>',
                    a_resp.text,
                    re.I | re.S,
                )
                if tm:
                    detected_title = clean_text(
                        re.sub(r"^Title:\s*", "", re.sub(r"<[^>]+>", " ", html.unescape(tm.group(1))))
                    )
        except HttpFetchError:
            pass

    if not pdftotext_bin:
        return {
            "ok": False,
            "arxiv_id": arxiv_id,
            "title": detected_title or arxiv_id,
            "abs_url": abs_url,
            "pdf_url": pdf_url,
            "sections": {},
            "output_path": "",
            "error": "系统未安装 pdftotext（poppler），跳过 PDF 全文解析",
        }

    try:
        resp = fetcher(
            pdf_url,
            method="GET",
            headers={
                "User-Agent": DEFAULT_USER_AGENT,
                "Accept": "application/pdf,*/*;q=0.8",
            },
            timeout=timeout,
            retries=1,
        )
    except HttpFetchError as exc:
        return {
            "ok": False,
            "arxiv_id": arxiv_id,
            "title": detected_title or arxiv_id,
            "abs_url": abs_url,
            "pdf_url": pdf_url,
            "sections": {},
            "output_path": "",
            "error": f"PDF 下载失败: {exc}",
        }

    raw = resp.raw_bytes
    if not raw.startswith(b"%PDF") or len(raw) > MAX_PDF_BYTES:
        return {
            "ok": False,
            "arxiv_id": arxiv_id,
            "title": detected_title or arxiv_id,
            "abs_url": abs_url,
            "pdf_url": pdf_url,
            "sections": {},
            "output_path": "",
            "error": f"响应不是有效 PDF 或超出体积上限 ({len(raw)} bytes)",
        }

    with tempfile.TemporaryDirectory(prefix="radar_arxiv_") as tmpdir:
        pdf_path = Path(tmpdir) / f"{arxiv_id}.pdf"
        pdf_path.write_bytes(raw)
        try:
            proc = subprocess.run(
                [pdftotext_bin, str(pdf_path), "-"],
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except (subprocess.TimeoutExpired, OSError) as exc:
            return {
                "ok": False,
                "arxiv_id": arxiv_id,
                "title": detected_title or arxiv_id,
                "abs_url": abs_url,
                "pdf_url": pdf_url,
                "sections": {},
                "output_path": "",
                "error": f"pdftotext 执行失败: {exc}",
            }

    full_text = proc.stdout or ""
    if proc.returncode != 0 or len(full_text.strip()) < 200:
        return {
            "ok": False,
            "arxiv_id": arxiv_id,
            "title": detected_title or arxiv_id,
            "abs_url": abs_url,
            "pdf_url": pdf_url,
            "sections": {},
            "output_path": "",
            "error": (proc.stderr or "PDF 文本提取为空").strip()[:240],
        }

    sections = parse_paper_sections(full_text)
    if sum(1 for v in sections.values() if len(v) > 200) < 2:
        # Retry with -layout for single-column papers where plain flow merges headings
        with tempfile.TemporaryDirectory(prefix="radar_arxiv_lay_") as tmpdir:
            pdf_path = Path(tmpdir) / f"{arxiv_id}.pdf"
            pdf_path.write_bytes(raw)
            try:
                proc_lay = subprocess.run(
                    [pdftotext_bin, "-layout", str(pdf_path), "-"],
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    check=False,
                )
                if proc_lay.returncode == 0 and proc_lay.stdout:
                    lay_sections = parse_paper_sections(proc_lay.stdout)
                    if sum(1 for v in lay_sections.values() if len(v) > 200) > sum(
                        1 for v in sections.values() if len(v) > 200
                    ):
                        sections = lay_sections
                        full_text = proc_lay.stdout
            except (subprocess.TimeoutExpired, OSError):
                pass
    final_title = detected_title or arxiv_id
    out_root = Path(output_dir) if output_dir else (DEFAULT_RESEARCH_SOURCES_DIR / "papers")
    out_root.mkdir(parents=True, exist_ok=True)
    out_path = out_root / f"{arxiv_id}_{safe_slug(final_title, max_len=36)}.md"

    label_map = (
        ("abstract", "Abstract"),
        ("method", "Method / Architecture"),
        ("experiments", "Experiments & Ablation"),
        ("limitations", "Limitations & Discussion"),
        ("conclusion", "Conclusion"),
    )
    doc_lines = [
        _render_yaml_frontmatter(
            {
                "title": final_title,
                "arxiv_id": arxiv_id,
                "abs_url": abs_url,
                "pdf_url": pdf_url,
                "pdf_bytes": len(raw),
                "total_chars": len(full_text),
                "extracted_at": now_iso(),
            }
        ),
        "",
        f"# {final_title}",
        "",
        f"- **arXiv 页面**：{abs_url}",
        f"- **PDF 链接**：{pdf_url}",
        f"- **全文提取字符数**：{len(full_text)}",
        "",
    ]
    for key, label in label_map:
        body = sections.get(key) or ""
        if body:
            doc_lines.extend([f"## {label}", "", body, ""])

    _write_text_atomic(out_path, "\n".join(doc_lines).strip() + "\n")

    return {
        "ok": True,
        "arxiv_id": arxiv_id,
        "title": final_title,
        "abs_url": abs_url,
        "pdf_url": pdf_url,
        "total_chars": len(full_text),
        "sections": {k: len(v) for k, v in sections.items()},
        "output_path": str(out_path),
        "error": "",
    }


# ---------------------------------------------------------------------------
# Cross-Period Thesis & Debate Dossier Bank
# ---------------------------------------------------------------------------


def _clean_evidence_list(raw_list: Any) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    if not isinstance(raw_list, list):
        return out
    for item in raw_list:
        if not isinstance(item, dict):
            continue
        claim = clean_text(item.get("claim") or "")
        if not claim:
            continue
        out.append(
            {
                "claim": claim,
                "source": clean_text(item.get("source") or ""),
                "date": clean_text(item.get("date") or ""),
                "url": safe_url(item.get("url") or ""),
            }
        )
    return out


def resolve_theses_path(library_dir: str | Path | None = None) -> Path:
    if library_dir:
        return Path(library_dir) / "dossiers" / "theses.json"
    return DEFAULT_THESES_PATH


def load_theses(library_dir: str | Path | None = None) -> dict[str, Any]:
    """Load and validate the git-tracked Thesis & Debate Dossier bank."""
    path = resolve_theses_path(library_dir)
    if not path.is_file():
        return {"version": 1, "updated_at": "", "theses": []}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"version": 1, "updated_at": "", "theses": []}
    if not isinstance(raw, dict):
        return {"version": 1, "updated_at": "", "theses": []}

    _THESIS_LENS_CANONICAL: dict[str, tuple[str, str, str]] = {
        "agi": ("agi", "agi_to_ceiling", "AI 与大模型"),
        "agi_to_ceiling": ("agi", "agi_to_ceiling", "AI 与大模型"),
        "tech_industry": ("tech_industry", "tech_to_industry", "技术与量产"),
        "tech_to_industry": ("tech_industry", "tech_to_industry", "技术与量产"),
        "market": ("market", "market_to_reality", "出货与融资"),
        "market_to_reality": ("market", "market_to_reality", "出货与融资"),
        "standard_policy": ("standard_policy", "standard_to_policy", "政策与标准"),
        "standard_to_policy": ("standard_policy", "standard_to_policy", "政策与标准"),
    }

    def _resolve_thesis_lens(entry: dict[str, Any], category: str, title_txt: str) -> tuple[str, str, str]:
        raw_lens = clean_text(entry.get("lens") or "").lower()
        raw_chain = clean_text(entry.get("chain_id") or "").lower()
        raw_label = clean_text(entry.get("lens_label") or "")
        for key in (raw_lens, raw_chain):
            if key in _THESIS_LENS_CANONICAL:
                c_lens, c_chain, c_label = _THESIS_LENS_CANONICAL[key]
                return c_lens, (clean_text(entry.get("chain_id") or "") or c_chain), (raw_label or c_label)
        hay = f"{category} {title_txt}"
        if any(k in hay for k in ("标准", "合规", "OTA", "审计", "政策", "法规", "准入")):
            c_lens, c_chain, c_label = _THESIS_LENS_CANONICAL["standard_policy"]
        elif any(k in hay for k in ("商业", "ROI", "出货", "订单", "资本", "融资", "账本", "交付", "RaaS")):
            c_lens, c_chain, c_label = _THESIS_LENS_CANONICAL["market"]
        elif any(k in hay for k in ("硬件", "形态", "算力", "触觉", "灵巧手", "部组件", "供应链", "电芯", "自由度")):
            c_lens, c_chain, c_label = _THESIS_LENS_CANONICAL["tech_industry"]
        else:
            c_lens, c_chain, c_label = _THESIS_LENS_CANONICAL["agi"]
        return c_lens, c_chain, (raw_label or c_label)

    theses_out: list[dict[str, Any]] = []
    for entry in raw.get("theses") or []:
        if not isinstance(entry, dict):
            continue
        tid = clean_text(entry.get("id") or entry.get("slug") or "")
        title = clean_text(entry.get("title") or "")
        if not tid or not title:
            continue
        category = clean_text(entry.get("category") or "行业分歧")
        lens, chain_id, lens_label = _resolve_thesis_lens(entry, category, title)
        theses_out.append(
            {
                "id": tid,
                "slug": clean_text(entry.get("slug") or tid),
                "lens": lens,
                "chain_id": chain_id,
                "lens_label": lens_label,
                "category": category,
                "title": title,
                "core_question": clean_text(entry.get("core_question") or ""),
                "verdict": clean_text(entry.get("verdict") or ""),
                "confidence": clean_text(entry.get("confidence") or "中等"),
                "pro_evidence": _clean_evidence_list(entry.get("pro_evidence")),
                "counter_evidence": _clean_evidence_list(entry.get("counter_evidence")),
                "open_questions": [clean_text(x) for x in (entry.get("open_questions") or []) if clean_text(x)],
                "watch_metrics": [clean_text(x) for x in (entry.get("watch_metrics") or []) if clean_text(x)],
                "related_standards": [clean_text(x) for x in (entry.get("related_standards") or []) if clean_text(x)],
                "updated_at": clean_text(entry.get("updated_at") or raw.get("updated_at") or ""),
            }
        )
    return {
        "version": int(raw.get("version") or 1),
        "updated_at": clean_text(raw.get("updated_at") or ""),
        "theses": theses_out,
    }


def save_theses(payload: dict[str, Any], library_dir: str | Path | None = None) -> Path:
    """Persist a validated Thesis & Debate Dossier bank atomically."""
    path = resolve_theses_path(library_dir)
    doc = {
        "version": int(payload.get("version") or 1),
        "updated_at": clean_text(payload.get("updated_at") or now_iso()[:10]),
        "theses": list(payload.get("theses") or []),
    }
    _write_json_atomic(path, doc)
    return path

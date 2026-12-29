"""Persistent user feedback store, adaptive downweighting profiler, and item scorer."""

from __future__ import annotations

import json
import os
import re
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from typing import Any

from .models import clean_text, dedupe_str_list, now_iso

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FEEDBACK_PATH = PROJECT_ROOT / "config" / "feedback.json"
DEFAULT_PROFILE_PATH = PROJECT_ROOT / "config" / "feedback_profile.json"
VALID_VOTES, EXPLICIT_PATTERN_REASONS = {"up", "down", "clear"}, {"偏花边水文", "非关注领域"}

PROTECTED_CORE_TERMS: frozenset[str] = frozenset({
    "人形机器人", "具身智能", "具身智能体", "国家标准", "强制性国家标准", "强标", "行业标准", "团体标准",
    "地方标准", "国际标准", "国标", "行标", "团标", "地标", "灵巧手", "双足机器人", "足式机器人", "仿生机器人",
    "具身大模型", "物理人工智能", "通用机器人", "机器人", "人工智能", "大模型", "标委会", "标准", "标准化",
    "政策", "征求意见", "征求意见稿", "拟立项", "编制说明", "现行", "即将实施", "正在审批", "融资", "并购",
    "ipo", "量产", "商业化", "供应链", "新品发布", "开源", "论文", "humanoid", "humanoids", "embodied",
    "embodied ai", "embodied intelligence", "robot", "robots", "robotics", "vla", "dexterous",
    "manipulation", "physical ai", "standard", "standards", "iso", "iec", "ieee", "itu", "gb", "gb/t",
    "gb/z", "tc591", "tc28", "tc260", "tc1", "miit", "samr", "sac", "arxiv", "lerobot", "isaac", "mujoco", "gr00t", "cosmos",
})
_PROTECTED_CJK_ROOTS: tuple[str, ...] = tuple(sorted((
    "人形机器人", "具身智能体", "强制性国家标准", "国家标准", "行业标准", "团体标准", "地方标准", "国际标准",
    "灵巧手", "双足机器人", "足式机器人", "具身大模型", "征求意见稿", "编制说明", "标委会", "标准化",
    "人工智能", "大模型", "强标", "国标", "行标", "团标", "地标",
), key=len, reverse=True))
_CJK_STOPWORDS: frozenset[str] = frozenset((
    "关于 发布 通知 公告 公示 公司 企业 推出 最新 研究 技术 系统 发展 工作 建设 管理 开展 组织 推进 加快 推动 "
    "如何 为什么 什么 我们 他们 可以 进行 通过 基于 用于 以及 相关 正式 全国 中国 北京 上海 世界 全球 年度 "
    "行业 产业 领域 应用 方案 要求 规范 指南 方法 通用 项目 计划 平台 中心 创新 科技 智能 时代 未来 今日 "
    "重磅 首次 全面 深度 解读 消息 报道 曝光 回应 宣布 完成 实现 突破 打造 亮相 登场 引发 网友 热议"
).split())
_EN_STOPWORDS: frozenset[str] = frozenset((
    "the and for with from that this new how why what into over more most news blog post update updates "
    "release using based via towards toward about after before between under your their our are was were "
    "will can has have had its all now out one two first next real world open model models system systems "
    "learning control policy data paper papers announces launches introduces"
).split())
_SALIENT_NOISE_CUES: tuple[str, ...] = (
    "春晚", "舞台表演", "舞台", "跳舞", "秧歌", "整活", "搞笑", "恶搞", "花絮", "吐槽", "网红", "八卦",
    "热搜", "综艺", "晚会", "表演", "视频合集", "表情包", "开箱", "带货", "扫地", "宠物", "玩具", "炒股",
    "涨停", "理财", "游戏", "娱乐", "营销", "软文", "段子", "viral", "prank", "funny", "gossip", "meme",
    "dancing", "tiktok", "giveaway", "sponsored", "clickbait", "horoscope", "celebrity",
)

_PARTICLE_CHARS = frozenset("的了在是有和与及把将被对从向到让为以而但或也都很太最更又再还就才")
_CJK_RUN_RE, _EN_WORD_RE = re.compile(r"[\u4e00-\u9fff]+"), re.compile(r"[A-Za-z][A-Za-z0-9\-]{2,}")
_CJK_SPLIT_PARTICLES_RE = re.compile(r"[的了在是有和与及把将被对从向到让把为以而但或也都很太最更又再还就才把]+")
_ASCII_CUE_RES = {c: re.compile(rf"(?<![A-Za-z0-9]){re.escape(c)}(?![A-Za-z0-9])") for c in _SALIENT_NOISE_CUES if c.isascii()}


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _ascii_token_in(pat_lower: str, text_lower: str) -> bool:
    rx = _ASCII_CUE_RES.get(pat_lower) or re.compile(rf"(?<![A-Za-z0-9]){re.escape(pat_lower)}(?![A-Za-z0-9])")
    return rx.search(text_lower) is not None


def is_protected_term(term: str) -> bool:
    cleaned = clean_text(term)
    if not cleaned or cleaned.lower() in PROTECTED_CORE_TERMS or cleaned in PROTECTED_CORE_TERMS:
        return True
    return bool(_CJK_RUN_RE.fullmatch(cleaned) and any(cleaned in root for root in _PROTECTED_CJK_ROOTS))


def _is_valid_pattern_token(token: str) -> bool:
    if not token or is_protected_term(token):
        return False
    if _CJK_RUN_RE.fullmatch(token):
        return 2 <= len(token) <= 4 and token not in _CJK_STOPWORDS and token[0] not in _PARTICLE_CHARS and token[-1] not in _PARTICLE_CHARS
    low = token.lower()
    return len(low) >= 3 and low not in _EN_STOPWORDS and not low.isdigit()


def _scrub_protected_roots(text: str) -> str:
    for root in _PROTECTED_CJK_ROOTS:
        text = text.replace(root, " ")
    return text


def _extract_title_tokens(title: str) -> set[str]:
    if not (cleaned := clean_text(title)):
        return set()
    tokens = {tok for m in _EN_WORD_RE.finditer(cleaned) if _is_valid_pattern_token(tok := m.group(0).lower().strip("-"))}
    for run_m in _CJK_RUN_RE.finditer(_scrub_protected_roots(cleaned)):
        for seg in _CJK_SPLIT_PARTICLES_RE.split(run_m.group(0)):
            seg = seg.strip()
            for n in (2, 3, 4):
                for i in range(max(0, len(seg) - n + 1)):
                    if len(seg) >= n and _is_valid_pattern_token(cand := seg[i : i + n]):
                        tokens.add(cand)
    return tokens


def _extract_salient_single_tokens(title: str, max_tokens: int = 3) -> list[str]:
    if not (cleaned := clean_text(title)):
        return []
    lower, chosen = cleaned.lower(), []
    for cue in _SALIENT_NOISE_CUES:
        if (_ascii_token_in(cue, lower) if cue.isascii() else (cue in cleaned)) and _is_valid_pattern_token(cue) and cue not in chosen:
            chosen.append(cue)
            if len(chosen) >= max_tokens:
                return chosen
    for run_m in _CJK_RUN_RE.finditer(_scrub_protected_roots(cleaned)):
        for seg in _CJK_SPLIT_PARTICLES_RE.split(run_m.group(0)):
            seg = seg.strip()
            for cand in ([seg] if 2 <= len(seg) <= 4 else ([seg[:2], seg[-2:]] if len(seg) > 4 else [])):
                if _is_valid_pattern_token(cand) and cand not in chosen:
                    chosen.append(cand)
                    break
            if len(chosen) >= max_tokens:
                return chosen
    for m in _EN_WORD_RE.finditer(cleaned):
        if _is_valid_pattern_token(tok := m.group(0).lower().strip("-")) and tok not in chosen:
            chosen.append(tok)
            if len(chosen) >= max_tokens:
                return chosen
    return chosen


def _build_vote_record(vote: str, entry: dict[str, Any], *, existing: dict[str, Any] | None = None, voted_at: str = "") -> dict[str, Any]:
    prev = existing or {}
    tags = dedupe_str_list([str(t) for t in (entry.get("tags") or []) if t]) or (list(prev.get("tags") or []) if prev else [])
    return {
        "vote": vote, "reason": clean_text(entry.get("reason")),
        "title": clean_text(entry.get("title")) or str(prev.get("title") or ""),
        "source_id": clean_text(entry.get("source_id")) or str(prev.get("source_id") or ""),
        "track": clean_text(entry.get("track")).lower() or str(prev.get("track") or ""),
        "tags": tags, "voted_at": voted_at or str(entry.get("voted_at") or now_iso()),
    }


def load_feedback_store(feedback_path: str | Path | None = None) -> dict[str, Any]:
    path, empty = (Path(feedback_path) if feedback_path else DEFAULT_FEEDBACK_PATH), {"version": 1, "updated_at": None, "votes": {}}
    if not path.is_file():
        return empty
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty
    if not isinstance(raw, dict):
        return empty
    votes_raw = raw.get("votes") if isinstance(raw.get("votes"), dict) else {}
    normalized = {
        k.strip(): _build_vote_record(vv, v, voted_at=str(v.get("voted_at") or raw.get("updated_at") or now_iso()))
        for k, v in votes_raw.items()
        if isinstance(k, str) and k.strip() and isinstance(v, dict) and (vv := str(v.get("vote") or "").strip().lower()) in ("up", "down")
    }
    return {"version": int(raw.get("version") or 1), "updated_at": raw.get("updated_at"), "votes": normalized}


def save_feedback_store(store: dict[str, Any], feedback_path: str | Path | None = None) -> Path:
    path = Path(feedback_path) if feedback_path else DEFAULT_FEEDBACK_PATH
    _write_json_atomic(path, {"version": 1, "updated_at": store.get("updated_at") or now_iso(), "votes": store.get("votes") or {}})
    return path


class FeedbackEngine:
    def __init__(self, feedback_path: str | Path | None = None, profile_path: str | Path | None = None) -> None:
        self.feedback_path = Path(feedback_path) if feedback_path else DEFAULT_FEEDBACK_PATH
        self.profile_path: Path | None = (
            Path(profile_path) if profile_path is not None
            else (DEFAULT_PROFILE_PATH if feedback_path is None else self.feedback_path.with_name("feedback_profile.json"))
        )
        self.store = load_feedback_store(self.feedback_path)

    @property
    def votes(self) -> dict[str, dict[str, Any]]:
        return self.store["votes"]

    def save(self) -> None:
        self.store["updated_at"] = now_iso()
        save_feedback_store(self.store, self.feedback_path)

    def _persist_and_profile(self) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
        self.save()
        profile = self.compute_profile()
        self.save_profile(profile)
        return dict(self.votes), profile

    def record_vote(
        self, project_key: str, vote: str, *, reason: str = "", title: str = "",
        source_id: str = "", track: str = "", tags: list[str] | None = None, voted_at: str | None = None,
    ) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
        if not (key := str(project_key or "").strip()):
            raise ValueError("project_key is required")
        if (vote_norm := str(vote or "").strip().lower()) not in VALID_VOTES:
            raise ValueError(f"Invalid vote '{vote}'. Expected one of: up, down, clear")
        if vote_norm == "clear":
            self.votes.pop(key, None)
        else:
            existing = self.votes.get(key) or {}
            entry = {"reason": reason, "title": title, "source_id": source_id, "track": track, "tags": tags if tags is not None else existing.get("tags")}
            self.votes[key] = _build_vote_record(vote_norm, entry, existing=existing, voted_at=voted_at or now_iso())
            if tags is not None and not tags:
                self.votes[key]["tags"] = []
        return self._persist_and_profile()

    def import_votes(self, payload: dict[str, Any] | str | Path) -> tuple[int, dict[str, dict[str, Any]], dict[str, Any]]:
        raw = json.loads(Path(payload).read_text(encoding="utf-8")) if isinstance(payload, (str, Path)) else payload
        if not isinstance(raw, dict):
            raise ValueError("Feedback import payload must be a JSON object")
        incoming = raw.get("votes") if isinstance(raw.get("votes"), dict) else raw
        if not isinstance(incoming, dict):
            raise ValueError("Feedback import payload contains no valid 'votes' object")
        merged = 0
        for key, entry in incoming.items():
            if not isinstance(key, str) or not key.strip() or not isinstance(entry, dict):
                continue
            norm_key, vv = key.strip(), str(entry.get("vote") or "").strip().lower()
            if vv == "clear" and norm_key in self.votes:
                del self.votes[norm_key]
                merged += 1
            elif vv in ("up", "down"):
                ts, existing = str(entry.get("voted_at") or raw.get("updated_at") or now_iso()), self.votes.get(norm_key)
                if not (existing and str(existing.get("voted_at") or "") > ts):
                    self.votes[norm_key] = _build_vote_record(vv, entry, existing=existing, voted_at=ts)
                    merged += 1
        votes, profile = self._persist_and_profile()
        return merged, votes, profile

    def save_profile(self, profile: dict[str, Any], path: str | Path | None = None) -> Path | None:
        if (target := Path(path) if path else self.profile_path) is not None:
            _write_json_atomic(target, profile)
        return target

    def compute_profile(self, generated_at: str | None = None) -> dict[str, Any]:
        ts, up_count, down_count, reason_counts = (generated_at or now_iso()), 0, 0, Counter()
        src_stats, tag_stats = {}, {}
        down_docs, up_docs, explicit_docs, tok_reasons, tok_examples, recent_votes = {}, {}, {}, {}, {}, []

        def _add_down_tok(tok: str, key: str, reason: str, title: str, *, explicit: bool = False) -> None:
            down_docs.setdefault(tok, set()).add(key)
            if explicit:
                explicit_docs.setdefault(tok, set()).add(key)
            if reason:
                tok_reasons.setdefault(tok, set()).add(reason)
            if title not in (exs := tok_examples.setdefault(tok, [])) and len(exs) < 3:
                exs.append(title)

        for key, entry in self.votes.items():
            if (vote := entry.get("vote")) not in ("up", "down"):
                continue
            is_up, reason = (vote == "up"), clean_text(entry.get("reason"))
            up_count, down_count = up_count + int(is_up), down_count + int(not is_up)
            if not is_up and reason:
                reason_counts[reason] += 1
            if sid := clean_text(entry.get("source_id")):
                src_stats.setdefault(sid, {"up": 0, "down": 0})["up" if is_up else "down"] += 1
            for raw_tag in entry.get("tags") or []:
                if tag := clean_text(raw_tag):
                    tag_stats.setdefault(tag, {"up": 0, "down": 0})["up" if is_up else "down"] += 1
            if title := clean_text(entry.get("title")):
                toks = _extract_title_tokens(title)
                if is_up:
                    for tok in toks:
                        up_docs.setdefault(tok, set()).add(key)
                else:
                    for tok in toks:
                        _add_down_tok(tok, key, reason, title)
                    if reason in EXPLICIT_PATTERN_REASONS:
                        for tok in _extract_salient_single_tokens(title, max_tokens=3):
                            _add_down_tok(tok, key, reason, title, explicit=True)
            recent_votes.append({"project_key": key, "vote": vote, "reason": reason, "title": title, "source_id": sid, "track": clean_text(entry.get("track")).lower(), "voted_at": str(entry.get("voted_at") or "")})
        recent_votes.sort(key=lambda r: (r["voted_at"], r["project_key"]), reverse=True)

        source_weights: dict[str, dict[str, Any]] = {}
        for sid, c in sorted(src_stats.items()):
            up, down, total = c["up"], c["down"], c["up"] + c["down"]
            rate = round(down / total, 4) if total else 0.0
            if down >= 2 and rate >= 0.4:
                delta, status = -max(15, min(30, int(round(15 + (rate - 0.4) * 15 + min(down - 2, 3) * 2)))), "downweighted"
            elif up >= 2 and down == 0:
                delta, status = 8, "boosted"
            else:
                delta, status = 0, "normal"
            source_weights[sid] = {"source_id": sid, "up": up, "down": down, "total": total, "down_rate": rate, "weight_delta": delta, "status": status}

        tag_weights: dict[str, dict[str, Any]] = {}
        for tag, c in sorted(tag_stats.items()):
            up, down, total = c["up"], c["down"], c["up"] + c["down"]
            rate = round(down / total, 4) if total else 0.0
            if not is_protected_term(tag) and down >= 2 and rate >= 0.5:
                delta, status = -min(15, 6 + (down - 2) * 3), "downweighted"
            elif up >= 2 and down == 0:
                delta, status = 5, "boosted"
            else:
                continue
            tag_weights[tag] = {"tag": tag, "up": up, "down": down, "total": total, "down_rate": rate, "weight_delta": delta, "status": status}

        raw_cands = []
        for tok, docs in down_docs.items():
            if is_protected_term(tok):
                continue
            d_cnt, u_cnt = len(docs), len(up_docs.get(tok, set()))
            if (d_cnt >= 2 and d_cnt > u_cnt) or (d_cnt >= 1 and u_cnt == 0 and tok in explicit_docs and bool(tok_reasons.get(tok, set()) & EXPLICIT_PATTERN_REASONS)):
                raw_cands.append({"pattern": tok, "count": d_cnt, "docs": docs, "reasons": sorted(tok_reasons.get(tok, set())), "weight_delta": -min(20, 10 + d_cnt * 2) if d_cnt >= 2 else -10, "examples": tok_examples.get(tok, [])[:2]})
        raw_cands.sort(key=lambda c: (len(c["pattern"]), c["count"]), reverse=True)
        kept: list[dict[str, Any]] = []
        for cand in raw_cands:
            if not any(cand["pattern"] in ex["pattern"] and cand["docs"].issubset(ex["docs"]) for ex in kept):
                kept.append(cand)
        kept.sort(key=lambda c: (abs(c["weight_delta"]), c["count"], len(c["pattern"]), c["pattern"]), reverse=True)
        downweighted_patterns = [
            {"pattern": c["pattern"], "count": c["count"], "down_count": c["count"], "up_count": len(up_docs.get(c["pattern"], set())), "reason": "、".join(c["reasons"]), "reasons": c["reasons"], "weight_delta": c["weight_delta"], "examples": c["examples"]}
            for c in kept[:30]
        ]

        summary_lines = ["暂无偏好反馈记录，当前所有信源与条目按默认权重排序。" if (up_count == 0 and down_count == 0) else f"累计偏好反馈：关注 👍 {up_count} 条，降权 👎 {down_count} 条。"]
        if down_srcs := [s for s in source_weights.values() if s["status"] == "downweighted"]:
            summary_lines.append(f"已自动降权信源（{len(down_srcs)} 个）：{'、'.join(f'{s["source_id"]}（踩 {s["down"]}/{s["total"]}，{s["weight_delta"]}）' for s in sorted(down_srcs, key=lambda x: x['weight_delta'])[:5])}。")
        if boost_srcs := [s for s in source_weights.values() if s["status"] == "boosted"]:
            summary_lines.append(f"已加权高信噪比信源（{len(boost_srcs)} 个）：{'、'.join(f'{s["source_id"]}（+{s["weight_delta"]}）' for s in boost_srcs[:5])}。")
        if downweighted_patterns:
            summary_lines.append(f"已提炼负向关键词模式（{len(downweighted_patterns)} 项）：{'、'.join(f'「{p["pattern"]}」({p["weight_delta"]})' for p in downweighted_patterns[:8])}。")
        if down_tags := [t for t in tag_weights.values() if t["status"] == "downweighted"]:
            summary_lines.append(f"已降权非核心标签（{len(down_tags)} 项）：{'、'.join(f'{t["tag"]}({t["weight_delta"]})' for t in down_tags[:6])}。")

        return {
            "version": 1, "updated_at": ts, "generated_at": ts, "stats": {"up_count": up_count, "down_count": down_count, "total_votes": up_count + down_count},
            "source_weights": source_weights, "tag_weights": tag_weights, "downweighted_patterns": downweighted_patterns,
            "reason_counts": dict(reason_counts.most_common()), "summary_lines": summary_lines, "recent_votes": recent_votes[:30],
        }

    def summarize_for_meta(self, profile: dict[str, Any] | None = None) -> dict[str, Any]:
        prof = profile if profile is not None else self.compute_profile()
        return {
            "up_count": int(prof.get("stats", {}).get("up_count", 0)), "down_count": int(prof.get("stats", {}).get("down_count", 0)),
            "downweighted_sources": [sid for sid, info in (prof.get("source_weights") or {}).items() if info.get("status") == "downweighted"],
            "downweighted_patterns_count": len(prof.get("downweighted_patterns") or []), "summary_lines": list(prof.get("summary_lines") or []),
        }


def _days_since(date_str: str | None, ref_date: date) -> int | None:
    if not date_str:
        return None
    try:
        return max(0, (ref_date - date.fromisoformat(str(date_str).strip()[:10])).days)
    except ValueError:
        return None


def score_item(
    item: dict[str, Any], profile: dict[str, Any] | None = None,
    votes: dict[str, dict[str, Any]] | None = None, *, reference_date: date | None = None,
) -> dict[str, Any]:
    ref, prof, vote_map = (reference_date or datetime.now().date()), (profile or {}), (votes or {})
    base = 50 + (20 if item.get("relevance") == "core" else 5) + (8 if (item.get("std_code") or item.get("plan_code")) else 0)
    base += (7 if str(item.get("status") or "") in ("征求意见", "正在审批", "即将实施", "现行", "已发布") else 0)
    base += (4 if item.get("attachments") else 0) + (4 if item.get("is_new") else 0)
    if (age := _days_since(item.get("published_at") or str(item.get("first_seen") or "")[:10], ref)) is not None:
        base += 8 if age <= 3 else (5 if age <= 7 else (2 if age <= 30 else 0))

    weight_delta, downweight_reasons, feedback_obj = 0, [], None
    if isinstance(direct := vote_map.get(str(item.get("project_key") or item.get("id") or "")), dict) and direct.get("vote") in ("up", "down"):
        fb_vote, fb_reason = direct["vote"], clean_text(direct.get("reason"))
        feedback_obj = {"vote": fb_vote, "reason": fb_reason, "voted_at": str(direct.get("voted_at") or "")}
        if fb_vote == "up":
            weight_delta += 20
        else:
            weight_delta -= 40
            downweight_reasons.append(f"已差评：{fb_reason}" if fb_reason else "已手动差评")

    source_id = str(item.get("source_id") or "")
    if isinstance(sw := (prof.get("source_weights") or {}).get(source_id), dict) and (s_delta := int(sw.get("weight_delta") or 0)):
        weight_delta += s_delta
        if s_delta < 0:
            downweight_reasons.append(f"信源降权：{source_id}（踩 {sw.get('down', 0)}/{sw.get('total', 0)}，{s_delta}）")

    tag_weights, tag_neg, tag_pos = (prof.get("tag_weights") or {}), 0, 0
    for raw_tag in item.get("tags") or []:
        if isinstance(tw := tag_weights.get(tag := clean_text(raw_tag)), dict):
            t_delta = int(tw.get("weight_delta") or 0)
            if t_delta < 0 and tag_neg > -20:
                applied = max(t_delta, -20 - tag_neg)
                tag_neg += applied
                downweight_reasons.append(f"标签降权：{tag}（{applied}）")
            elif t_delta > 0 and tag_pos < 10:
                tag_pos += min(t_delta, 10 - tag_pos)
    weight_delta += tag_neg + tag_pos

    title, pat_neg = clean_text(item.get("title")), 0
    title_lower = title.lower()
    for p in prof.get("downweighted_patterns") or []:
        if (pat := str(p.get("pattern") or "").strip()) and pat_neg > -25:
            if _ascii_token_in(pat.lower(), title_lower) if pat.isascii() else (pat in title):
                applied = max(int(p.get("weight_delta") or -10), -25 - pat_neg)
                pat_neg += applied
                downweight_reasons.append(f"相似内容降权：「{pat}」（{applied}）")
    weight_delta += pat_neg
    return {"score": max(0, min(100, base + weight_delta)), "weight_delta": weight_delta, "downweight_reasons": downweight_reasons, "feedback": feedback_obj}


def apply_feedback_to_items(
    items: list[dict[str, Any]], profile: dict[str, Any] | None = None,
    votes: dict[str, dict[str, Any]] | None = None, *, reference_date: date | None = None,
) -> list[dict[str, Any]]:
    ref = reference_date or datetime.now().date()
    return [{**it, **score_item(it, profile, votes, reference_date=ref)} for it in items]

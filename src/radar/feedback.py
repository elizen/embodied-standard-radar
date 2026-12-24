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

VALID_VOTES = {"up", "down", "clear"}
EXPLICIT_PATTERN_REASONS = {"偏花边水文", "非关注领域"}

# Protected core domain concepts that must NEVER receive negative weight adjustments
PROTECTED_CORE_TERMS: frozenset[str] = frozenset(
    {
        "人形机器人",
        "具身智能",
        "具身智能体",
        "国家标准",
        "强制性国家标准",
        "强标",
        "行业标准",
        "团体标准",
        "地方标准",
        "国际标准",
        "国标",
        "行标",
        "团标",
        "地标",
        "灵巧手",
        "双足机器人",
        "足式机器人",
        "仿生机器人",
        "具身大模型",
        "物理人工智能",
        "通用机器人",
        "机器人",
        "人工智能",
        "大模型",
        "标委会",
        "标准",
        "标准化",
        "政策",
        "征求意见",
        "征求意见稿",
        "拟立项",
        "编制说明",
        "现行",
        "即将实施",
        "正在审批",
        "融资",
        "并购",
        "ipo",
        "量产",
        "商业化",
        "供应链",
        "新品发布",
        "开源",
        "论文",
        "humanoid",
        "humanoids",
        "embodied",
        "embodied ai",
        "embodied intelligence",
        "robot",
        "robots",
        "robotics",
        "vla",
        "dexterous",
        "manipulation",
        "physical ai",
        "standard",
        "standards",
        "iso",
        "iec",
        "ieee",
        "itu",
        "gb",
        "gb/t",
        "gb/z",
        "tc591",
        "tc28",
        "tc260",
        "tc1",
        "miit",
        "samr",
        "sac",
        "arxiv",
        "lerobot",
        "isaac",
        "mujoco",
        "gr00t",
        "cosmos",
    }
)

# Protected CJK root substrings so n-gram splitting never penalizes parts of core terms
_PROTECTED_CJK_ROOTS: tuple[str, ...] = (
    "人形机器人",
    "具身智能体",
    "强制性国家标准",
    "国家标准",
    "行业标准",
    "团体标准",
    "地方标准",
    "国际标准",
    "灵巧手",
    "双足机器人",
    "足式机器人",
    "具身大模型",
    "征求意见稿",
    "编制说明",
    "标委会",
    "标准化",
    "人工智能",
    "大模型",
    "强标",
    "国标",
    "行标",
    "团标",
    "地标",
)

_CJK_STOPWORDS: frozenset[str] = frozenset(
    {
        "关于",
        "发布",
        "通知",
        "公告",
        "公示",
        "公司",
        "企业",
        "推出",
        "最新",
        "研究",
        "技术",
        "系统",
        "发展",
        "工作",
        "建设",
        "管理",
        "开展",
        "组织",
        "推进",
        "加快",
        "推动",
        "如何",
        "为什么",
        "什么",
        "我们",
        "他们",
        "可以",
        "进行",
        "通过",
        "基于",
        "用于",
        "以及",
        "相关",
        "正式",
        "全国",
        "中国",
        "北京",
        "上海",
        "世界",
        "全球",
        "年度",
        "行业",
        "产业",
        "领域",
        "应用",
        "方案",
        "要求",
        "规范",
        "指南",
        "方法",
        "通用",
        "项目",
        "计划",
        "平台",
        "中心",
        "创新",
        "科技",
        "智能",
        "时代",
        "未来",
        "今日",
        "重磅",
        "首次",
        "全面",
        "深度",
        "解读",
        "消息",
        "报道",
        "曝光",
        "回应",
        "宣布",
        "完成",
        "实现",
        "突破",
        "打造",
        "亮相",
        "登场",
        "引发",
        "网友",
        "热议",
    }
)

_EN_STOPWORDS: frozenset[str] = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "from",
        "that",
        "this",
        "new",
        "how",
        "why",
        "what",
        "into",
        "over",
        "more",
        "most",
        "news",
        "blog",
        "post",
        "update",
        "updates",
        "release",
        "using",
        "based",
        "via",
        "towards",
        "toward",
        "about",
        "after",
        "before",
        "between",
        "under",
        "your",
        "their",
        "our",
        "are",
        "was",
        "were",
        "will",
        "can",
        "has",
        "have",
        "had",
        "its",
        "all",
        "now",
        "out",
        "one",
        "two",
        "first",
        "next",
        "real",
        "world",
        "open",
        "model",
        "models",
        "system",
        "systems",
        "learning",
        "control",
        "policy",
        "data",
        "paper",
        "papers",
        "announces",
        "launches",
        "introduces",
    }
)

# High-salience fluff / off-topic markers prioritized for single-vote pattern extraction
_SALIENT_NOISE_CUES: tuple[str, ...] = (
    "春晚",
    "舞台表演",
    "舞台",
    "跳舞",
    "秧歌",
    "整活",
    "搞笑",
    "恶搞",
    "花絮",
    "吐槽",
    "网红",
    "八卦",
    "热搜",
    "综艺",
    "晚会",
    "表演",
    "视频合集",
    "表情包",
    "开箱",
    "带货",
    "扫地",
    "宠物",
    "玩具",
    "炒股",
    "涨停",
    "理财",
    "游戏",
    "娱乐",
    "营销",
    "软文",
    "段子",
    "viral",
    "prank",
    "funny",
    "gossip",
    "meme",
    "dancing",
    "tiktok",
    "giveaway",
    "sponsored",
    "clickbait",
    "horoscope",
    "celebrity",
)

_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")
_EN_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9\-]{2,}")
_CJK_SPLIT_PARTICLES_RE = re.compile(r"[的了在是有和与及把将被对从向到让把为以而但或也都很太最更又再还就才把]+")


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    content = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    tmp_path.write_text(content, encoding="utf-8")
    os.replace(tmp_path, path)


def is_protected_term(term: str) -> bool:
    """Return True if term is a protected core domain term or substring of one."""
    cleaned = clean_text(term)
    if not cleaned:
        return True
    lower = cleaned.lower()
    if lower in PROTECTED_CORE_TERMS or cleaned in PROTECTED_CORE_TERMS:
        return True
    # Prevent downweighting any 2-4 char slice of core CJK phrases (e.g. "人形", "具身", "机器", "国标")
    if _CJK_RUN_RE.fullmatch(cleaned):
        for root in _PROTECTED_CJK_ROOTS:
            if cleaned in root:
                return True
    return False


def _is_valid_pattern_token(token: str) -> bool:
    if not token:
        return False
    lower = token.lower()
    if is_protected_term(token):
        return False
    if _CJK_RUN_RE.fullmatch(token):
        if not (2 <= len(token) <= 4):
            return False
        if token in _CJK_STOPWORDS:
            return False
        # Avoid tokens whose head or tail is a pure stopword particle
        if token[0] in "的了在是有和与及把将被对从向到让为以而但或也都很太最更又再还就才":
            return False
        if token[-1] in "的了在是有和与及把将被对从向到让为以而但或也都很太最更又再还就才":
            return False
        return True
    # ASCII/English token
    if len(lower) < 3 or lower in _EN_STOPWORDS or lower.isdigit():
        return False
    return True


def _extract_title_tokens(title: str) -> set[str]:
    """Extract candidate 2-4 char CJK tokens and English words from a title."""
    cleaned = clean_text(title)
    if not cleaned:
        return set()
    tokens: set[str] = set()

    # English words
    for m in _EN_WORD_RE.finditer(cleaned):
        tok = m.group(0).lower().strip("-")
        if _is_valid_pattern_token(tok):
            tokens.add(tok)

    # CJK runs: strip protected roots first so n-grams don't bleed across them
    scrubbed = cleaned
    for root in sorted(_PROTECTED_CJK_ROOTS, key=len, reverse=True):
        scrubbed = scrubbed.replace(root, " ")

    for run_m in _CJK_RUN_RE.finditer(scrubbed):
        run = run_m.group(0)
        for seg in _CJK_SPLIT_PARTICLES_RE.split(run):
            seg = seg.strip()
            if len(seg) < 2:
                continue
            for n in (2, 3, 4):
                if len(seg) < n:
                    continue
                for i in range(0, len(seg) - n + 1):
                    cand = seg[i : i + n]
                    if _is_valid_pattern_token(cand):
                        tokens.add(cand)

    return tokens


def _extract_salient_single_tokens(title: str, max_tokens: int = 3) -> list[str]:
    """Extract at most `max_tokens` salient non-core tokens from one explicitly flagged title."""
    cleaned = clean_text(title)
    if not cleaned:
        return []
    lower = cleaned.lower()
    chosen: list[str] = []

    # 1. Known fluff/noise cues first
    for cue in _SALIENT_NOISE_CUES:
        if cue.isascii():
            if re.search(rf"(?<![A-Za-z0-9]){re.escape(cue)}(?![A-Za-z0-9])", lower):
                if _is_valid_pattern_token(cue) and cue not in chosen:
                    chosen.append(cue)
        elif cue in cleaned and _is_valid_pattern_token(cue) and cue not in chosen:
            chosen.append(cue)
        if len(chosen) >= max_tokens:
            return chosen

    # 2. Fall back to clean punctuation/particle-bounded non-core CJK phrases (2-4 chars) & EN words
    scrubbed = cleaned
    for root in sorted(_PROTECTED_CJK_ROOTS, key=len, reverse=True):
        scrubbed = scrubbed.replace(root, " ")

    for run_m in _CJK_RUN_RE.finditer(scrubbed):
        for seg in _CJK_SPLIT_PARTICLES_RE.split(run_m.group(0)):
            seg = seg.strip()
            if not seg:
                continue
            if 2 <= len(seg) <= 4 and _is_valid_pattern_token(seg) and seg not in chosen:
                chosen.append(seg)
            elif len(seg) > 4:
                head = seg[:2]
                tail = seg[-2:]
                for cand in (head, tail):
                    if _is_valid_pattern_token(cand) and cand not in chosen:
                        chosen.append(cand)
                        break
            if len(chosen) >= max_tokens:
                return chosen

    for m in _EN_WORD_RE.finditer(cleaned):
        tok = m.group(0).lower().strip("-")
        if _is_valid_pattern_token(tok) and tok not in chosen:
            chosen.append(tok)
            if len(chosen) >= max_tokens:
                return chosen

    return chosen


def load_feedback_store(feedback_path: str | Path | None = None) -> dict[str, Any]:
    """Load persistent feedback.json safely; return empty v1 structure if absent."""
    path = Path(feedback_path) if feedback_path else DEFAULT_FEEDBACK_PATH
    if not path.is_file():
        return {"version": 1, "updated_at": None, "votes": {}}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"version": 1, "updated_at": None, "votes": {}}
    if not isinstance(raw, dict):
        return {"version": 1, "updated_at": None, "votes": {}}
    votes_raw = raw.get("votes") if isinstance(raw.get("votes"), dict) else {}
    normalized_votes: dict[str, dict[str, Any]] = {}
    for k, v in votes_raw.items():
        if not isinstance(k, str) or not k.strip() or not isinstance(v, dict):
            continue
        vote_val = str(v.get("vote") or "").strip().lower()
        if vote_val not in ("up", "down"):
            continue
        normalized_votes[k.strip()] = {
            "vote": vote_val,
            "reason": clean_text(v.get("reason")),
            "title": clean_text(v.get("title")),
            "source_id": clean_text(v.get("source_id")),
            "track": clean_text(v.get("track")).lower(),
            "tags": dedupe_str_list([str(t) for t in (v.get("tags") or []) if t]),
            "voted_at": str(v.get("voted_at") or raw.get("updated_at") or now_iso()),
        }
    return {
        "version": int(raw.get("version") or 1),
        "updated_at": raw.get("updated_at"),
        "votes": normalized_votes,
    }


def save_feedback_store(store: dict[str, Any], feedback_path: str | Path | None = None) -> Path:
    path = Path(feedback_path) if feedback_path else DEFAULT_FEEDBACK_PATH
    payload = {
        "version": 1,
        "updated_at": store.get("updated_at") or now_iso(),
        "votes": store.get("votes") or {},
    }
    _write_json_atomic(path, payload)
    return path


class FeedbackEngine:
    """Manage persistent user votes, summarize adaptive downweighting rules, and score items."""

    def __init__(
        self,
        feedback_path: str | Path | None = None,
        profile_path: str | Path | None = None,
    ) -> None:
        self.feedback_path = Path(feedback_path) if feedback_path else DEFAULT_FEEDBACK_PATH
        if profile_path is not None:
            self.profile_path: Path | None = Path(profile_path)
        elif feedback_path is None:
            self.profile_path = DEFAULT_PROFILE_PATH
        else:
            self.profile_path = self.feedback_path.with_name("feedback_profile.json")
        self.store = load_feedback_store(self.feedback_path)

    @property
    def votes(self) -> dict[str, dict[str, Any]]:
        return self.store["votes"]

    def save(self) -> None:
        self.store["updated_at"] = now_iso()
        save_feedback_store(self.store, self.feedback_path)

    def record_vote(
        self,
        project_key: str,
        vote: str,
        *,
        reason: str = "",
        title: str = "",
        source_id: str = "",
        track: str = "",
        tags: list[str] | None = None,
        voted_at: str | None = None,
    ) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
        """Record an 'up', 'down', or 'clear' vote, persist store & profile, return (votes, profile)."""
        key = str(project_key or "").strip()
        if not key:
            raise ValueError("project_key is required")
        vote_norm = str(vote or "").strip().lower()
        if vote_norm not in VALID_VOTES:
            raise ValueError(f"Invalid vote '{vote}'. Expected one of: up, down, clear")

        if vote_norm == "clear":
            self.votes.pop(key, None)
        else:
            existing = self.votes.get(key) or {}
            self.votes[key] = {
                "vote": vote_norm,
                "reason": clean_text(reason) if vote_norm == "down" else clean_text(reason),
                "title": clean_text(title) or str(existing.get("title") or ""),
                "source_id": clean_text(source_id) or str(existing.get("source_id") or ""),
                "track": clean_text(track).lower() or str(existing.get("track") or ""),
                "tags": dedupe_str_list([str(t) for t in tags]) if tags is not None else list(existing.get("tags") or []),
                "voted_at": voted_at or now_iso(),
            }

        self.save()
        profile = self.compute_profile()
        self.save_profile(profile)
        return dict(self.votes), profile

    def import_votes(
        self,
        payload: dict[str, Any] | str | Path,
    ) -> tuple[int, dict[str, dict[str, Any]], dict[str, Any]]:
        """Merge exported browser feedback JSON into config/feedback.json."""
        if isinstance(payload, (str, Path)):
            raw = json.loads(Path(payload).read_text(encoding="utf-8"))
        else:
            raw = payload

        if not isinstance(raw, dict):
            raise ValueError("Feedback import payload must be a JSON object")

        incoming_votes = raw.get("votes") if isinstance(raw.get("votes"), dict) else raw
        if not isinstance(incoming_votes, dict):
            raise ValueError("Feedback import payload contains no valid 'votes' object")

        merged_count = 0
        for key, entry in incoming_votes.items():
            if not isinstance(key, str) or not key.strip() or not isinstance(entry, dict):
                continue
            vote_val = str(entry.get("vote") or "").strip().lower()
            if vote_val == "clear":
                if key.strip() in self.votes:
                    del self.votes[key.strip()]
                    merged_count += 1
                continue
            if vote_val not in ("up", "down"):
                continue

            norm_key = key.strip()
            incoming_ts = str(entry.get("voted_at") or raw.get("updated_at") or now_iso())
            existing = self.votes.get(norm_key)
            if existing and str(existing.get("voted_at") or "") > incoming_ts:
                continue

            self.votes[norm_key] = {
                "vote": vote_val,
                "reason": clean_text(entry.get("reason")),
                "title": clean_text(entry.get("title")) or (existing.get("title", "") if existing else ""),
                "source_id": clean_text(entry.get("source_id")) or (existing.get("source_id", "") if existing else ""),
                "track": clean_text(entry.get("track")).lower() or (existing.get("track", "") if existing else ""),
                "tags": dedupe_str_list([str(t) for t in (entry.get("tags") or []) if t])
                or (list(existing.get("tags") or []) if existing else []),
                "voted_at": incoming_ts,
            }
            merged_count += 1

        self.save()
        profile = self.compute_profile()
        self.save_profile(profile)
        return merged_count, dict(self.votes), profile

    def save_profile(self, profile: dict[str, Any], path: str | Path | None = None) -> Path | None:
        target = Path(path) if path else self.profile_path
        if target is None:
            return None
        _write_json_atomic(target, profile)
        return target

    def compute_profile(self, generated_at: str | None = None) -> dict[str, Any]:
        """Summarize votes into source weights, tag weights, negative patterns, and summary lines."""
        ts = generated_at or now_iso()
        up_count = 0
        down_count = 0
        reason_counts: Counter[str] = Counter()

        src_stats: dict[str, dict[str, int]] = {}
        tag_stats: dict[str, dict[str, int]] = {}

        # Track token -> set of downvoted project_keys / upvoted project_keys
        down_token_docs: dict[str, set[str]] = {}
        up_token_docs: dict[str, set[str]] = {}
        explicit_token_docs: dict[str, set[str]] = {}
        token_reasons: dict[str, set[str]] = {}
        token_examples: dict[str, list[str]] = {}

        recent_votes: list[dict[str, Any]] = []

        for key, entry in self.votes.items():
            vote = entry.get("vote")
            if vote not in ("up", "down"):
                continue
            is_up = vote == "up"
            if is_up:
                up_count += 1
            else:
                down_count += 1
                reason = clean_text(entry.get("reason"))
                if reason:
                    reason_counts[reason] += 1

            sid = clean_text(entry.get("source_id"))
            if sid:
                st = src_stats.setdefault(sid, {"up": 0, "down": 0})
                st["up" if is_up else "down"] += 1

            for raw_tag in entry.get("tags") or []:
                tag = clean_text(raw_tag)
                if not tag:
                    continue
                tst = tag_stats.setdefault(tag, {"up": 0, "down": 0})
                tst["up" if is_up else "down"] += 1

            title = clean_text(entry.get("title"))
            if title:
                toks = _extract_title_tokens(title)
                if is_up:
                    for tok in toks:
                        up_token_docs.setdefault(tok, set()).add(key)
                else:
                    reason = clean_text(entry.get("reason"))
                    for tok in toks:
                        down_token_docs.setdefault(tok, set()).add(key)
                        if reason:
                            token_reasons.setdefault(tok, set()).add(reason)
                        ex_list = token_examples.setdefault(tok, [])
                        if title not in ex_list and len(ex_list) < 3:
                            ex_list.append(title)
                    if reason in EXPLICIT_PATTERN_REASONS:
                        for tok in _extract_salient_single_tokens(title, max_tokens=3):
                            explicit_token_docs.setdefault(tok, set()).add(key)
                            down_token_docs.setdefault(tok, set()).add(key)
                            token_reasons.setdefault(tok, set()).add(reason)
                            ex_list = token_examples.setdefault(tok, [])
                            if title not in ex_list and len(ex_list) < 3:
                                ex_list.append(title)

            recent_votes.append(
                {
                    "project_key": key,
                    "vote": vote,
                    "reason": clean_text(entry.get("reason")),
                    "title": title,
                    "source_id": sid,
                    "track": clean_text(entry.get("track")).lower(),
                    "voted_at": str(entry.get("voted_at") or ""),
                }
            )

        recent_votes.sort(key=lambda r: (r["voted_at"], r["project_key"]), reverse=True)

        # 1. Source weights
        source_weights: dict[str, dict[str, Any]] = {}
        for sid, counts in sorted(src_stats.items()):
            up = counts["up"]
            down = counts["down"]
            total = up + down
            down_rate = round(down / total, 4) if total > 0 else 0.0
            if down >= 2 and down_rate >= 0.4:
                penalty = min(30, int(round(15 + (down_rate - 0.4) * 15 + min(down - 2, 3) * 2)))
                weight_delta = -max(15, penalty)
                status = "downweighted"
            elif up >= 2 and down == 0:
                weight_delta = 8
                status = "boosted"
            else:
                weight_delta = 0
                status = "normal"
            source_weights[sid] = {
                "source_id": sid,
                "up": up,
                "down": down,
                "total": total,
                "down_rate": down_rate,
                "weight_delta": weight_delta,
                "status": status,
            }

        # 2. Tag weights (strictly protect core terms from negative penalties)
        tag_weights: dict[str, dict[str, Any]] = {}
        for tag, counts in sorted(tag_stats.items()):
            up = counts["up"]
            down = counts["down"]
            total = up + down
            down_rate = round(down / total, 4) if total > 0 else 0.0
            protected = is_protected_term(tag)
            if not protected and down >= 2 and down_rate >= 0.5:
                weight_delta = -min(15, 6 + (down - 2) * 3)
                status = "downweighted"
            elif up >= 2 and down == 0:
                weight_delta = 5
                status = "boosted"
            else:
                continue
            tag_weights[tag] = {
                "tag": tag,
                "up": up,
                "down": down,
                "total": total,
                "down_rate": down_rate,
                "weight_delta": weight_delta,
                "status": status,
            }

        # 3. Downweighted title patterns (maximal repeated phrases + explicit reason cues)
        raw_candidates: list[dict[str, Any]] = []
        for tok, docs in down_token_docs.items():
            if is_protected_term(tok):
                continue
            up_docs = up_token_docs.get(tok, set())
            d_cnt = len(docs)
            u_cnt = len(up_docs)
            is_multi = d_cnt >= 2 and d_cnt > u_cnt
            is_explicit_single = (
                d_cnt >= 1
                and u_cnt == 0
                and tok in explicit_token_docs
                and bool(token_reasons.get(tok, set()) & EXPLICIT_PATTERN_REASONS)
            )
            if not (is_multi or is_explicit_single):
                continue
            if d_cnt >= 2:
                delta = -min(20, 10 + d_cnt * 2)
            else:
                delta = -10
            raw_candidates.append(
                {
                    "pattern": tok,
                    "count": d_cnt,
                    "docs": docs,
                    "reasons": sorted(token_reasons.get(tok, set())),
                    "weight_delta": delta,
                    "examples": token_examples.get(tok, [])[:2],
                }
            )

        # Deduplicate redundant shorter substrings that cover the exact same downvoted doc set
        raw_candidates.sort(key=lambda c: (len(c["pattern"]), c["count"]), reverse=True)
        kept_patterns: list[dict[str, Any]] = []
        for cand in raw_candidates:
            pat = cand["pattern"]
            docs = cand["docs"]
            redundant = False
            for existing in kept_patterns:
                if pat in existing["pattern"] and docs.issubset(existing["docs"]):
                    redundant = True
                    break
            if not redundant:
                kept_patterns.append(cand)

        kept_patterns.sort(
            key=lambda c: (abs(c["weight_delta"]), c["count"], len(c["pattern"]), c["pattern"]),
            reverse=True,
        )
        downweighted_patterns = [
            {
                "pattern": c["pattern"],
                "count": c["count"],
                "down_count": c["count"],
                "up_count": len(up_token_docs.get(c["pattern"], set())),
                "reason": "、".join(c["reasons"]),
                "reasons": c["reasons"],
                "weight_delta": c["weight_delta"],
                "examples": c["examples"],
            }
            for c in kept_patterns[:30]
        ]

        # 4. Human-readable Chinese summary lines
        summary_lines: list[str] = []
        if up_count == 0 and down_count == 0:
            summary_lines.append("暂无偏好反馈记录，当前所有信源与条目按默认权重排序。")
        else:
            summary_lines.append(f"累计偏好反馈：关注 👍 {up_count} 条，降权 👎 {down_count} 条。")

        down_sources = [
            s for s in source_weights.values() if s["status"] == "downweighted"
        ]
        boosted_sources = [
            s for s in source_weights.values() if s["status"] == "boosted"
        ]
        if down_sources:
            desc = "、".join(
                f"{s['source_id']}（踩 {s['down']}/{s['total']}，{s['weight_delta']}）"
                for s in sorted(down_sources, key=lambda x: x["weight_delta"])[:5]
            )
            summary_lines.append(f"已自动降权信源（{len(down_sources)} 个）：{desc}。")
        if boosted_sources:
            desc = "、".join(
                f"{s['source_id']}（+{s['weight_delta']}）"
                for s in boosted_sources[:5]
            )
            summary_lines.append(f"已加权高信噪比信源（{len(boosted_sources)} 个）：{desc}。")

        if downweighted_patterns:
            pat_desc = "、".join(
                f"「{p['pattern']}」({p['weight_delta']})"
                for p in downweighted_patterns[:8]
            )
            summary_lines.append(f"已提炼负向关键词模式（{len(downweighted_patterns)} 项）：{pat_desc}。")

        down_tags = [t for t in tag_weights.values() if t["status"] == "downweighted"]
        if down_tags:
            tag_desc = "、".join(f"{t['tag']}({t['weight_delta']})" for t in down_tags[:6])
            summary_lines.append(f"已降权非核心标签（{len(down_tags)} 项）：{tag_desc}。")

        return {
            "version": 1,
            "updated_at": ts,
            "generated_at": ts,
            "stats": {
                "up_count": up_count,
                "down_count": down_count,
                "total_votes": up_count + down_count,
            },
            "source_weights": source_weights,
            "tag_weights": tag_weights,
            "downweighted_patterns": downweighted_patterns,
            "reason_counts": dict(reason_counts.most_common()),
            "summary_lines": summary_lines,
            "recent_votes": recent_votes[:30],
        }

    def summarize_for_meta(self, profile: dict[str, Any] | None = None) -> dict[str, Any]:
        prof = profile if profile is not None else self.compute_profile()
        down_sources = [
            sid
            for sid, info in (prof.get("source_weights") or {}).items()
            if info.get("status") == "downweighted"
        ]
        return {
            "up_count": int(prof.get("stats", {}).get("up_count", 0)),
            "down_count": int(prof.get("stats", {}).get("down_count", 0)),
            "downweighted_sources": down_sources,
            "downweighted_patterns_count": len(prof.get("downweighted_patterns") or []),
            "summary_lines": list(prof.get("summary_lines") or []),
        }


def _days_since(date_str: str | None, ref_date: date) -> int | None:
    if not date_str:
        return None
    s = str(date_str).strip()[:10]
    try:
        d = date.fromisoformat(s)
    except ValueError:
        return None
    return max(0, (ref_date - d).days)


def score_item(
    item: dict[str, Any],
    profile: dict[str, Any] | None = None,
    votes: dict[str, dict[str, Any]] | None = None,
    *,
    reference_date: date | None = None,
) -> dict[str, Any]:
    """Compute item score (0..100), weight_delta, downweight_reasons, and direct feedback."""
    ref = reference_date or datetime.now().date()
    prof = profile or {}
    vote_map = votes or {}

    base = 50
    if item.get("relevance") == "core":
        base += 20
    else:
        base += 5

    if item.get("std_code") or item.get("plan_code"):
        base += 8
    status = str(item.get("status") or "")
    if status in ("征求意见", "正在审批", "即将实施", "现行", "已发布"):
        base += 7
    if item.get("attachments"):
        base += 4
    if item.get("is_new"):
        base += 4

    age = _days_since(item.get("published_at") or str(item.get("first_seen") or "")[:10], ref)
    if age is not None:
        if age <= 3:
            base += 8
        elif age <= 7:
            base += 5
        elif age <= 30:
            base += 2

    weight_delta = 0
    downweight_reasons: list[str] = []

    project_key = str(item.get("project_key") or item.get("id") or "")
    direct_entry = vote_map.get(project_key)
    feedback_obj: dict[str, Any] | None = None
    if isinstance(direct_entry, dict) and direct_entry.get("vote") in ("up", "down"):
        fb_vote = direct_entry["vote"]
        fb_reason = clean_text(direct_entry.get("reason"))
        feedback_obj = {
            "vote": fb_vote,
            "reason": fb_reason,
            "voted_at": str(direct_entry.get("voted_at") or ""),
        }
        if fb_vote == "up":
            weight_delta += 20
        else:
            weight_delta -= 40
            downweight_reasons.append(f"已差评：{fb_reason}" if fb_reason else "已手动差评")

    # Source weight adjustment
    source_id = str(item.get("source_id") or "")
    sw = (prof.get("source_weights") or {}).get(source_id)
    if isinstance(sw, dict):
        s_delta = int(sw.get("weight_delta") or 0)
        if s_delta != 0:
            weight_delta += s_delta
            if s_delta < 0:
                downweight_reasons.append(
                    f"信源降权：{source_id}（踩 {sw.get('down', 0)}/{sw.get('total', 0)}，{s_delta}）"
                )

    # Tag weight adjustment (capped)
    tag_weights = prof.get("tag_weights") or {}
    tag_neg = 0
    tag_pos = 0
    for raw_tag in item.get("tags") or []:
        tag = clean_text(raw_tag)
        tw = tag_weights.get(tag)
        if not isinstance(tw, dict):
            continue
        t_delta = int(tw.get("weight_delta") or 0)
        if t_delta < 0 and tag_neg > -20:
            applied = max(t_delta, -20 - tag_neg)
            tag_neg += applied
            downweight_reasons.append(f"标签降权：{tag}（{applied}）")
        elif t_delta > 0 and tag_pos < 10:
            applied = min(t_delta, 10 - tag_pos)
            tag_pos += applied
    weight_delta += tag_neg + tag_pos

    # Negative title pattern matching (capped at -25)
    title = clean_text(item.get("title"))
    title_lower = title.lower()
    pat_neg = 0
    for p in prof.get("downweighted_patterns") or []:
        pat = str(p.get("pattern") or "").strip()
        if not pat or pat_neg <= -25:
            continue
        matched = False
        if pat.isascii():
            matched = re.search(rf"(?<![A-Za-z0-9]){re.escape(pat.lower())}(?![A-Za-z0-9])", title_lower) is not None
        else:
            matched = pat in title
        if matched:
            p_delta = int(p.get("weight_delta") or -10)
            applied = max(p_delta, -25 - pat_neg)
            pat_neg += applied
            downweight_reasons.append(f"相似内容降权：「{pat}」（{applied}）")
    weight_delta += pat_neg

    final_score = max(0, min(100, base + weight_delta))
    return {
        "score": final_score,
        "weight_delta": weight_delta,
        "downweight_reasons": downweight_reasons,
        "feedback": feedback_obj,
    }


def apply_feedback_to_items(
    items: list[dict[str, Any]],
    profile: dict[str, Any] | None = None,
    votes: dict[str, dict[str, Any]] | None = None,
    *,
    reference_date: date | None = None,
) -> list[dict[str, Any]]:
    """Return copies of items annotated with score, weight_delta, downweight_reasons, feedback."""
    ref = reference_date or datetime.now().date()
    enriched: list[dict[str, Any]] = []
    for item in items:
        copy_item = dict(item)
        scoring = score_item(copy_item, profile, votes, reference_date=ref)
        copy_item.update(scoring)
        enriched.append(copy_item)
    return enriched

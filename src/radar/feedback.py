"""Persistent user feedback store, adaptive downweighting profiler, and item scorer."""
from __future__ import annotations; from collections import Counter; from datetime import date, datetime; import functools, itertools, json, os, re; from pathlib import Path
from typing import Any; from .models import clean_text, dedupe_str_list, now_iso; Obj = dict[str, Any]; PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FEEDBACK_PATH, DEFAULT_PROFILE_PATH = PROJECT_ROOT / "config/feedback.json", PROJECT_ROOT / "config/feedback_profile.json"
VALID_VOTES, EXPLICIT_PATTERN_REASONS = {"up", "down", "clear"}, {"偏花边水文", "非关注领域"}; PROTECTED_CORE_TERMS: frozenset[str] = frozenset((
    "人形机器人|具身智能|具身智能体|国家标准|强制性国家标准|强标|行业标准|团体标准|地方标准|国际标准|国标|行标|团标|地标|灵巧手|双足机器人|足式机器人|"
    "仿生机器人|具身大模型|物理人工智能|通用机器人|机器人|人工智能|大模型|标委会|标准|标准化|政策|征求意见|征求意见稿|拟立项|编制说明|现行|即将实施|"
    "正在审批|融资|并购|ipo|量产|商业化|供应链|新品发布|开源|论文|humanoid|humanoids|embodied|embodied ai|embodied intelligence|robot|"
    "robots|robotics|vla|dexterous|manipulation|physical ai|standard|standards|iso|iec|ieee|itu|gb|gb/t|gb/z|tc591|tc28|tc260|tc1|"
    "miit|samr|sac|arxiv|lerobot|isaac|mujoco|gr00t|cosmos"
).split("|")); _ROOTS = tuple(sorted((
    "人形机器人|具身智能体|强制性国家标准|国家标准|行业标准|团体标准|地方标准|国际标准|灵巧手|双足机器人|足式机器人|具身大模型|征求意见稿|编制说明|"
    "标委会|标准化|人工智能|大模型|强标|国标|行标|团标|地标"
).split("|"), key=len, reverse=True)); _CJK_STOP = frozenset((
    "关于 发布 通知 公告 公示 公司 企业 推出 最新 研究 技术 系统 发展 工作 建设 管理 开展 组织 推进 加快 推动 如何 为什么 什么 我们 他们 可以 进行 通过 基于 "
    "用于 以及 相关 正式 全国 中国 北京 上海 世界 全球 年度 行业 产业 领域 应用 方案 要求 规范 指南 方法 通用 项目 计划 平台 中心 创新 科技 智能 时代 未来 "
    "今日 重磅 首次 全面 深度 解读 消息 报道 曝光 回应 宣布 完成 实现 突破 打造 亮相 登场 引发 网友 热议"
).split()); _EN_STOP = frozenset((
    "the and for with from that this new how why what into over more most news blog post update updates release using based via "
    "towards toward about after before between under your their our are was were will can has have had its all now out one two "
    "first next real world open model models system systems learning control policy data paper papers announces launches introduces"
).split()); _CUES = tuple((
    "春晚 舞台表演 舞台 跳舞 秧歌 整活 搞笑 恶搞 花絮 吐槽 网红 八卦 热搜 综艺 晚会 表演 视频合集 表情包 开箱 带货 扫地 宠物 玩具 炒股 涨停 理财 游戏 "
    "娱乐 营销 软文 段子 viral prank funny gossip meme dancing tiktok giveaway sponsored clickbait horoscope celebrity"
).split()); _PARTICLES = frozenset("的了在是有和与及把将被对从向到让为以而但或也都很太最更又再还就才"); _CJK_RE, _EN_RE = re.compile(r"[\u4e00-\u9fff]+"), re.compile(r"[A-Za-z][A-Za-z0-9\-]{2,}")
_SPLIT_RE = re.compile(r"[的了在是有和与及把将被对从向到让为以而但或也都很太最更又再还就才]+")
@functools.lru_cache(maxsize=256)
def _ascii_rx(tok: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![A-Za-z0-9]){re.escape(tok)}(?![A-Za-z0-9])")
def _write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True); (tmp := path.with_name(f".{path.name}.tmp.{os.getpid()}")).write_text(text, encoding="utf-8"); os.replace(tmp, path)
def is_protected_term(term: str) -> bool:
    c = clean_text(term)
    return not c or c.lower() in PROTECTED_CORE_TERMS or c in PROTECTED_CORE_TERMS or bool(
        _CJK_RE.fullmatch(c) and any(c in r for r in _ROOTS))
def _valid_tok(tok: str) -> bool:
    if not tok or is_protected_term(tok):
        return False
    if _CJK_RE.fullmatch(tok):
        return 2 <= len(tok) <= 4 and tok not in _CJK_STOP and tok[0] not in _PARTICLES and tok[-1] not in _PARTICLES
    return len(low := tok.lower()) >= 3 and low not in _EN_STOP and not low.isdigit()
def _cjk_segs(text: str) -> list[str]:
    t = functools.reduce(lambda s, r: s.replace(r, " "), _ROOTS, text)
    return [s for m in _CJK_RE.finditer(t) for raw in _SPLIT_RE.split(m[0]) if (s := raw.strip())]
def _extract_toks(title: str) -> set[str]:
    if not (c := clean_text(title)):
        return set()
    en = {t for m in _EN_RE.finditer(c) if _valid_tok(t := m[0].lower().strip("-"))}
    return en | {w for s in _cjk_segs(c) for n in (2, 3, 4) for i in range(max(0, len(s) - n + 1)) if len(s) >= n and _valid_tok(w := s[i:i + n])}
def _extract_salient(title: str, cap: int = 3) -> list[str]:
    if not (c := clean_text(title)):
        return []
    low = c.lower(); cues = (q for q in _CUES if (bool(_ascii_rx(q).search(low)) if q.isascii() else (q in c)))
    segs = (next((w for w in ([s] if 2 <= len(s) <= 4 else ([s[:2], s[-2:]] if len(s) > 4 else [])) if _valid_tok(w)), "") for s in _cjk_segs(c))
    return list(itertools.islice(dict.fromkeys(t for t in itertools.chain(cues, segs, (m[0].lower().strip("-") for m in _EN_RE.finditer(c))) if _valid_tok(t)), cap))
def _vote_rec(vote: str, e: Obj, prev: Obj | None = None, ts: str = "") -> Obj:
    p, tags = (prev or {}), dedupe_str_list([str(t) for t in (e.get("tags") or []) if t])
    return {"vote": vote, "reason": clean_text(e.get("reason")), "title": clean_text(e.get("title")) or str(p.get("title") or ""),
            "source_id": clean_text(e.get("source_id")) or str(p.get("source_id") or ""), "tags": tags or list(p.get("tags") or []),
            "track": clean_text(e.get("track")).lower() or str(p.get("track") or ""), "voted_at": ts or str(e.get("voted_at") or now_iso())}
class FeedbackEngine:
    def __init__(self, feedback_path: str | Path | None = None, profile_path: str | Path | None = None) -> None:
        self.feedback_path = Path(feedback_path) if feedback_path else DEFAULT_FEEDBACK_PATH
        def_p = DEFAULT_PROFILE_PATH if feedback_path is None else self.feedback_path.with_name("feedback_profile.json")
        self.profile_path = Path(profile_path) if profile_path is not None else def_p
        try:
            raw = json.loads(self.feedback_path.read_text(encoding="utf-8")) if self.feedback_path.is_file() else {}
        except (OSError, json.JSONDecodeError):
            raw = {}
        vr = raw.get("votes") if isinstance(raw, dict) and isinstance(raw.get("votes"), dict) else {}
        votes = {k.strip(): _vote_rec(vv, v, ts=str(v.get("voted_at") or raw.get("updated_at") or now_iso()))
                 for k, v in vr.items() if isinstance(k, str) and k.strip() and isinstance(v, dict)
                 and (vv := str(v.get("vote") or "").strip().lower()) in ("up", "down")}
        self.store: Obj = {"version": int((raw if isinstance(raw, dict) else {}).get("version") or 1),
                           "updated_at": (raw if isinstance(raw, dict) else {}).get("updated_at"), "votes": votes}
    @property
    def votes(self) -> dict[str, Obj]:
        return self.store["votes"]
    def save(self) -> None:
        self.store["updated_at"] = now_iso()
        _write_text_atomic(self.feedback_path, json.dumps({"version": 1, "updated_at": self.store["updated_at"], "votes": self.votes}, ensure_ascii=False, indent=2) + "\n")
    def save_profile(self, profile: Obj, path: str | Path | None = None) -> Path | None:
        if (t := Path(path) if path else self.profile_path) is not None:
            _write_text_atomic(t, json.dumps(profile, ensure_ascii=False, indent=2) + "\n")
        return t
    def _persist(self) -> tuple[dict[str, Obj], Obj]:
        self.save(); self.save_profile(prof := self.compute_profile())
        return dict(self.votes), prof
    def record_vote(self, project_key: str, vote: str, *, reason: str = "", title: str = "", source_id: str = "",
                    track: str = "", tags: list[str] | None = None, voted_at: str | None = None) -> tuple[dict[str, Obj], Obj]:
        if not (k := str(project_key or "").strip()) or (vn := str(vote or "").strip().lower()) not in VALID_VOTES:
            raise ValueError(f"Invalid key/vote: {project_key!r}/{vote!r}")
        if vn == "clear":
            self.votes.pop(k, None)
        else:
            ex = self.votes.get(k) or {}; inp = {"reason": reason, "title": title, "source_id": source_id, "track": track, "tags": tags if tags is not None else ex.get("tags")}
            self.votes[k] = _vote_rec(vn, inp, ex, voted_at or now_iso()) | ({"tags": []} if tags is not None and not tags else {})
        return self._persist()
    def import_votes(self, payload: Obj | str | Path) -> tuple[int, dict[str, Obj], Obj]:
        raw = json.loads(Path(payload).read_text(encoding="utf-8")) if isinstance(payload, (str, Path)) else payload
        inc = raw.get("votes") if isinstance(raw, dict) and isinstance(raw.get("votes"), dict) else raw
        if not isinstance(raw, dict) or not isinstance(inc, dict):
            raise ValueError("Invalid feedback import payload")
        merged = 0
        for k, e in inc.items():
            if not (isinstance(k, str) and (nk := k.strip()) and isinstance(e, dict)):
                continue
            vv, ts, ex = str(e.get("vote") or "").strip().lower(), str(e.get("voted_at") or raw.get("updated_at") or now_iso()), self.votes.get(nk)
            if vv == "clear" and nk in self.votes:
                self.votes.pop(nk, None); merged += 1
            elif vv in ("up", "down") and not (ex and str(ex.get("voted_at") or "") > ts):
                self.votes[nk], merged = _vote_rec(vv, e, ex, ts), merged + 1
        return merged, *self._persist()
    def compute_profile(self, generated_at: str | None = None) -> Obj:
        ts, up_c, dn_c, r_cnt = (generated_at or now_iso()), 0, 0, Counter()
        s_up, s_dn, t_up, t_dn, dn_d, up_d, exp_d, t_rsn, t_ex, recent = Counter(), Counter(), Counter(), Counter(), {}, {}, set(), {}, {}, []
        def _mdn(tok: str, k: str, r: str, ttl: str, exp: bool = False) -> None:
            dn_d.setdefault(tok, set()).add(k); exp_d.update((tok,) if exp else ()); t_rsn.setdefault(tok, set()).update((r,) if r else ())
            if ttl not in (exs := t_ex.setdefault(tok, [])) and len(exs) < 3:
                exs.append(ttl)
        for k, e in self.votes.items():
            if (v := e.get("vote")) not in ("up", "down"):
                continue
            iu, r, ttl, sid = (v == "up"), clean_text(e.get("reason")), clean_text(e.get("title")), clean_text(e.get("source_id"))
            up_c, dn_c = up_c + int(iu), dn_c + int(not iu); r_cnt.update((r,) if (not iu and r) else ())
            if sid:
                (s_up if iu else s_dn)[sid] += 1
            for tg in filter(None, (clean_text(rt) for rt in (e.get("tags") or []))):
                (t_up if iu else t_dn)[tg] += 1
            for tok in (_extract_toks(ttl) if ttl else ()):
                up_d.setdefault(tok, set()).add(k) if iu else _mdn(tok, k, r, ttl)
            for tok in (_extract_salient(ttl, 3) if (ttl and not iu and r in EXPLICIT_PATTERN_REASONS) else ()):
                _mdn(tok, k, r, ttl, True)
            recent.append({"project_key": k, "vote": v, "reason": r, "title": ttl, "source_id": sid,
                           "track": clean_text(e.get("track")).lower(), "voted_at": str(e.get("voted_at") or "")})
        recent.sort(key=lambda x: (x["voted_at"], x["project_key"]), reverse=True)
        sw = {sid: {"source_id": sid, "up": u, "down": d, "total": tot, "down_rate": rt, "weight_delta": dl, "status": st}
              for sid in sorted(set(s_up) | set(s_dn)) for u, d, tot in ((s_up[sid], s_dn[sid], s_up[sid] + s_dn[sid]),)
              for rt in (round(d / tot, 4) if tot else 0.0,)
              for dl, st in ((-max(15, min(30, round(15 + (rt - 0.4) * 15 + min(d - 2, 3) * 2))), "downweighted")
                             if (d >= 2 and rt >= 0.4) else ((8, "boosted") if (u >= 2 and d == 0) else (0, "normal")),)}
        tw = {tg: {"tag": tg, "up": u, "down": d, "total": tot, "down_rate": rt,
                   "weight_delta": (-min(15, 6 + (d - 2) * 3) if d else 5), "status": ("downweighted" if d else "boosted")}
              for tg in sorted(set(t_up) | set(t_dn)) for u, d, tot in ((t_up[tg], t_dn[tg], t_up[tg] + t_dn[tg]),)
              for rt in (round(d / tot, 4) if tot else 0.0,) if (not is_protected_term(tg) and d >= 2 and rt >= 0.5) or (u >= 2 and d == 0)}
        cands = sorted([{"p": tok, "c": len(ds), "ds": ds, "rs": sorted(t_rsn.get(tok, set())),
                         "dl": -min(20, 10 + len(ds) * 2) if len(ds) >= 2 else -10, "ex": t_ex.get(tok, [])[:2]}
                        for tok, ds in dn_d.items() if not is_protected_term(tok) and (
                            (len(ds) >= 2 and len(ds) > len(up_d.get(tok, set())))
                            or (len(ds) >= 1 and not up_d.get(tok) and tok in exp_d and bool(t_rsn.get(tok, set()) & EXPLICIT_PATTERN_REASONS))
                        )], key=lambda c: (len(c["p"]), c["c"]), reverse=True)
        kept: list[Obj] = []
        for c in cands:
            if not any(c["p"] in ex["p"] and c["ds"].issubset(ex["ds"]) for ex in kept):
                kept.append(c)
        kept.sort(key=lambda c: (abs(c["dl"]), c["c"], len(c["p"]), c["p"]), reverse=True)
        pats = [{"pattern": c["p"], "count": c["c"], "down_count": c["c"], "up_count": len(up_d.get(c["p"], set())),
                 "reason": "、".join(c["rs"]), "reasons": c["rs"], "weight_delta": c["dl"], "examples": c["ex"]} for c in kept[:30]]
        lns = ["暂无偏好反馈记录，当前所有信源与条目按默认权重排序。" if not (up_c or dn_c) else f"累计偏好反馈：关注 👍 {up_c} 条，降权 👎 {dn_c} 条。"]
        for hdr, arr, cap, fn in (
            ("已自动降权信源", sorted([s for s in sw.values() if s["status"] == "downweighted"], key=lambda x: x["weight_delta"]),
             5, lambda s: f"{s['source_id']}（踩 {s['down']}/{s['total']}，{s['weight_delta']}）"),
            ("已加权高信噪比信源", [s for s in sw.values() if s["status"] == "boosted"], 5, lambda s: f"{s['source_id']}（+{s['weight_delta']}）"),
            ("已提炼负向关键词模式", pats, 8, lambda p: f"「{p['pattern']}」({p['weight_delta']})"),
            ("已降权非核心标签", [t for t in tw.values() if t["status"] == "downweighted"], 6, lambda t: f"{t['tag']}({t['weight_delta']})"),
        ):
            if arr:
                lns.append(f"{hdr}（{len(arr)} {'个' if '信源' in hdr else '项'}）：{'、'.join(fn(x) for x in arr[:cap])}。")
        return {"version": 1, "updated_at": ts, "generated_at": ts, "stats": {"up_count": up_c, "down_count": dn_c, "total_votes": up_c + dn_c},
                "source_weights": sw, "tag_weights": tw, "downweighted_patterns": pats, "reason_counts": dict(r_cnt.most_common()),
                "summary_lines": lns, "recent_votes": recent[:30]}
    def summarize_for_meta(self, profile: Obj | None = None) -> Obj:
        p = profile if profile is not None else self.compute_profile(); ds = [s for s, v in (p.get("source_weights") or {}).items() if v.get("status") == "downweighted"]
        return {"up_count": int(p.get("stats", {}).get("up_count", 0)), "down_count": int(p.get("stats", {}).get("down_count", 0)),
                "downweighted_sources": ds, "downweighted_patterns_count": len(p.get("downweighted_patterns") or []),
                "summary_lines": list(p.get("summary_lines") or [])}
def score_item(item: Obj, profile: Obj | None = None, votes: dict[str, Obj] | None = None, *, reference_date: date | None = None) -> Obj:
    ref, prof, vmap = (reference_date or datetime.now().date()), (profile or {}), (votes or {}); st_ok = str(item.get("status") or "") in ("征求意见", "正在审批", "即将实施", "现行", "已发布")
    base = 50 + (20 if item.get("relevance") == "core" else 5) + (8 if (item.get("std_code") or item.get("plan_code")) else 0)
    base += (7 if st_ok else 0) + (4 if item.get("attachments") else 0) + (4 if item.get("is_new") else 0)
    if rd := (item.get("published_at") or str(item.get("first_seen") or "")[:10]):
        try:
            age = max(0, (ref - date.fromisoformat(str(rd).strip()[:10])).days); base += 8 if age <= 3 else (5 if age <= 7 else (2 if age <= 30 else 0))
        except ValueError:
            pass
    dl, rsns, fb, sid = 0, [], None, str(item.get("source_id") or "")
    if isinstance(dv := vmap.get(str(item.get("project_key") or item.get("id") or "")), dict) and dv.get("vote") in ("up", "down"):
        fv, fr = dv["vote"], clean_text(dv.get("reason")); fb, dl = {"vote": fv, "reason": fr, "voted_at": str(dv.get("voted_at") or "")}, (20 if fv == "up" else -40)
        rsns.extend([f"已差评：{fr}" if fr else "已手动差评"] if fv == "down" else [])
    if isinstance(sw := (prof.get("source_weights") or {}).get(sid), dict) and (sd := int(sw.get("weight_delta") or 0)):
        dl += sd; rsns.extend([f"信源降权：{sid}（踩 {sw.get('down', 0)}/{sw.get('total', 0)}，{sd}）"] if sd < 0 else [])
    tw_m, tn, tp = (prof.get("tag_weights") or {}), 0, 0
    for rt in item.get("tags") or []:
        if isinstance(tw := tw_m.get(tg := clean_text(rt)), dict) and (td := int(tw.get("weight_delta") or 0)):
            if td < 0 and tn > -20:
                tn += (ap := max(td, -20 - tn)); rsns.append(f"标签降权：{tg}（{ap}）")
            elif td > 0 and tp < 10:
                tp += min(td, 10 - tp)
    ttl, pn = clean_text(item.get("title")), 0
    for p in prof.get("downweighted_patterns") or []:
        pat = str(p.get("pattern") or "").strip()
        if pat and pn > -25 and (bool(_ascii_rx(pat.lower()).search(ttl.lower())) if pat.isascii() else (pat in ttl)):
            pn += (ap := max(int(p.get("weight_delta") or -10), -25 - pn)); rsns.append(f"相似内容降权：「{pat}」（{ap}）")
    return {"score": max(0, min(100, base + (dl := dl + tn + tp + pn))), "weight_delta": dl, "downweight_reasons": rsns, "feedback": fb}
def apply_feedback_to_items(items: list[Obj], profile: Obj | None = None, votes: dict[str, Obj] | None = None,
                            *, reference_date: date | None = None) -> list[Obj]:
    ref = reference_date or datetime.now().date()
    return [{**it, **score_item(it, profile, votes, reference_date=ref)} for it in items]

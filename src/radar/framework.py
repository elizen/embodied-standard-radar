"""Four-Line Industry Judgment & Verified Shipment/Funding Ledger Engine."""
from __future__ import annotations
import copy, functools, json, re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from .models import clean_text, now_iso, safe_url
from .storage import classify_item_tab_bucket, parse_iso_utc
from .taxonomy import _low_rx, _md_tbl

Obj = dict[str, Any]
DEFAULT_LIBRARY_DIR = Path(__file__).resolve().parents[2] / "library"
VALID_CHAIN_IDS = ("agi_to_ceiling", "tech_to_industry", "market_to_reality", "standard_to_policy")
VALID_DIAGNOSIS_CODES = ("inflection", "engineering_gap", "stack_shift", "hype_risk")
DIAGNOSIS_LABELS = {"inflection": "开始落地", "engineering_gap": "卡在工程关", "stack_shift": "路线在变", "hype_risk": "宣传过热"}

_CHAIN_SIGNAL_REGEX: dict[str, re.Pattern[str]] = {
    "agi_to_ceiling": re.compile(
        r"世界模型|World\s*Model|VLA|WAM|大模型|多模态|推理|OpenAI|DeepMind|Gemini|Physical\s+Intelligence|π0|Cosmos|GR00T|Qwen|Skild", re.I),
    "tech_to_industry": re.compile(
        r"关节|灵巧手|触觉|力控|算力|延迟|功耗|电池|电芯|连接器|钨丝|腱绳|仿真|\bSim(?:ulation|-to-Real|2Real)?\b|腰部|轮式|双臂|BOM|量产工艺", re.I),
    "market_to_reality": re.compile(r"出货|交付|订单|量产|融资|估值|IPO|并购|商业化|产线|工厂|复购|RaaS|营收|成本", re.I),
    "standard_to_policy": re.compile(r"标准|国标|行标|强标|部委|工信部|市监|发改|数据局|训练场|立项|报批|公示|AI\s*Act|ISO|准入", re.I),
}
_CHAIN_LOW_RX = {k: _low_rx(p.pattern) for k, p in _CHAIN_SIGNAL_REGEX.items()}
_FUNDING_RE = _low_rx(r"融资|估值|领投|IPO|并购|上市|基金|亿元|亿美元|\$[0-9]+\s*[MB]|Series\s+[A-F]")
_DEALS_STREAM_RE = _low_rx(r"融资|估值|领投|IPO|并购|上市|量产|交付|订单|出货|产线|进厂|商业化|复购|中标|采购|亿元|亿美元|\$[0-9]+\s*[MB]|Series\s+[A-F]")
_DEADLINE_RE = re.compile(r"截止[：:\s]*(\d{4}-\d{2}-\d{2})")
_TRACK_MATRIX_REGEX: dict[str, re.Pattern[str]] = {
    k: _low_rx(rx) for ks, rx in (
        (("wheeled-dual-arm-industrial", "wheeled-bimanual-factory"), r"轮式|双臂|异构|升降|上下料|分拣|G1-D|银河通用|Galbot|工位|仓库"),
        (("shared-brain-heavy-machinery",), r"工程机械|特种|矿山|矿卡|港口|巡检|重载|无人装备|机械臂|仓储|叉车|卸货"),
        (("upstream-actuators-batteries-connectors", "upstream-shovels-actuators-cells"), r"连接器|电池|电芯|减速器|丝杠|关节|执行器|电机|传感器|线束|供应链|机床"),
        (("biped-factory-logistics",), r"汽车|总装|搬运|料箱|Digit|Figure|Optimus|Walker|优必选|Agility|宝马|工厂"),
        (("biped-heavy-industrial-assembly",), r"双足|汽车|总装|3C|工厂|产线|Figure|Optimus|Walker|优必选|Digit|智元|宇树"),
        (("high-dof-tactile-dexterous-hand", "dexterous-hand-tactile-skin"), r"灵巧手|触觉|电子皮肤|夹爪|夹持器|末端|腱绳|钨丝|插拔|力控|Dexterous|Tactile"),
        (("video-world-action-foundation",), r"世界模型|World\s*Model|WAM|VLA|π0|Cosmos|GR00T|Physical\s+Intelligence|跨本体|基础模型|视频"),
        (("semantic-wrapper-middleware", "semantic-vlm-wrapper-middleware"), r"规划|Agent|智能体|多模态|推理|大模型|VLM|代码|任务编排|工具调用"),
        (("home-companion-humanoid", "domestic-biped-butler-short-term"), r"家庭|养老|康养|陪伴|家务|服务机器人|(?<![A-Za-z0-9])1X(?![A-Za-z0-9])|NEO|安全标准|双足"),
        (("data-collection-training-grounds", "uncalibrated-teleop-data-farms"), r"训练场|数据采集|数采|数据集|遥操作|标定|仿真|\bSim(?:ulation|-to-Real|2Real)?\b|合成数据|12353|0576"),
        (("showroom-biped-pr-orders",), r"双足|展演|文旅|导览|意向|签约|订单|租赁"),
    ) for k in ks
}
_OEM_GROUPS: tuple[tuple[str, ...], ...] = tuple(tuple(g.split("|")) for g in (
    "宇树|unitree|g1|h1|b2 || 智元|agibot|远征|灵犀 || 优必选|ubtech|walker || 银河通用|galbot || 傅利叶|fourier|gr-1|gr-2 || "
    "北京人形|天工|x-humanoid|具身天工 || 乐聚|kuavo|夸父 || 众擎|engineai|pm01|se01 || 星动纪元|robotera|星动 || 逐际动力|limx|cl-1|tron || "
    "加速进化|booster || 松延动力|noetix || 开普勒|kepler || 小米机器人|cyberone || 小鹏|iron || figure|figure 02|helix || "
    "agility|digit|robofab || 1x technologies|neo gamma || tesla|特斯拉|optimus || boston dynamics|波士顿动力|atlas || "
    "apptronik|apollo || sanctuary|phoenix || neura|4ne-1"
).split(" || "))

def _norm_diag(code: str, label: str) -> str:
    if (c := clean_text(code).lower()) in VALID_DIAGNOSIS_CODES:
        return c
    lbl = clean_text(label)
    return "inflection" if any(k in lbl for k in ("落地", "拐点")) else (
        "stack_shift" if any(k in lbl for k in ("路线", "重构", "替代")) else ("hype_risk" if any(k in lbl for k in ("过热", "风口", "泡沫")) else "engineering_gap"))

_CH_KEYS = ("id", "order", "kicker", "title", "phenomenon", "support_variables", "essence_rule", "falsification_questions", "related_tracks")
_SHIP_KEYS = ("company", "region", "flagship_product", "morphology", "claimed_narrative", "verified_delivery",
              "customer_type", "commercial_stage", "unit_economics", "evidence_tier", "essence_note", "as_of", "source_url")

def _sk_row(rid: str, tn: str, dc: str, a: str, t: str, m: str, p: str, verd: str, act: str) -> Obj:
    cell = lambda s: dict(zip(("level", "detail"), s.split("|", 1)))
    return {"id": rid, "track_name": tn, "diagnosis": DIAGNOSIS_LABELS[dc], "diagnosis_code": dc, "agi_signal": cell(a),
            "tech_industry_signal": cell(t), "market_signal": cell(m), "policy_standard_signal": cell(p),
            "essence_verdict": verd, "action_implication": act}

DEFAULT_FRAMEWORK_SKELETON: Obj = {
    "version": 1, "updated_at": "2026-12-28",
    "thesis_statement": "结合通用大模型能力边界、端侧延迟功耗与部件寿命账、核实客户复购及国家标准准入政策交叉核对项目成色。",
    "chains": [dict(zip(_CH_KEYS, r)) for r in (
        ("agi_to_ceiling", 1, "01 · AI 与大模型", "通用大模型能解决什么、在物理接触任务上还差在哪", "多模态与视频世界模型持续刷新规划与仿真指标。",
         ["基础模型迭代速度 vs 垂直微调增益", "云端秒级推理与端侧毫秒级力控时差"], "纯文本任务拆解易被下一代通用模型替代，高频接触力控与异常恢复数据才是硬门槛。",
         ["底座模型升级后自研模块是否直接多余？", "真实干扰下动作响应能否稳定在100ms内？"], ["tech"]),
        ("tech_to_industry", 2, "02 · 技术与量产", "控制延迟、整机功耗、零部件寿命与物料成本决定能否进厂", "发布会双足展示密集，工厂实际试点多用轮式双臂与专用夹爪。",
         ["高层模型对运动控制P99延迟影响", "批量机台回差、线束弯折寿命与电池衰减"], "工程落地看千台量产机能否加载同一参数连续两班倒稳定运行。",
         ["共用端侧芯片时控制回路P99延迟是否超20ms？", "关键传动件与连接器2000小时MTBF是多少？"], ["tech", "industry"]),
        ("market_to_reality", 3, "03 · 出货与融资", "区分宣传意向单与实际交付量，盯紧老客户复购和产业资金流向", "大额战略签约频现，但进厂验收台数与确认收入差距显著。",
         ["无约束力意向书 vs 第三方客户验收台数", "单工位24个月总拥有成本回本周期"], "无同一客户二次复购扩编的出货只是样机试用，资金正转向有稳定节拍与正向毛利的产品。",
         ["公开订单中有多少台已开票验收并独立运行？", "计入运维与电池损耗后能否在24个月内回本？"], ["industry"]),
        ("standard_to_policy", 4, "04 · 政策与标准", "从牵头单位、数据规范与强制安全标准看支持重点与准入门槛", "九部门发布50子门类指南，9项强制安全标准与数采规范同步推进。",
         ["牵头起草单位反映的资源支持方向", "电气熔断与身份标识码等强标准入红线"], "推荐性标准指明采购倾斜方向，强制性标准决定低质产能准入底线。",
         ["该标准是否会成为国企招标验收依据？", "无硬件级急停熔断如何通过强标型式试验？"], ["policy", "committee", "standard"]))],
    "cross_matrix": [
        _sk_row("wheeled-dual-arm-industrial", "轮式升降双臂 / 异构工业工位操作", "inflection", "强支撑|视频监督与腰臂协同提升成功率",
                "已过关|省去双足耗电且物料成本可控", "出现复购|汽配与3C客户走向十至百台复购", "纳入目录|285号文单列CB异构肢体",
                "模型、成本、复购与政策四项条件到位，率先规模交付。", "锁定腰臂作业空间与快换末端接口切入工厂招标。"),
        _sk_row("semantic-wrapper-middleware", "纯文本大模型任务规划封装层", "stack_shift", "易被替代|通用推理模型自带工具调用与拆解",
                "延迟偏高|云端调用秒级停顿无法闭环力控", "付费意愿低|下游不为纯软件包装层单独付高价", "责任追溯|身份标识与审计直追底座与整机厂",
                "脱离真机力控与异常回流的简单规划层易在模型升级后失价值。", "转向端侧实时控制或具体工序真机数据闭环。"),
        _sk_row("high-dof-tactile-dexterous-hand", "高自由度触觉灵巧手与精密装配", "engineering_gap", "需求迫切|精密插拔依赖高分辨率力触觉",
                "寿命受限|传动绳疲劳与触觉温漂卡住产线", "科研与试点|科研数采活跃而重载产线多用夹爪", "接口统一|末端接口行标报批推动手腕统一",
                "长期价值高但寿命与免标定一致性待过关。", "攻关高寿命传动材料、免重标定触觉与通用快换接口。"),
        _sk_row("showroom-biped-pr-orders", "缺乏真实工位支撑的纯展演双足大额意向单", "hype_risk", "增益有限|固定轨迹表演不产跨场景训练数据",
                "能耗偏高|动态平衡耗电且跌倒维修成本高", "意向单居多|缺第三方制造客户复购多靠租赁", "门槛收紧|安全强标与真实在岗工时考核收紧",
                "声量大但算不平单机回本账，面临交付核查与强标考验。", "重点核对第三方开票验收台数与脱离驻场日均工时。")],
    "case_decodings": [{"id": "case-heterogeneous-shift", "primary_chain": "tech_to_industry", "date": "2026-12-28",
                        "title": "为什么多家整机厂进厂试点改用轮式双臂，同时国家标准专门增设“异构肢体”？",
                        "surface_phenomenon": "产线推出轮式升降G1-D且九部门指南增设CB异构肢体。", "structural_breakdown": "平整车间双足不增产出反增误差与耗电。",
                        "cross_check": "客户按节拍良率结算，政策写入国标解除形态限制。", "essence_takeaway": "共用具身大脑并按工序选底盘已成为共同方向。"}],
    "market_ledgers": {
        "shipments": [dict(zip(_SHIP_KEYS, s)) for s in (
            ("宇树科技 (Unitree)", "中国", "G1 / G1-D / H1", "双足人形 & 轮式升降双臂", "公开表示出货量全球领先并发布产线试点方案",
             "千台级实际商业交付（科研开发者为主，G1-D进入工业工位实测）", "高校实验室、开发者及汽配试点车间", "规模化硬件销售与工业试点",
             "G1基础版9.9万元起，核心部件自研支撑毛利", "A级（公开售价、招投标与到货实测印证）", "严控BOM成本跑通回款并以轮式切入工位。", "2026-12", "https://www.unitree.com/"),
            ("Agility Robotics", "北美", "Digit", "双足仓储搬运人形", "RoboFab规划万台年产能面向大型物流仓推广",
             "数十至百台级在岗运行（GXO运营仓库签署多年期RaaS合同）", "第三方合同物流（GXO）与车企厂内物流", "早期付费RaaS商业运营",
             "多年期服务费测算约24个月回本", "A级（GXO上市公司公开披露与现场记录）", "规划产能大于部署量但已跑通真实付费合同。", "2026-12", "https://agilityrobotics.com/"))],
        "funding": {
            "rotation_summary": [{"layer": "跨本体具身基础模型与世界模型", "trend": "高度集中", "share_hint": "单轮数亿美元级向头部集中",
                                  "essence": "资金投向具备跨硬件泛化与真机数据回流渠道的团队。"}],
            "deals": [{"entity": "Physical Intelligence (π)", "region": "北美", "layer": "具身基础模型", "round_and_amount": "Series A 4亿美元",
                       "valuation_or_scale": "约24亿美元估值", "key_backers": "Jeff Bezos, OpenAI, Thrive Capital", "date": "2026",
                       "essence_note": "押注跨本体通用操作基础模型层。", "source_url": "https://www.physicalintelligence.company/"}]},
        "agi_spillover": [{"milestone": "视频预测监督世界动作模型（WAM）实测优于同规模纯VLA", "org": "具身实验室", "date": "2026-12",
                           "capability_leap": "引入未来帧预测后干扰场景操作成功率提升约16个百分点。", "absorbed_stack": "手工视觉特征任务脚本",
                           "remaining_moat": "端侧毫秒级实时推理压缩与高频接触力反馈数据", "impact_level": "软硬结合改造", "source_url": "https://arxiv.org/"}]},
    "policy_via_standards": [{"id": "pol-heterogeneous-cb", "policy_intent_title": "九部门标准体系单列CB异构肢体并推进统一数据采集行标",
                              "surface_standard_signal": "285号文设CB异构肢体，66家参编数采行标同步报批公示。",
                              "underlying_policy_goal": "引导专项资金、训练场与国企采购转向实用构型与统一格式真机数据。",
                              "beneficiaries_and_barriers": "轮式双臂工位机型与合规训练场受益，非标数采空间收窄。",
                              "linked_standard_codes": ["2026-0576T-SJ", "SJ/T 12353-2026", "工信部联科〔2026〕285号"]}],
}

@functools.lru_cache(maxsize=8)
def _load_dossier_cached(path_str: str, mtime_ns: int) -> Obj:
    raw: Obj = {}
    if mtime_ns >= 0:
        try:
            raw = ld if isinstance(ld := json.loads(Path(path_str).read_text(encoding="utf-8")), dict) else {}
        except (OSError, json.JSONDecodeError):
            pass
    src = raw if raw.get("chains") else DEFAULT_FRAMEWORK_SKELETON
    cd = lambda d, ks, uk="": {**{k: clean_text(d.get(k) or "") for k in ks}, **({uk: safe_url(d.get(uk) or "")} if uk else {})}
    clst = lambda arr, req, ks, uk="": [cd(x, ks, uk) for x in (arr or []) if isinstance(x, dict) and clean_text(x.get(req) or "")]
    sc = lambda c: {"level": clean_text(c.get("level") or ""), "detail": clean_text(c.get("detail") or "")} if isinstance(c, dict) else {"level": "", "detail": clean_text(str(c or ""))}
    chains = sorted([{**cd(ch, ("id", "kicker", "title", "phenomenon", "essence_rule")), "order": int(ch.get("order") or i),
                      **{lk: [clean_text(x) for x in (ch.get(lk) or []) if clean_text(x)] for lk in ("support_variables", "falsification_questions", "related_tracks")}}
                     for i, ch in enumerate(src.get("chains") or [], 1) if isinstance(ch, dict) and clean_text(ch.get("id") or "")], key=lambda x: x["order"])
    matrix = [{"id": rid or tn, "track_name": tn, "diagnosis": DIAGNOSIS_LABELS[dc], "diagnosis_code": dc,
               **{k: sc(r.get(k)) for k in ("agi_signal", "tech_industry_signal", "market_signal", "policy_standard_signal")}, **cd(r, ("essence_verdict", "action_implication"))}
              for r in (src.get("cross_matrix") or []) if isinstance(r, dict)
              for rid, tn in ((clean_text(r.get("id") or ""), clean_text(r.get("track_name") or "") or clean_text(r.get("id") or "")),) if (rid or tn)
              for dc in (_norm_diag(str(r.get("diagnosis_code") or ""), str(r.get("diagnosis") or "")),)]
    cases = [{**cd(c, ("title", "surface_phenomenon", "structural_breakdown", "cross_check", "essence_takeaway", "date")),
              "id": clean_text(c.get("id") or clean_text(c.get("title") or "")[:24]), "primary_chain": clean_text(c.get("primary_chain") or "tech_to_industry")}
             for c in (src.get("case_decodings") or []) if isinstance(c, dict) and clean_text(c.get("title") or "")]
    rl = src.get("market_ledgers") if isinstance(src.get("market_ledgers"), dict) else {}
    rf = rl.get("funding") if isinstance(rl.get("funding"), dict) else {}
    deals = clst(rf.get("deals"), "entity", ("entity", "region", "layer", "round_and_amount", "valuation_or_scale", "key_backers", "date", "essence_note"), "source_url")
    agi = clst(rl.get("agi_spillover"), "milestone", ("milestone", "org", "date", "capability_leap", "absorbed_stack", "remaining_moat", "impact_level"), "source_url")
    pols = [{**cd(p, ("id", "policy_intent_title", "surface_standard_signal", "underlying_policy_goal", "beneficiaries_and_barriers")),
             "linked_standard_codes": [clean_text(x) for x in (p.get("linked_standard_codes") or []) if clean_text(x)]}
            for p in (src.get("policy_via_standards") or []) if isinstance(p, dict) and clean_text(p.get("policy_intent_title") or "")]
    return {"version": int(src.get("version") or 1), "updated_at": clean_text(src.get("updated_at") or "2026-12-28"),
            "thesis_statement": clean_text(src.get("thesis_statement") or DEFAULT_FRAMEWORK_SKELETON["thesis_statement"]),
            "chains": chains, "cross_matrix": matrix, "case_decodings": cases, "policy_via_standards": pols,
            "market_ledgers": {"shipments": clst(rl.get("shipments"), "company", _SHIP_KEYS[:-1], "source_url"),
                               "funding": {"rotation_summary": clst(rf.get("rotation_summary"), "layer", ("layer", "trend", "share_hint", "essence")), "deals": deals},
                               "agi_spillover": agi}}

def load_framework_dossier(library_dir: str | Path | None = None) -> Obj:
    p = (Path(library_dir) if library_dir is not None else DEFAULT_LIBRARY_DIR) / "dossiers/framework.json"
    return copy.deepcopy(_load_dossier_cached(str(p.resolve()), p.stat().st_mtime_ns if p.is_file() else -1))

def _sig_ref(it: Obj) -> dict[str, str]:
    pub = str(it.get("published_at") or it.get("first_seen") or "")[:10]
    return {"id": str(it.get("id") or it.get("project_key") or ""), "code": str(it.get("std_code") or it.get("plan_code") or ""),
            "title": str(it.get("title") or ""), "track": str(it.get("track") or ""), "status": str(it.get("status") or ""),
            "org": str(it.get("org") or it.get("source_name") or ""), "published_at": pub,
            "ingested_at": str(it.get("first_seen") or pub), "url": safe_url(it.get("url") or it.get("primary_url") or "")}

@functools.lru_cache(maxsize=256)
def _oem_rx(company: str, prod: str) -> re.Pattern[str] | None:
    als = [t for grp in _OEM_GROUPS if any(g in company.lower() for g in grp) for t in grp if len(t) >= 2]
    for p in filter(None, (x.strip() for x in re.split(r"[（()）/\s,&、]+", f"{company} {prod}"))):
        for cand in (p, re.sub(r"(科技|机器人|智能|创新中心|有限公司|股份)$", "", p).strip()):
            if len(c := cand.lower()) >= 2 and c not in ("ai", "robotics", "robot", "humanoid", "pro", "max") and c not in als:
                als.append(c)
    return re.compile("|".join(map(re.escape, dict.fromkeys(als)))) if als else None

@functools.lru_cache(maxsize=256)
def _track_rx(tid: str, tname: str) -> re.Pattern[str]:
    if tid in _TRACK_MATRIX_REGEX:
        return _TRACK_MATRIX_REGEX[tid]
    kws = [re.escape(t.lower()) for t in re.split(r"[（()）/\s+、，,·—-]+", tname) if len(t.strip()) >= 2]
    return re.compile("|".join(kws[:8]) if kws else r"机器人|具身")

@functools.lru_cache(maxsize=128)
def _codes_rx(codes: tuple[str, ...]) -> re.Pattern[str] | None:
    return re.compile("|".join(map(re.escape, codes))) if codes else None

def _match_sigs(prep: list[tuple[Obj, str]], rx: re.Pattern[str] | None, cap: int, dedupe: bool = False) -> list[dict[str, str]]:
    out, seen = [], set()
    for it, hay in (prep if rx else ()):
        iid = str(it.get("id") or it.get("project_key") or it.get("url") or "") if dedupe else ""
        if rx.search(hay) and (not iid or iid not in seen):  # type: ignore[union-attr]
            seen.update((iid,) if iid else ())
            out.append(_sig_ref(it))
            if len(out) >= cap:
                break
    return out

_FW_MEMO: dict[tuple[Any, ...], Obj] = {}
_FW_FAST: dict[tuple[Any, ...], tuple[Any, Obj]] = {}

def _clone_fw(r: Obj, ts: str) -> Obj:
    return r if r["generated_at"] == ts else {**r, "generated_at": ts}

def build_framework_payload(public_items: list[Obj] | None = None, *, library_dir: str | Path | None = None,
                            generated_at: str | None = None, base_dossier: Obj | None = None) -> Obj:
    ts, items_list = str(generated_at or now_iso()), (public_items or [])
    has_base = isinstance(base_dossier, dict) and bool(base_dossier.get("chains"))
    fp, ffast = None, None
    if len(items_list) >= 64:
        f0, f1 = (items_list[0] if isinstance(items_list[0], dict) else {}), (items_list[-1] if isinstance(items_list[-1], dict) else {})
        k0, k1 = (f0.get("id") or f0.get("title")), (f1.get("id") or f1.get("title"))
        bkey = ("b", id(base_dossier)) if has_base else ("f", str(library_dir or ""))
        ffast = (id(items_list), len(items_list), k0, k1, bkey, ts[:13])
        if (fhit := _FW_FAST.get(ffast)) is not None and fhit[0] is items_list:
            return _clone_fw(fhit[1], ts)
    path = (Path(library_dir) if library_dir is not None else DEFAULT_LIBRARY_DIR) / "dossiers/framework.json"
    mtime_ns = (path.stat().st_mtime_ns if (not has_base and path.is_file()) else -1)
    if len(items_list) >= 64:
        smp = tuple((it.get("id") or it.get("project_key"), it.get("published_at"),
                     (it.get("feedback") or {}).get("vote") if isinstance(it.get("feedback"), dict) else None)
                    for it in items_list[::max(1, len(items_list) // 16)] if isinstance(it, dict))
        dk = ("b", base_dossier.get("updated_at"), len(base_dossier.get("cross_matrix") or [])) if has_base else ("f", str(path), mtime_ns)  # type: ignore[union-attr]
        if (fp := (len(items_list), smp, dk, ts[:13])) in _FW_MEMO:
            rh = _clone_fw(_FW_MEMO[fp], ts)
            if ffast is not None:
                _FW_FAST[ffast] = (items_list, rh)
            return rh
    cutoff_7d = (parse_iso_utc(ts) or datetime.now(timezone.utc)) - timedelta(days=7)
    doc = dict(base_dossier) if has_base else load_framework_dossier(library_dir=library_dir)  # type: ignore[arg-type]
    clean = sorted([it for it in items_list if isinstance(it, dict) and not (isinstance(it.get("feedback"), dict) and it["feedback"].get("vote") == "down")],
                   key=lambda x: (str(x.get("published_at") or x.get("first_seen") or "")[:10], str(x.get("first_seen") or "")), reverse=True)
    prep, doc_p, ind_p, fw_lat, std_lat, vid_lat, live_tech = [], [], [], [], [], [], []
    fw_7d = mkt_7d = std_7d = vid_7d = open_dl = vid_tot = 0
    for it in clean:
        fs = parse_iso_utc(str(it.get("first_seen") or ""))
        pb = parse_iso_utc(str(it.get("published_at") or "")) if (fs is None or fs < cutoff_7d) else None
        in7, bkt, tr0 = ((fs is not None and fs >= cutoff_7d) or (pb is not None and pb >= cutoff_7d)), classify_item_tab_bucket(it), str(it.get("track") or "")
        trs = set(it.get("tracks") or [tr0])
        hay = f"{' '.join(str(it.get(k) or '') for k in ('title', 'summary', 'org', 'source_name', 'std_code', 'plan_code'))} {' '.join(str(t) for t in (it.get('tags') or []))}".lower()
        prep.append((it, hay))
        if bkt == "video":
            vid_tot, vid_7d = vid_tot + 1, vid_7d + int(in7)
            vid_lat.extend([_sig_ref(it)] if len(vid_lat) < 4 else [])
            continue
        doc_p.append((it, hay, in7, trs))
        ind_p.extend([(it, hay)] if ("industry" in trs or tr0 == "industry") else [])
        live_tech.extend([_sig_ref(it)] if (len(live_tech) < 6 and tr0 == "tech" and it.get("relevance") == "core") else [])
        if bkt == "policy_standard":
            std_7d += int(in7)
            std_lat.extend([_sig_ref(it)] if len(std_lat) < 4 else [])
            open_dl += int(bool((dm := _DEADLINE_RE.search(str(it.get("summary") or ""))) and dm[1] >= ts[:10]))
        else:
            fw_7d, mkt_7d = fw_7d + int(in7), mkt_7d + int(in7 and bkt == "market")
            fw_lat.extend([_sig_ref(it)] if (len(fw_lat) < 4 and (bkt != "market" or it.get("relevance") == "core")) else [])
    chains_out, matrix_out, diag_c = [], [], {k: 0 for k in VALID_DIAGNOSIS_CODES}
    for ch in doc.get("chains") or []:
        rtrs, pat, mc, mr, r7 = set(ch.get("related_tracks") or []), _CHAIN_LOW_RX.get(str(ch.get("id") or "")), [], [], 0
        for it, hay, in7, trs in doc_p:
            if (not rtrs or (rtrs & trs)) and (pat is None or pat.search(hay)):
                r7 += int(in7)
                (mc if it.get("relevance") == "core" else mr).append(it)
        chains_out.append({**ch, "live_signal_count": len(mc) + len(mr), "recent_signal_count_7d": r7, "recent_signals": [_sig_ref(it) for it in (mc + mr)[:4]]})
    for row in doc.get("cross_matrix") or []:
        dc = _norm_diag(str(row.get("diagnosis_code") or ""), str(row.get("diagnosis") or ""))
        diag_c[dc], pat, top3, tot_m, c7 = diag_c.get(dc, 0) + 1, _track_rx(str(row.get("id") or ""), str(row.get("track_name") or "")), [], 0, 0
        for it, hay, in7, _ in doc_p:
            if pat.search(hay):
                tot_m, c7 = tot_m + 1, c7 + int(in7)
                top3.extend([_sig_ref(it)] if len(top3) < 3 else [])
        matrix_out.append({**row, "diagnosis_code": dc, "diagnosis": DIAGNOSIS_LABELS[dc], "recent_signal_count_7d": c7, "total_signal_count": tot_m, "latest_signals": top3})
    pol_out = [{**pol, "matched_live_items": _match_sigs(prep, _codes_rx(tuple(str(c).strip().lower() for c in (pol.get("linked_standard_codes") or []) if str(c).strip())), 4, True)}
               for pol in (doc.get("policy_via_standards") or [])]
    ledgers = dict(doc.get("market_ledgers") or {})
    ships_out = [{**s, "recent_signals": _match_sigs(prep, _oem_rx(str(s.get("company") or ""), str(s.get("flagship_product") or "")), 2)}
                 for s in (ledgers.get("shipments") or [])]
    fblk, l_fund, l_stream = dict(ledgers.get("funding") or {"rotation_summary": [], "deals": []}), [], []
    for it, hay in ind_p:
        l_fund.extend([_sig_ref(it)] if (len(l_fund) < 8 and _FUNDING_RE.search(hay)) else [])
        l_stream.extend([_sig_ref(it)] if (len(l_stream) < 12 and _DEALS_STREAM_RE.search(hay)) else [])
        if len(l_fund) >= 8 and len(l_stream) >= 12:
            break
    ledgers.update({"shipments": ships_out, "funding": {**fblk, "live_funding_signals": l_fund}, "live_deals_stream": l_stream, "live_tech_signals": live_tech})
    rollups = {
        "framework": {"synced_at": ts, "new_7d": fw_7d, "latest_items": fw_lat[:4], "summary": f"近 7 天新增 {fw_7d} 条技术与产业动态，已关联至 {len(matrix_out)} 个细分方向。"},
        "market": {"synced_at": ts, "new_7d": mkt_7d, "latest_items": l_stream[:4], "summary": f"近 7 天新增 {mkt_7d} 条出货、产线与投融资动态，覆盖 {len(ships_out)} 家整机厂商。"},
        "standards": {"synced_at": ts, "new_7d": std_7d, "open_deadlines_count": open_dl, "latest_items": std_lat[:4], "summary": f"近 7 天新增 {std_7d} 条政策、标委会与标准进展，当前 {open_dl} 项正在公开征求意见或公示。"},
        "videos": {"synced_at": ts, "new_7d": vid_7d, "total_videos": vid_tot, "latest_items": vid_lat[:4], "summary": f"近 7 天新增 {vid_7d} 条一手研发访谈与真机实测视频（累计收录 {vid_tot} 条）。"}}
    summ = {"chains_count": len(chains_out), "matrix_tracks_count": len(matrix_out), "cases_count": len(doc.get("case_decodings") or []),
            "shipments_count": len(ships_out), "funding_deals_count": len(fblk.get("deals") or []), "live_deals_stream_count": len(l_stream),
            "agi_milestones_count": len(ledgers.get("agi_spillover") or []), "policy_decodings_count": len(pol_out), "diagnosis_counts": diag_c}
    res = {"version": int(doc.get("version") or 1), "generated_at": ts, "updated_at": str(doc.get("updated_at") or ts[:10]),
           "thesis_statement": str(doc.get("thesis_statement") or ""), "summary": summ, "tab_rollups": rollups, "chains": chains_out,
           "cross_matrix": matrix_out, "case_decodings": list(doc.get("case_decodings") or []), "market_ledgers": ledgers, "policy_via_standards": pol_out}
    if fp is not None:
        if len(_FW_MEMO) >= 16:
            _FW_MEMO.clear(); _FW_FAST.clear()
        _FW_MEMO[fp] = res
        if ffast is not None:
            _FW_FAST[ffast] = (items_list, res)
    return res

def _tok_ok(entry: Any, toks: list[str]) -> bool:
    return not toks or all(t in json.dumps(entry, ensure_ascii=False).lower() for t in toks)

def query_framework_matrix(payload: Obj, *, diagnosis: str = "", chain: str = "", q: str = "") -> Obj:
    dr, cr, qr = str(diagnosis or "").strip(), str(chain or "").strip(), str(q or "").strip()
    if cr and cr not in VALID_CHAIN_IDS:
        raise ValueError(f"Invalid chain '{cr}'")
    dl, toks = dr.lower(), [t.lower() for t in qr.split() if t.strip()]
    dn = (dl if dl in VALID_DIAGNOSIS_CODES else _norm_diag("", dr)) if (dr and dl not in ("all", "全部")) else None
    cm = [r for r in (payload.get("cross_matrix") or [])
          if (dn is None or dn == str(r.get("diagnosis_code") or "").lower() or dl in str(r.get("diagnosis") or "").lower()) and _tok_ok(r, toks)]
    return {"ok": True, "version": int(payload.get("version") or 1), "generated_at": str(payload.get("generated_at") or ""),
            "updated_at": str(payload.get("updated_at") or ""), "thesis_statement": str(payload.get("thesis_statement") or ""),
            "query": {"diagnosis": dr, "chain": cr, "q": qr}, "summary": payload.get("summary") or {}, "tab_rollups": payload.get("tab_rollups") or {},
            "count": len(cm), "cross_matrix": cm, "chains": [c for c in (payload.get("chains") or []) if not cr or str(c.get("id") or "") == cr],
            "case_decodings": [c for c in (payload.get("case_decodings") or []) if (not cr or str(c.get("primary_chain") or "") == cr) and _tok_ok(c, toks)],
            "policy_via_standards": [p for p in (payload.get("policy_via_standards") or []) if (not cr or cr == "standard_to_policy") and _tok_ok(p, toks)]}

def query_market_ledgers(payload: Obj, *, section: str = "all", q: str = "") -> Obj:
    if (sn := "agi" if (sr := str(section or "all").strip().lower() or "all") == "agi_spillover" else sr) not in ("all", "shipments", "funding", "agi"):
        raise ValueError(f"Invalid section '{section}'")
    qr, toks, ml = str(q or "").strip(), [t.lower() for t in str(q or "").split() if t.strip()], (payload.get("market_ledgers") or {})
    rf = ml.get("funding") if isinstance(ml.get("funding"), dict) else {}
    flt = lambda arr, ok: [x for x in (arr or []) if _tok_ok(x, toks)] if ok else []
    sh, rot, dls = flt(ml.get("shipments"), sn in ("all", "shipments")), flt(rf.get("rotation_summary"), sn in ("all", "funding")), flt(rf.get("deals"), sn in ("all", "funding"))
    lf, ls = flt(rf.get("live_funding_signals"), sn in ("all", "funding")), flt(ml.get("live_deals_stream"), sn in ("all", "funding", "shipments"))
    agi, lt = flt(ml.get("agi_spillover"), sn in ("all", "agi")), flt(ml.get("live_tech_signals"), sn in ("all", "agi"))
    return {"ok": True, "generated_at": str(payload.get("generated_at") or ""), "updated_at": str(payload.get("updated_at") or ""),
            "section": sn, "query": {"section": sn, "q": qr}, "tab_rollup": (payload.get("tab_rollups") or {}).get("market") or {},
            "counts": {"shipments": len(sh), "funding_layers": len(rot), "funding_deals": len(dls), "live_deals_stream": len(ls), "agi_spillover": len(agi)},
            "shipments": sh, "funding": {"rotation_summary": rot, "deals": dls, "live_funding_signals": lf},
            "live_deals_stream": ls, "agi_spillover": agi, "live_tech_signals": lt}

def format_framework_markdown(payload: Obj, *, section: str = "overview", diagnosis: str = "", chain: str = "", q: str = "") -> str:
    sec = str(section or "overview").strip().lower()
    fw = query_framework_matrix(payload, diagnosis=diagnosis, chain=chain, q=q)
    mkt = query_market_ledgers(payload, section=sec if sec in ("shipments", "funding", "agi") else "all", q=q)
    stats = (f"- **更新日期**：{payload.get('updated_at') or ''} | **分析维度**：{len(fw['chains'])} 条 | **细分方向评估**：{len(fw['cross_matrix'])} 项 | "
             f"**出货核实台账**：{len(mkt['shipments'])} 家 | **重点融资记录**：{len(mkt['funding']['deals'])} 笔 | "
             f"**AI 与大模型节点**：{len(mkt['agi_spillover'])} 项 | **政策与标准解读**：{len(fw['policy_via_standards'])} 项")
    lines = ["# 具身智能行业判断与出货融资核实台账", "", f"> **核心判断**：{payload.get('thesis_statement') or ''}", "", stats, ""]
    if sec in ("overview", "chains") and fw["chains"]:
        lines.extend(["## 一、四个核心判断维度", "", *(ln for c in fw["chains"] for ln in (
            f"### {c.get('order')}. {c.get('kicker')} — {c.get('title')}", f"- **常见现象**：{c.get('phenomenon')}",
            f"- **判断标准**：**{c.get('essence_rule')}**", f"- **核验问题**：{' / '.join(c.get('falsification_questions') or [])}", ""))])
    if sec in ("overview", "matrix") and fw["cross_matrix"]:
        rows = [(f"**{r.get('track_name')}**", f"**{r.get('diagnosis')}**", r["agi_signal"].get("level", ""), r["tech_industry_signal"].get("level", ""),
                 r["market_signal"].get("level", ""), r["policy_standard_signal"].get("level", ""), f"{r.get('essence_verdict')}（建议：{r.get('action_implication')}）")
                for r in fw["cross_matrix"]]
        lines.extend(["## 二、细分方向落地进度评估表", "", *_md_tbl(("细分方向", "当前状态", "AI 与大模型", "技术与量产", "出货与融资", "政策与标准", "结论与建议"), rows)])
    if sec in ("overview", "cases") and fw["case_decodings"]:
        lines.extend(["## 三、典型现象与产业原因拆解", "", *(ln for c in fw["case_decodings"] for ln in (
            f"- **{c.get('title')}**（维度：`{c.get('primary_chain')}`）", f"  - 现象：{c.get('surface_phenomenon')}",
            f"  - 原因分析：{c.get('structural_breakdown')}", f"  - 结论：**{c.get('essence_takeaway')}**")), ""])
    if sec in ("overview", "shipments") and mkt["shipments"]:
        rows = [(f"**{s.get('company')}**", s.get("region"), f"{s.get('flagship_product')}（{s.get('morphology')}）", s.get("claimed_narrative"),
                 f"**{s.get('verified_delivery')}**", f"{s.get('commercial_stage')}｜{s.get('unit_economics')}", s.get("evidence_tier")) for s in mkt["shipments"]]
        lines.extend(["## 四、全球与中国整机厂商出货核实台账（宣传口径 vs 已核实交付）", "",
                      *_md_tbl(("企业", "区域", "代表产品/构型", "企业公开宣传口径", "已核实交付与在岗规模", "商业阶段与回本周期", "证据等级"), rows)])
    if sec in ("overview", "funding") and (mkt["funding"]["rotation_summary"] or mkt["funding"]["deals"]):
        lines.extend(["## 五、一二级市场资金流向与重点融资记录", ""])
        if rot := mkt["funding"]["rotation_summary"]:
            lines.extend(_md_tbl(("产业链环节", "资金趋势", "规模特征", "投资原因"), [(f"**{r.get('layer')}**", r.get("trend"), r.get("share_hint"), r.get("essence")) for r in rot]))
        if dls := mkt["funding"]["deals"]:
            lines.extend(_md_tbl(("企业", "环节", "轮次与金额", "估值/规模", "主要投资方", "时间", "备注"),
                                 [(f"**{d.get('entity')}**", d.get("layer"), d.get("round_and_amount"), d.get("valuation_or_scale"), d.get("key_backers"), d.get("date"), d.get("essence_note")) for d in dls]))
    if sec in ("overview", "agi") and (agi := mkt["agi_spillover"]):
        lines.extend(["## 六、AI 与大模型关键进展及物理能力边界", "",
                      *_md_tbl(("重要进展", "机构", "日期", "解决的问题", "仍需真机攻关的硬门槛"),
                               [(f"**{a.get('milestone')}**", a.get("org"), a.get("date"), a.get("capability_leap"), f"**{a.get('remaining_moat')}**") for a in agi])])
    if sec in ("overview", "policy") and fw["policy_via_standards"]:
        lines.extend(["## 七、政策支持方向与标准准入解读", "", *(ln for p in fw["policy_via_standards"] for ln in (
            f"- **{p.get('policy_intent_title')}**", f"  - 表面动作：{p.get('surface_standard_signal')}",
            f"  - 底层意图：{p.get('underlying_policy_goal')}", f"  - 影响：{p.get('beneficiaries_and_barriers')}")), ""])
    return "\n".join(lines).strip() + "\n"

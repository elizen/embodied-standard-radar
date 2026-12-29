"""Four-Line Industry Judgment & Verified Shipment/Funding Ledger Engine."""

from __future__ import annotations

import copy
import functools
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .models import clean_text, now_iso, safe_url
from .storage import classify_item_tab_bucket, parse_iso_utc

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LIBRARY_DIR = PROJECT_ROOT / "library"
DEFAULT_FRAMEWORK_PATH = DEFAULT_LIBRARY_DIR / "dossiers" / "framework.json"

VALID_CHAIN_IDS = ("agi_to_ceiling", "tech_to_industry", "market_to_reality", "standard_to_policy")
VALID_DIAGNOSIS_CODES = ("inflection", "engineering_gap", "stack_shift", "hype_risk")
DIAGNOSIS_LABELS: dict[str, str] = {
    "inflection": "开始落地",
    "engineering_gap": "卡在工程关",
    "stack_shift": "路线在变",
    "hype_risk": "宣传过热",
}

def _compile_low_rx(rx: str) -> re.Pattern[str]:
    out: list[str] = []
    i, n, in_cls = 0, len(rx), False
    while i < n:
        ch = rx[i]
        if ch == "\\" and i + 1 < n:
            out.append(rx[i : i + 2])
            i += 2
            continue
        if ch == "[":
            in_cls = True
            out.append(ch)
        elif ch == "]":
            in_cls = False
            out.append(ch)
        elif "A" <= ch <= "Z" or "a" <= ch <= "z":
            if in_cls:
                if i + 2 < n and rx[i + 1] == "-" and rx[i + 2] != "]":
                    lo, hi = ch, rx[i + 2]
                    out.append(f"{lo}-{hi}")
                    if ("A" <= lo <= "Z" and "A" <= hi <= "Z") or ("a" <= lo <= "z" and "a" <= hi <= "z"):
                        out.append(f"{lo.swapcase()}-{hi.swapcase()}")
                    i += 3
                    continue
                out.append(f"{ch.lower()}{ch.upper()}")
            else:
                out.append(f"[{ch.lower()}{ch.upper()}]")
        else:
            out.append(ch)
        i += 1
    return re.compile("".join(out))


_CHAIN_SIGNAL_REGEX: dict[str, re.Pattern[str]] = {
    "agi_to_ceiling": _compile_low_rx(r"世界模型|World\s*Model|VLA|WAM|大模型|多模态|推理|OpenAI|DeepMind|Gemini|Physical\s+Intelligence|π0|Cosmos|GR00T|Qwen|Skild"),
    "tech_to_industry": _compile_low_rx(r"关节|灵巧手|触觉|力控|算力|延迟|功耗|电池|电芯|连接器|钨丝|腱绳|仿真|\bSim(?:ulation|-to-Real|2Real)?\b|腰部|轮式|双臂|BOM|量产工艺"),
    "market_to_reality": _compile_low_rx(r"出货|交付|订单|量产|融资|估值|IPO|并购|商业化|产线|工厂|复购|RaaS|营收|成本"),
    "standard_to_policy": _compile_low_rx(r"标准|国标|行标|强标|部委|工信部|市监|发改|数据局|训练场|立项|报批|公示|AI\s*Act|ISO|准入"),
}
_FUNDING_SIGNAL_RE = _compile_low_rx(r"融资|估值|领投|IPO|并购|上市|基金|亿元|亿美元|\$[0-9]+\s*[MB]|Series\s+[A-F]")
_DEALS_AND_ORDERS_STREAM_RE = _compile_low_rx(r"融资|估值|领投|IPO|并购|上市|量产|交付|订单|出货|产线|进厂|商业化|复购|中标|采购|亿元|亿美元|\$[0-9]+\s*[MB]|Series\s+[A-F]")
_DEADLINE_RE = re.compile(r"截止[：:\s]*(\d{4}-\d{2}-\d{2})")

_TRACK_MATRIX_REGEX: dict[str, re.Pattern[str]] = {
    k: _compile_low_rx(rx)
    for k, rx in (
        ("wheeled-dual-arm-industrial", r"轮式|双臂|异构|升降|上下料|分拣|G1-D|银河通用|Galbot|工位"),
        ("wheeled-bimanual-factory", r"轮式|双臂|异构|升降|上下料|分拣|G1-D|银河通用|Galbot|工位|仓库"),
        ("shared-brain-heavy-machinery", r"工程机械|特种|矿山|矿卡|港口|巡检|重载|无人装备|机械臂|仓储|叉车|卸货"),
        ("upstream-actuators-batteries-connectors", r"连接器|电池|电芯|减速器|丝杠|关节|执行器|电机|传感器|线束|供应链"),
        ("upstream-shovels-actuators-cells", r"连接器|电池|电芯|减速器|丝杠|关节|执行器|电机|传感器|线束|供应链|机床"),
        ("biped-factory-logistics", r"汽车|总装|搬运|料箱|Digit|Figure|Optimus|Walker|优必选|Agility|宝马|工厂"),
        ("biped-heavy-industrial-assembly", r"双足|汽车|总装|3C|工厂|产线|Figure|Optimus|Walker|优必选|Digit|智元|宇树"),
        ("high-dof-tactile-dexterous-hand", r"灵巧手|触觉|夹爪|夹持器|末端|腱绳|钨丝|插拔|力控|Dexterous|Tactile"),
        ("dexterous-hand-tactile-skin", r"灵巧手|触觉|电子皮肤|夹爪|夹持器|末端|腱绳|钨丝|插拔|力控|Dexterous|Tactile"),
        ("video-world-action-foundation", r"世界模型|World\s*Model|WAM|VLA|π0|Cosmos|GR00T|Physical\s+Intelligence|跨本体|基础模型|视频"),
        ("semantic-wrapper-middleware", r"规划|Agent|智能体|多模态|推理|大模型|VLM|代码生成|任务编排"),
        ("semantic-vlm-wrapper-middleware", r"规划|Agent|智能体|多模态|推理|大模型|VLM|代码|任务编排|工具调用"),
        ("home-companion-humanoid", r"家庭|养老|康养|陪伴|家务|服务机器人|(?<![A-Za-z0-9])1X(?![A-Za-z0-9])|NEO|安全标准"),
        ("domestic-biped-butler-short-term", r"家庭|养老|康养|陪伴|家务|服务机器人|(?<![A-Za-z0-9])1X(?![A-Za-z0-9])|NEO|双足"),
        ("data-collection-training-grounds", r"训练场|数据采集|数采|数据集|遥操作|仿真|\bSim(?:ulation|-to-Real|2Real)?\b|合成数据|12353|0576"),
        ("uncalibrated-teleop-data-farms", r"训练场|数据采集|数采|数据集|遥操作|标定|仿真|12353|0576"),
        ("showroom-biped-pr-orders", r"双足|展演|文旅|导览|意向|签约|订单|租赁"),
    )
}

_KNOWN_OEM_ALIASES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("unitree", ("宇树", "unitree", "g1", "h1", "b2")),
    ("agibot", ("智元", "agibot", "远征", "灵犀")),
    ("ubtech", ("优必选", "ubtech", "walker")),
    ("galbot", ("银河通用", "galbot")),
    ("fourier", ("傅利叶", "fourier", "gr-1", "gr-2")),
    ("x-humanoid", ("北京人形", "天工", "x-humanoid", "具身天工")),
    ("leju", ("乐聚", "kuavo", "夸父")),
    ("engineai", ("众擎", "engineai", "pm01", "se01")),
    ("robotera", ("星动纪元", "robotera", "星动")),
    ("limx", ("逐际动力", "limx", "cl-1", "tron")),
    ("booster", ("加速进化", "booster")),
    ("noetix", ("松延动力", "noetix")),
    ("kepler", ("开普勒", "kepler")),
    ("xiaomi", ("小米机器人", "cyberone")),
    ("xpeng", ("小鹏", "iron")),
    ("figure", ("figure", "figure 02", "helix")),
    ("agility", ("agility", "digit", "robofab")),
    ("1x", ("1x technologies", "neo gamma")),
    ("tesla", ("tesla", "特斯拉", "optimus")),
    ("boston dynamics", ("boston dynamics", "波士顿动力", "atlas")),
    ("apptronik", ("apptronik", "apollo")),
    ("sanctuary", ("sanctuary", "phoenix")),
    ("neura", ("neura", "4ne-1")),
)


def _normalize_diagnosis_code(raw_code: str, raw_label: str) -> str:
    code = clean_text(raw_code).lower()
    if code in VALID_DIAGNOSIS_CODES:
        return code
    lbl = clean_text(raw_label)
    if any(k in lbl for k in ("落地", "拐点")):
        return "inflection"
    if any(k in lbl for k in ("路线", "重构", "替代")):
        return "stack_shift"
    if any(k in lbl for k in ("过热", "风口", "泡沫")):
        return "hype_risk"
    return "engineering_gap"


def _clean_signal_cell(cell: Any) -> dict[str, str]:
    if isinstance(cell, dict):
        return {"level": clean_text(cell.get("level") or ""), "detail": clean_text(cell.get("detail") or "")}
    return {"level": "", "detail": clean_text(str(cell or ""))}


def resolve_framework_path(library_dir: str | Path | None = None) -> Path:
    return (Path(library_dir) if library_dir is not None else DEFAULT_LIBRARY_DIR) / "dossiers" / "framework.json"


DEFAULT_FRAMEWORK_SKELETON: dict[str, Any] = {
    "version": 1,
    "updated_at": "2026-12-28",
    "thesis_statement": "判断具身智能项目不能只看单次演示视频或一纸公告，需要把通用大模型真实能力边界、端侧延迟功耗与零部件寿命账、核实后的客户交付复购记录，以及国家标准与准入政策放在一起交叉核对。",
    "chains": [
        {"id": "agi_to_ceiling", "order": 1, "kicker": "01 · AI 与大模型", "title": "通用大模型能解决什么、在物理接触任务上还差在哪", "phenomenon": "多模态大模型与视频世界模型不断刷新任务规划和仿真分数，不少团队直接基于现成接口做上层包装。", "support_variables": ["通用基础模型迭代速度 vs 垂直微调带来的实际增益", "训练阶段引入未来帧视频监督对减少真机样本需求的作用", "云端秒级推理等待与端侧毫秒级力控反馈之间的时间差"], "essence_rule": "纯靠文本拆解任务、静态图像识别和代码拼接的软件层很容易被下一代通用大模型直接替代；真正难替代的是高频力觉接触控制与产线异常恢复数据。", "falsification_questions": ["底层通用大模型升级一代后，团队自研模块是变得更强，还是直接变得多余？", "在不暂停物理过程的真实干扰下，单次动作响应延迟能否稳定控制在 100 毫秒以内？"], "related_tracks": ["tech"]},
        {"id": "tech_to_industry", "order": 2, "kicker": "02 · 技术与量产", "title": "控制延迟、整机功耗、零部件寿命与物料成本决定能否进厂", "phenomenon": "发布会上双足跑跳和高自由度灵巧手展示密集，但工厂实际试点大量采用轮式升降双臂与专用夹爪。", "support_variables": ["共享端侧芯片时高层模型对 50Hz/1kHz 运动控制 P99 延迟的影响", "待机空载功耗与计入失败重试后的单件合格品电耗", "批量机台之间的关节回差、动态线束弯折寿命与高倍率电池衰减"], "essence_rule": "工程落地的硬指标不是单台样机演示上限，而是一千台量产机器能否直接加载同一份参数连续两班倒运行，不因公差漂移、线束断路或空载耗电而停机。", "falsification_questions": ["高层模型与全身运控共用端侧芯片时，控制回路 P99 延迟是否超过 20 毫秒安全阈值？", "关键传动件与腕部连接器连续运行 2000 小时后的平均无故障时间是多少？"], "related_tracks": ["tech", "industry"]},
        {"id": "market_to_reality", "order": 3, "kicker": "03 · 出货与融资", "title": "区分宣传意向单与实际交付量，盯紧老客户复购和产业资金流向", "phenomenon": "行业频繁出现数千至上万台战略签约消息，但实际进厂验收台数和财务确认收入差距很大。", "support_variables": ["无约束力框架意向书 vs 第三方工业与商业客户实际验收台数", "单工位 24 个月总拥有成本（TCO）相对人工替代的回本周期", "产业资金转向轮式实用构型、核心零部件与数据设施的比例"], "essence_rule": "没有同一客户二次复购扩编的出货只是付费样机试用；头部产业资金正在离开无明确工位回报的高估值项目，转向有稳定节拍和正向毛利的产品。", "falsification_questions": ["公开宣布的订单里，有多少台已完成开票验收并在脱离厂商驻场工程师后独立运行？", "算上远程协助人力、电池损耗与停机维护后，单台设备能否在 18 到 24 个月内收回成本？"], "related_tracks": ["industry"]},
        {"id": "standard_to_policy", "order": 4, "kicker": "04 · 政策与标准", "title": "从牵头起草单位、数据规范与强制安全标准看政策支持重点与准入门槛", "phenomenon": "九部门发布 50 子门类标准体系指南，9 项强制性安全标准与国家级训练场、数据采集规范同步推进。", "support_variables": ["牵头起草单位名单反映的行业主导权与公共资源支持方向", "强制性国家标准（电气熔断、身份标识码、算法更新审计）设定的市场准入门槛", "训练场与数据采集统一标准及欧美法规带来的出口合规要求"], "essence_rule": "推荐性标准指明公共采购和补贴往哪类构型倾斜，强制性标准决定哪些缺乏安全设计的低质产能会被挡在市场门外。", "falsification_questions": ["这项标准由哪些整机厂和检测院牵头，是否会成为后续国企招标的验收依据？", "强制性安全标准实施后，缺乏硬件级急停熔断与软件版本追溯能力的产品如何通过型式试验？"], "related_tracks": ["policy", "committee", "standard"]},
    ],
    "cross_matrix": [
        {"id": "wheeled-dual-arm-industrial", "track_name": "轮式升降双臂 / 异构工业工位操作", "diagnosis": "开始落地", "diagnosis_code": "inflection", "agi_signal": {"level": "强支撑", "detail": "视频监督训练与腰臂协同明显提升了半结构化工位抗干扰成功率。"}, "tech_industry_signal": {"level": "已过关", "detail": "省去双足平衡算力与跌倒风险，物料成本可控且连续作业续航稳定。"}, "market_signal": {"level": "出现复购", "detail": "汽配、3C 与物流分拣客户从单机试用走向十台至百台级复购。"}, "policy_standard_signal": {"level": "纳入目录", "detail": "九部门 285 号文专门列出 CB 异构肢体，明确纳入国家标准与采购支持范围。"}, "essence_verdict": "大模型能力、硬件成本、客户复购与政策目录四方面条件均已到位，是 2027 年最先规模化交付的主力形态。", "action_implication": "优先锁定腰臂作业空间与快换末端接口，按单件合格品成本切入工厂工位招标。"},
        {"id": "semantic-wrapper-middleware", "track_name": "纯文本大模型任务规划封装层", "diagnosis": "路线在变", "diagnosis_code": "stack_shift", "agi_signal": {"level": "易被替代", "detail": "新一代通用推理模型已自带工具调用与空间任务拆解能力。"}, "tech_industry_signal": {"level": "延迟偏高", "detail": "纯云端接口调用存在秒级停顿，无法直接闭环控制接触力矩。"}, "market_signal": {"level": "付费意愿低", "detail": "下游客户不愿为缺乏硬件控制闭环的软件包装层单独付高价。"}, "policy_standard_signal": {"level": "责任追溯", "detail": "智能体身份标识与算法审计直接追溯到底座模型和整机出厂方。"}, "essence_verdict": "脱离真机高频力控与现场异常数据回流的简单任务规划层，很容易在通用大模型升级时失去独立价值。", "action_implication": "减少纯上层提示词包装投入，转向端侧实时控制或具体工序真机数据闭环。"},
        {"id": "high-dof-tactile-dexterous-hand", "track_name": "高自由度触觉灵巧手与精密装配", "diagnosis": "卡在工程关", "diagnosis_code": "engineering_gap", "agi_signal": {"level": "需求迫切", "detail": "毫米级精密插拔仍是纯视觉模型短板，依赖高分辨率力触觉输入。"}, "tech_industry_signal": {"level": "寿命受限", "detail": "传动绳疲劳、触觉温漂磨损与换件后重新标定仍是千小时产线卡点。"}, "market_signal": {"level": "科研与试点", "detail": "高校科研与数采中心采购活跃，工业重载产线仍优先选用专用夹爪。"}, "policy_standard_signal": {"level": "接口统一", "detail": "灵巧手与夹持器接口行业标准率先报批，推动手腕机械电气接口统一。"}, "essence_verdict": "长期价值高，但连续运行寿命和免标定一致性尚未过关；接口标准统一后会加速模组厂商优胜劣汰。", "action_implication": "重点攻关高寿命传动材料、免重标定触觉模块与国标通用腕部快换接口。"},
        {"id": "showroom-biped-pr-orders", "track_name": "缺乏真实工位支撑的纯展演双足大额意向单", "diagnosis": "宣传过热", "diagnosis_code": "hype_risk", "agi_signal": {"level": "增益有限", "detail": "固定轨迹舞蹈与迎宾表演不产生跨场景操作所需的有效训练数据。"}, "tech_industry_signal": {"level": "能耗偏高", "detail": "双足维持动态平衡持续消耗电池功率，跌倒维修成本高。"}, "market_signal": {"level": "意向单居多", "detail": "签约金额大但缺少第三方制造业客户复购，多依赖展馆租赁与关联方试点。"}, "policy_standard_signal": {"level": "门槛收紧", "detail": "9 项安全强标推进且地方补贴考核转向真实在岗工时，压缩刷单空间。"}, "essence_verdict": "宣传声量大但算不平单机回本账，2027 年将面临实际交付核查与安全强标准入双重考验。", "action_implication": "尽调时重点核对第三方开票验收台数、脱离驻场后的日均开机时长与电池维护费用。"},
    ],
    "case_decodings": [
        {"id": "case-heterogeneous-shift", "title": "为什么多家整机厂进厂试点改用轮式双臂，同时国家标准专门增设“异构肢体”？", "surface_phenomenon": "宇树在汽配产线推出轮式升降 G1-D，多家工厂焊装与分拣工位改用轮式底盘或专用夹爪，九部门指南同步增设 CB 异构肢体。", "primary_chain": "tech_to_industry", "structural_breakdown": "工厂车间地面平整，双足行走不增加工序产出，反而带来机身晃动误差与额外耗电；保留腰部俯仰与双臂自由度即可覆盖 0 到 2 米作业高度。", "cross_check": "客户侧制造业只按节拍与良率结算；政策侧把异构肢体写入国家标准体系，解除了地方采购和专项申报“非双足不算人形”的限制。", "essence_takeaway": "共用具身大脑、按工序选择最划算底盘与末端，已经成为工程成本与产业政策的共同方向。", "date": "2026-12-28"},
    ],
    "market_ledgers": {
        "shipments": [
            {"company": "宇树科技 (Unitree)", "region": "中国", "flagship_product": "G1 / G1-D / H1", "morphology": "双足人形 & 轮式升降双臂", "claimed_narrative": "公开表示人形机器人出货量全球领先，并发布汽配产线多工种试点方案", "verified_delivery": "千台级实际商业交付（以高校科研、开发者、巡检展演为主，G1-D 已进入工业工位实测）", "customer_type": "全球高校实验室、AI 开发者、商业展演及汽车零部件试点车间", "commercial_stage": "规模化硬件销售（科研与开发者市场实现正向回款 + 工业工位试点）", "unit_economics": "G1 基础版 9.9 万元起，关键零部件高比例自研支撑硬件毛利", "evidence_tier": "A级（公开售价、招投标记录与国内外实验室到货实测交叉印证）", "essence_note": "靠严格物料成本控制先在科研与开发者市场跑通现金回款，再用 G1-D 轮式机型切入工厂真实工位。", "as_of": "2026-12", "source_url": "https://www.unitree.com/"},
            {"company": "Agility Robotics", "region": "北美", "flagship_product": "Digit", "morphology": "双足仓储搬运人形", "claimed_narrative": "RoboFab 工厂规划万台级年产能，面向北美大型物流仓推广", "verified_delivery": "数十至百台级在岗运行（GXO Logistics 运营的 Spanx 仓库签署多年期按服务付费合同）", "customer_type": "第三方合同物流企业（GXO）与汽车制造厂内物流", "commercial_stage": "早期付费 RaaS 商业运营", "unit_economics": "按多年期服务费测算约 24 个月回本，专注标准料箱周转单一工序", "evidence_tier": "A级（GXO 上市公司公开合作披露与现场运行记录）", "essence_note": "规划产能远大于当前实际部署量，但已跑通第三方物流客户真实付费合同。", "as_of": "2026-12", "source_url": "https://agilityrobotics.com/"},
        ],
        "funding": {
            "rotation_summary": [
                {"layer": "跨本体具身基础模型与世界模型", "trend": "高度集中", "share_hint": "单轮数亿美元级向极少数头部集中", "essence": "资金集中投向具备跨硬件泛化能力与大规模真机数据回流渠道的基础模型团队。"},
                {"layer": "上游核心零部件（连接器/电芯/力控关节）", "trend": "确定性增强", "share_hint": "产业资本与上市公司并购定增活跃", "essence": "接口标准逐步收敛后，能过车规与工规寿命测试的核心部件率先拿到批量订单。"},
            ],
            "deals": [
                {"entity": "Physical Intelligence (π)", "region": "北美", "layer": "具身基础模型", "round_and_amount": "Series A 4亿美元", "valuation_or_scale": "约24亿美元估值", "key_backers": "Jeff Bezos, OpenAI, Thrive Capital", "date": "2026", "essence_note": "押注跨本体通用操作基础模型层。", "source_url": "https://www.physicalintelligence.company/"},
            ],
        },
        "agi_spillover": [
            {"milestone": "视频预测监督世界动作模型（WAM）实测显著优于同规模纯VLA", "org": "学术界 / 头部具身实验室", "date": "2026-12", "capability_leap": "训练阶段引入未来视频帧预测后，干扰场景操作成功率提升约16个百分点。", "absorbed_stack": "依赖手工视觉特征提取的脆弱任务脚本", "remaining_moat": "端侧毫秒级实时推理压缩与高频接触力反馈数据", "impact_level": "需要软硬结合改造", "source_url": "https://arxiv.org/"},
        ],
    },
    "policy_via_standards": [
        {"id": "pol-heterogeneous-cb", "policy_intent_title": "九部门标准体系单列“CB 异构肢体”并推进统一数据采集行标，明确产业支持与验收门槛", "surface_standard_signal": "工信部等九部门 285 号文专门设立 CB 异构肢体子门类，66 家单位参编的数据采集行标同步报批公示。", "underlying_policy_goal": "引导地方专项资金、公共训练场与国企技改采购转向实用构型与统一格式高质量真机数据。", "beneficiaries_and_barriers": "轮式双臂工业工位机型与合规训练场直接受益；低效概念机型与非标散装数采空间收窄。", "linked_standard_codes": ["2026-0576T-SJ", "SJ/T 12353-2026", "工信部联科〔2026〕285号"]},
    ],
}


@functools.lru_cache(maxsize=8)
def _load_dossier_cached(path_str: str, mtime_ns: int) -> dict[str, Any]:
    raw: dict[str, Any] = {}
    if mtime_ns >= 0:
        try:
            loaded = json.loads(Path(path_str).read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                raw = loaded
        except (OSError, json.JSONDecodeError):
            raw = {}
    src = raw if raw.get("chains") else DEFAULT_FRAMEWORK_SKELETON

    def _c_dict(d: dict[str, Any], keys: tuple[str, ...], url_key: str = "") -> dict[str, Any]:
        out = {k: clean_text(d.get(k) or "") for k in keys}
        if url_key:
            out[url_key] = safe_url(d.get(url_key) or "")
        return out

    chains_out = sorted(
        [
            {
                "id": clean_text(ch.get("id") or ""),
                "order": int(ch.get("order") or idx),
                "kicker": clean_text(ch.get("kicker") or ""),
                "title": clean_text(ch.get("title") or ""),
                "phenomenon": clean_text(ch.get("phenomenon") or ""),
                "support_variables": [clean_text(x) for x in (ch.get("support_variables") or []) if clean_text(x)],
                "essence_rule": clean_text(ch.get("essence_rule") or ""),
                "falsification_questions": [clean_text(x) for x in (ch.get("falsification_questions") or []) if clean_text(x)],
                "related_tracks": [clean_text(x) for x in (ch.get("related_tracks") or []) if clean_text(x)],
            }
            for idx, ch in enumerate(src.get("chains") or [], start=1)
            if isinstance(ch, dict) and clean_text(ch.get("id") or "")
        ],
        key=lambda x: x["order"],
    )

    matrix_out: list[dict[str, Any]] = []
    for row in src.get("cross_matrix") or []:
        if not isinstance(row, dict):
            continue
        rid, tname = clean_text(row.get("id") or ""), clean_text(row.get("track_name") or "")
        if not rid and not tname:
            continue
        dcode = _normalize_diagnosis_code(str(row.get("diagnosis_code") or ""), str(row.get("diagnosis") or ""))
        matrix_out.append(
            {
                "id": rid or tname, "track_name": tname or rid,
                "diagnosis": DIAGNOSIS_LABELS[dcode], "diagnosis_code": dcode,
                "agi_signal": _clean_signal_cell(row.get("agi_signal")),
                "tech_industry_signal": _clean_signal_cell(row.get("tech_industry_signal")),
                "market_signal": _clean_signal_cell(row.get("market_signal")),
                "policy_standard_signal": _clean_signal_cell(row.get("policy_standard_signal")),
                "essence_verdict": clean_text(row.get("essence_verdict") or ""),
                "action_implication": clean_text(row.get("action_implication") or ""),
            }
        )

    cases_out = [
        {
            **_c_dict(c, ("title", "surface_phenomenon", "structural_breakdown", "cross_check", "essence_takeaway", "date")),
            "id": clean_text(c.get("id") or clean_text(c.get("title") or "")[:24]),
            "primary_chain": clean_text(c.get("primary_chain") or "tech_to_industry"),
        }
        for c in (src.get("case_decodings") or [])
        if isinstance(c, dict) and clean_text(c.get("title") or "")
    ]

    rl = src.get("market_ledgers") if isinstance(src.get("market_ledgers"), dict) else {}
    rf = rl.get("funding") if isinstance(rl.get("funding"), dict) else {}
    ship_keys = ("company", "region", "flagship_product", "morphology", "claimed_narrative", "verified_delivery", "customer_type", "commercial_stage", "unit_economics", "evidence_tier", "essence_note", "as_of")
    shipments_out = [_c_dict(s, ship_keys, "source_url") for s in (rl.get("shipments") or []) if isinstance(s, dict) and clean_text(s.get("company") or "")]
    rot_out = [_c_dict(r, ("layer", "trend", "share_hint", "essence")) for r in (rf.get("rotation_summary") or []) if isinstance(r, dict) and clean_text(r.get("layer") or "")]
    deals_out = [_c_dict(d, ("entity", "region", "layer", "round_and_amount", "valuation_or_scale", "key_backers", "date", "essence_note"), "source_url") for d in (rf.get("deals") or []) if isinstance(d, dict) and clean_text(d.get("entity") or "")]
    agi_out = [_c_dict(a, ("milestone", "org", "date", "capability_leap", "absorbed_stack", "remaining_moat", "impact_level"), "source_url") for a in (rl.get("agi_spillover") or []) if isinstance(a, dict) and clean_text(a.get("milestone") or "")]
    policy_out = [
        {
            **_c_dict(p, ("id", "policy_intent_title", "surface_standard_signal", "underlying_policy_goal", "beneficiaries_and_barriers")),
            "linked_standard_codes": [clean_text(x) for x in (p.get("linked_standard_codes") or []) if clean_text(x)],
        }
        for p in (src.get("policy_via_standards") or [])
        if isinstance(p, dict) and clean_text(p.get("policy_intent_title") or "")
    ]

    return {
        "version": int(src.get("version") or 1),
        "updated_at": clean_text(src.get("updated_at") or "2026-12-28"),
        "thesis_statement": clean_text(src.get("thesis_statement") or DEFAULT_FRAMEWORK_SKELETON["thesis_statement"]),
        "chains": chains_out,
        "cross_matrix": matrix_out,
        "case_decodings": cases_out,
        "market_ledgers": {"shipments": shipments_out, "funding": {"rotation_summary": rot_out, "deals": deals_out}, "agi_spillover": agi_out},
        "policy_via_standards": policy_out,
    }


def load_framework_dossier(library_dir: str | Path | None = None) -> dict[str, Any]:
    path = resolve_framework_path(library_dir)
    mtime_ns = path.stat().st_mtime_ns if path.is_file() else -1
    return copy.deepcopy(_load_dossier_cached(str(path.resolve()), mtime_ns))


def _mini_signal_ref(item: dict[str, Any]) -> dict[str, str]:
    pub = str(item.get("published_at") or item.get("first_seen") or "")[:10]
    return {
        "id": str(item.get("id") or item.get("project_key") or ""),
        "code": str(item.get("std_code") or item.get("plan_code") or ""),
        "title": str(item.get("title") or ""),
        "track": str(item.get("track") or ""),
        "status": str(item.get("status") or ""),
        "org": str(item.get("org") or item.get("source_name") or ""),
        "published_at": pub,
        "ingested_at": str(item.get("first_seen") or pub),
        "url": safe_url(item.get("url") or item.get("primary_url") or ""),
    }


@functools.lru_cache(maxsize=256)
def _extract_oem_aliases(company: str, flagship_product: str) -> tuple[str, ...]:
    comp_low = company.lower()
    aliases: list[str] = []
    for _, group in _KNOWN_OEM_ALIASES:
        if any(g in comp_low for g in group):
            for tok in group:
                if len(tok) >= 2 and tok not in aliases:
                    aliases.append(tok)
    for part in re.split(r"[（()）/\s,&、]+", f"{company} {flagship_product}"):
        p = part.strip()
        if not p:
            continue
        p_clean = re.sub(r"(科技|机器人|智能|创新中心|有限公司|股份)$", "", p).strip()
        for cand in (p, p_clean):
            c_low = cand.lower()
            if len(c_low) >= 2 and c_low not in ("ai", "robotics", "robot", "humanoid", "pro", "max") and c_low not in aliases:
                aliases.append(c_low)
    return tuple(aliases)


@functools.lru_cache(maxsize=256)
def _build_track_pattern(track_id: str, track_name: str) -> re.Pattern[str]:
    if track_id in _TRACK_MATRIX_REGEX:
        return _TRACK_MATRIX_REGEX[track_id]
    kws = [re.escape(tok.lower()) for tok in re.split(r"[（()）/\s+、，,·—-]+", track_name) if len(tok.strip()) >= 2]
    return re.compile("|".join(kws[:8]) if kws else r"机器人|具身")


_FW_MEMO: dict[tuple[Any, ...], dict[str, Any]] = {}


def build_framework_payload(
    public_items: list[dict[str, Any]] | None = None,
    *,
    library_dir: str | Path | None = None,
    generated_at: str | None = None,
    base_dossier: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ts = str(generated_at or now_iso())
    items_list = public_items or []
    path = resolve_framework_path(library_dir)
    mtime_ns = path.stat().st_mtime_ns if (base_dossier is None and path.is_file()) else -1
    if len(items_list) >= 64 and base_dossier is None:
        sample = tuple(
            (it.get("id") or it.get("project_key"), it.get("published_at"), (it.get("feedback") or {}).get("vote") if isinstance(it.get("feedback"), dict) else None)
            for it in items_list[:: max(1, len(items_list) // 16)]
            if isinstance(it, dict)
        )
        fp = (len(items_list), sample, str(path), mtime_ns, ts)
        if fp in _FW_MEMO:
            return copy.deepcopy(_FW_MEMO[fp])
    else:
        fp = None

    ref_dt = parse_iso_utc(ts) or datetime.now(timezone.utc)
    cutoff_7d = ref_dt - timedelta(days=7)
    doc = dict(base_dossier) if (isinstance(base_dossier, dict) and base_dossier.get("chains")) else load_framework_dossier(library_dir=library_dir)

    clean_items = [
        it for it in items_list
        if isinstance(it, dict) and not (isinstance(it.get("feedback"), dict) and it["feedback"].get("vote") == "down")
    ]
    clean_items.sort(
        key=lambda x: (str(x.get("published_at") or x.get("first_seen") or "")[:10], str(x.get("first_seen") or "")),
        reverse=True,
    )

    # Single O(N) precomputation pass: bucket, tracks, 7d window, haystack (eliminates 24x redundant calls!)
    prepared: list[tuple[dict[str, Any], str, bool, str, set[str]]] = []
    doc_prepared: list[tuple[dict[str, Any], str, bool, set[str]]] = []
    ind_prepared: list[tuple[dict[str, Any], str]] = []
    fw_7d = mkt_7d = std_7d = vid_7d = open_dl_cnt = vid_total = 0
    fw_latest: list[dict[str, str]] = []
    std_latest: list[dict[str, str]] = []
    vid_latest: list[dict[str, str]] = []
    live_agi_tech: list[dict[str, str]] = []
    ts_ymd = ts[:10]

    for it in clean_items:
        fs_dt = parse_iso_utc(str(it.get("first_seen") or ""))
        pb_dt = parse_iso_utc(str(it.get("published_at") or "")) if (fs_dt is None or fs_dt < cutoff_7d) else None
        in_7d = (fs_dt is not None and fs_dt >= cutoff_7d) or (pb_dt is not None and pb_dt >= cutoff_7d)
        bucket = classify_item_tab_bucket(it)
        tr_primary = str(it.get("track") or "")
        tr_set = set(it.get("tracks") or [tr_primary])
        tags = it.get("tags")
        tag_str = " ".join(str(t) for t in tags) if tags else ""
        hay = f"{it.get('title') or ''} {it.get('summary') or ''} {it.get('org') or ''} {it.get('source_name') or ''} {it.get('std_code') or ''} {it.get('plan_code') or ''} {tag_str}".lower()
        prepared.append((it, hay, in_7d, bucket, tr_set))

        if bucket == "video":
            vid_total += 1
            if in_7d:
                vid_7d += 1
            if len(vid_latest) < 4:
                vid_latest.append(_mini_signal_ref(it))
            continue

        doc_prepared.append((it, hay, in_7d, tr_set))
        if "industry" in tr_set or tr_primary == "industry":
            ind_prepared.append((it, hay))
        if len(live_agi_tech) < 6 and tr_primary == "tech" and it.get("relevance") == "core":
            live_agi_tech.append(_mini_signal_ref(it))

        if bucket == "policy_standard":
            if in_7d:
                std_7d += 1
            if len(std_latest) < 4:
                std_latest.append(_mini_signal_ref(it))
            dm = _DEADLINE_RE.search(str(it.get("summary") or ""))
            if dm and dm.group(1) >= ts_ymd:
                open_dl_cnt += 1
        elif bucket == "market":
            if in_7d:
                mkt_7d += 1
                fw_7d += 1
            if len(fw_latest) < 4 and it.get("relevance") == "core":
                fw_latest.append(_mini_signal_ref(it))
        else:
            if in_7d:
                fw_7d += 1
            if len(fw_latest) < 4:
                fw_latest.append(_mini_signal_ref(it))

    enriched_chains: list[dict[str, Any]] = []
    for ch in doc.get("chains") or []:
        ch_copy = dict(ch)
        rel_tracks = set(ch_copy.get("related_tracks") or [])
        pat = _CHAIN_SIGNAL_REGEX.get(str(ch_copy.get("id") or ""))
        matched_core: list[dict[str, Any]] = []
        matched_rel: list[dict[str, Any]] = []
        recent_7d = 0
        for it, hay, in_7d, tr_set in doc_prepared:
            if rel_tracks and not (rel_tracks & tr_set):
                continue
            if pat is None or pat.search(hay):
                if in_7d:
                    recent_7d += 1
                if it.get("relevance") == "core":
                    matched_core.append(it)
                else:
                    matched_rel.append(it)
        ch_copy["live_signal_count"] = len(matched_core) + len(matched_rel)
        ch_copy["recent_signal_count_7d"] = recent_7d
        ch_copy["recent_signals"] = [_mini_signal_ref(it) for it in (matched_core + matched_rel)[:4]]
        enriched_chains.append(ch_copy)

    enriched_matrix: list[dict[str, Any]] = []
    diag_counts = {k: 0 for k in VALID_DIAGNOSIS_CODES}
    for row in doc.get("cross_matrix") or []:
        row_copy = dict(row)
        dcode = _normalize_diagnosis_code(str(row_copy.get("diagnosis_code") or ""), str(row_copy.get("diagnosis") or ""))
        row_copy["diagnosis_code"] = dcode
        row_copy["diagnosis"] = DIAGNOSIS_LABELS[dcode]
        diag_counts[dcode] = diag_counts.get(dcode, 0) + 1
        pat = _build_track_pattern(str(row_copy.get("id") or ""), str(row_copy.get("track_name") or ""))
        top3: list[dict[str, str]] = []
        total_m = cnt_7d = 0
        for it, hay, in_7d, _ in doc_prepared:
            if pat.search(hay):
                total_m += 1
                if in_7d:
                    cnt_7d += 1
                if len(top3) < 3:
                    top3.append(_mini_signal_ref(it))
        row_copy["recent_signal_count_7d"] = cnt_7d
        row_copy["total_signal_count"] = total_m
        row_copy["latest_signals"] = top3
        enriched_matrix.append(row_copy)

    enriched_policy: list[dict[str, Any]] = []
    for pol in doc.get("policy_via_standards") or []:
        pol_copy = dict(pol)
        codes_low = tuple(str(c).strip().lower() for c in (pol_copy.get("linked_standard_codes") or []) if str(c).strip())
        matched_pol: list[dict[str, str]] = []
        if codes_low:
            seen_ids: set[str] = set()
            for it, hay, _, _, _ in prepared:
                if any(c in hay for c in codes_low):
                    iid = str(it.get("id") or it.get("project_key") or it.get("url") or "")
                    if iid and iid in seen_ids:
                        continue
                    if iid:
                        seen_ids.add(iid)
                    matched_pol.append(_mini_signal_ref(it))
                    if len(matched_pol) >= 4:
                        break
        pol_copy["matched_live_items"] = matched_pol
        enriched_policy.append(pol_copy)

    ledgers = dict(doc.get("market_ledgers") or {})
    enriched_shipments: list[dict[str, Any]] = []
    for s in ledgers.get("shipments") or []:
        s_copy = dict(s)
        oem_aliases = _extract_oem_aliases(str(s_copy.get("company") or ""), str(s_copy.get("flagship_product") or ""))
        oem_hits: list[dict[str, str]] = []
        if oem_aliases:
            for it, hay, _, _, _ in prepared:
                if any(a in hay for a in oem_aliases):
                    oem_hits.append(_mini_signal_ref(it))
                    if len(oem_hits) >= 2:
                        break
        s_copy["recent_signals"] = oem_hits
        enriched_shipments.append(s_copy)
    ledgers["shipments"] = enriched_shipments

    funding_block = dict(ledgers.get("funding") or {"rotation_summary": [], "deals": []})
    live_funding: list[dict[str, str]] = []
    live_deals_stream: list[dict[str, str]] = []
    for it, hay in ind_prepared:
        if len(live_funding) < 8 and _FUNDING_SIGNAL_RE.search(hay):
            live_funding.append(_mini_signal_ref(it))
        if len(live_deals_stream) < 12 and _DEALS_AND_ORDERS_STREAM_RE.search(hay):
            live_deals_stream.append(_mini_signal_ref(it))
        if len(live_funding) >= 8 and len(live_deals_stream) >= 12:
            break

    funding_block["live_funding_signals"] = live_funding
    ledgers["funding"] = funding_block
    ledgers["live_deals_stream"] = live_deals_stream
    ledgers["live_tech_signals"] = live_agi_tech

    tab_rollups = {
        "framework": {"synced_at": ts, "new_7d": fw_7d, "summary": f"近 7 天新增 {fw_7d} 条技术与产业动态，已关联至 {len(enriched_matrix)} 个细分方向。", "latest_items": fw_latest[:4]},
        "market": {"synced_at": ts, "new_7d": mkt_7d, "summary": f"近 7 天新增 {mkt_7d} 条出货、产线与投融资动态，覆盖 {len(enriched_shipments)} 家整机厂商。", "latest_items": live_deals_stream[:4]},
        "standards": {"synced_at": ts, "new_7d": std_7d, "open_deadlines_count": open_dl_cnt, "summary": f"近 7 天新增 {std_7d} 条政策、标委会与标准进展，当前 {open_dl_cnt} 项正在公开征求意见或公示。", "latest_items": std_latest[:4]},
        "videos": {"synced_at": ts, "new_7d": vid_7d, "total_videos": vid_total, "summary": f"近 7 天新增 {vid_7d} 条一手研发访谈与真机实测视频（累计收录 {vid_total} 条）。", "latest_items": vid_latest[:4]},
    }
    summary = {
        "chains_count": len(enriched_chains),
        "matrix_tracks_count": len(enriched_matrix),
        "cases_count": len(doc.get("case_decodings") or []),
        "shipments_count": len(enriched_shipments),
        "funding_deals_count": len(funding_block.get("deals") or []),
        "live_deals_stream_count": len(live_deals_stream),
        "agi_milestones_count": len(ledgers.get("agi_spillover") or []),
        "policy_decodings_count": len(enriched_policy),
        "diagnosis_counts": diag_counts,
    }
    result = {
        "version": int(doc.get("version") or 1),
        "generated_at": ts,
        "updated_at": str(doc.get("updated_at") or ts_ymd),
        "thesis_statement": str(doc.get("thesis_statement") or ""),
        "summary": summary,
        "tab_rollups": tab_rollups,
        "chains": enriched_chains,
        "cross_matrix": enriched_matrix,
        "case_decodings": list(doc.get("case_decodings") or []),
        "market_ledgers": ledgers,
        "policy_via_standards": enriched_policy,
    }
    if fp is not None:
        if len(_FW_MEMO) >= 16:
            _FW_MEMO.clear()
        _FW_MEMO[fp] = copy.deepcopy(result)
    return result


def _tok_match(entry: Any, tokens: list[str]) -> bool:
    if not tokens:
        return True
    hay = json.dumps(entry, ensure_ascii=False).lower()
    return all(tok in hay for tok in tokens)


def query_framework_matrix(payload: dict[str, Any], *, diagnosis: str = "", chain: str = "", q: str = "") -> dict[str, Any]:
    diag_raw, chain_raw, q_raw = str(diagnosis or "").strip(), str(chain or "").strip(), str(q or "").strip()
    if chain_raw and chain_raw not in VALID_CHAIN_IDS:
        raise ValueError(f"Invalid chain '{chain_raw}'. Expected one of {list(VALID_CHAIN_IDS)}")
    diag_low = diag_raw.lower()
    diag_norm = None
    if diag_raw and diag_low != "all" and diag_raw != "全部":
        diag_norm = diag_low if diag_low in VALID_DIAGNOSIS_CODES else _normalize_diagnosis_code("", diag_raw)
    tokens = [tok.lower() for tok in q_raw.split() if tok.strip()]

    chains = [c for c in (payload.get("chains") or []) if not chain_raw or str(c.get("id") or "") == chain_raw]
    cross_matrix = [
        row for row in (payload.get("cross_matrix") or [])
        if (diag_norm is None or diag_norm == str(row.get("diagnosis_code") or "").lower() or diag_low in str(row.get("diagnosis") or "").lower())
        and _tok_match(row, tokens)
    ]
    cases = [c for c in (payload.get("case_decodings") or []) if (not chain_raw or str(c.get("primary_chain") or "") == chain_raw) and _tok_match(c, tokens)]
    policies = [p for p in (payload.get("policy_via_standards") or []) if (not chain_raw or chain_raw == "standard_to_policy") and _tok_match(p, tokens)]

    return {
        "ok": True, "version": int(payload.get("version") or 1),
        "generated_at": str(payload.get("generated_at") or ""), "updated_at": str(payload.get("updated_at") or ""),
        "thesis_statement": str(payload.get("thesis_statement") or ""),
        "query": {"diagnosis": diag_raw, "chain": chain_raw, "q": q_raw},
        "summary": payload.get("summary") or {}, "tab_rollups": payload.get("tab_rollups") or {},
        "count": len(cross_matrix), "chains": chains, "cross_matrix": cross_matrix,
        "case_decodings": cases, "policy_via_standards": policies,
    }


def query_market_ledgers(payload: dict[str, Any], *, section: str = "all", q: str = "") -> dict[str, Any]:
    sec_raw = str(section or "all").strip().lower() or "all"
    sec_norm = "agi" if sec_raw == "agi_spillover" else sec_raw
    if sec_norm not in ("all", "shipments", "funding", "agi"):
        raise ValueError(f"Invalid section '{section}'. Expected one of ['all', 'shipments', 'funding', 'agi']")
    q_raw = str(q or "").strip()
    tokens = [tok.lower() for tok in q_raw.split() if tok.strip()]

    ledgers = payload.get("market_ledgers") or {}
    rf = ledgers.get("funding") if isinstance(ledgers.get("funding"), dict) else {}
    flt = lambda arr, ok: [x for x in (arr or []) if _tok_match(x, tokens)] if ok else []
    shipments = flt(ledgers.get("shipments"), sec_norm in ("all", "shipments"))
    rot = flt(rf.get("rotation_summary"), sec_norm in ("all", "funding"))
    deals = flt(rf.get("deals"), sec_norm in ("all", "funding"))
    live_fund = flt(rf.get("live_funding_signals"), sec_norm in ("all", "funding"))
    live_stream = flt(ledgers.get("live_deals_stream"), sec_norm in ("all", "funding", "shipments"))
    agi = flt(ledgers.get("agi_spillover"), sec_norm in ("all", "agi"))
    live_tech = flt(ledgers.get("live_tech_signals"), sec_norm in ("all", "agi"))

    return {
        "ok": True, "generated_at": str(payload.get("generated_at") or ""), "updated_at": str(payload.get("updated_at") or ""),
        "section": sec_norm, "query": {"section": sec_norm, "q": q_raw},
        "tab_rollup": (payload.get("tab_rollups") or {}).get("market") or {},
        "counts": {"shipments": len(shipments), "funding_layers": len(rot), "funding_deals": len(deals), "live_deals_stream": len(live_stream), "agi_spillover": len(agi)},
        "shipments": shipments, "funding": {"rotation_summary": rot, "deals": deals, "live_funding_signals": live_fund},
        "live_deals_stream": live_stream, "agi_spillover": agi, "live_tech_signals": live_tech,
    }


def format_framework_markdown(payload: dict[str, Any], *, section: str = "overview", diagnosis: str = "", chain: str = "", q: str = "") -> str:
    sec = str(section or "overview").strip().lower()
    fw = query_framework_matrix(payload, diagnosis=diagnosis, chain=chain, q=q)
    mkt = query_market_ledgers(payload, section=sec if sec in ("shipments", "funding", "agi") else "all", q=q)
    esc = lambda v: str(v or "").replace("|", "｜")

    lines = [
        "# 具身智能行业判断与出货融资核实台账", "",
        f"> **核心判断**：{payload.get('thesis_statement') or ''}", "",
        f"- **更新日期**：{payload.get('updated_at') or ''} | **分析维度**：{len(fw['chains'])} 条 | **细分方向评估**：{len(fw['cross_matrix'])} 项 | **出货核实台账**：{len(mkt['shipments'])} 家 | **重点融资记录**：{len(mkt['funding']['deals'])} 笔 | **AI 与大模型节点**：{len(mkt['agi_spillover'])} 项 | **政策与标准解读**：{len(fw['policy_via_standards'])} 项", "",
    ]
    if sec in ("overview", "chains") and fw["chains"]:
        lines.extend(["## 一、四个核心判断维度", ""])
        for ch in fw["chains"]:
            lines.extend([f"### {ch.get('order')}. {ch.get('kicker')} — {ch.get('title')}", f"- **常见现象**：{ch.get('phenomenon')}", f"- **判断标准**：**{ch.get('essence_rule')}**", f"- **核验问题**：{' / '.join(ch.get('falsification_questions') or [])}", ""])
    if sec in ("overview", "matrix") and fw["cross_matrix"]:
        lines.extend(["## 二、细分方向落地进度评估表", "", "| 细分方向 | 当前状态 | AI 与大模型 | 技术与量产 | 出货与融资 | 政策与标准 | 结论与建议 |", "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |"])
        for r in fw["cross_matrix"]:
            lines.append(f"| **{r.get('track_name')}** | **{r.get('diagnosis')}** | {r['agi_signal'].get('level', '')} | {r['tech_industry_signal'].get('level', '')} | {r['market_signal'].get('level', '')} | {r['policy_standard_signal'].get('level', '')} | {esc(r.get('essence_verdict'))}（建议：{esc(r.get('action_implication'))}） |")
        lines.append("")
    if sec in ("overview", "cases") and fw["case_decodings"]:
        lines.extend(["## 三、典型现象与产业原因拆解", ""])
        for c in fw["case_decodings"]:
            lines.extend([f"- **{c.get('title')}**（维度：`{c.get('primary_chain')}`）", f"  - 现象：{c.get('surface_phenomenon')}", f"  - 原因分析：{c.get('structural_breakdown')}", f"  - 结论：**{c.get('essence_takeaway')}**"])
        lines.append("")
    if sec in ("overview", "shipments") and mkt["shipments"]:
        lines.extend(["## 四、全球与中国整机厂商出货核实台账（宣传口径 vs 已核实交付）", "", "| 企业 | 区域 | 代表产品/构型 | 企业公开宣传口径 | 已核实交付与在岗规模 | 商业阶段与回本周期 | 证据等级 |", "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |"])
        for s in mkt["shipments"]:
            lines.append(f"| **{s.get('company')}** | {s.get('region')} | {esc(s.get('flagship_product'))}（{esc(s.get('morphology'))}） | {esc(s.get('claimed_narrative'))} | **{esc(s.get('verified_delivery'))}** | {esc(s.get('commercial_stage'))}｜{esc(s.get('unit_economics'))} | {esc(s.get('evidence_tier'))} |")
        lines.append("")
    if sec in ("overview", "funding") and (mkt["funding"]["rotation_summary"] or mkt["funding"]["deals"]):
        lines.extend(["## 五、一二级市场资金流向与重点融资记录", ""])
        if mkt["funding"]["rotation_summary"]:
            lines.extend(["| 产业链环节 | 资金趋势 | 规模特征 | 投资原因 |", "| :--- | :--- | :--- | :--- |"])
            for r in mkt["funding"]["rotation_summary"]:
                lines.append(f"| **{r.get('layer')}** | {r.get('trend')} | {r.get('share_hint')} | {esc(r.get('essence'))} |")
            lines.append("")
        if mkt["funding"]["deals"]:
            lines.extend(["| 企业 | 环节 | 轮次与金额 | 估值/规模 | 主要投资方 | 时间 | 备注 |", "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |"])
            for d in mkt["funding"]["deals"]:
                lines.append(f"| **{d.get('entity')}** | {d.get('layer')} | {esc(d.get('round_and_amount'))} | {esc(d.get('valuation_or_scale'))} | {esc(d.get('key_backers'))} | {d.get('date')} | {esc(d.get('essence_note'))} |")
            lines.append("")
    if sec in ("overview", "agi") and mkt["agi_spillover"]:
        lines.extend(["## 六、AI 与大模型关键进展及物理能力边界", "", "| 重要进展 | 机构 | 日期 | 解决的问题 | 仍需真机攻关的硬门槛 |", "| :--- | :--- | :--- | :--- | :--- |"])
        for a in mkt["agi_spillover"]:
            lines.append(f"| **{esc(a.get('milestone'))}** | {a.get('org')} | {a.get('date')} | {esc(a.get('capability_leap'))} | **{esc(a.get('remaining_moat'))}** |")
        lines.append("")
    if sec in ("overview", "policy") and fw["policy_via_standards"]:
        lines.extend(["## 七、政策支持方向与标准准入解读", ""])
        for p in fw["policy_via_standards"]:
            lines.extend([f"- **{p.get('policy_intent_title')}**", f"  - 表面动作：{p.get('surface_standard_signal')}", f"  - 底层意图：{p.get('underlying_policy_goal')}", f"  - 影响：{p.get('beneficiaries_and_barriers')}"])
        lines.append("")
    return "\n".join(lines).strip() + "\n"

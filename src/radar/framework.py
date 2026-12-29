"""Four-Line Industry Judgment & Verified Shipment/Funding Ledger Engine.

Pure Python 3 standard library implementation supporting four grounded analytical lines:
  1. `agi_to_ceiling`     — AI 与大模型（通用大模型能解决什么、在高频物理接触上还差在哪）
  2. `tech_to_industry`   — 技术与量产（成功率、延迟功耗、零部件寿命与物料成本能不能进厂）
  3. `market_to_reality`  — 出货与融资（实际交付了多少、老客户有没有复购、资金投向哪）
  4. `standard_to_policy` — 政策与标准（谁在牵头定规则、强制门槛在哪、政策重点支持什么）
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import re
from pathlib import Path
from typing import Any

from .models import clean_text, now_iso, safe_url
from .storage import classify_item_tab_bucket, parse_iso_utc

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LIBRARY_DIR = PROJECT_ROOT / "library"
DEFAULT_FRAMEWORK_PATH = DEFAULT_LIBRARY_DIR / "dossiers" / "framework.json"

VALID_CHAIN_IDS = (
    "agi_to_ceiling",
    "tech_to_industry",
    "market_to_reality",
    "standard_to_policy",
)

VALID_DIAGNOSIS_CODES = (
    "inflection",
    "engineering_gap",
    "stack_shift",
    "hype_risk",
)

DIAGNOSIS_LABELS: dict[str, str] = {
    "inflection": "开始落地",
    "engineering_gap": "卡在工程关",
    "stack_shift": "路线在变",
    "hype_risk": "宣传过热",
}

_CHAIN_SIGNAL_REGEX: dict[str, re.Pattern[str]] = {
    "agi_to_ceiling": re.compile(
        r"世界模型|World\s*Model|VLA|WAM|大模型|多模态|推理|OpenAI|DeepMind|Gemini|Physical\s+Intelligence|π0|Cosmos|GR00T|Qwen|Skild",
        re.I,
    ),
    "tech_to_industry": re.compile(
        r"关节|灵巧手|触觉|力控|算力|延迟|功耗|电池|电芯|连接器|钨丝|腱绳|仿真|Sim|腰部|轮式|双臂|BOM|量产工艺",
        re.I,
    ),
    "market_to_reality": re.compile(
        r"出货|交付|订单|量产|融资|估值|IPO|并购|商业化|产线|工厂|复购|RaaS|营收|成本",
        re.I,
    ),
    "standard_to_policy": re.compile(
        r"标准|国标|行标|强标|部委|工信部|市监|发改|数据局|训练场|立项|报批|公示|AI\s*Act|ISO|准入",
        re.I,
    ),
}

_FUNDING_SIGNAL_RE = re.compile(
    r"融资|估值|领投|IPO|并购|上市|基金|亿元|亿美元|\$[0-9]+\s*[MB]|Series\s+[A-F]",
    re.I,
)
_DEALS_AND_ORDERS_STREAM_RE = re.compile(
    r"融资|估值|领投|IPO|并购|上市|量产|交付|订单|出货|产线|进厂|商业化|复购|中标|采购|亿元|亿美元|\$[0-9]+\s*[MB]|Series\s+[A-F]",
    re.I,
)
_DEADLINE_RE = re.compile(r"截止[：:\s]*(\d{4}-\d{2}-\d{2})")

_TRACK_MATRIX_REGEX: dict[str, re.Pattern[str]] = {
    "wheeled-dual-arm-industrial": re.compile(
        r"轮式|双臂|异构|升降|上下料|分拣|G1-D|银河通用|Galbot|工位", re.I
    ),
    "wheeled-bimanual-factory": re.compile(
        r"轮式|双臂|异构|升降|上下料|分拣|G1-D|银河通用|Galbot|工位|仓库", re.I
    ),
    "shared-brain-heavy-machinery": re.compile(
        r"工程机械|特种|矿山|矿卡|港口|巡检|重载|无人装备|机械臂|仓储|叉车|卸货", re.I
    ),
    "upstream-actuators-batteries-connectors": re.compile(
        r"连接器|电池|电芯|减速器|丝杠|关节|执行器|电机|传感器|线束|供应链", re.I
    ),
    "upstream-shovels-actuators-cells": re.compile(
        r"连接器|电池|电芯|减速器|丝杠|关节|执行器|电机|传感器|线束|供应链|机床", re.I
    ),
    "biped-factory-logistics": re.compile(
        r"汽车|总装|搬运|料箱|Digit|Figure|Optimus|Walker|优必选|Agility|宝马|工厂", re.I
    ),
    "biped-heavy-industrial-assembly": re.compile(
        r"双足|汽车|总装|3C|工厂|产线|Figure|Optimus|Walker|优必选|Digit|智元|宇树", re.I
    ),
    "high-dof-tactile-dexterous-hand": re.compile(
        r"灵巧手|触觉|夹爪|夹持器|末端|腱绳|钨丝|插拔|力控|Dexterous|Tactile", re.I
    ),
    "dexterous-hand-tactile-skin": re.compile(
        r"灵巧手|触觉|电子皮肤|夹爪|夹持器|末端|腱绳|钨丝|插拔|力控|Dexterous|Tactile", re.I
    ),
    "video-world-action-foundation": re.compile(
        r"世界模型|World\s*Model|WAM|VLA|π0|Cosmos|GR00T|Physical\s+Intelligence|跨本体|基础模型|视频", re.I
    ),
    "semantic-wrapper-middleware": re.compile(
        r"规划|Agent|智能体|多模态|推理|大模型|VLM|代码生成|任务编排", re.I
    ),
    "semantic-vlm-wrapper-middleware": re.compile(
        r"规划|Agent|智能体|多模态|推理|大模型|VLM|代码|任务编排|工具调用", re.I
    ),
    "home-companion-humanoid": re.compile(
        r"家庭|养老|康养|陪伴|家务|服务机器人|1X|NEO|安全标准", re.I
    ),
    "domestic-biped-butler-short-term": re.compile(
        r"家庭|养老|康养|陪伴|家务|服务机器人|1X|NEO|双足", re.I
    ),
    "data-collection-training-grounds": re.compile(
        r"训练场|数据采集|数采|数据集|遥操作|仿真|Sim|合成数据|12353|0576", re.I
    ),
    "uncalibrated-teleop-data-farms": re.compile(
        r"训练场|数据采集|数采|数据集|遥操作|标定|仿真|12353|0576", re.I
    ),
    "showroom-biped-pr-orders": re.compile(
        r"双足|展演|文旅|导览|意向|签约|订单|租赁", re.I
    ),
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
    ("1x", ("1x", "1x technologies", "neo gamma", "eve")),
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
    if any(k in lbl for k in ("工程", "卡点", "待攻关")):
        return "engineering_gap"
    if any(k in lbl for k in ("路线", "重构", "替代")):
        return "stack_shift"
    if any(k in lbl for k in ("过热", "风口", "泡沫")):
        return "hype_risk"
    return "engineering_gap"


# ---------------------------------------------------------------------------
# Graceful Built-in Skeleton Fallback (used when library/dossiers/framework.json
# is absent in isolated unit tests or cold environments — ZERO AI jargon)
# ---------------------------------------------------------------------------

DEFAULT_FRAMEWORK_SKELETON: dict[str, Any] = {
    "version": 1,
    "updated_at": "2026-12-28",
    "thesis_statement": (
        "判断具身智能项目不能只看单次演示视频或一纸公告，需要把通用大模型真实能力边界、"
        "端侧延迟功耗与零部件寿命账、核实后的客户交付复购记录，以及国家标准与准入政策放在一起交叉核对。"
    ),
    "chains": [
        {
            "id": "agi_to_ceiling",
            "order": 1,
            "kicker": "01 · AI 与大模型",
            "title": "通用大模型能解决什么、在物理接触任务上还差在哪",
            "phenomenon": "多模态大模型与视频世界模型不断刷新任务规划和仿真分数，不少团队直接基于现成接口做上层包装。",
            "support_variables": [
                "通用基础模型迭代速度 vs 垂直微调带来的实际增益",
                "训练阶段引入未来帧视频监督对减少真机样本需求的作用",
                "云端秒级推理等待与端侧毫秒级力控反馈之间的时间差",
            ],
            "essence_rule": "纯靠文本拆解任务、静态图像识别和代码拼接的软件层很容易被下一代通用大模型直接替代；真正难替代的是高频力觉接触控制与产线异常恢复数据。",
            "falsification_questions": [
                "底层通用大模型升级一代后，团队自研模块是变得更强，还是直接变得多余？",
                "在不暂停物理过程的真实干扰下，单次动作响应延迟能否稳定控制在 100 毫秒以内？",
                "训练数据增加 4 倍时，实际作业成功率是持续上升还是停滞不前？",
            ],
            "related_tracks": ["tech"],
        },
        {
            "id": "tech_to_industry",
            "order": 2,
            "kicker": "02 · 技术与量产",
            "title": "控制延迟、整机功耗、零部件寿命与物料成本决定能否进厂",
            "phenomenon": "发布会上双足跑跳和高自由度灵巧手展示密集，但工厂实际试点大量采用轮式升降双臂与专用夹爪。",
            "support_variables": [
                "共享端侧芯片时高层模型对 50Hz/1kHz 运动控制 P99 延迟的影响",
                "待机空载功耗与计入失败重试后的单件合格品电耗",
                "批量机台之间的关节回差、动态线束弯折寿命与高倍率电池衰减",
            ],
            "essence_rule": "工程落地的硬指标不是单台样机演示上限，而是一千台量产机器能否直接加载同一份参数连续两班倒运行，不因公差漂移、线束断路或空载耗电而停机。",
            "falsification_questions": [
                "精简机身自由度后，作业空间缩水是否会导致动作重试次数成倍增加？",
                "高层模型与全身运控共用端侧芯片时，控制回路 P99 延迟是否超过 20 毫秒安全阈值？",
                "关键传动件与腕部连接器连续运行 2000 小时后的平均无故障时间是多少？",
            ],
            "related_tracks": ["tech", "industry"],
        },
        {
            "id": "market_to_reality",
            "order": 3,
            "kicker": "03 · 出货与融资",
            "title": "区分宣传意向单与实际交付量，盯紧老客户复购和产业资金流向",
            "phenomenon": "行业频繁出现数千至上万台战略签约消息，但实际进厂验收台数和财务确认收入差距很大。",
            "support_variables": [
                "无约束力框架意向书、关联方采购 vs 第三方工业与商业客户实际验收台数",
                "单工位 24 个月总拥有成本（TCO）或按月租赁相对人工替代的回本周期",
                "一二级市场产业资金从纯双足概念转向轮式实用构型、核心零部件与数据设施的比例",
            ],
            "essence_rule": "没有同一客户二次复购扩编的出货只是付费样机试用；头部产业资金正在离开无明确工位回报的高估值项目，转向有稳定节拍和正向毛利的产品。",
            "falsification_questions": [
                "公开宣布的订单里，有多少台已完成开票验收并在脱离厂商驻场工程师后独立运行？",
                "买单经费来自科研展厅预算，还是纳入产线降本考核的生产运营预算？",
                "算上远程协助人力、电池损耗与停机维护后，单台设备能否在 18 到 24 个月内收回成本？",
            ],
            "related_tracks": ["industry"],
        },
        {
            "id": "standard_to_policy",
            "order": 4,
            "kicker": "04 · 政策与标准",
            "title": "从牵头起草单位、数据规范与强制安全标准看政策支持重点与准入门槛",
            "phenomenon": "九部门发布 50 子门类标准体系指南，9 项强制性安全标准与国家级训练场、数据采集规范同步推进。",
            "support_variables": [
                "牵头起草单位名单反映的行业主导权与公共资源支持方向",
                "强制性国家标准（电气熔断、身份标识码、算法更新审计）设定的市场准入门槛",
                "训练场与数据采集统一标准对地方重复建设的规范作用，以及欧美法规带来的出口合规要求",
            ],
            "essence_rule": "看标准不只是为了被动应付检查：推荐性标准指明公共采购和补贴往哪类构型倾斜，强制性标准决定哪些缺乏安全设计的低质产能会被挡在市场门外。",
            "falsification_questions": [
                "这项标准由哪些整机厂和检测院牵头，是否会成为后续国企招标的验收依据？",
                "强制性安全标准实施后，缺乏硬件级急停熔断与软件版本追溯能力的产品如何通过型式试验？",
                "国内标准与欧盟机械法规、AI 法案在硬件安全冗余上有哪些必须提前预留的差异？",
            ],
            "related_tracks": ["policy", "committee", "standard"],
        },
    ],
    "cross_matrix": [
        {
            "id": "wheeled-dual-arm-industrial",
            "track_name": "轮式升降双臂 / 异构工业工位操作",
            "diagnosis": "开始落地",
            "diagnosis_code": "inflection",
            "agi_signal": {"level": "强支撑", "detail": "视频监督训练与腰臂协同明显提升了半结构化工位抗干扰成功率。"},
            "tech_industry_signal": {"level": "已过关", "detail": "省去双足平衡算力与跌倒风险，物料成本可控且连续作业续航稳定。"},
            "market_signal": {"level": "出现复购", "detail": "汽配、3C 与物流分拣客户从单机试用走向十台至百台级复购。"},
            "policy_standard_signal": {"level": "纳入目录", "detail": "九部门 285 号文专门列出 CB 异构肢体，明确纳入国家标准与采购支持范围。"},
            "essence_verdict": "大模型能力、硬件成本、客户复购与政策目录四方面条件均已到位，是 2027 年最先规模化交付的主力形态。",
            "action_implication": "优先锁定腰臂作业空间与快换末端接口，按单件合格品成本切入工厂工位招标。",
        },
        {
            "id": "semantic-wrapper-middleware",
            "track_name": "纯文本大模型任务规划封装层",
            "diagnosis": "路线在变",
            "diagnosis_code": "stack_shift",
            "agi_signal": {"level": "易被替代", "detail": "新一代通用推理模型已自带工具调用与空间任务拆解能力。"},
            "tech_industry_signal": {"level": "延迟偏高", "detail": "纯云端接口调用存在秒级停顿，无法直接闭环控制接触力矩。"},
            "market_signal": {"level": "付费意愿低", "detail": "下游客户不愿为缺乏硬件控制闭环的软件包装层单独付高价。"},
            "policy_standard_signal": {"level": "责任追溯", "detail": "智能体身份标识与算法审计直接追溯到底座模型和整机出厂方。"},
            "essence_verdict": "脱离真机高频力控与现场异常数据回流的简单任务规划层，很容易在通用大模型升级时失去独立价值。",
            "action_implication": "减少纯上层提示词包装投入，转向端侧实时控制或具体工序真机数据闭环。",
        },
        {
            "id": "high-dof-tactile-dexterous-hand",
            "track_name": "高自由度触觉灵巧手与精密装配",
            "diagnosis": "卡在工程关",
            "diagnosis_code": "engineering_gap",
            "agi_signal": {"level": "需求迫切", "detail": "毫米级精密插拔仍是纯视觉模型短板，依赖高分辨率力触觉输入。"},
            "tech_industry_signal": {"level": "寿命受限", "detail": "传动绳疲劳、触觉温漂磨损与换件后重新标定仍是千小时产线卡点。"},
            "market_signal": {"level": "科研与试点", "detail": "高校科研与数采中心采购活跃，工业重载产线仍优先选用专用夹爪。"},
            "policy_standard_signal": {"level": "接口统一", "detail": "灵巧手与夹持器接口行业标准率先报批，推动手腕机械电气接口统一。"},
            "essence_verdict": "长期价值高，但连续运行寿命和免标定一致性尚未过关；接口标准统一后会加速模组厂商优胜劣汰。",
            "action_implication": "重点攻关高寿命传动材料、免重标定触觉模块与国标通用腕部快换接口。",
        },
        {
            "id": "showroom-biped-pr-orders",
            "track_name": "缺乏真实工位支撑的纯展演双足大额意向单",
            "diagnosis": "宣传过热",
            "diagnosis_code": "hype_risk",
            "agi_signal": {"level": "增益有限", "detail": "固定轨迹舞蹈与迎宾表演不产生跨场景操作所需的有效训练数据。"},
            "tech_industry_signal": {"level": "能耗偏高", "detail": "双足维持动态平衡持续消耗电池功率，跌倒维修成本高。"},
            "market_signal": {"level": "意向单居多", "detail": "签约金额大但缺少第三方制造业客户复购，多依赖展馆租赁与关联方试点。"},
            "policy_standard_signal": {"level": "门槛收紧", "detail": "9 项安全强标推进且地方补贴考核转向真实在岗工时，压缩刷单空间。"},
            "essence_verdict": "宣传声量大但算不平单机回本账，2027 年将面临实际交付核查与安全强标准入双重考验。",
            "action_implication": "尽调时重点核对第三方开票验收台数、脱离驻场后的日均开机时长与电池维护费用。",
        },
    ],
    "case_decodings": [
        {
            "id": "case-heterogeneous-shift",
            "title": "为什么多家整机厂进厂试点改用轮式双臂，同时国家标准专门增设“异构肢体”？",
            "surface_phenomenon": "宇树在汽配产线推出轮式升降 G1-D，多家工厂焊装与分拣工位改用轮式底盘或专用夹爪，九部门指南同步增设 CB 异构肢体。",
            "primary_chain": "tech_to_industry",
            "structural_breakdown": "工厂车间地面平整，双足行走不增加工序产出，反而带来机身晃动误差与额外耗电；保留腰部俯仰与双臂自由度即可覆盖 0 到 2 米作业高度。",
            "cross_check": "客户侧制造业只按节拍与良率结算；政策侧把异构肢体写入国家标准体系，解除了地方采购和专项申报“非双足不算人形”的限制。",
            "essence_takeaway": "共用具身大脑、按工序选择最划算底盘与末端，已经成为工程成本与产业政策的共同方向。",
            "date": "2026-12-28",
        }
    ],
    "market_ledgers": {
        "shipments": [
            {
                "company": "宇树科技 (Unitree)",
                "region": "中国",
                "flagship_product": "G1 / G1-D / H1",
                "morphology": "双足人形 & 轮式升降双臂",
                "claimed_narrative": "公开表示人形机器人出货量全球领先，并发布汽配产线多工种试点方案",
                "verified_delivery": "千台级实际商业交付（以高校科研、开发者、巡检展演为主，G1-D 已进入工业工位实测）",
                "customer_type": "全球高校实验室、AI 开发者、商业展演及汽车零部件试点车间",
                "commercial_stage": "规模化硬件销售（科研与开发者市场实现正向回款 + 工业工位试点）",
                "unit_economics": "G1 基础版 9.9 万元起，关键零部件高比例自研支撑硬件毛利",
                "evidence_tier": "A级（公开售价、招投标记录与国内外实验室到货实测交叉印证）",
                "essence_note": "靠严格物料成本控制先在科研与开发者市场跑通现金回款，再用 G1-D 轮式机型切入工厂真实工位。",
                "as_of": "2026-12",
                "source_url": "https://www.unitree.com/",
            },
            {
                "company": "Agility Robotics",
                "region": "北美",
                "flagship_product": "Digit",
                "morphology": "双足仓储搬运人形",
                "claimed_narrative": "RoboFab 工厂规划万台级年产能，面向北美大型物流仓推广",
                "verified_delivery": "数十至百台级在岗运行（GXO Logistics 运营的 Spanx 仓库签署多年期按服务付费合同）",
                "customer_type": "第三方合同物流企业（GXO）与汽车制造厂内物流",
                "commercial_stage": "早期付费 RaaS 商业运营",
                "unit_economics": "按多年期服务费测算约 24 个月回本，专注标准料箱周转单一工序",
                "evidence_tier": "A级（客户上市公司财报与正式商业运营合同披露）",
                "essence_note": "不贪图全能场景，围绕标准料箱搬运把出勤率、安全围栏配合与回本周期算清楚。",
                "as_of": "2026-12",
                "source_url": "https://agilityrobotics.com/",
            },
        ],
        "funding": {
            "rotation_summary": [
                {
                    "layer": "跨本体具身大模型与通用控制软件",
                    "trend": "资金向头部集中",
                    "share_hint": "头部单轮数亿美元级",
                    "essence": "机构重金投入能跨不同硬件迁移的操作模型团队，缺乏真机数据闭环的跟风团队融资变难。",
                },
                {
                    "layer": "一体化关节、高倍率电池与工业级连接器",
                    "trend": "确定性持续上升",
                    "share_hint": "制造业龙头与产业基金重点布局",
                    "essence": "无论下游哪家整机胜出都必须采购的易损硬部件，最先形成稳定制造业订单与毛利。",
                },
            ],
            "deals": [
                {
                    "entity": "Physical Intelligence (π)",
                    "region": "北美",
                    "layer": "具身基础模型",
                    "round_and_amount": "数亿美元级成长轮融资",
                    "valuation_or_scale": "头部跨本体操作模型企业",
                    "key_backers": "头部科技基金与产业投资方",
                    "date": "2025-2026",
                    "essence_note": "反映市场对跨硬件动作预训练模型（π0 / π0.5）的集中投入。",
                    "source_url": "https://www.physicalintelligence.company/",
                }
            ],
        },
        "agi_spillover": [
            {
                "milestone": "W-WAM 视频未来帧监督消融实验 & π0.5 真机精密接触对照",
                "org": "学术界 / Physical Intelligence",
                "date": "2026-12-24",
                "capability_leap": "证明训练阶段引入未来帧视频监督可明显提升抗背景干扰能力，且推理阶段无需生成视频即可保持约 80 毫秒延迟。",
                "absorbed_stack": "仅靠静态单帧图像微调动作头的早期方案",
                "remaining_moat": "毫米级圆柱插拔等高接触任务所需的真机力觉反馈与失败恢复数据",
                "impact_level": "通用模型可大幅改进 / 真机物理硬门槛仍存",
                "source_url": "https://arxiv.org/abs/2612.41454v1",
            }
        ],
    },
    "policy_via_standards": [
        {
            "id": "policy-training-ground-consolidation",
            "policy_intent_title": "规范地方重复建设，建立可跨中心通用的具身训练数据验收标准",
            "surface_standard_signal": "《人形机器人 训练场构建技术规范》（SJ/T 12353-2026）与 66 家单位联合起草的《数据采集技术要求》（2026-0576T-SJ）配套推进。",
            "underlying_policy_goal": "避免各地补贴建设的数采中心形成互不兼容的数据孤岛，通过统一时间戳、关节力矩真值与标定格式建立公共数据采购准绳。",
            "beneficiaries_and_barriers": "利好国家级与省级重点创新中心及合规数采设备商；不符合统一字段要求的数据将难以进入公共采购目录。",
            "linked_standard_codes": ["SJ/T 12353-2026", "2026-0576T-SJ", "2026-0577T-SJ", "GB/Z 415-2026"],
        },
        {
            "id": "policy-mandatory-licensing-redline",
            "policy_intent_title": "通过电气急停熔断、身份标识码与算法更新审计设定强制准入门槛",
            "surface_standard_signal": "工信部公示《人形机器人 电气安全要求》等 9 项强标计划，国标委公示强标《人工智能 智能体身份标识码》（2026004466）及算法更新安全要求。",
            "underlying_policy_goal": "在机器人批量进入车间和公共场所前，提前明确硬件级安全红线与软件版本责任追溯依据，淘汰缺乏安全设计的低价拼装产品。",
            "beneficiaries_and_barriers": "具备硬件双通道急停熔断、可信身份模块与 OTA 回滚审计体系的整机厂具备准入优势；简单拼装产能将无法通过强制检验。",
            "linked_standard_codes": ["2026004466", "20263116-Q-252", "20262542-Q-339"],
        },
    ],
}


# ---------------------------------------------------------------------------
# Loading, Validation & Live SQLite Signal Enrichment
# ---------------------------------------------------------------------------


def resolve_framework_path(library_dir: str | Path | None = None) -> Path:
    if library_dir:
        return Path(library_dir) / "dossiers" / "framework.json"
    return DEFAULT_FRAMEWORK_PATH


def _clean_signal_cell(raw: Any) -> dict[str, str]:
    if isinstance(raw, dict):
        return {
            "level": clean_text(raw.get("level") or ""),
            "detail": clean_text(raw.get("detail") or ""),
        }
    return {"level": "", "detail": clean_text(str(raw or ""))}


def load_framework_dossier(library_dir: str | Path | None = None) -> dict[str, Any]:
    """Load and validate `library/dossiers/framework.json`, falling back cleanly to built-in skeleton."""
    path = resolve_framework_path(library_dir)
    raw: dict[str, Any] = {}
    if path.is_file():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                raw = loaded
        except (OSError, json.JSONDecodeError):
            raw = {}

    src = raw if raw.get("chains") else DEFAULT_FRAMEWORK_SKELETON

    chains_out: list[dict[str, Any]] = []
    for idx, ch in enumerate(src.get("chains") or [], start=1):
        if not isinstance(ch, dict):
            continue
        cid = clean_text(ch.get("id") or "")
        if not cid:
            continue
        chains_out.append(
            {
                "id": cid,
                "order": int(ch.get("order") or idx),
                "kicker": clean_text(ch.get("kicker") or ""),
                "title": clean_text(ch.get("title") or ""),
                "phenomenon": clean_text(ch.get("phenomenon") or ""),
                "support_variables": [clean_text(x) for x in (ch.get("support_variables") or []) if clean_text(x)],
                "essence_rule": clean_text(ch.get("essence_rule") or ""),
                "falsification_questions": [
                    clean_text(x) for x in (ch.get("falsification_questions") or []) if clean_text(x)
                ],
                "related_tracks": [clean_text(x) for x in (ch.get("related_tracks") or []) if clean_text(x)],
            }
        )
    chains_out.sort(key=lambda x: x["order"])

    matrix_out: list[dict[str, Any]] = []
    for row in src.get("cross_matrix") or []:
        if not isinstance(row, dict):
            continue
        rid = clean_text(row.get("id") or "")
        tname = clean_text(row.get("track_name") or "")
        if not rid and not tname:
            continue
        dcode = _normalize_diagnosis_code(
            str(row.get("diagnosis_code") or ""),
            str(row.get("diagnosis") or ""),
        )
        diag = DIAGNOSIS_LABELS[dcode]
        matrix_out.append(
            {
                "id": rid or tname,
                "track_name": tname or rid,
                "diagnosis": diag,
                "diagnosis_code": dcode,
                "agi_signal": _clean_signal_cell(row.get("agi_signal")),
                "tech_industry_signal": _clean_signal_cell(row.get("tech_industry_signal")),
                "market_signal": _clean_signal_cell(row.get("market_signal")),
                "policy_standard_signal": _clean_signal_cell(row.get("policy_standard_signal")),
                "essence_verdict": clean_text(row.get("essence_verdict") or ""),
                "action_implication": clean_text(row.get("action_implication") or ""),
            }
        )

    cases_out: list[dict[str, Any]] = []
    for c in src.get("case_decodings") or []:
        if not isinstance(c, dict):
            continue
        ttl = clean_text(c.get("title") or "")
        if not ttl:
            continue
        cases_out.append(
            {
                "id": clean_text(c.get("id") or ttl[:24]),
                "title": ttl,
                "surface_phenomenon": clean_text(c.get("surface_phenomenon") or ""),
                "primary_chain": clean_text(c.get("primary_chain") or "tech_to_industry"),
                "structural_breakdown": clean_text(c.get("structural_breakdown") or ""),
                "cross_check": clean_text(c.get("cross_check") or ""),
                "essence_takeaway": clean_text(c.get("essence_takeaway") or ""),
                "date": clean_text(c.get("date") or ""),
            }
        )

    raw_ledgers = src.get("market_ledgers") if isinstance(src.get("market_ledgers"), dict) else {}
    shipments_out: list[dict[str, Any]] = []
    for s in raw_ledgers.get("shipments") or []:
        if not isinstance(s, dict) or not clean_text(s.get("company") or ""):
            continue
        shipments_out.append(
            {
                "company": clean_text(s.get("company") or ""),
                "region": clean_text(s.get("region") or ""),
                "flagship_product": clean_text(s.get("flagship_product") or ""),
                "morphology": clean_text(s.get("morphology") or ""),
                "claimed_narrative": clean_text(s.get("claimed_narrative") or ""),
                "verified_delivery": clean_text(s.get("verified_delivery") or ""),
                "customer_type": clean_text(s.get("customer_type") or ""),
                "commercial_stage": clean_text(s.get("commercial_stage") or ""),
                "unit_economics": clean_text(s.get("unit_economics") or ""),
                "evidence_tier": clean_text(s.get("evidence_tier") or ""),
                "essence_note": clean_text(s.get("essence_note") or ""),
                "as_of": clean_text(s.get("as_of") or ""),
                "source_url": safe_url(s.get("source_url") or ""),
            }
        )

    raw_funding = raw_ledgers.get("funding") if isinstance(raw_ledgers.get("funding"), dict) else {}
    rot_out: list[dict[str, str]] = []
    for r in raw_funding.get("rotation_summary") or []:
        if not isinstance(r, dict) or not clean_text(r.get("layer") or ""):
            continue
        rot_out.append(
            {
                "layer": clean_text(r.get("layer") or ""),
                "trend": clean_text(r.get("trend") or ""),
                "share_hint": clean_text(r.get("share_hint") or ""),
                "essence": clean_text(r.get("essence") or ""),
            }
        )

    deals_out: list[dict[str, str]] = []
    for d in raw_funding.get("deals") or []:
        if not isinstance(d, dict) or not clean_text(d.get("entity") or ""):
            continue
        deals_out.append(
            {
                "entity": clean_text(d.get("entity") or ""),
                "region": clean_text(d.get("region") or ""),
                "layer": clean_text(d.get("layer") or ""),
                "round_and_amount": clean_text(d.get("round_and_amount") or ""),
                "valuation_or_scale": clean_text(d.get("valuation_or_scale") or ""),
                "key_backers": clean_text(d.get("key_backers") or ""),
                "date": clean_text(d.get("date") or ""),
                "essence_note": clean_text(d.get("essence_note") or ""),
                "source_url": safe_url(d.get("source_url") or ""),
            }
        )

    agi_out: list[dict[str, str]] = []
    for a in raw_ledgers.get("agi_spillover") or []:
        if not isinstance(a, dict) or not clean_text(a.get("milestone") or ""):
            continue
        agi_out.append(
            {
                "milestone": clean_text(a.get("milestone") or ""),
                "org": clean_text(a.get("org") or ""),
                "date": clean_text(a.get("date") or ""),
                "capability_leap": clean_text(a.get("capability_leap") or ""),
                "absorbed_stack": clean_text(a.get("absorbed_stack") or ""),
                "remaining_moat": clean_text(a.get("remaining_moat") or ""),
                "impact_level": clean_text(a.get("impact_level") or ""),
                "source_url": safe_url(a.get("source_url") or ""),
            }
        )

    policy_out: list[dict[str, Any]] = []
    for p in src.get("policy_via_standards") or []:
        if not isinstance(p, dict) or not clean_text(p.get("policy_intent_title") or ""):
            continue
        policy_out.append(
            {
                "id": clean_text(p.get("id") or ""),
                "policy_intent_title": clean_text(p.get("policy_intent_title") or ""),
                "surface_standard_signal": clean_text(p.get("surface_standard_signal") or ""),
                "underlying_policy_goal": clean_text(p.get("underlying_policy_goal") or ""),
                "beneficiaries_and_barriers": clean_text(p.get("beneficiaries_and_barriers") or ""),
                "linked_standard_codes": [
                    clean_text(x) for x in (p.get("linked_standard_codes") or []) if clean_text(x)
                ],
            }
        )

    return {
        "version": int(src.get("version") or 1),
        "updated_at": clean_text(src.get("updated_at") or "2026-12-28"),
        "thesis_statement": clean_text(src.get("thesis_statement") or DEFAULT_FRAMEWORK_SKELETON["thesis_statement"]),
        "chains": chains_out,
        "cross_matrix": matrix_out,
        "case_decodings": cases_out,
        "market_ledgers": {
            "shipments": shipments_out,
            "funding": {
                "rotation_summary": rot_out,
                "deals": deals_out,
            },
            "agi_spillover": agi_out,
        },
        "policy_via_standards": policy_out,
    }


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


def _extract_oem_aliases(company: str, flagship_product: str) -> list[str]:
    comp_low = company.lower()
    aliases: list[str] = []
    for _, group in _KNOWN_OEM_ALIASES:
        if any(g in comp_low for g in group):
            for tok in group:
                if len(tok) >= 2 and tok not in aliases:
                    aliases.append(tok)
    # Also extract clean Chinese/English names from `company` and `flagship_product`
    for part in re.split(r"[（()）/\s,&、]+", f"{company} {flagship_product}"):
        p = part.strip()
        if not p:
            continue
        p_clean = re.sub(r"(科技|机器人|智能|创新中心|有限公司|股份)$", "", p).strip()
        for cand in (p, p_clean):
            c_low = cand.lower()
            if len(c_low) >= 2 and c_low not in ("ai", "robotics", "robot", "humanoid", "pro", "max") and c_low not in aliases:
                aliases.append(c_low)
    return aliases


def _build_track_pattern(track_id: str, track_name: str) -> re.Pattern[str]:
    if track_id in _TRACK_MATRIX_REGEX:
        return _TRACK_MATRIX_REGEX[track_id]
    kws = [
        re.escape(tok)
        for tok in re.split(r"[（()）/\s+、，,·—-]+", track_name)
        if len(tok.strip()) >= 2
    ]
    if not kws:
        return re.compile(r"机器人|具身", re.I)
    return re.compile("|".join(kws[:8]), re.I)


def _is_within_days(item: dict[str, Any], cutoff_dt: datetime) -> bool:
    for field in ("first_seen", "published_at"):
        dt = parse_iso_utc(str(item.get(field) or ""))
        if dt is not None and dt >= cutoff_dt:
            return True
    return False


def build_framework_payload(
    public_items: list[dict[str, Any]] | None = None,
    *,
    library_dir: str | Path | None = None,
    generated_at: str | None = None,
    base_dossier: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build enriched `data/framework.json` joining SQLite items onto tracks, OEMs, deals stream, and per-tab rollups."""
    ts = str(generated_at or now_iso())
    ref_dt = parse_iso_utc(ts) or datetime.now(timezone.utc)
    cutoff_7d = ref_dt - timedelta(days=7)

    doc = (
        dict(base_dossier)
        if isinstance(base_dossier, dict) and base_dossier.get("chains")
        else load_framework_dossier(library_dir=library_dir)
    )

    clean_items: list[dict[str, Any]] = []
    for it in public_items or []:
        if not isinstance(it, dict):
            continue
        fb = it.get("feedback")
        if isinstance(fb, dict) and fb.get("vote") == "down":
            continue
        clean_items.append(it)

    # Sort newest first (published_at / first_seen)
    clean_items.sort(
        key=lambda x: (
            str(x.get("published_at") or x.get("first_seen") or "")[:10],
            str(x.get("first_seen") or ""),
        ),
        reverse=True,
    )

    # Precompute item search text once for fast joins
    item_haystacks: list[tuple[dict[str, Any], str, bool]] = []
    for it in clean_items:
        hay = (
            f"{it.get('title') or ''} {it.get('summary') or ''} "
            f"{it.get('org') or ''} {it.get('source_name') or ''} "
            f"{it.get('std_code') or ''} {it.get('plan_code') or ''} "
            f"{' '.join(str(t) for t in (it.get('tags') or []))}"
        )
        item_haystacks.append((it, hay, _is_within_days(it, cutoff_7d)))

    # 1. Enrich each analytical chain with live counts & up to 4 recent core signals
    enriched_chains: list[dict[str, Any]] = []
    for ch in doc.get("chains") or []:
        ch_copy = dict(ch)
        cid = str(ch_copy.get("id") or "")
        rel_tracks = set(ch_copy.get("related_tracks") or [])
        pat = _CHAIN_SIGNAL_REGEX.get(cid)
        matched_items: list[dict[str, Any]] = []
        recent_7d = 0
        for it, hay, in_7d in item_haystacks:
            if classify_item_tab_bucket(it) == "video":
                continue
            it_tracks = set(it.get("tracks") or [it.get("track")])
            if rel_tracks and not (rel_tracks & it_tracks):
                continue
            if pat is None or pat.search(hay):
                matched_items.append(it)
                if in_7d:
                    recent_7d += 1
        core_first = sorted(
            matched_items,
            key=lambda x: (0 if x.get("relevance") == "core" else 1),
        )
        ch_copy["live_signal_count"] = len(matched_items)
        ch_copy["recent_signal_count_7d"] = recent_7d
        ch_copy["recent_signals"] = [_mini_signal_ref(it) for it in core_first[:4]]
        enriched_chains.append(ch_copy)

    # 2. Enrich every `cross_matrix` track with `recent_signal_count_7d` & `latest_signals` (up to 3)
    enriched_matrix: list[dict[str, Any]] = []
    for row in doc.get("cross_matrix") or []:
        row_copy = dict(row)
        dcode = _normalize_diagnosis_code(
            str(row_copy.get("diagnosis_code") or ""),
            str(row_copy.get("diagnosis") or ""),
        )
        row_copy["diagnosis_code"] = dcode
        row_copy["diagnosis"] = DIAGNOSIS_LABELS[dcode]

        pat = _build_track_pattern(str(row_copy.get("id") or ""), str(row_copy.get("track_name") or ""))
        track_matches: list[dict[str, Any]] = []
        cnt_7d = 0
        for it, hay, in_7d in item_haystacks:
            if classify_item_tab_bucket(it) == "video":
                continue
            if pat.search(hay):
                track_matches.append(it)
                if in_7d:
                    cnt_7d += 1
        row_copy["recent_signal_count_7d"] = cnt_7d
        row_copy["total_signal_count"] = len(track_matches)
        row_copy["latest_signals"] = [_mini_signal_ref(it) for it in track_matches[:3]]
        enriched_matrix.append(row_copy)

    # 3. Enrich policy_via_standards with matched live policy/committee/standard items
    enriched_policy: list[dict[str, Any]] = []
    for pol in doc.get("policy_via_standards") or []:
        pol_copy = dict(pol)
        codes = [str(c).strip() for c in (pol_copy.get("linked_standard_codes") or []) if str(c).strip()]
        matched_pol: list[dict[str, str]] = []
        seen_ids: set[str] = set()
        if codes:
            for it, hay, _ in item_haystacks:
                hay_low = hay.lower()
                if any(code.lower() in hay_low for code in codes):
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

    # 4. Enrich market_ledgers: every OEM shipment gets `recent_signals` (up to 2) + `live_deals_stream` (top 12)
    ledgers = dict(doc.get("market_ledgers") or {})
    enriched_shipments: list[dict[str, Any]] = []
    for s in ledgers.get("shipments") or []:
        s_copy = dict(s)
        aliases = _extract_oem_aliases(
            str(s_copy.get("company") or ""),
            str(s_copy.get("flagship_product") or ""),
        )
        oem_hits: list[dict[str, str]] = []
        if aliases:
            for it, hay, _ in item_haystacks:
                hay_low = hay.lower()
                if any(al in hay_low for al in aliases):
                    oem_hits.append(_mini_signal_ref(it))
                    if len(oem_hits) >= 2:
                        break
        s_copy["recent_signals"] = oem_hits
        enriched_shipments.append(s_copy)
    ledgers["shipments"] = enriched_shipments

    funding_block = dict(ledgers.get("funding") or {"rotation_summary": [], "deals": []})
    live_funding: list[dict[str, str]] = []
    live_deals_stream: list[dict[str, str]] = []
    for it, hay, _ in item_haystacks:
        if classify_item_tab_bucket(it) == "video":
            continue
        it_tracks = it.get("tracks") or [it.get("track")]
        if "industry" not in it_tracks and str(it.get("track") or "") != "industry":
            continue
        if _FUNDING_SIGNAL_RE.search(hay) and len(live_funding) < 8:
            live_funding.append(_mini_signal_ref(it))
        if _DEALS_AND_ORDERS_STREAM_RE.search(hay) and len(live_deals_stream) < 12:
            live_deals_stream.append(_mini_signal_ref(it))

    funding_block["live_funding_signals"] = live_funding
    ledgers["funding"] = funding_block
    ledgers["live_deals_stream"] = live_deals_stream

    live_agi_tech = [
        _mini_signal_ref(it)
        for it, _, _ in item_haystacks
        if classify_item_tab_bucket(it) != "video"
        and it.get("relevance") == "core"
        and str(it.get("track") or "") == "tech"
    ][:6]
    ledgers["live_tech_signals"] = live_agi_tech

    # 5. Build per-tab dynamic SQLite rollups (`tab_rollups`) for every major tab
    fw_7d = 0
    mkt_7d = 0
    std_7d = 0
    vid_7d = 0
    open_dl_cnt = 0
    fw_latest: list[dict[str, str]] = []
    std_latest: list[dict[str, str]] = []
    vid_latest: list[dict[str, str]] = []
    vid_total = 0

    for it, hay, in_7d in item_haystacks:
        bucket = classify_item_tab_bucket(it)
        if bucket == "video":
            vid_total += 1
            if in_7d:
                vid_7d += 1
            if len(vid_latest) < 4:
                vid_latest.append(_mini_signal_ref(it))
        elif bucket == "policy_standard":
            if in_7d:
                std_7d += 1
            if len(std_latest) < 4:
                std_latest.append(_mini_signal_ref(it))
            dm = _DEADLINE_RE.search(str(it.get("summary") or ""))
            if dm and dm.group(1) >= ts[:10]:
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

    tab_rollups: dict[str, dict[str, Any]] = {
        "framework": {
            "synced_at": ts,
            "new_7d": fw_7d,
            "summary": f"近 7 天新增 {fw_7d} 条技术与产业动态，已关联至 {len(enriched_matrix)} 个细分方向。",
            "latest_items": fw_latest[:4],
        },
        "market": {
            "synced_at": ts,
            "new_7d": mkt_7d,
            "summary": f"近 7 天新增 {mkt_7d} 条出货、产线与投融资动态，覆盖 {len(enriched_shipments)} 家整机厂商。",
            "latest_items": live_deals_stream[:4],
        },
        "standards": {
            "synced_at": ts,
            "new_7d": std_7d,
            "open_deadlines_count": open_dl_cnt,
            "summary": f"近 7 天新增 {std_7d} 条政策、标委会与标准进展，当前 {open_dl_cnt} 项正在公开征求意见或公示。",
            "latest_items": std_latest[:4],
        },
        "videos": {
            "synced_at": ts,
            "new_7d": vid_7d,
            "total_videos": vid_total,
            "summary": f"近 7 天新增 {vid_7d} 条一手研发访谈与真机实测视频（累计收录 {vid_total} 条）。",
            "latest_items": vid_latest[:4],
        },
    }

    diag_counts = {k: 0 for k in VALID_DIAGNOSIS_CODES}
    for row in enriched_matrix:
        dc = str(row.get("diagnosis_code") or "")
        if dc in diag_counts:
            diag_counts[dc] += 1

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

    return {
        "version": int(doc.get("version") or 1),
        "generated_at": ts,
        "updated_at": str(doc.get("updated_at") or ts[:10]),
        "thesis_statement": str(doc.get("thesis_statement") or ""),
        "summary": summary,
        "tab_rollups": tab_rollups,
        "chains": enriched_chains,
        "cross_matrix": enriched_matrix,
        "case_decodings": list(doc.get("case_decodings") or []),
        "market_ledgers": ledgers,
        "policy_via_standards": enriched_policy,
    }


# ---------------------------------------------------------------------------
# Structured Query Helpers (shared by MCP Server, CLI, and Local HTTP API v1)
# ---------------------------------------------------------------------------


def query_framework_matrix(
    payload: dict[str, Any],
    *,
    diagnosis: str = "",
    chain: str = "",
    q: str = "",
) -> dict[str, Any]:
    """Filter the 4-line industry judgment matrix, chains, cases, and policy interpretations."""
    diag_raw = str(diagnosis or "").strip()
    chain_raw = str(chain or "").strip()
    q_raw = str(q or "").strip()

    if chain_raw and chain_raw not in VALID_CHAIN_IDS:
        raise ValueError(f"Invalid chain '{chain_raw}'. Expected one of {list(VALID_CHAIN_IDS)}")

    diag_low = diag_raw.lower()
    diag_norm: str | None = None
    if diag_raw and diag_low != "all" and diag_raw != "全部":
        if diag_low in VALID_DIAGNOSIS_CODES:
            diag_norm = diag_low
        else:
            diag_norm = _normalize_diagnosis_code("", diag_raw)

    tokens = [tok.lower() for tok in q_raw.split() if tok.strip()]

    chains = [
        c
        for c in (payload.get("chains") or [])
        if not chain_raw or str(c.get("id") or "") == chain_raw
    ]

    cross_matrix: list[dict[str, Any]] = []
    for row in payload.get("cross_matrix") or []:
        if diag_norm is not None:
            r_code = str(row.get("diagnosis_code") or "").lower()
            r_lbl = str(row.get("diagnosis") or "").lower()
            if diag_norm != r_code and diag_low not in r_lbl:
                continue
        if tokens:
            hay = json.dumps(row, ensure_ascii=False).lower()
            if not all(tok in hay for tok in tokens):
                continue
        cross_matrix.append(row)

    cases: list[dict[str, Any]] = []
    for c in payload.get("case_decodings") or []:
        if chain_raw and str(c.get("primary_chain") or "") != chain_raw:
            continue
        if tokens:
            hay = json.dumps(c, ensure_ascii=False).lower()
            if not all(tok in hay for tok in tokens):
                continue
        cases.append(c)

    policies: list[dict[str, Any]] = []
    for p in payload.get("policy_via_standards") or []:
        if chain_raw and chain_raw != "standard_to_policy":
            continue
        if tokens:
            hay = json.dumps(p, ensure_ascii=False).lower()
            if not all(tok in hay for tok in tokens):
                continue
        policies.append(p)

    return {
        "ok": True,
        "version": int(payload.get("version") or 1),
        "generated_at": str(payload.get("generated_at") or ""),
        "updated_at": str(payload.get("updated_at") or ""),
        "thesis_statement": str(payload.get("thesis_statement") or ""),
        "query": {"diagnosis": diag_raw, "chain": chain_raw, "q": q_raw},
        "summary": payload.get("summary") or {},
        "tab_rollups": payload.get("tab_rollups") or {},
        "count": len(cross_matrix),
        "chains": chains,
        "cross_matrix": cross_matrix,
        "case_decodings": cases,
        "policy_via_standards": policies,
    }


def query_market_ledgers(
    payload: dict[str, Any],
    *,
    section: str = "all",
    q: str = "",
) -> dict[str, Any]:
    """Filter verified shipment ledger, funding deals/live stream, and AI model milestones."""
    sec_raw = str(section or "all").strip().lower() or "all"
    if sec_raw == "agi_spillover":
        sec_norm = "agi"
    else:
        sec_norm = sec_raw
    if sec_norm not in ("all", "shipments", "funding", "agi"):
        raise ValueError(
            f"Invalid section '{section}'. Expected one of ['all', 'shipments', 'funding', 'agi']"
        )

    q_raw = str(q or "").strip()
    tokens = [tok.lower() for tok in q_raw.split() if tok.strip()]

    def _matches(entry: Any) -> bool:
        if not tokens:
            return True
        hay = json.dumps(entry, ensure_ascii=False).lower()
        return all(tok in hay for tok in tokens)

    ledgers = payload.get("market_ledgers") or {}
    raw_shipments = list(ledgers.get("shipments") or [])
    raw_funding = ledgers.get("funding") if isinstance(ledgers.get("funding"), dict) else {}
    raw_rot = list(raw_funding.get("rotation_summary") or [])
    raw_deals = list(raw_funding.get("deals") or [])
    raw_live_fund = list(raw_funding.get("live_funding_signals") or [])
    raw_live_stream = list(ledgers.get("live_deals_stream") or [])
    raw_agi = list(ledgers.get("agi_spillover") or [])
    raw_live_tech = list(ledgers.get("live_tech_signals") or [])

    shipments = [s for s in raw_shipments if _matches(s)] if sec_norm in ("all", "shipments") else []
    rot = [r for r in raw_rot if _matches(r)] if sec_norm in ("all", "funding") else []
    deals = [d for d in raw_deals if _matches(d)] if sec_norm in ("all", "funding") else []
    live_fund = [f for f in raw_live_fund if _matches(f)] if sec_norm in ("all", "funding") else []
    live_stream = [d for d in raw_live_stream if _matches(d)] if sec_norm in ("all", "funding", "shipments") else []
    agi = [a for a in raw_agi if _matches(a)] if sec_norm in ("all", "agi") else []
    live_tech = [t for t in raw_live_tech if _matches(t)] if sec_norm in ("all", "agi") else []

    return {
        "ok": True,
        "generated_at": str(payload.get("generated_at") or ""),
        "updated_at": str(payload.get("updated_at") or ""),
        "section": sec_norm,
        "query": {"section": sec_norm, "q": q_raw},
        "tab_rollup": (payload.get("tab_rollups") or {}).get("market") or {},
        "counts": {
            "shipments": len(shipments),
            "funding_layers": len(rot),
            "funding_deals": len(deals),
            "live_deals_stream": len(live_stream),
            "agi_spillover": len(agi),
        },
        "shipments": shipments,
        "funding": {
            "rotation_summary": rot,
            "deals": deals,
            "live_funding_signals": live_fund,
        },
        "live_deals_stream": live_stream,
        "agi_spillover": agi,
        "live_tech_signals": live_tech,
    }


def format_framework_markdown(
    payload: dict[str, Any],
    *,
    section: str = "overview",
    diagnosis: str = "",
    chain: str = "",
    q: str = "",
) -> str:
    """Render a clean plain-Chinese Markdown report for `tracker.py framework`."""
    sec = str(section or "overview").strip().lower()
    fw = query_framework_matrix(payload, diagnosis=diagnosis, chain=chain, q=q)
    mkt = query_market_ledgers(
        payload,
        section=sec if sec in ("shipments", "funding", "agi") else "all",
        q=q,
    )

    lines: list[str] = [
        "# 具身智能行业判断与出货融资核实台账",
        "",
        f"> **核心判断**：{payload.get('thesis_statement') or ''}",
        "",
        f"- **更新日期**：{payload.get('updated_at') or ''} | **分析维度**：{len(fw['chains'])} 条 | "
        f"**细分方向评估**：{len(fw['cross_matrix'])} 项 | **出货核实台账**：{len(mkt['shipments'])} 家 | "
        f"**重点融资记录**：{len(mkt['funding']['deals'])} 笔 | **AI 与大模型节点**：{len(mkt['agi_spillover'])} 项 | "
        f"**政策与标准解读**：{len(fw['policy_via_standards'])} 项",
        "",
    ]

    if sec in ("overview", "chains") and fw["chains"]:
        lines.extend(["## 一、四个核心判断维度", ""])
        for ch in fw["chains"]:
            lines.extend(
                [
                    f"### {ch.get('order')}. {ch.get('kicker')} — {ch.get('title')}",
                    f"- **常见现象**：{ch.get('phenomenon')}",
                    f"- **判断标准**：**{ch.get('essence_rule')}**",
                    f"- **核验问题**：{' / '.join(ch.get('falsification_questions') or [])}",
                    "",
                ]
            )

    if sec in ("overview", "matrix") and fw["cross_matrix"]:
        lines.extend(
            [
                "## 二、细分方向落地进度评估表",
                "",
                "| 细分方向 | 当前状态 | AI 与大模型 | 技术与量产 | 出货与融资 | 政策与标准 | 结论与建议 |",
                "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for row in fw["cross_matrix"]:
            verdict = f"{row.get('essence_verdict', '')}（建议：{row.get('action_implication', '')}）".replace("|", "｜")
            lines.append(
                f"| **{row.get('track_name')}** | **{row.get('diagnosis')}** | "
                f"{row['agi_signal'].get('level', '')} | {row['tech_industry_signal'].get('level', '')} | "
                f"{row['market_signal'].get('level', '')} | {row['policy_standard_signal'].get('level', '')} | {verdict} |"
            )
        lines.append("")

    if sec in ("overview", "cases") and fw["case_decodings"]:
        lines.extend(["## 三、典型现象与产业原因拆解", ""])
        for c in fw["case_decodings"]:
            lines.extend(
                [
                    f"- **{c.get('title')}**（维度：`{c.get('primary_chain')}`）",
                    f"  - 现象：{c.get('surface_phenomenon')}",
                    f"  - 原因分析：{c.get('structural_breakdown')}",
                    f"  - 结论：**{c.get('essence_takeaway')}**",
                ]
            )
        lines.append("")

    if sec in ("overview", "shipments") and mkt["shipments"]:
        lines.extend(
            [
                "## 四、全球与中国整机厂商出货核实台账（宣传口径 vs 已核实交付）",
                "",
                "| 企业 | 区域 | 代表产品/构型 | 企业公开宣传口径 | 已核实交付与在岗规模 | 商业阶段与回本周期 | 证据等级 |",
                "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for s in mkt["shipments"]:
            prod = f"{s.get('flagship_product')}（{s.get('morphology')}）".replace("|", "｜")
            stage_econ = f"{s.get('commercial_stage')}｜{s.get('unit_economics')}".replace("|", "｜")
            lines.append(
                f"| **{s.get('company')}** | {s.get('region')} | {prod} | "
                f"{str(s.get('claimed_narrative') or '').replace('|', '｜')} | "
                f"**{str(s.get('verified_delivery') or '').replace('|', '｜')}** | "
                f"{stage_econ} | {str(s.get('evidence_tier') or '').replace('|', '｜')} |"
            )
        lines.append("")

    if sec in ("overview", "funding") and (mkt["funding"]["rotation_summary"] or mkt["funding"]["deals"]):
        lines.extend(["## 五、一二级市场资金流向与重点融资记录", ""])
        if mkt["funding"]["rotation_summary"]:
            lines.extend(
                [
                    "| 产业链环节 | 资金趋势 | 规模特征 | 投资原因 |",
                    "| :--- | :--- | :--- | :--- |",
                ]
            )
            for r in mkt["funding"]["rotation_summary"]:
                lines.append(
                    f"| **{r.get('layer')}** | {r.get('trend')} | {r.get('share_hint')} | {str(r.get('essence') or '').replace('|', '｜')} |"
                )
            lines.append("")
        if mkt["funding"]["deals"]:
            lines.extend(
                [
                    "| 企业 | 环节 | 轮次与金额 | 估值/规模 | 主要投资方 | 时间 | 备注 |",
                    "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
                ]
            )
            for d in mkt["funding"]["deals"]:
                lines.append(
                    f"| **{d.get('entity')}** | {d.get('layer')} | {str(d.get('round_and_amount') or '').replace('|', '｜')} | "
                    f"{str(d.get('valuation_or_scale') or '').replace('|', '｜')} | "
                    f"{str(d.get('key_backers') or '').replace('|', '｜')} | {d.get('date')} | "
                    f"{str(d.get('essence_note') or '').replace('|', '｜')} |"
                )
            lines.append("")

    if sec in ("overview", "agi") and mkt["agi_spillover"]:
        lines.extend(
            [
                "## 六、AI 与大模型关键进展及物理能力边界",
                "",
                "| 重要进展 | 机构 | 日期 | 解决的问题 | 可直接替代的旧方案 | 仍需真机攻关的硬门槛 |",
                "| :--- | :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for a in mkt["agi_spillover"]:
            lines.append(
                f"| **{str(a.get('milestone') or '').replace('|', '｜')}** | {a.get('org')} | {a.get('date')} | "
                f"{str(a.get('capability_leap') or '').replace('|', '｜')} | "
                f"{str(a.get('absorbed_stack') or '').replace('|', '｜')} | "
                f"**{str(a.get('remaining_moat') or '').replace('|', '｜')}** |"
            )
        lines.append("")

    if sec in ("overview", "policy") and fw["policy_via_standards"]:
        lines.extend(
            [
                "## 七、政策与标准：从起草单位与强制安全标准看准入要求",
                "",
                "| 政策方向 | 相关标准进展 | 政策实际目标 | 受益企业与准入门槛 |",
                "| :--- | :--- | :--- | :--- |",
            ]
        )
        for p in fw["policy_via_standards"]:
            lines.append(
                f"| **{p.get('policy_intent_title')}** | {str(p.get('surface_standard_signal') or '').replace('|', '｜')} | "
                f"{str(p.get('underlying_policy_goal') or '').replace('|', '｜')} | "
                f"{str(p.get('beneficiaries_and_barriers') or '').replace('|', '｜')} |"
            )
        lines.append("")

    return "\n".join(lines).strip() + "\n"

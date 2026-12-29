"""2026 Nine-Ministry Humanoid & Embodied AI Standard Taxonomy, Compliance Engine & Pro Key Helpers.

Pure Python 3 standard library implementation aligned with:
  《国家人形机器人产业标准体系建设指南（2026版）》（工信部联科〔2026〕285号）
  6 Core Pillars (A..F) and all 50 Subcategories (AA..FH).
"""

from __future__ import annotations

import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from .models import now_iso

GUIDELINE_REF = "工信部联科〔2026〕285号《国家人形机器人产业标准体系建设指南（2026版）》"

_DEADLINE_RE = re.compile(r"截止\s*(\d{4}-\d{2}-\d{2})")
_MANDATORY_CODE_RE = re.compile(r"(?:^GB\s+\d|20\d{6}-Q-\d{3}|GQTAQZQ\d+)", re.IGNORECASE)
_MANDATORY_TEXT_RE = re.compile(r"强制性(?:国家标准|国标|标准)")

# ---------------------------------------------------------------------------
# 1. Official 6 Pillars & 50 Subcategories (工信部联科〔2026〕285号)
# ---------------------------------------------------------------------------

PILLAR_DEFS: tuple[dict[str, str], ...] = (
    {
        "code": "A",
        "name": "基础共性",
        "desc": "解决行业共同语言、统一分类分级口径、数字身份、中试验证、测试评估与可靠性可持续标尺问题。",
    },
    {
        "code": "B",
        "name": "类脑与智算",
        "desc": "统筹人形机器人大小脑与智算领域，规范智能计算、多模态数据、基础模型、世界模型与群体智能技术要求。",
    },
    {
        "code": "C",
        "name": "肢体与部组件",
        "desc": "覆盖类人肢体、异构肢体及感知、执行器、致动、通信、芯片、能源、连接等核心模组模块化与通用化要求。",
    },
    {
        "code": "D",
        "name": "整机与系统",
        "desc": "规范通专整机机械与性能指标、接口与中间件、操作系统、设计仿真平台、互联互通及人机环交互要求。",
    },
    {
        "code": "E",
        "name": "应用",
        "desc": "规定工业制造、民生服务与特种作业等重点行业和典型场景下人形机器人开发、运行、协同与维护技术要求。",
    },
    {
        "code": "F",
        "name": "安全伦理",
        "desc": "贯穿人形机器人全生命周期安全底线，涵盖物理本体熔断安全、网络数据安全、模型算法迭代审计、行为应用安全与伦理治理。",
    },
)

SUBCATEGORY_DEFS: tuple[dict[str, str], ...] = (
    # (一) A 基础共性 (9)
    {"code": "AA", "pillar": "A", "name": "术语与定义", "desc": "规范人形机器人领域词汇、核心概念、技术要素与应用场景定义。"},
    {"code": "AB", "pillar": "A", "name": "分类分级", "desc": "规范物理形态分类、智能化程度分级与软硬件平台分类方法体系。"},
    {"code": "AC", "pillar": "A", "name": "数字身份", "desc": "规范数字身份定义、身份载体、可信核验及全生命周期赋码溯源要求。"},
    {"code": "AD", "pillar": "A", "name": "中试与概念验证", "desc": "规范工程化验证平台、训练场基础设施、中试流程及质量追溯体系。"},
    {"code": "AE", "pillar": "A", "name": "测试与评估", "desc": "规范物理机能、智能特征及系统协同能力的通用试验方法与评估体系。"},
    {"code": "AF", "pillar": "A", "name": "可靠性与可维修性", "desc": "规范寿命评估、故障恢复、安全失效机制及全生命周期运维管理要求。"},
    {"code": "AG", "pillar": "A", "name": "开源开放", "desc": "规范开放硬件描述、开源软件协议、数据共享机制及兼容性认证体系。"},
    {"code": "AH", "pillar": "A", "name": "可持续", "desc": "规范能耗限值指标、碳排放核算模型、资源回收利用率及报废处置流程。"},
    {"code": "AI", "pillar": "A", "name": "其他基础共性", "desc": "涵盖新型交叉共性技术、前瞻性预研与先导基础标准。"},
    # (二) B 类脑与智算 (11)
    {"code": "BA", "pillar": "B", "name": "智能计算", "desc": "规范芯片训练推理部署生态、算子与通信接口及云边协同推训运行环境。"},
    {"code": "BB", "pillar": "B", "name": "数据", "desc": "规范多模态数据规划、采集、预处理、存储、质量评估与跨模态互操作要求。"},
    {"code": "BC", "pillar": "B", "name": "基础模型", "desc": "规范大语言模型、多模态大模型、视觉-语言-动作（VLA）模型技术体系。"},
    {"code": "BD", "pillar": "B", "name": "世界模型", "desc": "规范真实物理环境理解、场景模拟、状态预测及动态生成技术框架与能力分级。"},
    {"code": "BE", "pillar": "B", "name": "智能中间层", "desc": "规范模型预测输出、执行模组与交互系统间的标准化链接与动作映射。"},
    {"code": "BF", "pillar": "B", "name": "开发平台", "desc": "规范智能系统开发平台架构设计、核心功能模块、集成开发环境及模型管理平台。"},
    {"code": "BG", "pillar": "B", "name": "垂类模型", "desc": "规范面向特定工序与垂直场景的专用模型架构、多模态交互及场景适配要求。"},
    {"code": "BH", "pillar": "B", "name": "通用模型", "desc": "规范通用模型预训练、跨任务泛化、端云部署及成熟度评测方法。"},
    {"code": "BI", "pillar": "B", "name": "类脑应用", "desc": "规范神经形态与类脑智能系统面向机器人终端场景的应用技术要求。"},
    {"code": "BJ", "pillar": "B", "name": "群体智能", "desc": "规范多机协同感知、跨机通信协议、任务分配与云边端分布式决策机制。"},
    {"code": "BK", "pillar": "B", "name": "其他类脑智算", "desc": "涵盖新兴交叉智能技术、配套支撑与暂未独立成类的智算标准。"},
    # (三) C 肢体与部组件 (10)
    {"code": "CA", "pillar": "C", "name": "类人肢体", "desc": "规范高仿人类形态或功能的机械臂、躯干与双足下肢结构设计、性能与轻量化要求。"},
    {"code": "CB", "pillar": "C", "name": "异构肢体", "desc": "规范轮式升降、复合底盘与非对称多臂等拓展作业边界的异构肢体设计与接口要求。"},
    {"code": "CC", "pillar": "C", "name": "感知模组", "desc": "规范激光雷达、三维视觉、六维力传感器、触觉与电子皮肤等感知精度与可靠性要求。"},
    {"code": "CD", "pillar": "C", "name": "执行器模组", "desc": "规范多指灵巧手、平行/磁力夹爪、吸附型等末端执行单元性能参数与接口测试方法。"},
    {"code": "CE", "pillar": "C", "name": "致动模组", "desc": "规范电驱动旋转/直线一体化关节、液压气动致动器、减速器与腱绳传动动力机构要求。"},
    {"code": "CF", "pillar": "C", "name": "通信模组", "desc": "规范机内高速总线、无线电发射与移动网络通信单元带宽、时延及协议测试方法。"},
    {"code": "CG", "pillar": "C", "name": "芯片模组", "desc": "规范主控与端侧算力控制集成电路单元接口协议、算力能效指标与集成测试要求。"},
    {"code": "CH", "pillar": "C", "name": "能源模组", "desc": "规范高倍率动力电池组、功率密度、热管理、补能接口及电池与能源管理系统（BMS/EMS）。"},
    {"code": "CI", "pillar": "C", "name": "连接模组", "desc": "规范小型盲插连接器、柔性印制板接口及高动态耐弯折线束组件的互连协议与寿命要求。"},
    {"code": "CJ", "pillar": "C", "name": "其他部组件", "desc": "规范关键结构件、仿生腱绳钨丝等功能材料及新增部组件通用技术要求。"},
    # (四) D 整机与系统 (8)
    {"code": "DA", "pillar": "D", "name": "通专整机", "desc": "规范通用与专用人形机器人整机机械结构、运动机能、作业负载与通用技术条件。"},
    {"code": "DB", "pillar": "D", "name": "接口与中间件", "desc": "规范控制接口、反馈接口、硬件模块化接口框架及模块间实时通信中间件。"},
    {"code": "DC", "pillar": "D", "name": "操作系统", "desc": "规范通用及专用机器人操作系统架构设计、实时资源调度、设备驱动与系统调用。"},
    {"code": "DD", "pillar": "D", "name": "设计与仿真平台", "desc": "规范仿真环境构建、物理引擎接口、数据回放格式、虚实迁移（Sim-to-Real）与在环测试。"},
    {"code": "DE", "pillar": "D", "name": "应用软件与应用商店", "desc": "规范机器人技能应用软件架构、调用API准则、分发格式与应用商店审核机制。"},
    {"code": "DF", "pillar": "D", "name": "互联互通与协同", "desc": "规范单机内部与多设备组网互联互通、跨厂商通信互操作及多组件安全认证机制。"},
    {"code": "DG", "pillar": "D", "name": "人—机—环交互", "desc": "规范人、机器、环境三元空间交互接口、工效学、无障碍力触觉交互与人机协同评价。"},
    {"code": "DH", "pillar": "D", "name": "其他整机系统", "desc": "规范整机工程验收、集群部署运维、数字孪生标定适配等配套系统标准。"},
    # (五) E 应用 (4)
    {"code": "EA", "pillar": "E", "name": "工业领域", "desc": "规范结构化与半结构化工业制造场景下典型作业任务定义、节拍协同效率与应用评价。"},
    {"code": "EB", "pillar": "E", "name": "服务领域", "desc": "规范养老康养、家政分选、商业文旅、卫健教育等高频人机接触场景功能与服务质量评价。"},
    {"code": "EC", "pillar": "E", "name": "特种领域", "desc": "规范危险环境探测、应急侦察、电力矿山与抢险救援等复杂环境下远控与应急处置要求。"},
    {"code": "ED", "pillar": "E", "name": "其他应用", "desc": "规范新兴跨界与定制化人形机器人应用场景的专用部署标准。"},
    # (六) F 安全伦理 (8)
    {"code": "FA", "pillar": "F", "name": "安全伦理总则", "desc": "规范全生命周期安全总体框架、风险分级方法、安全治理准则及通用安全基本要求。"},
    {"code": "FB", "pillar": "F", "name": "物理本体安全", "desc": "规范机械结构可靠性、电气系统安全、急停与物理熔断机制及核心硬件供应链安全可控。"},
    {"code": "FC", "pillar": "F", "name": "网络与数据安全", "desc": "规范无线电与通信协议安全、云端控台防护、语料与个人隐私数据全流程安全保护。"},
    {"code": "FD", "pillar": "F", "name": "模型算法安全", "desc": "规范算法逻辑合规、自主决策可控、对抗鲁棒性、生成内容标识及OTA算法迭代审计。"},
    {"code": "FE", "pillar": "F", "name": "行为安全", "desc": "规范感知规划安全、运动控制力限值、人机接触防撞应急响应及预期功能安全验证。"},
    {"code": "FF", "pillar": "F", "name": "应用安全", "desc": "规范工业、服务、养老、教育等具体场景准入条件、任务边界设定与运行监测事故处置。"},
    {"code": "FG", "pillar": "F", "name": "伦理与社会治理", "desc": "规范技术研发与应用伦理准则、透明度披露、人类福祉影响评估及法律法规遵循要求。"},
    {"code": "FH", "pillar": "F", "name": "其他安全伦理", "desc": "规范跨境合规互认、新型自主智能体跨域治理等前沿安全标准。"},
)

_SUBCAT_BY_CODE: dict[str, dict[str, str]] = {s["code"]: s for s in SUBCATEGORY_DEFS}

# Priority-ordered deterministic regex classification rules (specific -> general)
_CLASSIFICATION_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    # F 安全伦理
    ("FB", re.compile(r"电气安全|机械安全|物理熔断|功能安全|工业机器人安全|可穿戴机器人安全|ISO\s*10218|22440|IEC\s*80601", re.I)),
    ("FC", re.compile(r"信息安全|数据安全|数据处理安全|语料库安全|隐私保护|安全网关|网络安全技术.*语料|SC27|IEEE\s*7005|IEEE\s*7012", re.I)),
    ("FD", re.compile(r"模型.*安全|稳健性测评|生成合成内容|对抗攻击|算法迭代审计|智能体审计|智能体沙箱|智能体系统开发安全|智能体应用安全|空中下载|(?:\bOTA\b)|可信赖", re.I)),
    ("FE", re.compile(r"人机交互安全|预期功能安全|行为安全|ISO/PAS\s*5672|15066|Collaborative\s+applications.*measuring", re.I)),
    ("FF", re.compile(r"养老机器人安全|安全要求.*(?:服务领域|特种应用领域|工业领域)|(?:服务领域|特种应用领域|工业领域).*安全|人工智能应用安全|未成年人应用安全|生命周期风险评价|ISO\s*31101|23482", re.I)),
    ("FG", re.compile(r"伦理|社会治理|Well-Being|IEEE\s*7010|IEEE\s*7014|IEEE\s*7007|Beneficial\s*AI|21221|Transparency|12792|explainability|6254", re.I)),
    ("FA", re.compile(r"安全要求\s*第1部分[:：]通用安全|具身智能安全指南|安全治理框架|安全测评系统集成架构|风险管理", re.I)),
    # C 肢体与部组件
    ("CI", re.compile(r"连接器|线束|线缆|盲插|柔性印制板", re.I)),
    ("CH", re.compile(r"能源管理|电池|电芯|电源|充电|补能|BMS", re.I)),
    ("CD", re.compile(r"灵巧手|灵巧操作|末端执行器|夹爪|夹持执行器|吸附执行器|end\s+effector|ISO\s*11593", re.I)),
    ("CE", re.compile(r"一体化关节|旋转关节|直线关节|关节接口|关节电机驱动器|减速装置|减速器|致动器|伺服|空心杯", re.I)),
    ("CJ", re.compile(r"钨丝|腱绳|轻量化材料|仿生材料|结构件|轴承", re.I)),
    ("CC", re.compile(r"激光雷达|视觉传感器|力矩传感器|力传感器|六维力|触觉传感器|电子皮肤|编码器|三维环境感知|环境感知", re.I)),
    ("CF", re.compile(r"移动互联网网络质量|短距交互通信|无线通信|通信模组|总线协议", re.I)),
    ("CG", re.compile(r"芯片模组|算力芯片|控制芯片|控制器技术规范", re.I)),
    ("CB", re.compile(r"异构肢体|轮式升降双臂|复合移动肢体|四足机器人", re.I)),
    ("CA", re.compile(r"类人肢体|仿生上肢|仿生下肢|双足机构", re.I)),
    # D 整机与系统 (specific OS / store / middleware before general AI)
    ("DC", re.compile(r"操作系统", re.I)),
    ("DE", re.compile(r"应用商店|应用软件分发|终端智能体分发平台", re.I)),
    ("DD", re.compile(r"仿真|在环测试|数字孪生", re.I)),
    ("DF", re.compile(r"互联互通|智能体互联\s*第[145679]部分|互操作|Communications\s+and\s+interoperability|ISO\s*21423", re.I)),
    # B 类脑与智算
    ("BD", re.compile(r"世界模型|World\s*Model|真实环境理解及生成", re.I)),
    ("BB", re.compile(r"数据采集|数据集|数据质量|数据标注|数据交换格式|数据治理|训练数据|数据生成|合成数据", re.I)),
    ("AD", re.compile(r"训练场|中试|概念验证", re.I)),
    ("BA", re.compile(r"云边协同.*推训|异构智算|大模型训练和推理框架|大模型训练平台|大模型推理平台|边缘侧大模型推理|硬件适配接口|计算资源运维|计算平台|采训推系统|智能计算|算子", re.I)),
    ("BC", re.compile(r"多模态理解大模型|具身智能大模型|大语言模型|视觉[-—－]语言[-—－]动作|基础模型", re.I)),
    ("BE", re.compile(r"图形用户界面智能体|智能中间层|精细操作任务统一表示|应用框架及接口|非API系统协同|上下文共享|终端智能体与", re.I)),
    ("BF", re.compile(r"模型管理平台|智能体平台|模型训练平台|开发平台|自主编程系统", re.I)),
    ("BJ", re.compile(r"群体智能|多机协同|多机管理|多智能体协同|云边端协同系统|集群协同", re.I)),
    ("BG", re.compile(r"语音识别模型|工业智能体|工业本体建模|缺陷智能检测|政务大模型|科研文献助手|数据分析智能体|知识计算引擎|虚拟数字人|垂类模型|专用模型", re.I)),
    ("BH", re.compile(r"大模型应用成熟度|模型运营成熟度|生成式人工智能服务能力|代理型人工智能|智能体技术要求|智能体通用要求|智能体基础技术|具身智能系统技术规范|具身智能\s*系统规范|通用大模型|通用模型", re.I)),
    ("BI", re.compile(r"类脑|脉冲神经网络|神经形态", re.I)),
    # A 基础共性
    ("AC", re.compile(r"身份标识码|产品标识码|身份码|身份管理|数字身份|赋码", re.I)),
    ("AB", re.compile(r"分类分级|智能化分级|智能化能力分级|分类方法|分级技术要求|分级评价|产业边界界定|企业认定", re.I)),
    ("AA", re.compile(r"术语和定义|术语|Vocabulary|ISO\s*8373", re.I)),
    ("AF", re.compile(r"寿命测试|寿命评估|平均无故障时间|精度退化|可靠性|可维修性|全生命周期管理", re.I)),
    ("AH", re.compile(r"可持续|碳排放|环境影响评价|绿色回收|能耗限值|Environmental\s+sustainability|20226", re.I)),
    ("AG", re.compile(r"开源|开放硬件|兼容性认证", re.I)),
    ("AE", re.compile(r"评测方法|测试方法|评测规范|评测指南|测评规范|测评指标|评价方法|试验方法|电磁兼容|精度标定|differentiated\s+benchmarking|Testing\s+of\s+AI|42119|Performance\s+criteria|ISO\s*18646|ISO\s*5363|42006", re.I)),
    # D 整机与系统 (general whole-machine & interaction)
    ("DA", re.compile(r"整机通用技术要求|通用技术条件|人形机器人技术要求\s*第[13456]部分|人形机器人\s*整机", re.I)),
    ("DB", re.compile(r"本体通信接口|具身智能云协议|Modularity|模块化|ISO\s*22166|中间件|接口规范", re.I)),
    ("DG", re.compile(r"人-系统交互|人机交互|工效学|人机协同|无障碍|力触觉交互", re.I)),
    # E 应用
    ("EB", re.compile(r"家用|家庭陪伴|服务机器人|养老|康复|外骨骼|医疗|教育|文旅|分选整理|导览|智能体服务应用", re.I)),
    ("EC", re.compile(r"特种|应急|排涝|救援|防爆|化工园区巡检|管道内检测|爬壁|矿山|电力巡检|水下|核电|空间", re.I)),
    ("EA", re.compile(r"工业用人形机器人|工业具身智能|工业机器人|弧焊|焊接|汽车座舱|装配|搬运|分层注水|智能制造", re.I)),
)


def is_tracked_standard(item: dict[str, Any]) -> bool:
    """Return True if an item is a tracked standard record eligible for 50-subcategory mapping."""
    if not isinstance(item, dict):
        return False
    if item.get("media_type") == "video":
        return False
    if str(item.get("track") or "") == "standard":
        return True
    if str(item.get("std_code") or "").strip() or str(item.get("plan_code") or "").strip():
        return True
    if str(item.get("track") or "") == "committee" and _MANDATORY_TEXT_RE.search(str(item.get("title") or "")):
        return True
    return False


def is_mandatory_standard(item: dict[str, Any]) -> bool:
    """Detect mandatory national standards (GB without /T or /Z, -Q- plan codes, or explicit mandatory notices)."""
    code_str = f"{item.get('std_code') or ''} {item.get('plan_code') or ''}".strip()
    if code_str and _MANDATORY_CODE_RE.search(code_str):
        return True
    hay = f"{item.get('title') or ''} {item.get('summary') or ''} {item.get('level') or ''}"
    return bool(_MANDATORY_TEXT_RE.search(hay))


def parse_ref_datetime(ref_date: str | None) -> datetime:
    raw = str(ref_date or "").strip()
    cst = timezone(timedelta(hours=8))
    if re.match(r"^\d{4}-\d{2}-\d{2}", raw):
        try:
            return datetime.strptime(raw[:10], "%Y-%m-%d").replace(tzinfo=cst)
        except ValueError:
            pass
    return datetime.now(cst)


def extract_deadline_info(item: dict[str, Any], ref_dt: datetime) -> tuple[str, int | None]:
    """Extract (YYYY-MM-DD, days_left) if item has an active public-comment/approval deadline."""
    hay = f"{item.get('summary') or ''} {item.get('title') or ''}"
    m = _DEADLINE_RE.search(hay)
    if not m:
        return "", None
    dl_str = m.group(1)
    try:
        dl_dt = datetime.strptime(dl_str, "%Y-%m-%d").replace(tzinfo=ref_dt.tzinfo)
    except ValueError:
        return "", None
    delta_days = (dl_dt.date() - ref_dt.date()).days
    if delta_days < 0:
        return dl_str, None
    return dl_str, delta_days


def classify_standard_subcategory(item: dict[str, Any]) -> str:
    """Deterministically classify a standard record into one of the 50 subcategories (AA..FH)."""
    primary_hay = " ".join(
        str(x or "")
        for x in (
            item.get("std_code"),
            item.get("plan_code"),
            item.get("title"),
        )
    )
    for sub_code, pattern in _CLASSIFICATION_RULES:
        if pattern.search(primary_hay):
            return sub_code
    full_hay = f"{primary_hay} {item.get('summary') or ''}"
    for sub_code, pattern in _CLASSIFICATION_RULES:
        if pattern.search(full_hay):
            return sub_code
    if re.search(r"安全|风险|治理", full_hay):
        return "FH"
    if re.search(r"人工智能|\bAI\b|模型|智能体|算法", primary_hay, re.I):
        return "BK"
    if re.search(r"整机|系统|机器人", primary_hay):
        return "DH"
    return "AI"


# ---------------------------------------------------------------------------
# 2. Compliance Configurator Profiles & Rules
# ---------------------------------------------------------------------------

COMPLIANCE_MORPHOLOGIES: tuple[dict[str, str], ...] = (
    {"id": "biped_humanoid", "label": "双足通用人形整机"},
    {"id": "wheeled_dual_arm", "label": "轮式升降双臂 / 异构肢体"},
    {"id": "dexterous_hand", "label": "灵巧手与专用末端执行器"},
    {"id": "industrial_mobile", "label": "工业移动操作与重载装备"},
    {"id": "service_interactive", "label": "家庭 / 文旅 / 商业交互机器人"},
)

COMPLIANCE_MARKETS: tuple[dict[str, str], ...] = (
    {"id": "cn", "label": "中国大陆准入（国标 / 行标 / 强标）"},
    {"id": "eu", "label": "欧盟出海（EU AI Act / ISO / 机械法规）"},
    {"id": "global", "label": "北美与国际通用（ISO / IEEE / NIST）"},
)

COMPLIANCE_SUBSYSTEMS: tuple[dict[str, str], ...] = (
    {"id": "safety_electrical", "label": "物理熔断、电气与机械安全"},
    {"id": "battery_power", "label": "高倍率动力电芯与运输合规"},
    {"id": "model_ota", "label": "端侧模型、世界模型与算法迭代审计"},
    {"id": "data_training", "label": "训练场构建与多模态数据采集"},
    {"id": "actuators_connectors", "label": "关节模组、腱绳传动与盲插连接器"},
)

_COMPLIANCE_RULE_TEMPLATES: tuple[dict[str, Any], ...] = (
    {
        "rule_id": "R-CN-FB-01",
        "title": "物理熔断急停、电气绝缘与整机机械安全强标红线",
        "severity": "mandatory",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "industrial_mobile", "service_interactive"],
        "markets": ["cn"],
        "subsystems": ["safety_electrical"],
        "pillar_code": "F",
        "action": "在主供电回路与关节驱动母线配置独立于主控软件的硬件级物理熔断与安全扭矩关断（STO）通道，完成《人形机器人 电气安全要求》等强标条款及整机通用/场景安全对标测试。",
        "standard_refs": [
            "《人形机器人 电气安全要求》等9项强制性国家标准计划",
            "20262542-Q-339《工业机器人安全要求 第1部分：整机》",
            "20261658-T-604《人形机器人安全要求 第1部分：通用安全》",
        ],
        "match_regex": r"电气安全要求.*9项强制性|20262542-Q-339|20262543-Q-339|20261658-T-604|20261657-T-604",
    },
    {
        "rule_id": "R-CN-FF-02",
        "title": "高频人机接触场景（家庭/康养/公共服务）行为与防夹安全准入",
        "severity": "mandatory",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "service_interactive"],
        "markets": ["cn"],
        "subsystems": ["safety_electrical"],
        "pillar_code": "F",
        "action": "针对非受控公众与康养环境设定动态速度/接触力上限、倾覆保护与失电制动策略，出厂前通过个人家用、公共服务及养老场景专项试验方法验证。",
        "standard_refs": [
            "20261653-T-604《人形机器人安全要求 第3部分：个人及家用服务领域》",
            "20262891-T-604《人形机器人安全要求 第4部分：公共服务领域》",
            "2026-1901T-SJ《人形机器人 养老机器人安全要求及试验方法》",
        ],
        "match_regex": r"20261653-T-604|20262891-T-604|2026-1901T-SJ|20257054-T-604",
    },
    {
        "rule_id": "R-CN-FD-03",
        "title": "智能体身份赋码、信息安全强标与OTA算法迭代审计留痕",
        "severity": "mandatory",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "dexterous_hand", "industrial_mobile", "service_interactive"],
        "markets": ["cn"],
        "subsystems": ["model_ota"],
        "pillar_code": "F",
        "action": "为每台部署终端写入可信智能体数字身份标识码，建立端侧策略权重OTA签名校验、双沙箱隔离、一键版本回滚及全链路决策日志审计台账。",
        "standard_refs": [
            "2026004466《人工智能 智能体身份标识码》（强制性国标拟立项）",
            "20263116-Q-252《智能体应用安全基本要求》（强制性国标）",
            "《人形机器人 信息安全要求》拟立项强制性国家标准",
            "20265447-T-469《网络安全技术 具身智能安全指南》",
        ],
        "match_regex": r"智能体身份标识码|20263116-Q-252|人形机器人\s*信息安全要求|20265447-T-469",
    },
    {
        "rule_id": "R-CN-BD-04",
        "title": "具身智能分级宣称与工业世界模型能力对标核验",
        "severity": "high",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "industrial_mobile", "service_interactive"],
        "markets": ["cn"],
        "subsystems": ["model_ota"],
        "pillar_code": "B",
        "action": "统一投标文件与产品手册中的智能化等级口径（对齐国标GB/Z 312与行标SJ/T 12355），并在共享端侧GPU上隔离高层策略与50Hz以上实时运控线程，确保控制P99响应不越界。",
        "standard_refs": [
            "GB/Z 312-2026《人工智能 具身智能智能化分级》",
            "SJ/T 12355-2026《人形机器人 智能化能力分级》",
            "2026006743《工业智能模型与系统 世界模型 第3部分：核心能力与分级要求》",
            "20263035-Z-469《人工智能 世界模型评测规范》",
        ],
        "match_regex": r"GB/Z\s*312-2026|SJ/T\s*12355-2026|世界模型\s*第[123]部分|20263035-Z-469|20266037-Z-469",
    },
    {
        "rule_id": "R-CN-BB-05",
        "title": "训练场建设验收与多模态真机数据采集字段对齐",
        "severity": "high",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "dexterous_hand", "industrial_mobile"],
        "markets": ["cn"],
        "subsystems": ["data_training"],
        "pillar_code": "B",
        "action": "遥操作与在岗回流数据包须按66家共研行标统一时间戳同步、关节力矩真值、相机内外参标定与异常接管标签，保障跨训练场数据交易与验收兼容。",
        "standard_refs": [
            "2026-0576T-SJ《人形机器人 数据采集技术要求》",
            "2026-0577T-SJ《人形机器人 数据采集专用整机技术规范》",
            "SJ/T 12353-2026《人形机器人 训练场构建技术规范》",
            "GB/Z 415-2026《人工智能 具身智能训练场技术要求》",
        ],
        "match_regex": r"2026-0576T-SJ|2026-0577T-SJ|SJ/T\s*12353-2026|GB/Z\s*415-2026|20264770-T-469",
    },
    {
        "rule_id": "R-CN-CH-06",
        "title": "高倍率脉冲放电电池组、BMS热失控抑制与整机能源管理",
        "severity": "high",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "industrial_mobile", "service_interactive"],
        "markets": ["cn"],
        "subsystems": ["battery_power"],
        "pillar_code": "C",
        "action": "针对关节瞬态大电流脉冲工况核验电芯温升、热扩散阻断与驻留空载功耗控制，建立BMS充放电保护、换电接口防拉弧及全生命周期容量衰减台账。",
        "standard_refs": [
            "20261642-T-604《人形机器人能源管理系统技术要求》",
            "2026-1297T-SJ《人形机器人 全生命周期管理规范》",
            "GB 38031 / GB 44240 动力与锂离子蓄电池安全强标体系",
        ],
        "match_regex": r"20261642-T-604|2026-1297T-SJ",
    },
    {
        "rule_id": "R-CN-CD-07",
        "title": "一体化关节、灵巧手/夹爪末端接口与小型盲插连接器标准化",
        "severity": "recommended",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "dexterous_hand", "industrial_mobile"],
        "markets": ["cn"],
        "subsystems": ["actuators_connectors"],
        "pillar_code": "C",
        "action": "手腕快换机械法兰、电气供电与高速通信触点对齐HEIS末端接口规范；高动态走线区优先选用RMA/RMC/RMD/RMJ盲插连接器以降低前臂线束疲劳故障率。",
        "standard_refs": [
            "2026-0578T-SJ《人形机器人 整机通用技术要求》",
            "2026-0579T-SJ / 0580T-SJ《末端执行器接口技术规范 第1/2部分》",
            "SJ/T 12356-2026《人形机器人 电驱动一体化关节技术规范》",
            "SJ/T 12357-2026《人形机器人与具身智能 灵巧手技术规范》",
            "《仿生机器人用连接器》第1–7部分行业标准计划",
        ],
        "match_regex": r"2026-0578T-SJ|2026-0579T-SJ|2026-0580T-SJ|SJ/T\s*12356-2026|SJ/T\s*12357-2026|仿生机器人用连接器\s*第1部分|20255586-T-604",
    },
    # EU Market Rules
    {
        "rule_id": "R-EU-FB-01",
        "title": "欧盟机械法规 (EU) 2023/1230 与 ISO 10218:2025 准入CE合规",
        "severity": "mandatory",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "dexterous_hand", "industrial_mobile", "service_interactive"],
        "markets": ["eu"],
        "subsystems": ["safety_electrical"],
        "pillar_code": "F",
        "action": "按2027年1月全面强制适用的欧盟机械法规（取代2006/42/EC）与新版ISO 10218-1/-2:2025编制技术文档（TCF），完成接触力/压强限值测量及自演进控制系统风险评估。",
        "standard_refs": [
            "Regulation (EU) 2023/1230 (EU Machinery Regulation)",
            "ISO 10218-1:2025 / ISO 10218-2:2025 工业机器人与工作站安全",
            "ISO/PAS 5672:2023 协作应用准静态与瞬态力压强测试方法",
        ],
        "match_regex": r"ISO\s*10218-1:2025|ISO\s*10218-2:2025|ISO/PAS\s*5672:2023|ISO\s*31101:2023",
    },
    {
        "rule_id": "R-EU-FD-02",
        "title": "欧盟人工智能法案（EU AI Act）高风险AI安全组件与生成交互红线",
        "severity": "mandatory",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "industrial_mobile", "service_interactive"],
        "markets": ["eu"],
        "subsystems": ["model_ota"],
        "pillar_code": "F",
        "action": "作为机械产品安全组件的端侧AI策略须建立欧盟高风险AI质量管理体系、上市后监测与人工接管机制；导览/家庭多模态交互机器人严格落实Art. 5生成内容禁令与软件SBOM漏洞审计。",
        "standard_refs": [
            "EU AI Act (EU) 2024/1689 Annex I 高风险机械安全组件 & Art. 5 禁令",
            "ISO/IEC TS 42119-3:2026 AI系统验证与确认分析",
            "ISO/IEC 42006:2025 AI管理体系审核认证要求",
        ],
        "match_regex": r"ISO/IEC\s*TS\s*42119-3:2026|ISO/IEC\s*42006:2025|ISO/IEC\s*TS\s*42119-2:2025",
    },
    {
        "rule_id": "R-EU-CH-03",
        "title": "欧盟新电池法规 (EU) 2023/1542 碳足迹核算与 UN 38.3 跨境运输",
        "severity": "mandatory",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "industrial_mobile", "service_interactive"],
        "markets": ["eu"],
        "subsystems": ["battery_power"],
        "pillar_code": "C",
        "action": "出货欧洲的整机大容量锂电池包须取得UN 38.3航空/海运测试报告，并按欧盟电池法规准备电芯碳足迹声明、二维码数字电池护照及可拆卸更换说明。",
        "standard_refs": [
            "UN 38.3 危险货物运输试验和标准手册（锂电池强制测试）",
            "Regulation (EU) 2023/1542 欧盟电池与废电池法规",
            "ISO/IEC TR 20226:2025 AI系统环境可持续性",
        ],
        "match_regex": r"ISO/IEC\s*TR\s*20226:2025|20261642-T-604",
    },
    {
        "rule_id": "R-EU-BB-04",
        "title": "现场视觉/语音采集 GDPR 合规脱敏与 AI 透明度披露",
        "severity": "high",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "industrial_mobile", "service_interactive"],
        "markets": ["eu"],
        "subsystems": ["data_training"],
        "pillar_code": "F",
        "action": "机载相机与麦克风在欧洲工厂或商业场所采集运维回流数据时，须在端侧实时模糊人脸/车牌并阻断未授权个人数据跨境回传，提供符合ISO/IEC 12792的透明度说明。",
        "standard_refs": [
            "EU GDPR (EU) 2016/679 端侧隐私默认保护与跨境传输限制",
            "ISO/IEC 12792:2025 人工智能系统透明度分类与披露",
            "ISO/IEC TS 6254:2025 可解释性目标与方法",
        ],
        "match_regex": r"ISO/IEC\s*12792:2025|ISO/IEC\s*TS\s*6254:2025",
    },
    {
        "rule_id": "R-EU-DB-05",
        "title": "欧洲工业/服务机器人模块化互操作与末端快换标准对标",
        "severity": "recommended",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "dexterous_hand", "industrial_mobile", "service_interactive"],
        "markets": ["eu"],
        "subsystems": ["actuators_connectors"],
        "pillar_code": "D",
        "action": "面向欧洲产线集成商交付时，通信与调度接口对齐ISO 21423互操作协议，软件信息模型与末端快换法兰兼容ISO 22166与ISO 11593。",
        "standard_refs": [
            "ISO 21423:2026 工业移动机器人通信与互操作性",
            "ISO 22166-1 / 22166-201 / 22166-202 服务机器人模块化系列",
            "ISO 11593:2022 工业环境机器人末端执行器自动快换系统",
        ],
        "match_regex": r"ISO\s*21423:2026|ISO\s*22166-202:2025|ISO\s*22166-201:2024|ISO\s*11593:2022",
    },
    # Global / North America Rules
    {
        "rule_id": "R-GLB-FB-01",
        "title": "北美与国际通用机器人机械电气安全（ISO 10218:2025 / ANSI R15.06 / UL 3100）",
        "severity": "mandatory",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "dexterous_hand", "industrial_mobile", "service_interactive"],
        "markets": ["global"],
        "subsystems": ["safety_electrical"],
        "pillar_code": "F",
        "action": "北美工厂与商业部署须满足OSHA认可的NRTL电气安全认证（对标ISO 10218:2025 / ANSI/A3 R15.06及移动自动化设备UL 3100），具备双通道急停回路与失效安全制动。",
        "standard_refs": [
            "ISO 10218-1:2025 / ISO 10218-2:2025 (ANSI/A3 R15.06 同步基线)",
            "ISO/IEC TS 22440 人工智能与功能安全融合",
            "ISO 31101:2023 服务机器人应用安全管理",
        ],
        "match_regex": r"ISO\s*10218-1:2025|ISO\s*10218-2:2025|ISO/IEC\s*TS\s*22440|ISO\s*31101:2023",
    },
    {
        "rule_id": "R-GLB-FD-02",
        "title": "NIST AI 风险管理框架、模型验证确认与 IEEE 自主系统伦理审计",
        "severity": "high",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "industrial_mobile", "service_interactive"],
        "markets": ["global"],
        "subsystems": ["model_ota"],
        "pillar_code": "F",
        "action": "面向跨国企业采购安全审查，建立符合NIST AI RMF与ISO/IEC TS 42119-3的模型边界测试、越权沙箱隔离及异常接管复盘文档。",
        "standard_refs": [
            "NIST AI Risk Management Framework (AI RMF) 更新草案",
            "ISO/IEC TS 42119-3:2026 AI系统验证与确认分析",
            "IEEE 7014 / IEEE 7007 自主系统伦理对齐与本体标准",
        ],
        "match_regex": r"NIST\s*Drafts\s*Updated|ISO/IEC\s*TS\s*42119-3:2026|IEEE\s*7014|IEEE\s*7007",
    },
    {
        "rule_id": "R-GLB-CH-03",
        "title": "跨境海空运 UN 38.3 强制测试与移动机器人动力电池安全认证",
        "severity": "mandatory",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "industrial_mobile", "service_interactive"],
        "markets": ["global"],
        "subsystems": ["battery_power"],
        "pillar_code": "C",
        "action": "样机与量产批次国际物流发运前必须持有UN 38.3测试摘要（Test Summary）与MSDS；北美现场商用部署需配套UL 2271轻型移动动力电池包认证。",
        "standard_refs": [
            "UN 38.3 锂电池跨境航空与海运强制安全试验",
            "UL 2271 轻型电动与移动机器人电池组标准",
            "ISO/IEC TR 20226:2025 能效与环境可持续性",
        ],
        "match_regex": r"ISO/IEC\s*TR\s*20226:2025|20261642-T-604",
    },
    {
        "rule_id": "R-GLB-BB-04",
        "title": "跨国客户现场数据主权隔离与机器可读隐私条款（IEEE 7005 / 7012）",
        "severity": "high",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "dexterous_hand", "industrial_mobile", "service_interactive"],
        "markets": ["global"],
        "subsystems": ["data_training"],
        "pillar_code": "B",
        "action": "为海外B端与C端部署提供本地离线运行开关与数据采集授权分级（对齐IEEE 7005雇主数据治理与IEEE 7012机器可读隐私协议）。",
        "standard_refs": [
            "IEEE 7005 企业与工作场所数据治理标准",
            "IEEE 7012 机器可读个人隐私条款标准",
            "ISO/IEC 12792:2025 人工智能透明度披露",
        ],
        "match_regex": r"IEEE\s*7005|IEEE\s*7012|ISO/IEC\s*12792:2025",
    },
    {
        "rule_id": "R-GLB-DB-05",
        "title": "国际多厂商调度互操作、末端接口与运动机能基准测试",
        "severity": "recommended",
        "morphologies": ["biped_humanoid", "wheeled_dual_arm", "dexterous_hand", "industrial_mobile", "service_interactive"],
        "markets": ["global"],
        "subsystems": ["actuators_connectors"],
        "pillar_code": "D",
        "action": "对接国际工厂FMS系统时采用ISO 21423互操作规范；整机移动定位、操作与能耗性能规格书引用ISO 18646与ISO 11593通用测试基准。",
        "standard_refs": [
            "ISO 21423:2026 工业移动机器人通信与互操作",
            "ISO 18646-2 / 18646-3 / 18646-4 机器人移动与操作性能试验方法",
            "ISO 11593:2022 末端执行器自动更换接口",
        ],
        "match_regex": r"ISO\s*21423:2026|ISO\s*18646-2:2024|ISO\s*18646-4:2021|ISO\s*11593:2022",
    },
)


def _format_sample_standard(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(item.get("id") or item.get("project_key") or ""),
        "code": str(item.get("std_code") or item.get("plan_code") or item.get("level") or "标准"),
        "title": str(item.get("title") or ""),
        "status": str(item.get("status") or ""),
        "org": str(item.get("org") or item.get("source_name") or ""),
        "url": str(item.get("url") or ""),
    }


def _format_matched_standard(item: dict[str, Any], ref_dt: datetime) -> dict[str, Any]:
    dl_str, days_left = extract_deadline_info(item, ref_dt)
    out: dict[str, Any] = {
        "id": str(item.get("id") or item.get("project_key") or ""),
        "code": str(item.get("std_code") or item.get("plan_code") or item.get("level") or "标准"),
        "title": str(item.get("title") or ""),
        "status": str(item.get("status") or ""),
        "deadline": dl_str if days_left is not None else "",
        "days_left": days_left,
        "url": str(item.get("url") or ""),
    }
    return out


def build_taxonomy_payload(
    items: list[dict[str, Any]],
    ref_date: str | None = None,
    *,
    public_safe: bool = True,
) -> dict[str, Any]:
    """Build full 6-Pillar / 50-Subcategory taxonomy & compliance profiles payload (`taxonomy.json`)."""
    ts = str(ref_date or now_iso())
    ref_dt = parse_ref_datetime(ts)

    filtered_all: list[dict[str, Any]] = []
    for raw in items or []:
        if not isinstance(raw, dict):
            continue
        if public_safe:
            fb = raw.get("feedback")
            if isinstance(fb, dict) and fb.get("vote") == "down":
                continue
        filtered_all.append(raw)

    tracked_stds = [it for it in filtered_all if is_tracked_standard(it)]
    subcat_buckets: dict[str, list[dict[str, Any]]] = {s["code"]: [] for s in SUBCATEGORY_DEFS}
    subcat_mandatory: dict[str, int] = {s["code"]: 0 for s in SUBCATEGORY_DEFS}

    total_mandatory = 0
    open_deadlines_count = 0

    for it in tracked_stds:
        sub_code = classify_standard_subcategory(it)
        subcat_buckets[sub_code].append(it)
        if is_mandatory_standard(it):
            subcat_mandatory[sub_code] += 1
            total_mandatory += 1
        _, days_left = extract_deadline_info(it, ref_dt)
        if days_left is not None:
            open_deadlines_count += 1

    pillars_out: list[dict[str, Any]] = []
    covered_subcats = 0
    whitespace_subcats = 0

    for p_def in PILLAR_DEFS:
        p_code = p_def["code"]
        p_subs = [s for s in SUBCATEGORY_DEFS if s["pillar"] == p_code]
        sub_entries: list[dict[str, Any]] = []
        p_std_count = 0
        p_mand_count = 0

        for s_def in p_subs:
            sc = s_def["code"]
            bucket = subcat_buckets[sc]
            # Sort core & coded standards first for crisp sample display
            bucket_sorted = sorted(
                bucket,
                key=lambda x: (
                    0 if is_mandatory_standard(x) else 1,
                    0 if x.get("relevance") == "core" else 1,
                    0 if (x.get("std_code") or x.get("plan_code")) else 1,
                    str(x.get("published_at") or x.get("first_seen") or ""),
                ),
            )
            cnt = len(bucket_sorted)
            mcnt = subcat_mandatory[sc]
            is_ws = cnt == 0
            if is_ws:
                whitespace_subcats += 1
            else:
                covered_subcats += 1
            p_std_count += cnt
            p_mand_count += mcnt

            sub_entry: dict[str, Any] = {
                "code": sc,
                "name": s_def["name"],
                "pillar": p_code,
                "desc": s_def["desc"],
                "count": cnt,
                "mandatory_count": mcnt,
                "is_whitespace": is_ws,
                "sample_standards": [_format_sample_standard(it) for it in bucket_sorted[:6]],
            }
            if not public_safe:
                sub_entry["all_standard_ids"] = [
                    str(it.get("id") or it.get("project_key") or "") for it in bucket_sorted
                ]
            sub_entries.append(sub_entry)

        pillars_out.append(
            {
                "code": p_code,
                "name": p_def["name"],
                "desc": p_def["desc"],
                "standards_count": p_std_count,
                "mandatory_count": p_mand_count,
                "subcategories": sub_entries,
            }
        )

    # Build compliance rules with live matched standards from filtered_all
    rules_out: list[dict[str, Any]] = []
    for tmpl in _COMPLIANCE_RULE_TEMPLATES:
        pat = re.compile(tmpl["match_regex"], re.I)
        matched: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for it in filtered_all:
            if it.get("media_type") == "video":
                continue
            hay = f"{it.get('std_code') or ''} {it.get('plan_code') or ''} {it.get('title') or ''} {it.get('summary') or ''}"
            if pat.search(hay):
                iid = str(it.get("id") or it.get("project_key") or it.get("url") or "")
                if iid and iid in seen_ids:
                    continue
                if iid:
                    seen_ids.add(iid)
                matched.append(_format_matched_standard(it, ref_dt))
                if len(matched) >= 6:
                    break
        rules_out.append(
            {
                "rule_id": tmpl["rule_id"],
                "title": tmpl["title"],
                "severity": tmpl["severity"],
                "morphologies": list(tmpl["morphologies"]),
                "markets": list(tmpl["markets"]),
                "subsystems": list(tmpl["subsystems"]),
                "pillar_code": tmpl["pillar_code"],
                "action": tmpl["action"],
                "standard_refs": list(tmpl["standard_refs"]),
                "matched_standards": matched,
            }
        )

    return {
        "version": 1,
        "generated_at": ts,
        "guideline_ref": GUIDELINE_REF,
        "summary": {
            "total_pillars": len(PILLAR_DEFS),
            "total_subcategories": len(SUBCATEGORY_DEFS),
            "covered_subcategories": covered_subcats,
            "whitespace_subcategories": whitespace_subcats,
            "mapped_standards_count": len(tracked_stds),
            "mandatory_count": total_mandatory,
            "open_deadlines_count": open_deadlines_count,
        },
        "pillars": pillars_out,
        "compliance_profiles": {
            "morphologies": [dict(m) for m in COMPLIANCE_MORPHOLOGIES],
            "markets": [dict(m) for m in COMPLIANCE_MARKETS],
            "subsystems": [dict(s) for s in COMPLIANCE_SUBSYSTEMS],
            "rules": rules_out,
        },
    }


_SEVERITY_ORDER: dict[str, int] = {"mandatory": 0, "high": 1, "recommended": 2}
_SEVERITY_LABELS: dict[str, str] = {
    "mandatory": "强制红线",
    "high": "高优准入",
    "recommended": "推荐对标",
}


def evaluate_compliance(
    taxonomy_payload: dict[str, Any],
    morphology: str = "biped_humanoid",
    market: str = "cn",
    subsystems: list[str] | tuple[str, ...] | str | None = None,
) -> dict[str, Any]:
    """Evaluate product compliance checklist & export clean Chinese Markdown audit brief."""
    profiles = (taxonomy_payload or {}).get("compliance_profiles") or {}
    morph_list = profiles.get("morphologies") or list(COMPLIANCE_MORPHOLOGIES)
    market_list = profiles.get("markets") or list(COMPLIANCE_MARKETS)
    sub_list = profiles.get("subsystems") or list(COMPLIANCE_SUBSYSTEMS)
    rules = profiles.get("rules") or []

    morph_map = {str(m["id"]): str(m["label"]) for m in morph_list if isinstance(m, dict) and m.get("id")}
    market_map = {str(m["id"]): str(m["label"]) for m in market_list if isinstance(m, dict) and m.get("id")}
    sub_map = {str(s["id"]): str(s["label"]) for s in sub_list if isinstance(s, dict) and s.get("id")}

    morph_id = str(morphology or "biped_humanoid").strip() or "biped_humanoid"
    if morph_id not in morph_map:
        morph_id = "biped_humanoid"
    market_id = str(market or "cn").strip().lower() or "cn"
    if market_id not in market_map:
        market_id = "cn"

    norm_subs: list[str] = []
    if isinstance(subsystems, str):
        raw_parts = [p.strip() for p in subsystems.split(",") if p.strip()]
    elif isinstance(subsystems, (list, tuple, set)):
        raw_parts = [str(p).strip() for p in subsystems if str(p).strip()]
    else:
        raw_parts = []
    for p in raw_parts:
        if p in sub_map and p not in norm_subs:
            norm_subs.append(p)

    matched_rules: list[dict[str, Any]] = []
    for r in rules:
        if not isinstance(r, dict):
            continue
        r_morphs = r.get("morphologies") or []
        r_markets = r.get("markets") or []
        r_subs = r.get("subsystems") or []
        if r_morphs and morph_id not in r_morphs:
            continue
        if r_markets and market_id not in r_markets:
            continue
        if norm_subs and r_subs and not any(s in r_subs for s in norm_subs):
            continue
        matched_rules.append(r)

    matched_rules.sort(
        key=lambda r: (_SEVERITY_ORDER.get(str(r.get("severity") or ""), 9), str(r.get("rule_id") or ""))
    )

    mandatory_count = sum(1 for r in matched_rules if r.get("severity") == "mandatory")

    urgent_deadlines: list[dict[str, Any]] = []
    seen_dl: set[str] = set()
    for r in matched_rules:
        for ms in r.get("matched_standards") or []:
            if not isinstance(ms, dict):
                continue
            dl = str(ms.get("deadline") or "").strip()
            days_left = ms.get("days_left")
            if dl and isinstance(days_left, int) and days_left >= 0:
                key = str(ms.get("id") or ms.get("title") or dl)
                if key not in seen_dl:
                    seen_dl.add(key)
                    urgent_deadlines.append(
                        {
                            "id": ms.get("id") or "",
                            "code": ms.get("code") or "标准",
                            "title": ms.get("title") or "",
                            "status": ms.get("status") or "",
                            "deadline": dl,
                            "days_left": days_left,
                            "url": ms.get("url") or "",
                            "rule_id": r.get("rule_id") or "",
                        }
                    )
    urgent_deadlines.sort(key=lambda x: (x["days_left"], x["deadline"]))

    sub_labels = [sub_map[s] for s in norm_subs] if norm_subs else ["全部核心子系统（默认全检）"]
    gen_date = str((taxonomy_payload or {}).get("generated_at") or now_iso())[:10]

    md_lines: list[str] = [
        "# 具身智能产品合规与标准对标底稿",
        "",
        f"- **基准依据**：{(taxonomy_payload or {}).get('guideline_ref') or GUIDELINE_REF}",
        f"- **生成日期**：{gen_date}",
        f"- **本体构型**：{morph_map.get(morph_id, morph_id)}（`{morph_id}`）",
        f"- **目标市场**：{market_map.get(market_id, market_id)}（`{market_id}`）",
        f"- **核查子系统**：{' / '.join(sub_labels)}",
        f"- **核查结论**：命中 **{len(matched_rules)}** 项合规条款（其中强制红线 **{mandatory_count}** 项，近期公示窗口 **{len(urgent_deadlines)}** 项）",
        "",
    ]

    if urgent_deadlines:
        md_lines.extend(
            [
                "## 一、近期标准公示与报批窗口（需优先跟进）",
                "",
                "| 截止日期 | 剩余天数 | 编号/层级 | 当前阶段 | 标准名称 |",
                "| :--- | :---: | :--- | :--- | :--- |",
            ]
        )
        for d in urgent_deadlines:
            title_cell = f"[{d['title']}]({d['url']})" if d.get("url") else d["title"]
            md_lines.append(
                f"| **{d['deadline']}** | 剩 {d['days_left']} 天 | `{d['code']}` | {d['status']} | {title_cell} |"
            )
        md_lines.append("")

    sec_title = "## 二、分项合规动作与标准对标清单" if urgent_deadlines else "## 一、分项合规动作与标准对标清单"
    md_lines.extend(
        [
            sec_title,
            "",
            "| 规则编号 | 等级 | 体系板块 | 合规控制点 | 工程落地动作与依据标准 |",
            "| :--- | :--- | :---: | :--- | :--- |",
        ]
    )
    for r in matched_rules:
        sev_lbl = _SEVERITY_LABELS.get(str(r.get("severity") or ""), "对标")
        sev_cell = f"**{sev_lbl}**" if r.get("severity") == "mandatory" else sev_lbl
        refs_txt = "；".join(str(x) for x in (r.get("standard_refs") or [])[:3])
        action_cell = f"{r.get('action') or ''}（依据：{refs_txt}）".replace("|", "｜")
        md_lines.append(
            f"| `{r.get('rule_id')}` | {sev_cell} | `{r.get('pillar_code')}` | **{r.get('title')}** | {action_cell} |"
        )
    md_lines.append("")

    return {
        "ok": True,
        "query": {
            "morphology": morph_id,
            "morphology_label": morph_map.get(morph_id, morph_id),
            "market": market_id,
            "market_label": market_map.get(market_id, market_id),
            "subsystems": norm_subs,
        },
        "matched_rules": matched_rules,
        "mandatory_count": mandatory_count,
        "urgent_deadlines": urgent_deadlines,
        "markdown": "\n".join(md_lines),
    }


# ---------------------------------------------------------------------------
# 3. Cryptographic Pro Key Helpers
# ---------------------------------------------------------------------------


def hash_pro_key(key: str) -> str:
    """Return lowercase SHA-256 hex digest of a Pro Access Key."""
    cleaned = str(key or "").strip()
    if not cleaned:
        raise ValueError("Pro key must not be empty")
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()


def generate_pro_key(prefix: str = "rbt_live_") -> tuple[str, str]:
    """Generate a cryptographic Pro Access Key `(raw_key, sha256_hash)`."""
    clean_prefix = str(prefix or "rbt_live_").strip()
    raw_key = f"{clean_prefix}{secrets.token_hex(16)}"
    return raw_key, hash_pro_key(raw_key)

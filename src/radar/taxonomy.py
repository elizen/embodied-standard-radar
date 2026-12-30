"""2026 Nine-Ministry Humanoid & Embodied AI Standard Taxonomy, Compliance Engine & Pro Key Helpers."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
import functools, hashlib, re, secrets
from typing import Any
from .models import now_iso

Obj = dict[str, Any]
GUIDELINE_REF = "工信部联科〔2026〕285号《国家人形机器人产业标准体系建设指南（2026版）》"

def _low_rx(rx: str) -> re.Pattern[str]:
    return re.compile(re.sub(r"\\.|[A-Z]+", lambda m: m[0] if m[0].startswith("\\") else m[0].lower(), rx))

def _md_tbl(cols: tuple[str, ...], rows: list[tuple[Any, ...]], align: tuple[str, ...] = ()) -> list[str]:
    esc, seps = (lambda v: " ".join(str("" if v is None else v).replace("|", "｜").splitlines())), (align or tuple(":---" for _ in cols))
    return [f"| {' | '.join(cols)} |", f"| {' | '.join(seps)} |", *[f"| {' | '.join(esc(c) for c in r)} |" for r in rows], ""]

_DEADLINE_RE, _MAND_TEXT_RE = re.compile(r"截止\s*(\d{4}-\d{2}-\d{2})"), re.compile(r"强制性(?:国家标准|国标|标准)")
_MAND_CODE_RE = re.compile(r"(?:^GB\s+\d|20\d{6}-Q-\d{3}|GQTAQZQ\d+)", re.I)
_FB_FH_RE, _FB_BK_RE, _FB_DH_RE = re.compile(r"安全|风险|治理"), _low_rx(r"人工智能|\bAI\b|模型|智能体|算法"), re.compile(r"整机|系统|机器人")

_PILLAR_ROWS = """
A|基础共性|解决行业共同语言、统一分类分级口径、数字身份、中试验证、测试评估与可靠性可持续标尺问题。
B|类脑与智算|统筹人形机器人大小脑与智算领域，规范智能计算、多模态数据、基础模型、世界模型与群体智能技术要求。
C|肢体与部组件|覆盖类人肢体、异构肢体及感知、执行器、致动、通信、芯片、能源、连接等核心模组模块化与通用化要求。
D|整机与系统|规范通专整机机械与性能指标、接口与中间件、操作系统、设计仿真平台、互联互通及人机环交互要求。
E|应用|规定工业制造、民生服务与特种作业等重点行业和典型场景下人形机器人开发、运行、协同与维护技术要求。
F|安全伦理|贯穿人形机器人全生命周期安全底线，涵盖物理本体熔断安全、网络数据安全、模型算法迭代审计、行为应用安全与伦理治理。
"""
PILLAR_DEFS: tuple[dict[str, str], ...] = tuple(
    {"code": c, "name": n, "desc": d} for ln in _PILLAR_ROWS.strip().splitlines() for c, n, d in (ln.split("|"),))

_SUBCAT_ROWS = """
AA|术语与定义|规范人形机器人领域词汇、核心概念、技术要素与应用场景定义。 || AB|分类分级|规范物理形态分类、智能化程度分级与软硬件平台分类方法体系。
AC|数字身份|规范数字身份定义、身份载体、可信核验及全生命周期赋码溯源要求。 || AD|中试与概念验证|规范工程化验证平台、训练场基础设施、中试流程及质量追溯体系。
AE|测试与评估|规范物理机能、智能特征及系统协同能力的通用试验方法与评估体系。 || AF|可靠性与可维修性|规范寿命评估、故障恢复、安全失效机制及全生命周期运维管理要求。
AG|开源开放|规范开放硬件描述、开源软件协议、数据共享机制及兼容性认证体系。 || AH|可持续|规范能耗限值指标、碳排放核算模型、资源回收利用率及报废处置流程。
AI|其他基础共性|涵盖新型交叉共性技术、前瞻性预研与先导基础标准。 || BA|智能计算|规范芯片训练推理部署生态、算子与通信接口及云边协同推训运行环境。
BB|数据|规范多模态数据规划、采集、预处理、存储、质量评估与跨模态互操作要求。 || BC|基础模型|规范大语言模型、多模态大模型、视觉-语言-动作（VLA）模型技术体系。
BD|世界模型|规范真实物理环境理解、场景模拟、状态预测及动态生成技术框架与能力分级。 || BE|智能中间层|规范模型预测输出、执行模组与交互系统间的标准化链接与动作映射。
BF|开发平台|规范智能系统开发平台架构设计、核心功能模块、集成开发环境及模型管理平台。 || BG|垂类模型|规范面向特定工序与垂直场景的专用模型架构、多模态交互及场景适配要求。
BH|通用模型|规范通用模型预训练、跨任务泛化、端云部署及成熟度评测方法。 || BI|类脑应用|规范神经形态与类脑智能系统面向机器人终端场景的应用技术要求。
BJ|群体智能|规范多机协同感知、跨机通信协议、任务分配与云边端分布式决策机制。 || BK|其他类脑智算|涵盖新兴交叉智能技术、配套支撑与暂未独立成类的智算标准。
CA|类人肢体|规范高仿人类形态或功能的机械臂、躯干与双足下肢结构设计、性能与轻量化要求。 || CB|异构肢体|规范轮式升降、复合底盘与非对称多臂等拓展作业边界的异构肢体设计与接口要求。
CC|感知模组|规范激光雷达、三维视觉、六维力传感器、触觉与电子皮肤等感知精度与可靠性要求。 || CD|执行器模组|规范多指灵巧手、平行/磁力夹爪、吸附型等末端执行单元性能参数与接口测试方法。
CE|致动模组|规范电驱动旋转/直线一体化关节、液压气动致动器、减速器与腱绳传动动力机构要求。 || CF|通信模组|规范机内高速总线、无线电发射与移动网络通信单元带宽、时延及协议测试方法。
CG|芯片模组|规范主控与端侧算力控制集成电路单元接口协议、算力能效指标与集成测试要求。 || CH|能源模组|规范高倍率动力电池组、功率密度、热管理、补能接口及电池与能源管理系统（BMS/EMS）。
CI|连接模组|规范小型盲插连接器、柔性印制板接口及高动态耐弯折线束组件的互连协议与寿命要求。 || CJ|其他部组件|规范关键结构件、仿生腱绳钨丝等功能材料及新增部组件通用技术要求。
DA|通专整机|规范通用与专用人形机器人整机机械结构、运动机能、作业负载与通用技术条件。 || DB|接口与中间件|规范控制接口、反馈接口、硬件模块化接口框架及模块间实时通信中间件。
DC|操作系统|规范通用及专用机器人操作系统架构设计、实时资源调度、设备驱动与系统调用。 || DD|设计与仿真平台|规范仿真环境构建、物理引擎接口、数据回放格式、虚实迁移（Sim-to-Real）与在环测试。
DE|应用软件与应用商店|规范机器人技能应用软件架构、调用API准则、分发格式与应用商店审核机制。 || DF|互联互通与协同|规范单机内部与多设备组网互联互通、跨厂商通信互操作及多组件安全认证机制。
DG|人—机—环交互|规范人、机器、环境三元空间交互接口、工效学、无障碍力触觉交互与人机协同评价。 || DH|其他整机系统|规范整机工程验收、集群部署运维、数字孪生标定适配等配套系统标准。
EA|工业领域|规范结构化与半结构化工业制造场景下典型作业任务定义、节拍协同效率与应用评价。 || EB|服务领域|规范养老康养、家政分选、商业文旅、卫健教育等高频人机接触场景功能与服务质量评价。
EC|特种领域|规范危险环境探测、应急侦察、电力矿山与抢险救援等复杂环境下远控与应急处置要求。 || ED|其他应用|规范新兴跨界与定制化人形机器人应用场景的专用部署标准。
FA|安全伦理总则|规范全生命周期安全总体框架、风险分级方法、安全治理准则及通用安全基本要求。 || FB|物理本体安全|规范机械结构可靠性、电气系统安全、急停与物理熔断机制及核心硬件供应链安全可控。
FC|网络与数据安全|规范无线电与通信协议安全、云端控台防护、语料与个人隐私数据全流程安全保护。 || FD|模型算法安全|规范算法逻辑合规、自主决策可控、对抗鲁棒性、生成内容标识及OTA算法迭代审计。
FE|行为安全|规范感知规划安全、运动控制力限值、人机接触防撞应急响应及预期功能安全验证。 || FF|应用安全|规范工业、服务、养老、教育等具体场景准入条件、任务边界设定与运行监测事故处置。
FG|伦理与社会治理|规范技术研发与应用伦理准则、透明度披露、人类福祉影响评估及法律法规遵循要求。 || FH|其他安全伦理|规范跨境合规互认、新型自主智能体跨域治理等前沿安全标准。
"""
SUBCATEGORY_DEFS: tuple[dict[str, str], ...] = tuple(
    {"code": c, "pillar": c[0], "name": n, "desc": d}
    for ln in _SUBCAT_ROWS.strip().splitlines() for cell in ln.split(" || ") for c, n, d in (cell.split("|"),))

_CLASS_ROWS = r"""
FB::电气安全|机械安全|物理熔断|功能安全|工业机器人安全|可穿戴机器人安全|ISO\s*10218|22440|IEC\s*80601
FC::信息安全|数据安全|数据处理安全|语料库安全|隐私保护|安全网关|网络安全技术.*语料|SC27|IEEE\s*7005|IEEE\s*7012
FD::模型.*安全|稳健性测评|生成合成内容|对抗攻击|算法迭代审计|智能体审计|智能体沙箱|智能体系统开发安全|智能体应用安全|空中下载|(?:\bOTA\b)|可信赖
FE::人机交互安全|预期功能安全|行为安全|ISO/PAS\s*5672|15066|Collaborative\s+applications.*measuring
FF::养老机器人安全|安全要求.*(?:服务领域|特种应用领域|工业领域)|(?:服务领域|特种应用领域|工业领域).*安全|人工智能应用安全|未成年人应用安全|生命周期风险评价|ISO\s*31101|23482
FG::伦理|社会治理|Well-Being|IEEE\s*7010|IEEE\s*7014|IEEE\s*7007|Beneficial\s*AI|21221|Transparency|12792|explainability|6254
FA::安全要求\s*第1部分[:：]通用安全|具身智能安全指南|安全治理框架|安全测评系统集成架构|风险管理 || CI::连接器|线束|线缆|盲插|柔性印制板
CH::能源管理|电池|电芯|电源|充电|补能|BMS || CD::灵巧手|灵巧操作|末端执行器|夹爪|夹持执行器|吸附执行器|end\s+effector|ISO\s*11593
CE::一体化关节|旋转关节|直线关节|关节接口|关节电机驱动器|减速装置|减速器|致动器|伺服|空心杯 || CJ::钨丝|腱绳|轻量化材料|仿生材料|结构件|轴承
CC::激光雷达|视觉传感器|力矩传感器|力传感器|六维力|触觉传感器|电子皮肤|编码器|三维环境感知|环境感知
CF::移动互联网网络质量|短距交互通信|无线通信|通信模组|总线协议 || CG::芯片模组|算力芯片|控制芯片|控制器技术规范
CB::异构肢体|轮式升降双臂|复合移动肢体|四足机器人 || CA::类人肢体|仿生上肢|仿生下肢|双足机构 || DC::操作系统
DE::应用商店|应用软件分发|终端智能体分发平台 || DD::仿真|在环测试|数字孪生
DF::互联互通|智能体互联\s*第[145679]部分|互操作|Communications\s+and\s+interoperability|ISO\s*21423 || BD::世界模型|World\s*Model|真实环境理解及生成
BB::数据采集|数据集|数据质量|数据标注|数据交换格式|数据治理|训练数据|数据生成|合成数据 || AD::训练场|中试|概念验证
BA::云边协同.*推训|异构智算|大模型训练和推理框架|大模型训练平台|大模型推理平台|边缘侧大模型推理|硬件适配接口|计算资源运维|计算平台|采训推系统|智能计算|算子
BC::多模态理解大模型|具身智能大模型|大语言模型|视觉[-—－]语言[-—－]动作|基础模型
BE::图形用户界面智能体|智能中间层|精细操作任务统一表示|应用框架及接口|非API系统协同|上下文共享|终端智能体与
BF::模型管理平台|智能体平台|模型训练平台|开发平台|自主编程系统 || BJ::群体智能|多机协同|多机管理|多智能体协同|云边端协同系统|集群协同
BG::语音识别模型|工业智能体|工业本体建模|缺陷智能检测|政务大模型|科研文献助手|数据分析智能体|知识计算引擎|虚拟数字人|垂类模型|专用模型
BH::大模型应用成熟度|模型运营成熟度|生成式人工智能服务能力|代理型人工智能|智能体技术要求|智能体通用要求|智能体基础技术|具身智能系统技术规范|具身智能\s*系统规范|通用大模型|通用模型
BI::类脑|脉冲神经网络|神经形态 || AC::身份标识码|产品标识码|身份码|身份管理|数字身份|赋码
AB::分类分级|智能化分级|智能化能力分级|分类方法|分级技术要求|分级评价|产业边界界定|企业认定 || AA::术语和定义|术语|Vocabulary|ISO\s*8373
AF::寿命测试|寿命评估|平均无故障时间|精度退化|可靠性|可维修性|全生命周期管理 || AG::开源|开放硬件|兼容性认证
AH::可持续|碳排放|环境影响评价|绿色回收|能耗限值|Environmental\s+sustainability|20226
AE::评测方法|测试方法|评测规范|评测指南|测评规范|测评指标|评价方法|试验方法|电磁兼容|精度标定|differentiated\s+benchmarking|Testing\s+of\s+AI|42119|Performance\s+criteria|ISO\s*18646|ISO\s*5363|42006
DA::整机通用技术要求|通用技术条件|人形机器人技术要求\s*第[13456]部分|人形机器人\s*整机 || DB::本体通信接口|具身智能云协议|Modularity|模块化|ISO\s*22166|中间件|接口规范
DG::人-系统交互|人机交互|工效学|人机协同|无障碍|力触觉交互 || EB::家用|家庭陪伴|服务机器人|养老|康复|外骨骼|医疗|教育|文旅|分选整理|导览|智能体服务应用
EC::特种|应急|排涝|救援|防爆|化工园区巡检|管道内检测|爬壁|矿山|电力巡检|水下|核电|空间 || EA::工业用人形机器人|工业具身智能|工业机器人|弧焊|焊接|汽车座舱|装配|搬运|分层注水|智能制造
"""
_CLASSIFICATION_RULES: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (c, _low_rx(rx)) for ln in _CLASS_ROWS.strip().splitlines() for cell in ln.split(" || ") for c, rx in (cell.split("::", 1),))

def is_tracked_standard(item: Obj) -> bool:
    if not isinstance(item, dict) or item.get("media_type") == "video":
        return False
    tr, has_c = str(item.get("track") or ""), bool(str(item.get("std_code") or "").strip() or str(item.get("plan_code") or "").strip())
    return tr == "standard" or has_c or (tr == "committee" and bool(_MAND_TEXT_RE.search(str(item.get("title") or ""))))

@functools.lru_cache(maxsize=8192)
def _is_mand(sc: str, pc: str, ttl: str, summ: str, lvl: str) -> bool:
    return (bool(cs := f"{sc} {pc}".strip()) and bool(_MAND_CODE_RE.search(cs))) or bool(_MAND_TEXT_RE.search(f"{ttl} {summ} {lvl}"))

def is_mandatory_standard(it: Obj) -> bool:
    return _is_mand(*(str(it.get(k) or "") for k in ("std_code", "plan_code", "title", "summary", "level")))

def parse_ref_datetime(ref_date: str | None) -> datetime:
    raw, cst = str(ref_date or "").strip(), timezone(timedelta(hours=8))
    try:
        return datetime.strptime(raw[:10], "%Y-%m-%d").replace(tzinfo=cst) if (len(raw) >= 10 and raw[4] == "-" and raw[7] == "-") else datetime.now(cst)
    except ValueError:
        return datetime.now(cst)

def extract_deadline_info(item: Obj, ref_dt: datetime) -> tuple[str, int | None]:
    if not (m := _DEADLINE_RE.search(f"{item.get('summary') or ''} {item.get('title') or ''}")):
        return "", None
    try:
        delta = (datetime.strptime(m[1], "%Y-%m-%d").date() - ref_dt.date()).days
    except ValueError:
        return "", None
    return (m[1], None) if delta < 0 else (m[1], delta)

@functools.lru_cache(maxsize=8192)
def _classify_cached(sc: str, pc: str, ttl: str, summ: str) -> str:
    ph, fh = (p := f"{sc} {pc} {ttl}".lower()), f"{p} {summ.lower()}"
    return (next((c for c, pat in _CLASSIFICATION_RULES if pat.search(ph)), "")
            or next((c for c, pat in _CLASSIFICATION_RULES if pat.search(fh)), "")
            or ("FH" if _FB_FH_RE.search(fh) else ("BK" if _FB_BK_RE.search(ph) else ("DH" if _FB_DH_RE.search(ph) else "AI"))))

def classify_standard_subcategory(it: Obj) -> str:
    return _classify_cached(*(str(it.get(k) or "") for k in ("std_code", "plan_code", "title", "summary")))

COMPLIANCE_MORPHOLOGIES: tuple[dict[str, str], ...] = tuple({"id": k, "label": v} for k, v in (
    ("biped_humanoid", "双足通用人形整机"), ("wheeled_dual_arm", "轮式升降双臂 / 异构肢体"), ("dexterous_hand", "灵巧手与专用末端执行器"),
    ("industrial_mobile", "工业移动操作与重载装备"), ("service_interactive", "家庭 / 文旅 / 商业交互机器人")))
COMPLIANCE_MARKETS: tuple[dict[str, str], ...] = tuple({"id": k, "label": v} for k, v in (
    ("cn", "中国大陆准入（国标 / 行标 / 强标）"), ("eu", "欧盟出海（EU AI Act / ISO / 机械法规）"), ("global", "北美与国际通用（ISO / IEEE / NIST）")))
COMPLIANCE_SUBSYSTEMS: tuple[dict[str, str], ...] = tuple({"id": k, "label": v} for k, v in (
    ("safety_electrical", "物理熔断、电气与机械安全"), ("battery_power", "高倍率动力电芯与运输合规"),
    ("model_ota", "端侧模型、世界模型与算法迭代审计"), ("data_training", "训练场构建与多模态数据采集"),
    ("actuators_connectors", "关节模组、腱绳传动与盲插连接器")))
_M_GROUPS = {"A": [m["id"] for m in COMPLIANCE_MORPHOLOGIES], "S": ["biped_humanoid", "wheeled_dual_arm", "service_interactive"]}
_M_GROUPS["W"], _M_GROUPS["R"] = [x for x in _M_GROUPS["A"] if x != "dexterous_hand"], [x for x in _M_GROUPS["A"] if x != "service_interactive"]
_RULE_DATA = r"""
R-CN-FB-01::mandatory::W::cn::safety_electrical::F::物理熔断急停、电气绝缘与整机机械安全强标红线::电气安全要求.*9项强制性|20262542-Q-339|20262543-Q-339|20261658-T-604|20261657-T-604
在供电与关节驱动母线配置独立硬件级物理熔断与STO通道，完成电气与整机通用安全对标测试。::《人形机器人 电气安全要求》等9项强制性国标计划|20262542-Q-339《工业机器人安全要求 第1部分：整机》|20261658-T-604《人形机器人安全要求 第1部分：通用安全》
R-CN-FF-02::mandatory::S::cn::safety_electrical::F::高频人机接触场景（家庭/康养/公共服务）行为与防夹安全准入::20261653-T-604|20262891-T-604|2026-1901T-SJ|20257054-T-604
针对非受控公众与康养环境设定动态速度/接触力上限、倾覆保护与失电制动策略，通过专项试验验证。::20261653-T-604《安全要求 第3部分：个人及家用服务》|20262891-T-604《安全要求 第4部分：公共服务》|2026-1901T-SJ《养老机器人安全要求及试验方法》
R-CN-FD-03::mandatory::A::cn::model_ota::F::智能体身份赋码、信息安全强标与OTA算法迭代审计留痕::智能体身份标识码|20263116-Q-252|人形机器人\s*信息安全要求|20265447-T-469
为部署终端写入可信智能体身份标识码，建立端侧策略OTA签名校验、双沙箱隔离与决策日志审计台账。::2026004466《人工智能 智能体身份标识码》|20263116-Q-252《智能体应用安全基本要求》|《人形机器人 信息安全要求》强标计划|20265447-T-469《具身智能安全指南》
R-CN-BD-04::high::W::cn::model_ota::B::具身智能分级宣称与工业世界模型能力对标核验::GB/Z\s*312-2026|SJ/T\s*12355-2026|世界模型\s*第[123]部分|20263035-Z-469|20266037-Z-469
统一投标与产品手册智能化等级口径（对齐GB/Z 312与SJ/T 12355），隔离端侧高层策略与50Hz以上运控线程。::GB/Z 312-2026《具身智能智能化分级》|SJ/T 12355-2026《人形机器人 智能化能力分级》|2026006743《世界模型 第3部分》|20263035-Z-469《世界模型评测规范》
R-CN-BB-05::high::R::cn::data_training::B::训练场建设验收与多模态真机数据采集字段对齐::2026-0576T-SJ|2026-0577T-SJ|SJ/T\s*12353-2026|GB/Z\s*415-2026|20264770-T-469
遥操作与在岗回流数据须按66家共研行标统一时间戳、关节力矩真值、相机内外参标定与异常接管标签。::2026-0576T-SJ《数据采集技术要求》|2026-0577T-SJ《数据采集专用整机技术规范》|SJ/T 12353-2026《训练场构建技术规范》|GB/Z 415-2026《具身智能训练场技术要求》
R-CN-CH-06::high::W::cn::battery_power::C::高倍率脉冲放电电池组、BMS热失控抑制与整机能源管理::20261642-T-604|2026-1297T-SJ
针对关节瞬态脉冲工况核验电芯温升、热扩散阻断与空载功耗，建立BMS充放电保护与容量衰减台账。::20261642-T-604《人形机器人能源管理系统技术要求》|2026-1297T-SJ《人形机器人 全生命周期管理规范》|GB 38031 / GB 44240 锂电池安全强标
R-CN-CD-07::recommended::R::cn::actuators_connectors::C::一体化关节、灵巧手/夹爪末端接口与小型盲插连接器标准化::2026-0578T-SJ|2026-0579T-SJ|2026-0580T-SJ|SJ/T\s*12356-2026|SJ/T\s*12357-2026|仿生机器人用连接器\s*第1部分|20255586-T-604
手腕快换法兰、供电与高速通信触点对齐HEIS末端接口规范，高动态走线区选用RMA/RMC/RMD/RMJ盲插连接器。::2026-0578T-SJ《整机通用技术要求》|2026-0579T/0580T-SJ《末端执行器接口技术规范》|SJ/T 12356-2026《一体化关节》|SJ/T 12357-2026《灵巧手》|《仿生机器人用连接器》行标
R-EU-FB-01::mandatory::A::eu::safety_electrical::F::欧盟机械法规 (EU) 2023/1230 与 ISO 10218:2025 准入CE合规::ISO\s*10218-1:2025|ISO\s*10218-2:2025|ISO/PAS\s*5672:2023|ISO\s*31101:2023
按2027年1月全面强制适用的欧盟机械法规与ISO 10218-1/-2:2025编制技术文档（TCF）与接触力测量报告。::Regulation (EU) 2023/1230 (EU Machinery Regulation)|ISO 10218-1/-2:2025 工业机器人安全|ISO/PAS 5672:2023 协作应用力压强测试
R-EU-FD-02::mandatory::W::eu::model_ota::F::欧盟人工智能法案（EU AI Act）高风险AI安全组件与生成交互红线::ISO/IEC\s*TS\s*42119-3:2026|ISO/IEC\s*42006:2025|ISO/IEC\s*TS\s*42119-2:2025
作为机械安全组件的端侧AI策略须建立高风险AI质量管理与人工接管机制，交互终端落实Art. 5禁令与SBOM审计。::EU AI Act (EU) 2024/1689 Annex I & Art. 5|ISO/IEC TS 42119-3:2026 AI系统验证与确认|ISO/IEC 42006:2025 AI管理体系审核要求
R-EU-CH-03::mandatory::W::eu::battery_power::C::欧盟新电池法规 (EU) 2023/1542 碳足迹核算与 UN 38.3 跨境运输::ISO/IEC\s*TR\s*20226:2025|20261642-T-604
出货欧洲锂电池包须取得UN 38.3海空运测试报告，并准备电芯碳足迹声明、数字电池护照及更换说明。::UN 38.3 锂电池强制测试|Regulation (EU) 2023/1542 欧盟电池法规|ISO/IEC TR 20226:2025 AI系统环境可持续性
R-EU-BB-04::high::W::eu::data_training::F::现场视觉/语音采集 GDPR 合规脱敏与 AI 透明度披露::ISO/IEC\s*12792:2025|ISO/IEC\s*TS\s*6254:2025
机载相机与麦克风在欧洲现场采集运维回流数据时须端侧实时模糊人脸/车牌，提供ISO/IEC 12792透明度说明。::EU GDPR (EU) 2016/679 隐私默认保护|ISO/IEC 12792:2025 AI系统透明度分类与披露|ISO/IEC TS 6254:2025 可解释性目标与方法
R-EU-DB-05::recommended::A::eu::actuators_connectors::D::欧洲工业/服务机器人模块化互操作与末端快换标准对标::ISO\s*21423:2026|ISO\s*22166-202:2025|ISO\s*22166-201:2024|ISO\s*11593:2022
面向欧洲产线集成商交付时，通信调度接口对齐ISO 21423互操作协议，末端快换法兰兼容ISO 22166与ISO 11593。::ISO 21423:2026 工业移动机器人通信与互操作|ISO 22166 服务机器人模块化系列|ISO 11593:2022 末端执行器自动快换系统
R-GLB-FB-01::mandatory::A::global::safety_electrical::F::北美与国际通用机器人机械电气安全（ISO 10218:2025 / ANSI R15.06 / UL 3100）::ISO\s*10218-1:2025|ISO\s*10218-2:2025|ISO/IEC\s*TS\s*22440|ISO\s*31101:2023
北美工厂与商业部署须满足OSHA认可的NRTL电气安全认证（对标ISO 10218:2025 / ANSI R15.06及UL 3100）。::ISO 10218-1/-2:2025 (ANSI/A3 R15.06 基线)|ISO/IEC TS 22440 AI与功能安全融合|ISO 31101:2023 服务机器人应用安全管理
R-GLB-FD-02::high::W::global::model_ota::F::NIST AI 风险管理框架、模型验证确认与 IEEE 自主系统伦理审计::NIST\s*Drafts\s*Updated|ISO/IEC\s*TS\s*42119-3:2026|IEEE\s*7014|IEEE\s*7007
面向跨国企业采购安全审查，建立符合NIST AI RMF与ISO/IEC TS 42119-3的模型边界测试与沙箱隔离文档。::NIST AI Risk Management Framework (AI RMF)|ISO/IEC TS 42119-3:2026 AI系统验证与确认|IEEE 7014 / IEEE 7007 自主系统伦理标准
R-GLB-CH-03::mandatory::W::global::battery_power::C::跨境海空运 UN 38.3 强制测试与移动机器人动力电池安全认证::ISO/IEC\s*TR\s*20226:2025|20261642-T-604
国际物流发运前必须持有UN 38.3测试摘要与MSDS，北美现场商用部署需配套UL 2271轻型移动动力电池包认证。::UN 38.3 锂电池跨境海空运强制试验|UL 2271 轻型移动机器人电池组标准|ISO/IEC TR 20226:2025 能效与环境可持续性
R-GLB-BB-04::high::A::global::data_training::B::跨国客户现场数据主权隔离与机器可读隐私条款（IEEE 7005 / 7012）::IEEE\s*7005|IEEE\s*7012|ISO/IEC\s*12792:2025
为海外部署提供本地离线运行开关与数据采集授权分级（对齐IEEE 7005企业数据治理与IEEE 7012隐私条款）。::IEEE 7005 企业与工作场所数据治理标准|IEEE 7012 机器可读个人隐私条款标准|ISO/IEC 12792:2025 人工智能透明度披露
R-GLB-DB-05::recommended::A::global::actuators_connectors::D::国际多厂商调度互操作、末端接口与运动机能基准测试::ISO\s*21423:2026|ISO\s*18646-2:2024|ISO\s*18646-4:2021|ISO\s*11593:2022
对接国际工厂FMS系统时采用ISO 21423互操作规范，整机移动与操作性能规格书引用ISO 18646与ISO 11593基准。::ISO 21423:2026 工业移动机器人通信与互操作|ISO 18646-2/-3/-4 机器人移动与操作性能试验方法|ISO 11593:2022 末端执行器自动更换接口
""".strip().splitlines()
_COMPLIANCE_RULE_TEMPLATES: tuple[Obj, ...] = tuple(
    {"rule_id": rid, "title": ttl, "severity": sev, "morphologies": _M_GROUPS[mg], "markets": [mk], "subsystems": [sb],
     "pillar_code": pc, "action": act, "standard_refs": refs.split("|"), "_pat": _low_rx(rx)}
    for h, b in zip(_RULE_DATA[0::2], _RULE_DATA[1::2])
    for rid, sev, mg, mk, sb, pc, ttl, rx in (h.split("::"),) for act, refs in (b.split("::"),))
_TAX_MEMO: dict[tuple[Any, ...], Obj] = {}
_TAX_FAST: dict[tuple[Any, ...], tuple[Any, Obj]] = {}

def _clone_tax(r: Obj, ts: str) -> Obj:
    return r if r["generated_at"] == ts else {**r, "generated_at": ts}

def _std_brief(it: Obj) -> dict[str, str]:
    return {"id": str(it.get("id") or it.get("project_key") or ""), "title": str(it.get("title") or ""),
            "code": str(it.get("std_code") or it.get("plan_code") or it.get("level") or "标准"),
            "status": str(it.get("status") or ""), "url": str(it.get("url") or "")}

def build_taxonomy_payload(items: list[Obj], ref_date: str | None = None, *, public_safe: bool = True) -> Obj:
    ts, fp, ffast = str(ref_date or now_iso()), None, None
    if items and len(items) >= 64:
        f0, f1 = (items[0] if isinstance(items[0], dict) else {}), (items[-1] if isinstance(items[-1], dict) else {})
        k0, k1 = (f0.get("id") or f0.get("title")), (f1.get("id") or f1.get("title"))
        ffast = (id(items), len(items), k0, k1, ts[:10], public_safe)
        if (fhit := _TAX_FAST.get(ffast)) is not None and fhit[0] is items:
            return _clone_tax(fhit[1], ts)
        smp = tuple((it.get("id") or it.get("project_key"), it.get("title"), it.get("status"), it.get("std_code"),
                     (it.get("feedback") or {}).get("vote") if isinstance(it.get("feedback"), dict) else None)
                    for it in items[::max(1, len(items) // 16)] if isinstance(it, dict))
        if (fp := (len(items), k0, k1, smp, ts[:10], public_safe)) in _TAX_MEMO:
            res_hit = _clone_tax(_TAX_MEMO[fp], ts)
            _TAX_FAST[ffast] = (items, res_hit)
            return res_hit
    ref_dt, filtered, nv_hays = parse_ref_datetime(ts), [], []
    for raw in items or []:
        if not isinstance(raw, dict) or (public_safe and isinstance(raw.get("feedback"), dict) and raw["feedback"].get("vote") == "down"):
            continue
        filtered.append(raw)
        if raw.get("media_type") != "video":
            iid = str(raw.get("id") or raw.get("project_key") or raw.get("url") or "")
            nv_hays.append((raw, iid, f"{raw.get('std_code') or ''} {raw.get('plan_code') or ''} {raw.get('title') or ''} {raw.get('summary') or ''}".lower()))
    buckets: dict[str, list[tuple[tuple[int, int, int, str], Obj]]] = {s["code"]: [] for s in SUBCATEGORY_DEFS}
    sub_mand, tracked, tot_mand, open_dl = {s["code"]: 0 for s in SUBCATEGORY_DEFS}, 0, 0, 0
    for it in filter(is_tracked_standard, filtered):
        tracked += 1
        sc, mand = classify_standard_subcategory(it), is_mandatory_standard(it)
        sub_mand[sc], tot_mand = sub_mand[sc] + int(mand), tot_mand + int(mand)
        open_dl += int(extract_deadline_info(it, ref_dt)[1] is not None)
        sk = (0 if mand else 1, 0 if it.get("relevance") == "core" else 1,
              0 if (it.get("std_code") or it.get("plan_code")) else 1, str(it.get("published_at") or it.get("first_seen") or ""))
        buckets[sc].append((sk, it))
    pillars_out, cov_sub, ws_sub = [], 0, 0
    for pd in PILLAR_DEFS:
        pc, subs, p_cnt, p_mand = pd["code"], [], 0, 0
        for sd in (s for s in SUBCATEGORY_DEFS if s["pillar"] == pc):
            pairs = sorted(buckets[sc := sd["code"]], key=lambda p: p[0])
            cnt, mcnt = len(pairs), sub_mand[sc]
            cov_sub, ws_sub, p_cnt, p_mand = cov_sub + int(cnt > 0), ws_sub + int(cnt == 0), p_cnt + cnt, p_mand + mcnt
            smps = [{**_std_brief(it), "org": str(it.get("org") or it.get("source_name") or "")} for _, it in pairs[:6]]
            all_ids = {} if public_safe else {"all_standard_ids": [str(it.get("id") or it.get("project_key") or "") for _, it in pairs]}
            subs.append({"code": sc, "name": sd["name"], "pillar": pc, "desc": sd["desc"], "count": cnt,
                         "mandatory_count": mcnt, "is_whitespace": cnt == 0, "sample_standards": smps, **all_ids})
        pillars_out.append({"code": pc, "name": pd["name"], "desc": pd["desc"], "standards_count": p_cnt, "mandatory_count": p_mand, "subcategories": subs})
    rules_out = []
    for tmpl in _COMPLIANCE_RULE_TEMPLATES:
        pat, matched, seen = tmpl["_pat"], [], set()
        for it, iid, hay in nv_hays:
            if pat.search(hay) and (not iid or iid not in seen):
                seen.update((iid,) if iid else ())
                dl_s, days = extract_deadline_info(it, ref_dt)
                matched.append({**_std_brief(it), "deadline": dl_s if days is not None else "", "days_left": days})
                if len(matched) >= 6:
                    break
        rules_out.append({k: (list(v) if isinstance(v, list) else v) for k, v in tmpl.items() if k != "_pat"} | {"matched_standards": matched})
    summ = {"total_pillars": len(PILLAR_DEFS), "total_subcategories": len(SUBCATEGORY_DEFS), "covered_subcategories": cov_sub,
            "whitespace_subcategories": ws_sub, "mapped_standards_count": tracked, "mandatory_count": tot_mand, "open_deadlines_count": open_dl}
    cprof = {"morphologies": [dict(m) for m in COMPLIANCE_MORPHOLOGIES], "markets": [dict(m) for m in COMPLIANCE_MARKETS],
             "subsystems": [dict(s) for s in COMPLIANCE_SUBSYSTEMS], "rules": rules_out}
    res = {"version": 1, "generated_at": ts, "guideline_ref": GUIDELINE_REF, "summary": summ, "pillars": pillars_out, "compliance_profiles": cprof}
    if fp is not None:
        if len(_TAX_MEMO) >= 16:
            _TAX_MEMO.clear()
            _TAX_FAST.clear()
        _TAX_MEMO[fp] = res
        if ffast is not None:
            _TAX_FAST[ffast] = (items, res)
    return res

_SEV_ORD, _SEV_LBL = {"mandatory": 0, "high": 1, "recommended": 2}, {"mandatory": "强制红线", "high": "高优准入", "recommended": "推荐对标"}

def evaluate_compliance(taxonomy_payload: Obj, morphology: str = "biped_humanoid", market: str = "cn",
                        subsystems: list[str] | tuple[str, ...] | str | None = None) -> Obj:
    prof = (taxonomy_payload or {}).get("compliance_profiles") or {}
    lmap = lambda k, fb: {str(x["id"]): str(x["label"]) for x in (prof.get(k) or fb) if isinstance(x, dict) and x.get("id")}
    m_map, k_map, s_map = lmap("morphologies", COMPLIANCE_MORPHOLOGIES), lmap("markets", COMPLIANCE_MARKETS), lmap("subsystems", COMPLIANCE_SUBSYSTEMS)
    mid = sm if (sm := str(morphology or "biped_humanoid").strip()) in m_map else "biped_humanoid"
    kid = sk if (sk := str(market or "cn").strip().lower()) in k_map else "cn"
    parts = [p.strip() for p in subsystems.split(",")] if isinstance(subsystems, str) else [str(p).strip() for p in (subsystems or [])]
    nsubs = list(dict.fromkeys(p for p in parts if p and p in s_map))
    r_ok = lambda r: (isinstance(r, dict) and (not r.get("morphologies") or mid in r["morphologies"]) and (not r.get("markets") or kid in r["markets"])
                      and (not nsubs or not r.get("subsystems") or any(s in r["subsystems"] for s in nsubs)))
    rules = sorted(filter(r_ok, prof.get("rules") or []), key=lambda r: (_SEV_ORD.get(str(r.get("severity") or ""), 9), str(r.get("rule_id") or "")))
    mand_c, dls, seen_dl = sum(1 for r in rules if r.get("severity") == "mandatory"), [], set()
    for r in rules:
        for ms in (x for x in (r.get("matched_standards") or []) if isinstance(x, dict)):
            if (dl := str(ms.get("deadline") or "").strip()) and isinstance(days := ms.get("days_left"), int) and days >= 0:
                if (dk := str(ms.get("id") or ms.get("title") or dl)) not in seen_dl:
                    seen_dl.add(dk)
                    dls.append({"id": ms.get("id") or "", "code": ms.get("code") or "标准", "title": ms.get("title") or "",
                                "status": ms.get("status") or "", "deadline": dl, "days_left": days, "url": ms.get("url") or "",
                                "rule_id": r.get("rule_id") or ""})
    dls.sort(key=lambda x: (x["days_left"], x["deadline"]))
    slbls = [s_map[s] for s in nsubs] if nsubs else ["全部核心子系统（默认全检）"]
    gref, gdt = ((taxonomy_payload or {}).get("guideline_ref") or GUIDELINE_REF), str((taxonomy_payload or {}).get("generated_at") or now_iso())[:10]
    lines = [f"# 具身智能产品合规与标准对标底稿\n\n- **基准依据**：{gref}\n- **生成日期**：{gdt}\n- **本体构型**：{m_map.get(mid, mid)}（`{mid}`）\n"
             f"- **目标市场**：{k_map.get(kid, kid)}（`{kid}`）\n- **核查子系统**：{' / '.join(slbls)}\n"
             f"- **核查结论**：命中 **{len(rules)}** 项合规条款（其中强制红线 **{mand_c}** 项，近期公示窗口 **{len(dls)}** 项）\n"]
    if dls:
        dl_rows = [(f"**{d['deadline']}**", f"剩 {d['days_left']} 天", f"`{d['code']}`", d["status"],
                    f"[{d['title']}]({d['url']})" if d.get("url") else d["title"]) for d in dls]
        lines.extend(["## 一、近期标准公示与报批窗口（需优先跟进）", "", *_md_tbl(("截止日期", "剩余天数", "编号/层级", "当前阶段", "标准名称"), dl_rows)])
    r_rows = [(f"`{r.get('rule_id')}`", f"**{sl}**" if r.get("severity") == "mandatory" else sl, f"`{r.get('pillar_code')}`", f"**{r.get('title')}**",
               f"{r.get('action') or ''}（依据：{'；'.join(str(x) for x in (r.get('standard_refs') or [])[:3])}）")
              for r in rules for sl in (_SEV_LBL.get(str(r.get("severity") or ""), "对标"),)]
    lines.extend(["## 二、分项合规动作与标准对标清单" if dls else "## 一、分项合规动作与标准对标清单", "",
                  *_md_tbl(("规则编号", "等级", "体系板块", "合规控制点", "工程落地动作与依据标准"), r_rows)])
    q_obj = {"morphology": mid, "morphology_label": m_map.get(mid, mid), "market": kid, "market_label": k_map.get(kid, kid), "subsystems": nsubs}
    return {"ok": True, "query": q_obj, "matched_rules": rules, "mandatory_count": mand_c, "urgent_deadlines": dls, "markdown": "\n".join(lines)}

def hash_pro_key(key: str) -> str:
    if not (cleaned := str(key or "").strip()):
        raise ValueError("Pro key must not be empty")
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()

def generate_pro_key(prefix: str = "rbt_live_") -> tuple[str, str]:
    return (rk := f"{str(prefix or 'rbt_live_').strip()}{secrets.token_hex(16)}"), hash_pro_key(rk)

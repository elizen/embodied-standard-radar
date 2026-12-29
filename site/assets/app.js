/* ==========================================================================
   Embodied AI & Robotics Radar — Production Frontend (ES Module)
   Plain-Chinese Decision Views · Hourly Incremental Pulse · Per-Tab DB Rollups
   100% Unlocked Standards Library · Watchlist & .ics Alerts · Deep Report 30% Preview
   100% safe DOM node construction via el() and textContent · Zero backstage telemetry
   ========================================================================== */

export const VALID_VIEWS = [
  'feed',
  'tech',
  'industry',
  'policy',
  'standards',
  'reports',
  'agent',
];

export const TRACKS = [
  { id: 'all', label: '全部动态' },
  { id: 'tech', label: '前沿技术' },
  { id: 'industry', label: '产业与资本' },
  { id: 'policy', label: '政策法规' },
  { id: 'standard', label: '标准体系' },
];

export const TRACK_SHORT = {
  committee: '标准体系',
  standard: '标准体系',
  policy: '政策法规',
  industry: '产业与资本',
  tech: '前沿技术',
};

export const FEED_MODES = [
  { id: 'incremental', label: '最新入库与状态更新' },
  { id: 'published', label: '按发布时间' },
  { id: 'watchlist', label: '仅看我的盯防' },
];

export const STAGES = [
  { key: '拟立项', label: '拟立项', urgent: true },
  { key: '立项', label: '立项在研', urgent: false },
  { key: '正在审批', label: '报批审批', urgent: true },
  { key: '已发布', label: '已发布', urgent: false },
  { key: '即将实施', label: '即将实施', urgent: false },
  { key: '现行', label: '现行有效', urgent: false },
];

export const VIDEO_CATS = [
  { id: 'all', label: '全部精选' },
  { id: 'interview', label: '人物访谈' },
  { id: 'demo', label: '真机与系统' },
  { id: 'talk', label: '技术讨论' },
];

export const REPORT_TABS = [
  { id: 'special', label: '深度专题' },
  { id: 'weekly', label: '周期周报' },
  { id: 'monthly', label: '月度复盘' },
];

export const THESIS_LENSES = [
  { id: 'all', label: '全部领域' },
  { id: 'agi', label: '01 · 前沿技术' },
  { id: 'tech_industry', label: '02 · 产业与资本' },
  { id: 'market', label: '03 · 政策法规' },
  { id: 'standard_policy', label: '04 · 标准体系' },
];

export const THESIS_LENS_SHORT = {
  agi: '01 · 前沿技术',
  tech_industry: '02 · 产业与资本',
  market: '03 · 政策法规',
  standard_policy: '04 · 标准体系',
};

export const FRONTPAGE_PILLARS_FALLBACK = [
  {
    id: 'tech',
    code: '01',
    name: '前沿技术',
    support_formula: '模型边界 · 路线辩题 · 访谈',
    essence: '跟进大模型能力边界、12 条核心路线分歧正反实证与一线研究者深度访谈视频。',
    headline_metric: '前沿技术与访谈',
    target_view: 'tech',
    target_sub: 'agi',
  },
  {
    id: 'industry',
    code: '02',
    name: '产业与资本',
    support_formula: '方向判断 · 厂商进展 · 资本',
    essence: '评估细分方向落地进度，核实重点厂商实际交付与客户复购，梳理一二级投融资与并购动向。',
    headline_metric: '17 家厂商 · 21 笔融资',
    target_view: 'industry',
    target_sub: 'matrix',
  },
  {
    id: 'policy',
    code: '03',
    name: '政策法规',
    support_formula: '部委规划 · 海外法规 · 动态',
    essence: '拆解部委联合发文意图与财政支持导向，持续跟进欧盟及国际 AI/机械法规生效节点。',
    headline_metric: '政策风向与法规动态',
    target_view: 'policy',
    target_sub: 'lens',
  },
  {
    id: 'standards',
    code: '04',
    name: '标准体系',
    support_formula: '标委会 · 189 项标准 · 合规',
    essence: '合并标委会动态与全部国标/行标检索，支持起草单位反查、50 子门类分布、合规自检与公示提醒。',
    headline_metric: '189 项标准免费开放',
    target_view: 'standards',
    target_sub: 'all',
  },
];

export const TECH_SUBVIEWS = [
  { id: 'agi', label: '大模型边界' },
  { id: 'theses', label: '核心路线辩题' },
  { id: 'videos', label: '人物访谈与视频' },
];

export const INDUSTRY_SUBVIEWS = [
  { id: 'matrix', label: '方向判断' },
  { id: 'shipments', label: '厂商进展' },
  { id: 'funding', label: '资本动向' },
  { id: 'cases', label: '案例拆解' },
];

export const POLICY_SUBVIEWS = [
  { id: 'lens', label: '政策风向解读' },
  { id: 'news', label: '部委与海外动态' },
];

export const FRAMEWORK_SUBVIEWS = [
  { id: 'matrix', label: '赛道逐项判断' },
  { id: 'chains', label: '四条分析主线' },
  { id: 'cases', label: '典型问题拆解' },
];

export const DIAGNOSIS_PLAIN_LABELS = {
  inflection: '开始落地',
  engineering_gap: '卡在工程关',
  stack_shift: '路线在变',
  hype_risk: '宣传过热',
};

export const FRAMEWORK_DIAGNOSES = [
  { id: 'all', label: '全部赛道' },
  { id: 'inflection', label: '开始落地' },
  { id: 'engineering_gap', label: '卡在工程关' },
  { id: 'stack_shift', label: '路线在变' },
  { id: 'hype_risk', label: '宣传过热' },
];

export const AGI_IMPACT_ZONES = [
  '通用模型就能做',
  '需要软硬结合改造',
  '真机与物理硬门槛',
];

export const MARKET_SUBVIEWS = [
  { id: 'shipments', label: '厂商进展与交付' },
  { id: 'funding', label: '资本动向' },
  { id: 'agi', label: '大模型能力边界' },
];

export const STD_SUBVIEWS = [
  { id: 'all', label: '标准全库' },
  { id: 'matrix', label: '50 子门类矩阵' },
  { id: 'compliance', label: '合规自检' },
  { id: 'deadlines', label: '公示倒计时' },
  { id: 'coalitions', label: '起草单位' },
  { id: 'committees', label: '归口标委会' },
];

/* Built-in Instant Client Fallback for data/framework.json (Plain Chinese, Zero AI Jargon) */
export const FRAMEWORK_FALLBACK = {
  version: 1,
  updated_at: '2026-12-29',
  thesis_statement: '看具身智能不能只听发布会口号：把「AI 与大模型能解决什么、技术与量产能不能进厂、实际出货了多少且客户有没有复购、谁在牵头定政策与标准门槛」四件事放在一起交叉核对，才能分清哪些方向开始落地、哪些还卡在工程关。',
  chains: [
    {
      id: 'agi_to_ceiling',
      order: 1,
      kicker: '01 · AI 与大模型',
      title: '通用大模型能解决什么、还差在哪',
      phenomenon: '不少团队密集演示叠衣服、做咖啡或自建高层任务拆解软件，宣称建起了算法壁垒。',
      support_variables: ['通用推理模型升级速度', '训练期未来帧视频监督提升幅度', '云端长耗时思考 vs 端侧 50Hz 实时控制差距', '真机异常恢复与现场接触数据积累'],
      essence_rule: '只做纯文本或代码任务拆解、不碰底层高频力控的软件层，很容易在通用大模型升级时被直接替代；真正难替代的是「视频物理预测训练 + 大批量在岗机器人的故障恢复数据」。',
      falsification_questions: [
        '当底层通用模型升级一代时，你的自研软件是跟着变强，还是被模型自带的代码与工具调用直接替代？',
        '在不暂停时间等云端思考的前提下，遇到零件打滑、遮挡或毫米级插拔，单步响应能不能稳在 100ms 以内？',
        '你的训练数据来自实验室摆拍示教，还是客户产线每天真实运行中产生的人工接管与纠偏记录？',
      ],
      related_tracks: ['tech'],
    },
    {
      id: 'tech_to_industry',
      order: 2,
      kicker: '02 · 技术与量产',
      title: '成功率、延迟功耗与零部件寿命能不能进厂',
      phenomenon: '发布会爱比全身自由度数量、芯片峰值算力 TOPS，以及双足跑跳动作的视觉效果。',
      support_variables: ['共用端侧芯片下 50Hz 运控 P99 延迟', '空载待机功耗与含失败重试的单件电耗', '腰部俯仰与底盘配合的有效作业范围', '高频弯折线束连接器与关节模组寿命一致性'],
      essence_rule: '工厂检验技术的标准不是“像不像人”，而是每做完一件合格品的电费、设备折旧和平均无故障运行时间（MTBF）；省去双足平衡开销的轮式升降双臂和智能化工程机械会最先批量进厂。',
      falsification_questions: [
        '高层视觉动作模型与底层全身运控共用端侧芯片时，控制周期 P99 会不会超过 20ms 红线？待机空载功耗占了电池电量的多少？',
        '把失败重试和人工复位耽误的时间全算进去后，单件能耗与节拍还能不能算过传统专机或熟练工？',
        '量产第 1 台和第 1000 台的关节间隙与摩擦差异，是否小到不用逐台重新标定就能直接跑同一套模型权重？',
      ],
      related_tracks: ['tech', 'industry'],
    },
    {
      id: 'market_to_reality',
      order: 3,
      kicker: '03 · 产业与资本',
      title: '实际交付了多少、客户有没有复购、钱投向哪',
      phenomenon: '行业频繁出现“签下万台战略合作”“百亿园区落户”通稿，一级市场估值起伏很大。',
      support_variables: ['已确认收入的实际交付台数 vs 框架合作意向书', '老客户二次增购比例 vs 展厅/高校单次采购', '买断或月租（RaaS）替代两班倒工人的回本周期', '产业资金向上游高可靠零部件与头部基础模型集中的程度'],
      essence_rule: '不披露交付批次、在岗运行工时和复购比例的“战略签约”只能当宣传参考；真正的商业落地，发生在制造业客户用运营预算复购第 2 批机器、且 18–24 个月能收回成本的时候。',
      falsification_questions: [
        '公开宣称的订单里，已开票确认收入、并在客户产线连续跑满 1000 小时的真实台数是多少？',
        '付款方是高校科研、地方展馆、股东关联方试用，还是按良品率和出勤工时考核的外部工厂客户？',
        '算上驻场工程师调试、远程接管坐席和两年电池衰减更换后，客户真实的回本周期是几个月？',
      ],
      related_tracks: ['industry'],
    },
    {
      id: 'standard_to_policy',
      order: 4,
      kicker: '04 · 政策与标准',
      title: '谁在牵头定规则、强制门槛在哪、政策支持什么',
      phenomenon: '各类标委会成立、行业标准公示与部委指南密集发布，容易被当成普通公文而忽略其中的准入信号。',
      support_variables: ['训练场与数据采集行业标准对数据格式的统一要求', '9 项强制性国标划定的电气、机械与信息安全准入红线', '“CB 异构肢体”写入九部门指南对非双足实用机型的采购支持', '欧盟新机械法规与算法审计带来的出口认证门槛'],
      essence_rule: '看标准重点看三件事：推荐性分类标准决定哪些机型能进国企招标目录，数据采集标准决定哪些训练场数据能被跨厂复用，强制性国标与海外机械法规决定谁能拿到上市销售与出口准入资格。',
      falsification_questions: [
        '这项标准由哪几家整机厂和检测院所牵头？测试指标是以哪类技术路线作为验收基准？',
        '政策把“异构肢体”和“算法迭代审计”写进九部门体系指南，分别给轮式双臂机型和高频 OTA 升级带来了什么具体要求？',
        '面对 2027 年 1 月生效的欧盟新机械法规与国内 9 项强标立项，产品硬件电路是否预留了独立的物理急停与安全冗余？',
      ],
      related_tracks: ['policy', 'standard', 'committee'],
    },
  ],
  cross_matrix: [
    {
      id: 'wheeled-dual-arm-industrial',
      track_name: '轮式升降双臂 + 工厂固定或半结构化工位（分拣 / 上下料 / 质检）',
      diagnosis: '开始落地',
      diagnosis_code: 'inflection',
      recent_signal_count_7d: 4,
      agi_signal: { level: '支撑明确', detail: '带未来帧预测的动作模型显著提升了工厂光照变化与背景干扰下的抓取稳定性。' },
      tech_industry_signal: { level: '工程过关', detail: '省去双足动态平衡算力与摔倒风险，配合 3 自由度腰部即可覆盖 0–2 米高度，物料成本比双足低 35%–50%。' },
      market_signal: { level: '已有复购', detail: '汽配、3C 电子与夜间零售仓已出现十台至百台级常态在岗机队与续约订单。' },
      policy_standard_signal: { level: '目录支持', detail: '九部门体系指南单列 CB 异构肢体，轮式双臂正式纳入国家级标准与政企采购口径。' },
      essence_verdict: '工程稳定性、整机成本与政策采购目录三项条件均已跑通，是 2027 年最容易算清回本账的交付主力。',
      action_implication: '优先跟进具备腰部大作业空间、快换夹爪与产线异常数据回流机制的整机及工序集成团队。',
    },
    {
      id: 'shared-brain-heavy-machinery',
      track_name: '通用感知控制模块 + 工程机械与特种作业装备（矿山 / 港口 / 高危巡检）',
      diagnosis: '开始落地',
      diagnosis_code: 'inflection',
      recent_signal_count_7d: 3,
      agi_signal: { level: '可迁移', detail: '三维空间感知与强化学习控制策略可直接迁移到液压机械臂与重载移动底盘。' },
      tech_industry_signal: { level: '可靠性高', detail: '车载供电充足，没有微型关节散热与电池减重难题，车规级传感器供应链成熟。' },
      market_signal: { level: '回款清晰', detail: '露天矿无人矿卡与自动修坡挖机出勤率超 95%，直接替代高危环境高薪司机。' },
      policy_standard_signal: { level: '政策鼓励', detail: '矿山安监与高危岗位无人化改造有明确的安全生产专项预算支持。' },
      essence_verdict: '不纠结人形外观，把具身感知控制装进成熟高客单价工程装备，单机回本速度最快。',
      action_implication: '重点关注拥有主机厂渠道与现场运维体系的工程装备智能化团队。',
    },
    {
      id: 'high-rate-battery-connectors-actuators',
      track_name: '高倍率脉冲电芯、盲插连接器、力触觉传感与高一致性关节供应链',
      diagnosis: '开始落地',
      diagnosis_code: 'inflection',
      recent_signal_count_7d: 5,
      agi_signal: { level: '需求刚性', detail: '高频动作控制与精细接触操作对瞬时大电流放电和低回差执行器提出硬要求。' },
      tech_industry_signal: { level: '进入量产', detail: '低内阻全极耳高倍率电芯与小型盲插连接器已进入头部整机厂批量验证。' },
      market_signal: { level: '订单确定', detail: '无论下游哪家整机厂跑出来，科研机、商演机和工厂机型都必须采购高可靠核心部件。' },
      policy_standard_signal: { level: '标准卡位', detail: '仿生机器人连接器 1–5 部分行标拟立项与 UN 38.3 运输强制测试确立了供应商门槛。' },
      essence_verdict: '下游整机还在竞争，上游高频损耗零部件接口规格已开始统一，现金流兑现更早。',
      action_implication: '重点跟踪进入头部本体定点名单的连接器、六维力/触觉传感器与高倍率电池包供应商。',
    },
    {
      id: 'biped-general-factory',
      track_name: '纯双足通用人形进厂（总装线重物搬运与长时连续作业）',
      diagnosis: '卡在工程关',
      diagnosis_code: 'engineering_gap',
      recent_signal_count_7d: 4,
      agi_signal: { level: '进展较快', detail: '全身协调与双臂配合进步明显，但精密插拔与突发抗干扰仍需大量真机预训练。' },
      tech_industry_signal: { level: '仍有瓶颈', detail: '两班倒工况下的 2 小时续航换电折旧、腕部线束疲劳寿命与控制延迟抖动尚待继续攻关。' },
      market_signal: { level: '小批试用', detail: '车厂目前多为几台到几十台的工位实训，离同节拍替代熟练工人还有成本差距。' },
      policy_standard_signal: { level: '强标立项', detail: '工信部首批 9 项强标立项重点约束双足跌倒防护、硬件急停与人机协作安全。' },
      essence_verdict: '长期空间大，但 2027 年核心任务仍是百台级产线实训磨寿命、把电池和维修成本降下来。',
      action_implication: '理性看待“万台进厂”预期，重点核查单机连续无故障工时（MTBF）与换电综合成本实测值。',
    },
    {
      id: 'dexterous-hand-tactile',
      track_name: '高自由度灵巧手与高密度触觉电子皮肤模组',
      diagnosis: '卡在工程关',
      diagnosis_code: 'engineering_gap',
      recent_signal_count_7d: 3,
      agi_signal: { level: '亟需触觉', detail: '纯视觉方案在毫米级装配和易滑物品抓取上接近瓶颈，必须结合力觉与触觉反馈。' },
      tech_industry_signal: { level: '寿命待解', detail: '腱绳长期拉伸蠕变、表层硅胶磨损漂移以及换件免重标定仍是千小时连续作业难点。' },
      market_signal: { level: '采购分化', detail: '高校科研倾向采购 15–22 自由度灵巧手；工厂产线仍优先选低成本高可靠的二指/磁力夹爪。' },
      policy_standard_signal: { level: '标准起草中', detail: '属于 CD/CC 核心子门类，抓取性能评测与寿命分级标准正在起草阶段。' },
      essence_verdict: '技术上限高但耐用度尚未过关，短期工业现场仍是专用夹爪与简化灵巧手并行使用。',
      action_implication: '关注具备耐磨损免标定结构设计及端侧低延迟触觉处理能力的硬件团队。',
    },
    {
      id: 'thin-llm-planner-wrappers',
      track_name: '不做硬件闭环、仅在大模型外层做任务拆解的纯软件中间商',
      diagnosis: '路线在变',
      diagnosis_code: 'stack_shift',
      recent_signal_count_7d: 2,
      agi_signal: { level: '易被替代', detail: '新一代通用推理模型凭代码生成即可零样本跑通 94.2% 的双臂仿真操作任务。' },
      tech_industry_signal: { level: '缺少抓地力', detail: '不掌握底层 1kHz 力控接口与现场接触数据，解决不了实时延迟和滑移失效问题。' },
      market_signal: { level: '续费承压', detail: '整机厂普遍自研端到端控制或直接调用头部大模型，独立外层规划软件议价空间变窄。' },
      policy_standard_signal: { level: '审计趋严', detail: 'FD 模型算法安全要求版本可回滚与事故责任可追溯，黑盒中间层难进大厂供应链。' },
      essence_verdict: '上下两头受挤：往上拼不过通用大模型迭代，往下拿不到在岗机器人的真实故障数据。',
      action_implication: '谨慎评估既无自有硬件控制接口、也无独家产线运行数据回流的纯外层软件项目。',
    },
    {
      id: 'isolated-teleop-data-farms',
      track_name: '脱离真实工位部署的纯人工静态遥操作数采外包场',
      diagnosis: '路线在变',
      diagnosis_code: 'stack_shift',
      recent_signal_count_7d: 2,
      agi_signal: { level: '收益递减', detail: '视频预训练降低了冷启动示教门槛，实际在岗纠错数据比实验室重复摆拍更有价值。' },
      tech_industry_signal: { level: '跨机难复用', detail: '不同机器人臂长、关节参数与相机标定不一致，导致跨机型遥操作数据迁移损耗大。' },
      market_signal: { level: '单价下行', detail: '多地同质化数采中心集中建设，普通人工摆拍单条轨迹采购价明显回落。' },
      policy_standard_signal: { level: '统一标准', detail: 'SJ/T 12353 训练场规范与 66 家参编的数据采集行标出台，统一元数据与质量验收门槛。' },
      essence_verdict: '人工遥操作只解决起步阶段数据；未对齐国家行标格式或未绑定真实产线的散装数采场价值下降。',
      action_implication: '转向带精确力矩/触觉时间戳校准的行业实训场与在岗异常接管数据管线。',
    },
    {
      id: 'unverified-home-butler-orders',
      track_name: 'C 端全能家务保姆人形概念与无交付约束的“万台意向订单”宣传',
      diagnosis: '宣传过热',
      diagnosis_code: 'hype_risk',
      recent_signal_count_7d: 2,
      agi_signal: { level: '长尾未解', detail: '家庭环境杂物、液体、老人儿童与宠物互动容错率极低，开放场景泛化远未成熟。' },
      tech_industry_signal: { level: '安全风险高', detail: '50kg 以上大扭矩双足机器人在狭小居室一旦失稳倾倒，极易造成人身伤害。' },
      market_signal: { level: '意向居多', detail: '高调宣传的大额订单多为无定金违约约束的合作框架或展陈试点，真实个人家庭买单极少。' },
      policy_standard_signal: { level: '法规严管', detail: '居家隐私采集与大型自主机械人身安全责任认定极其严格，强制准入门槛最高。' },
      essence_verdict: '居家物理安全、单机售价与复杂家务成功率三道关都没过，2027—2028 年难以批量进入普通家庭。',
      action_implication: '对主打全能家务概念且主要靠框架协议宣传订单规模的项目保持审慎，逐笔核实开票交付。',
    },
  ],
  case_decodings: [
    {
      id: 'case-10k-orders-vs-fleets',
      title: '“签下数千至上万台意向订单”频现，为什么上游丝杠与高倍率电芯出货量没有同比例放大？',
      surface_phenomenon: '多家本体厂商发布数千台乃至上万台战略合作签约消息，表面看行业似乎已进入万台商业放量期。',
      primary_chain: 'market_to_reality',
      structural_breakdown: '拆开合同条款通常分三类：第一类是无定金、无刚性交期的园区或生态伙伴框架意向；第二类是高校科研、训练场与展馆导览采购（单批几台到几十台，不考核产线节拍）；第三类才是工厂按良品率与出勤率验收付款的正式生产批次。',
      cross_check: '核对上游高倍率电芯、行星滚柱丝杠与六维力传感器的实际批量供货数可知，目前全球真正留在客户车间连续干活的人形/类人形机队仍在“头部单厂几十台至数百台”规模。',
      essence_takeaway: '核实订单只看三个硬数字：已确认营业收入台数、非关联外部工业客户占比、同一客户半年内的二次增购率。',
      date: '2026-12-28',
    },
    {
      id: 'case-prodigi-vs-edge-loop',
      title: '通用推理模型零样本跑通 94.2% 双臂 57 关节仿真任务，具身模型团队会被大模型直接替代吗？',
      surface_phenomenon: 'ProDigi 调用 GPT-6.3 Astra 在不微调动作网络的情况下完成 113/120 项灵巧操作仿真，引发“通用大模型通吃机器人”的讨论。',
      primary_chain: 'agi_to_ceiling',
      structural_breakdown: '仿真器里可以冻结物理时间等云端模型思考 4 分 30 秒；但在真实重力和摩擦环境下，动作之间停顿几分钟会导致零件滑落、工位节拍作废。而在真机毫米级圆柱插装抗干扰测试中，经过大规模真机预训练的 π0.5（68.3%）仍远高于无具身预训练的模型。',
      cross_check: '结合 EmbodiedPerf 1kHz 实测，端侧 50Hz 运控要求 P99 延迟低于 20ms，云端慢思考替代不了端侧高频接触控制。',
      essence_takeaway: '容易被替代的是纯文本任务拆解外层；真正有壁垒的是低延迟动作控制与真实工位故障恢复数据。',
      date: '2026-12-26',
    },
    {
      id: 'case-wheeled-heterogeneous-policy',
      title: '为什么宇树汽配试点用轮式双臂 G1-D、丰田焊装线用永磁夹爪，九部门指南同步单列“CB 异构肢体”？',
      surface_phenomenon: '过去最强调双足五指仿人的国内外厂商与国家标准体系，在 2026 年底同步转向支持轮式双臂与专用夹爪。',
      primary_chain: 'tech_to_industry',
      structural_breakdown: '绝大多数现代化车间地面平整但节拍要求苛刻：双足站立行走持续消耗电池与算力，还会带来机身晃动误差；轮式升降立柱配 3 自由度腰部（锁死腰部会让作业成功率下降 36.7 个百分点）能用近一半成本换来更稳的末端定位精度。',
      cross_check: '九部门指南把 CB 异构肢体正式写进国家标准框架，给轮式双臂与复合机型参与央国企招标及首台（套）申报扫清了分类障碍。',
      essence_takeaway: '工业落地正在按工位投入产出比快速收敛：“灵巧上肢 + 大范围腰部 + 稳定轮式底盘”是 2027 年工厂主力构型。',
      date: '2026-12-25',
    },
    {
      id: 'case-training-ground-standards',
      title: '工信部接连推进 42 家《训练场构建规范》与 66 家《数据采集技术要求》，想解决什么实际问题？',
      surface_phenomenon: '几个月内，《人形机器人 训练场构建技术规范》与《人形机器人 数据采集技术要求》集齐 60 余家整机厂与院所快速推进。',
      primary_chain: 'standard_to_policy',
      structural_breakdown: '前两年多地上马具身智能训练场，但各家坐标系定义、多相机帧同步精度、关节力矩记录格式互不兼容，投入不少资金却产出许多无法跨厂复用的数据。统一建场与采数标准，核心是给公共训练场设立统一的数据验收标尺。',
      cross_check: '不符合国家行标时间戳与力矩元数据要求的外包遥操作数据，后续很难进入公共数据集采购与合规模型训练库。',
      essence_takeaway: '这两项行标实质是给各地训练场建设划定统一验收质量线，避免低质量重复采数浪费预算。',
      date: '2026-12-24',
    },
    {
      id: 'case-ota-audit-mandatory',
      title: '头部机队每几分钟下发一次模型权重，为什么中国指南新增“算法迭代审计”、欧盟机械法规取消过渡期？',
      surface_phenomenon: '海外产线机队展示高频云端 OTA 更新能力的同时，中欧监管部门同步把“物理急停熔断”与“算法迭代审计”列为核心安全要求。',
      primary_chain: 'standard_to_policy',
      structural_breakdown: '传统工业机械臂固件几年不变，出厂做一次认证即可；而具身机器人每次 OTA 更新神经网络权重，都可能改变动作轨迹与碰撞风险。如果没有独立于 AI 主控芯片的硬件急停回路和每次权重升级的测试回滚台账，一次错误推送就可能导致整批产线停工伤人。',
      cross_check: '对照工信部首批 9 项强标立项与 2027-01-20 强制生效的欧盟新机械法规，硬件安全隔离与版本审计日志正成为国内外共同出厂门槛。',
      essence_takeaway: '2027 年起“模型能跑通”不等于“产品能合规交付”，硬件级急停保护与可回滚 OTA 台账将成为整机标配。',
      date: '2026-12-22',
    },
    {
      id: 'case-tops-myth-p99',
      title: '端侧芯片纸面算力 TOPS 翻倍、单步推理快 13 倍，为什么机械臂做完一整套动作总耗时只缩短 6%？',
      surface_phenomenon: '不少硬件选型只盯单帧推理毫秒数和芯片峰值 TOPS，以为换更大算力芯片就能成倍加快作业节拍。',
      primary_chain: 'tech_to_industry',
      structural_breakdown: 'EmbodiedPerf 1kHz 实测揭示了两个工程事实：第一，机械臂物理加减速移动占了总时间的 90% 以上，频繁小步调用抵消了单次低延迟；第二，等待机械臂移动期间芯片显存空载待机耗掉了 60%–81% 的电量，而且不隔离线程会让 50Hz 运控 P99 延迟跳到 21.9ms 引发机身失稳。',
      cross_check: '算上抓取失败重试后，成功率偏低的轻量模型每完成一件合格品的总耗电量反而高出 3.84 倍。',
      essence_takeaway: '芯片与控制器选型不能只看峰值 TOPS，必须按“运控线程隔离 P99、待机底噪功耗、每件合格品总电耗”三项指标实测。',
      date: '2026-12-24',
    },
  ],
  market_ledgers: {
    shipments: [
      {
        company: '宇树科技 (Unitree)',
        region: '中国',
        flagship_product: 'G1 / G1-D (轮式双臂) / H1',
        morphology: '双足人形 & 轮式升降双臂',
        claimed_narrative: '公开宣称全球人形出货量领先，科研教育与工业工位试点同步推进',
        verified_delivery: '年实际交付超千台级（以 G1 科研开发、高校教学与商演为主；轮式双臂 G1-D 已进汽配厂多工位实测）',
        customer_type: '全球高校实验室、AI 开发团队、商业展演及汽车零部件试点工厂',
        commercial_stage: '科研与开发机批量销售回款 + 工业轮式双臂产线试用',
        unit_economics: 'G1 基础版 9.9 万元起，标准化硬件毛利与现金回款清晰',
        evidence_tier: '供应链与公开交付交叉核实',
        essence_note: '靠强机电成本控制先占住全球科研开发硬件市场，工业场景务实推出轮式双臂 G1-D。',
        as_of: '2026-12',
        source_url: 'https://www.unitree.com/',
      },
      {
        company: '优必选 (UBTECH · 9880.HK)',
        region: '中国',
        flagship_product: 'Walker S1 / Walker S2',
        morphology: '双足工业人形 + 自主换电体系',
        claimed_narrative: '公开披露累计获多家车企超 500 台意向订单并推进多机协同进厂',
        verified_delivery: '港股财报与公告披露多批次车厂实训与交付，单厂十台至数十台级分拣搬运试点',
        customer_type: '比亚迪、吉利、东风柳汽、富士康、顺丰等制造与物流头部企业',
        commercial_stage: '头部车厂多工位实训向小批量产线采购过渡',
        unit_economics: '高客单价产线定制集成，同时参编 67 项核心国行标建立大客户准入优势',
        evidence_tier: '上市公司公告与车间实训披露',
        essence_note: '国内标准参编数量与车厂实训覆盖面居前，2027 年重点观察常规商业复购比例与交付毛利率。',
        as_of: '2026-12',
        source_url: 'https://www.ubtrobot.com/',
      },
      {
        company: '智元机器人 (AgiBot)',
        region: '中国',
        flagship_product: '远征 A2 / 灵犀 X1 / 精灵 G1',
        morphology: '双足人形 & 轮式双臂数采/作业机',
        claimed_narrative: '临港量产工厂累计下线破千台，开源真机数据集 AgiBot World',
        verified_delivery: '临港产线累计下线超千台（含自有大型真机数采训练场装机、政企展厅及制造客户交付批次）',
        customer_type: '自有与合作数采训练场、汽车与电子制造客户、政企展厅',
        commercial_stage: '千台级工厂自产组装验证 + 轮式工业机型客户导入',
        unit_economics: '通过自研核心关节模组降低物料成本，用规模化真机数采场支撑模型迭代',
        evidence_tier: '产线下线实录与开源数据集核实',
        essence_note: '评估其 2027 年商业进度时，重点区分“自建训练场内部装机数”与“外部客户买断交付数”。',
        as_of: '2026-12',
        source_url: 'https://www.agibot.com/',
      },
      {
        company: '银河通用 (Galbot)',
        region: '中国',
        flagship_product: 'Galbot G1 (轮式双臂折叠本体)',
        morphology: '轮式全向底盘 + 折叠升降双臂',
        claimed_narrative: '与连锁药店及即时零售仓签署数千家门店分阶段部署合作',
        verified_delivery: '北京等城市多家 24 小时智慧药房常态化夜间值守拣药，车厂料箱搬运同步实测',
        customer_type: '连锁药房夜间闪电仓、即时零售前置仓、汽车主机厂',
        commercial_stage: '垂直零售闪电仓夜间替代人工小批量常态运营',
        unit_economics: '省去双足高成本，轮式双臂在 24 小时药房夜班具备明确的人力替代回本账',
        evidence_tier: '线下在岗门店实测核实',
        essence_note: '坚持“合成仿真预训练 + 轮式双臂 + 标准货架药盒拣选”路线，场景边界清晰。',
        as_of: '2026-12',
        source_url: 'https://www.galbot.com/',
      },
      {
        company: '中联重科 (Zoomlion · 工程装备智能化)',
        region: '中国',
        flagship_product: '智能挖掘机 ZE145GUB / 无人矿卡集群',
        morphology: '通用感知控制模块 + 重载工程装备/工业人形双线',
        claimed_narrative: '将具身感知与运动控制模块装入矿山与土方机械实现规模商用',
        verified_delivery: '新疆、内蒙露天矿超百台无人矿卡常态编组运行（出勤率 95%+），自动修坡挖机实现客户交付',
        customer_type: '大型露天煤矿、基建施工承包商、自有智能制造车间',
        commercial_stage: '重载特种作业场景批量商业回款',
        unit_economics: '高危矿区三班倒替代高薪司机，12–18 个月即可收回智能化改装增量投入',
        evidence_tier: '上市公司运营数据核实',
        essence_note: '印证了技术进产业的一条务实路径：先把具身控制能力装进能直接产生现金流的成熟工程装备。',
        as_of: '2026-12',
        source_url: 'https://www.zoomlion.com/',
      },
      {
        company: 'Figure AI',
        region: '美国',
        flagship_product: 'Figure 02 / Figure 03 (Helix VLA)',
        morphology: '双足通用人形',
        claimed_narrative: '公开提及未来四年十万台量产目标并签约第二家大型企业客户',
        verified_delivery: '宝马斯帕坦堡工厂等车间数十台至百台级机队闭环测试与高频权重更新验证',
        customer_type: 'BMW 汽车钣金/焊装车间及北美头部物流与制造大客户',
        commercial_stage: '头部工业大客户驻场机队连续运行爬坡期',
        unit_economics: '高额融资支撑自建产线与端到端 Helix 模型研发，单机连续无故障工时持续提升',
        evidence_tier: '客户车间实拍与工程披露',
        essence_note: '北美软硬一体代表团队，重点跟踪其第 2、第 3 家外部客户的实际扩编台数。',
        as_of: '2026-12',
        source_url: 'https://www.figure.ai/',
      },
      {
        company: 'Agility Robotics',
        region: '美国',
        flagship_product: 'Digit',
        morphology: '反向膝双足移动操作机器人（专用托举末端，无五指手）',
        claimed_narrative: 'RoboFab 工厂建成年产万台规划产能',
        verified_delivery: 'GXO Logistics 履约仓正式签署多年期 RaaS 付费合同在岗运行（数十台级常态搬运标准料箱）',
        customer_type: 'GXO 第三方物流仓（Spanx 履约产线）、舍弗勒及亚马逊测试仓',
        commercial_stage: '全球较早跑通多年期 RaaS 正式商业合同的双足物流机型',
        unit_economics: 'RaaS 月租约 $8,500 加部署费，对比北美仓库两班倒高流失率人工具备约 2 年回本潜力',
        evidence_tier: '客户财报与正式 RaaS 商业合同核实',
        essence_note: '注意“工厂规划产能万台”不等于“实际出货万台”；务实之处在于砍掉复杂五指手，专注标准料箱搬运。',
        as_of: '2026-12',
        source_url: 'https://agilityrobotics.com/',
      },
      {
        company: 'Tesla',
        region: '美国',
        flagship_product: 'Optimus Gen 2 / Gen 3 (22自由度腱绳灵巧手)',
        morphology: '双足通用人形',
        claimed_narrative: '远期目标年产百万台、批量成本压到 2 万美元以内',
        verified_delivery: '特斯拉自有电池与整车工厂内部数十台至百台级在岗分拣测试，尚未向外部客户正式销售交付',
        customer_type: 'Tesla 自有超级工厂内部工位自用验证',
        commercial_stage: '内部车间实训与第 3 代灵巧手及执行器工程定型阶段',
        unit_economics: '依托车规供应链具备很强的远期降本能力，当前工程样机综合成本仍明显高于 2 万美元目标',
        evidence_tier: '股东大会与财报电话会核实',
        essence_note: '全球零部件定型重要参考标杆；2027 年重点盯外部首批交付时间表与 22 自由度灵巧手耐用寿命。',
        as_of: '2026-12',
        source_url: 'https://www.tesla.com/',
      },
    ],
    funding: {
      rotation_summary: [
        {
          layer: '01 · 跨机型具身基础模型与物理视频预测模型',
          trend: '资金向头部集中',
          share_hint: '单笔 $300M–$1B+ 大额融资集中在极少数核心实验室',
          essence: '投资机构看清纯外层软件微调缺少壁垒，大额资金集中流向拥有大规模真机预训练能力的头部模型团队。',
        },
        {
          layer: '02 · 轮式双臂与高投资回报率工序机型',
          trend: '明显升温',
          share_hint: '车企、物流与零售等产业方领投占比超过 55%',
          essence: '纯财务投资更重回本账，手握真实车间与仓库场景的产业投资方优先支持 18–24 个月能算清账的实用机型。',
        },
        {
          layer: '03 · 核心零部件（高倍率电芯/触觉传感/连接器/丝杠）',
          trend: '订单确定性高',
          share_hint: '一二级市场衔接最紧，收入与毛利最先兑现',
          essence: '不赌单一整机厂胜负，符合强制安全标准与高频损耗更换需求的上游零部件厂商订单最稳。',
        },
        {
          layer: '04 · 同质化跟随型纯双足整机项目',
          trend: '明显分化',
          share_hint: '缺少自有收入或大厂场景绑定的 B 轮后项目融资周期拉长 2 倍以上',
          essence: '单靠步态展示视频已很难拿到高估值，既无科研机销售现金流又无工厂复购的团队面临洗牌。',
        },
        {
          layer: '05 · 散装静态人工遥操作数采外包',
          trend: '快速降温',
          share_hint: '各地零散建设收缩，向符合国家行标的训练场集中',
          essence: '国家数采行标出台加上视频预训练效率提升，脱离产线闭环的纯人工摆拍数采场吸引力明显下降。',
        },
      ],
      deals: [
        {
          entity: 'Physical Intelligence (π)',
          region: '美国',
          layer: '跨机型具身动作模型',
          round_and_amount: 'Series A/B 累计超 $470M+',
          valuation_or_scale: '估值 $2.4B+ 头部梯队',
          key_backers: 'Jeff Bezos, Thrive Capital, Lux Capital, OpenAI 等',
          date: '2025—2026',
          essence_note: '押注跨机型通用动作模型（π0 / π0.5），重点验证多机型混合预训练在精细插装上的上限。',
          source_url: 'https://www.physicalintelligence.company/',
        },
        {
          entity: 'Figure AI',
          region: '美国',
          layer: '软硬一体通用人形',
          round_and_amount: 'Series B $675M 及后续大额战略融资',
          valuation_or_scale: '数十亿至百亿美元级估值',
          key_backers: 'Microsoft, NVIDIA, Jeff Bezos, Parkway Venture 等',
          date: '2025—2026',
          essence_note: '算力大厂与产业资金联合投入，重注软硬自研全栈与车厂驻场机队高频迭代。',
          source_url: 'https://www.figure.ai/',
        },
        {
          entity: 'Skild AI',
          region: '美国',
          layer: '通用机器人基础模型',
          round_and_amount: 'Series A $300M+',
          valuation_or_scale: '估值 $1.5B+',
          key_backers: 'Lightspeed, Coatue, SoftBank, Jeff Bezos 等',
          date: '2025—2026',
          essence_note: '聚焦跨足式与操作机器人的统一运动操作模型，体现硅谷对跨硬件控制软件层的定价预期。',
          source_url: 'https://www.skild.ai/',
        },
        {
          entity: '宇树科技 (Unitree)',
          region: '中国',
          layer: '高性价比整机与机电自研',
          round_and_amount: 'C 轮等累计十亿元级人民币融资',
          valuation_or_scale: '国内正向硬件销售现金流代表厂商',
          key_backers: '美团、金石投资、源码、深创投、北京机器人产业基金等',
          date: '2025—2026',
          essence_note: '一级市场少有的靠标准化整机批量出货实现自我造血、且具备全球开发者用户的本体企业。',
          source_url: 'https://www.unitree.com/',
        },
        {
          entity: '银河通用 (Galbot)',
          region: '中国',
          layer: '轮式双臂与合成仿真训练',
          round_and_amount: '天使及战略轮累计超十亿元人民币',
          valuation_or_scale: '国内轮式双臂商业落地代表团队',
          key_backers: '美团战投、北汽产投、商汤国香、讯飞基金、香港投资管理公司等',
          date: '2025—2026',
          essence_note: '即时零售与车企股东直接带真实场景入股，跑通“产业投资 + 夜间药房真实门店运营”模式。',
          source_url: 'https://www.galbot.com/',
        },
        {
          entity: '智元机器人 (AgiBot)',
          region: '中国',
          layer: '整机量产线与开源真机数据集',
          round_and_amount: '多轮战略融资累计十数亿元级',
          valuation_or_scale: '国内头部全栈团队',
          key_backers: '高瓴、奇绩创坛、比亚迪、上汽尚颀、软通动力、临港体系等',
          date: '2025—2026',
          essence_note: '车企与地方产业资金协同，通过自建工厂组装线与开源真机数据集扩大生态影响力。',
          source_url: 'https://www.agibot.com/',
        },
      ],
    },
    agi_spillover: [
      {
        milestone: 'GPT-6.3 Astra + ProDigi 代码自生成操作框架',
        org: 'ProDigi Research / Frontier LLM',
        date: '2026-12-24',
        impact_zone: '通用模型就能做',
        impact_level: '通用模型就能做',
        capability_leap: '无需动作网络微调，8分40秒自动编写控制工具函数后，在 120 项 57 关节双臂仿真任务中达到 94.2% 成功率。',
        absorbed_stack: '手写任务状态机、简单代码调用封装以及不做物理力控的纯语义任务拆解层，通用模型就能直接完成。',
        remaining_moat: '单回合中位等待 4分30秒应付不了零件动态滑移；毫秒级接触力控与端侧 50Hz 实时闭环仍是真机硬门槛。',
        source_url: 'https://arxiv.org/abs/2612.41434v1',
      },
      {
        milestone: 'W-WAM 未来帧视频监督动作模型对比实测',
        org: '北大 / 南科大 / NUS',
        date: '2026-12-24',
        impact_zone: '需要软硬结合改造',
        impact_level: '需要软硬结合改造',
        capability_leap: '严格对照实验证实：训练期加入未来帧视频预测可带来 +10.65~16.00 个百分点成功率提升，且随数据量扩大持续上升。',
        absorbed_stack: '只拿静态图文多模态模型直接接动作头、缺少物理状态变化预测的老一代训练方案竞争力明显下降。',
        remaining_moat: '需要软硬结合改造：训练期用视频学物理规律、推理期关掉视频生成直出动作（约 80ms），并配合真机接触微调。',
        source_url: 'https://arxiv.org/abs/2612.41454v1',
      },
      {
        milestone: 'Physical Intelligence π0.5 / π1 跨机型真机预训练',
        org: 'Physical Intelligence',
        date: '2026-12',
        impact_zone: '真机与物理硬门槛',
        impact_level: '真机与物理硬门槛',
        capability_leap: '在真机圆柱体精密插装三类人为强干扰测试中保持 68.3% 完成率（无具身预训练对照组几乎为零），具备现场出错后自主重抓能力。',
        absorbed_stack: '单一固定工位录制几十条轨迹训练出的单任务脚本模型，很难在抗干扰泛化上与之竞争。',
        remaining_moat: '真机与物理硬门槛：必须依靠大批量在岗部署机队长期积累的真实接触失败与人工纠正数据。',
        source_url: 'https://www.youtube.com/watch?v=ZEheHVY89Iw',
      },
      {
        milestone: 'NVIDIA Cosmos 物理仿真工具链 + GR00T + OpenShell 硬件沙箱',
        org: 'NVIDIA',
        date: '2026-12',
        impact_zone: '需要软硬结合改造',
        impact_level: '需要软硬结合改造',
        capability_leap: '把合成物理视频生成、基础人形步态控制与硬件级安全审批沙箱做成标准化开发底座。',
        absorbed_stack: '中小型整机厂无需再从零搭建基础物理仿真管线和入门级步态训练框架。',
        remaining_moat: '特定工业工序最后一公里的力触觉标定、高一致性低成本硬件制造与客户车间驻场运维经验。',
        source_url: 'https://www.youtube.com/watch?v=RW2ExRs1U3o',
      },
    ],
  },
  policy_via_standards: [
    {
      id: 'pol-01-heterogeneous-legitimacy',
      policy_intent_title: '单列“CB 异构肢体”：给轮式双臂与非双足实用机型打开政企招标与采购目录',
      surface_standard_signal: '工信部等九部门《国家人形机器人产业标准体系建设指南（2026版）》在 C 板块将 CB 异构肢体与 CA 类人肢体并列。',
      underlying_policy_goal: '纠偏各地招商与采购“只看双足外观”的倾向，引导技改资金、首台（套）支持与国企订单投向 2027 年真能进厂干活算清账的轮式双臂及复合机型。',
      beneficiaries_and_barriers: '直接利好轮式升降双臂（如 G1-D、Galbot 等）及工程作业机型参与招投标；仅靠仿人外形但缺少工位作业效率的样机不再有目录排他优势。',
      linked_standard_codes: ['工信部联科〔2026〕285号', 'GB/Z 312-2026'],
    },
    {
      id: 'pol-02-data-consolidation',
      policy_intent_title: '“建场 + 采数”两项行标配套推进：统一全国训练场数据验收标准，减少低质重复采数',
      surface_standard_signal: '《人形机器人 训练场构建技术规范》（42 家起草）已发布，《人形机器人 数据采集技术要求》（66 家参编）进入报批公示。',
      underlying_policy_goal: '解决各地训练场数据格式不统一、缺少关节力矩与精确同步时间戳导致数据无法跨厂复用的问题，为高质量数据集共享与国家评测铺路。',
      beneficiaries_and_barriers: '参编创新中心与头部整机厂对齐了统一数据格式；不符合行标元数据规范的零散遥操作外包数据将很难进入公共采购库。',
      linked_standard_codes: ['SJ/T 12353-2026', '2026-0576T-SJ'],
    },
    {
      id: 'pol-03-mandatory-redlines',
      policy_intent_title: '首批 9 项强制性国标立项 + 硬件急停/算法审计：用强制安全门槛淘汰无安全冗余的拼装机',
      surface_standard_signal: '工信部启动电气安全、信息安全等 9 项人形机器人强制性国标（GB）立项，九部门指南明确写入硬件级急停保护与算法迭代审计。',
      underlying_policy_goal: '在机器人批量进入商场公共空间与工厂人机混流工位前划清法定安全红线，防止严重伤人或网络失控事故影响行业落地。',
      beneficiaries_and_barriers: '要求整机电路板预留独立于 AI 主控的硬件急停回路、安全加密芯片与 OTA 可回滚日志；缺少功能安全正向设计的产品将无法获准上市销售。',
      linked_standard_codes: ['GQTAQZQ0435-2026', '2026004466', '工信部联科〔2026〕285号'],
    },
    {
      id: 'pol-04-coalition-discourse',
      policy_intent_title: '189 项核心标准起草名单分布：头部整机厂、国家级检测院所与通信算力企业共同定标',
      surface_standard_signal: '库内 189 项核心标准中有 115 项处于报批审批阶段，优必选、电子标准院、中兴、北自所、上海/北京人形中心、信通院、小米、宇树参编数量居前。',
      underlying_policy_goal: '让拥有真实产线测试数据的整机厂与第三方检测院所共同制定测试方法与分级指标，把经过工程验证的参数转化为行业通用验收门槛。',
      beneficiaries_and_barriers: '在尚未挂网专项标准的 9 个空白子门类（如中试验证、开源开放、能效回收等）提前联合院所提交团标或行标草案的企业，仍有机会参与规则制定。',
      linked_standard_codes: ['GB/Z 312-2026', '2026006743'],
    },
    {
      id: 'pol-05-dual-track-trade-wall',
      policy_intent_title: '欧盟机械法规 (EU) 2023/1230 零过渡期生效 + AI 法案：出海欧洲必须提前准备双轨认证',
      surface_standard_signal: '2027-01-20 起欧盟新机械法规全面强制取代旧机械指令，叠加 ISO 10218:2025 功能安全/网络安全要求及 EU AI Act 高风险安全组件评估。',
      underlying_policy_goal: '欧盟将 AI 自主控制安全评估、软件物料清单（SBOM）与防篡改控制链路绑进 CE 强制认证，实质提高了进口机器人进入欧洲车间的合规门槛。',
      beneficiaries_and_barriers: '在研发阶段同步按“国内 GB/SJ + 国际 ISO 10218:2025 / UN 38.3”双轨准备测试文档的整机厂，能更快拿下海外工业订单。',
      linked_standard_codes: ['Regulation (EU) 2023/1230', 'ISO 10218-1/-2:2025', 'EU AI Act (EU) 2024/1689', 'UN 38.3'],
    },
  ],
};

/* 2026 Nine-Ministry Humanoid & Embodied AI Standard System (工信部联科〔2026〕285号)
 * 6 Pillars (A–F) & 50 Subcategories (AA–FH) client-side deterministic specification
 */
export const TAXONOMY_PILLARS_SPEC = [
  {
    code: 'A',
    name: '基础共性',
    desc: '术语定义、分类分级、数字身份、中试验证、测试评估与可靠性通用要求',
    subcategories: [
      { code: 'AA', name: '术语与定义', rx: /术语|定义|词汇|通则/ },
      { code: 'AB', name: '分类分级', rx: /分类分级|智能化分级|能力分级|等级划分|GB\/Z\s*312/ },
      { code: 'AC', name: '产品数字身份', rx: /数字身份|标识解析|编码规则|一机一码|追溯码|身份标识/ },
      { code: 'AD', name: '中试与概念验证', rx: /中试|概念验证|试验验证平台/ },
      { code: 'AE', name: '测试与评估', rx: /测试方法|性能测试|评测方法|试验方法|评价指标/ },
      { code: 'AF', name: '可靠性与可维修性', rx: /可靠性|耐久性|寿命|可维修|平均无故障|环境适应性/ },
      { code: 'AG', name: '开源开放', rx: /开源|开放社区|软硬件协同开源/ },
      { code: 'AH', name: '可持续发展', rx: /绿色|低碳|回收|能效评价|可持续/ },
      { code: 'AI', name: '其他基础共性', rx: /标准化工作导则|体系建设指南|285号/ },
    ],
  },
  {
    code: 'B',
    name: '类脑与智算',
    desc: '大小脑协同计算、训练场与全流程数据、基础模型、世界模型与多机协同',
    subcategories: [
      { code: 'BA', name: '智能计算', rx: /智算|智能计算|算力调度|端云协同计算/ },
      { code: 'BB', name: '数据采集与治理', rx: /数据采集|训练场|数据集|数据标注|数据格式|12353|0576T/ },
      { code: 'BC', name: '基础模型', rx: /基础模型|多模态大模型|视觉语言动作|VLA/ },
      { code: 'BD', name: '世界模型', rx: /世界模型|物理仿真预测|状态预测|2026006743/ },
      { code: 'BE', name: '智能中间层', rx: /中间层|技能编排|策略接口|动作原子/ },
      { code: 'BF', name: '开发平台与工具链', rx: /开发平台|工具链|模型训练框架|编译部署/ },
      { code: 'BG', name: '垂类专用模型', rx: /专用模型|工业智能模型|行业模型/ },
      { code: 'BH', name: '通用具身模型', rx: /通用模型|具身智能模型|跨本体泛化/ },
      { code: 'BI', name: '类脑智能应用', rx: /类脑|运动小脑|全身运控|反射控制/ },
      { code: 'BJ', name: '群体智能', rx: /群体智能|多机协同决策|集群调度/ },
      { code: 'BK', name: '其他类脑与智算', rx: /认知推理|知识图谱构建/ },
    ],
  },
  {
    code: 'C',
    name: '肢体与部组件',
    desc: '类人肢体、异构肢体、多模态感知、灵巧手执行器、高倍率电池与盲插连接器',
    subcategories: [
      { code: 'CA', name: '类人肢体', rx: /上肢|下肢|双足|躯干|仿人机械臂/ },
      { code: 'CB', name: '异构肢体', rx: /异构肢体|轮足|轮式双臂|复合移动底盘/ },
      { code: 'CC', name: '感知部组件', rx: /传感器|触觉|电子皮肤|六维力|激光雷达|深度相机|视觉传感/ },
      { code: 'CD', name: '末端执行器与灵巧手', rx: /灵巧手|末端执行器|夹爪|仿生手/ },
      { code: 'CE', name: '关节与致动模组', rx: /关节模组|一体化关节|减速器|丝杠|空心杯电机|致动器|腱绳/ },
      { code: 'CF', name: '通信模组', rx: /通信模组|总线通信|无线通信|网络质量.*具身/ },
      { code: 'CG', name: '端侧芯片模组', rx: /芯片模组|端侧计算芯片|主控板|SoC/ },
      { code: 'CH', name: '能源与电池模组', rx: /电池|锂离子|电源管理|快充|换电|电芯|UN\s*38\.3/ },
      { code: 'CI', name: '连接模组与线束', rx: /连接器|盲插|线束|机电元件|RMA|RMC|RMD|RMJ/ },
      { code: 'CJ', name: '其他肢体与部组件', rx: /结构材料|轻量化材料|散热组件/ },
    ],
  },
  {
    code: 'D',
    name: '整机与系统',
    desc: '整机通用技术条件、软硬件接口中间件、实时操作系统、仿真平台与人机交互',
    subcategories: [
      { code: 'DA', name: '通专整机技术要求', rx: /人形机器人\s*通用技术|整机技术条件|整机性能/ },
      { code: 'DB', name: '接口与中间件', rx: /软件接口|硬件接口|中间件|ROS|DDS/ },
      { code: 'DC', name: '实时操作系统', rx: /操作系统|实时内核|RTOS/ },
      { code: 'DD', name: '设计与仿真平台', rx: /仿真平台|数字孪生|物理引擎|URDF/ },
      { code: 'DE', name: '应用软件与软件商店', rx: /应用软件|技能商店|软件包分发/ },
      { code: 'DF', name: '设备互联与多机协同', rx: /互联互通|设备协同|产线集成接口/ },
      { code: 'DG', name: '人—机—环自然交互', rx: /人机交互|语音交互|无障碍|触觉交互|情感交互/ },
      { code: 'DH', name: '其他整机与系统', rx: /远程遥操作|运维诊断系统/ },
    ],
  },
  {
    code: 'E',
    name: '应用',
    desc: '制造业工位导入、商业与民生服务、高危特种作业及新兴场景应用规范',
    subcategories: [
      { code: 'EA', name: '工业制造领域', rx: /工业应用|汽车制造|装配作业|物流搬运|巡检运维|工业机器人/ },
      { code: 'EB', name: '民生与商业服务', rx: /家庭服务|养老|护理|导览|文旅|商业服务|教育机器人/ },
      { code: 'EC', name: '特种作业领域', rx: /特种机器人|应急救援|消防|矿山|核电|极地|防爆/ },
      { code: 'ED', name: '其他新兴应用场景', rx: /农业应用|科研教学场景|商业航天辅助/ },
    ],
  },
  {
    code: 'F',
    name: '安全伦理',
    desc: '贯穿全生命周期的强制安全总则、硬件急停熔断、数据隐私、算法审计与治理要求',
    subcategories: [
      { code: 'FA', name: '安全总则', rx: /安全要求|安全规范|安全通则|ISO\s*10218|GB\s*11291/, mandatoryHint: true },
      { code: 'FB', name: '物理本体与电气安全', rx: /电气安全|机械安全|物理熔断|急停|防夹|电磁兼容|EMC|功能安全/, mandatoryHint: true },
      { code: 'FC', name: '网络与数据安全', rx: /网络安全|数据安全|个人信息|隐私保护|数据出境|信息安全/, mandatoryHint: true },
      { code: 'FD', name: '模型与算法安全', rx: /算法安全|模型安全|算法迭代审计|OTA|自主决策可控|幻觉防护/, mandatoryHint: true },
      { code: 'FE', name: '行为与人机协作安全', rx: /协作安全|碰撞力|动态限速|行为边界|15066/, mandatoryHint: true },
      { code: 'FF', name: '应用场景安全', rx: /应用安全|作业现场安全|公共场所运行安全/ },
      { code: 'FG', name: '科技伦理与社会治理', rx: /伦理|治理|内容标识|未成年人保护|AI\s*Act/ },
      { code: 'FH', name: '其他安全与合规', rx: /供应链安全|安全评估认证/ },
    ],
  },
];

export const COMPLIANCE_DEFAULTS = {
  morphologies: [
    { id: 'biped_humanoid', label: '双足通用人形整机' },
    { id: 'wheeled_dual_arm', label: '轮式升降双臂 / 异构肢体' },
    { id: 'dexterous_hand', label: '灵巧手与末端执行器' },
    { id: 'industrial_mobile', label: '工业移动操作与重载装备' },
    { id: 'service_interactive', label: '家庭 / 文旅 / 商业交互' },
  ],
  markets: [
    { id: 'cn', label: '中国大陆准入（国标 / 行标 / 强标）' },
    { id: 'eu', label: '欧盟出海（EU AI Act / ISO / 机械法规）' },
    { id: 'global', label: '北美与国际通用（ISO / IEEE / UN）' },
  ],
  subsystems: [
    { id: 'safety_electrical', label: '硬件急停、电气与机械安全' },
    { id: 'battery_power', label: '高倍率动力电芯与运输合规' },
    { id: 'model_ota', label: '端侧模型、世界模型与算法迭代审计' },
    { id: 'data_training', label: '训练场构建与多模态数据采集' },
    { id: 'actuators_connectors', label: '关节模组、腱绳传动与盲插连接器' },
  ],
  rules: [
    {
      rule_id: 'CN-FB-ELEC-01',
      title: '强制性电气安全、绝缘耐压与独立硬件急停熔断回路',
      severity: 'mandatory',
      morphologies: ['biped_humanoid', 'wheeled_dual_arm', 'industrial_mobile', 'service_interactive'],
      markets: ['cn'],
      subsystems: ['safety_electrical'],
      pillar_code: 'FB',
      action: '配置不依赖端侧主控软件的硬件级急停（E-Stop）与过流物理熔断回路，完成绝缘电阻、漏电流与 EMC 摸底测试，跟进工信部首批 9 项人形机器人强标立项技术指标。',
      standard_refs: [
        { code: 'GQTAQZQ0435-2026', title: '人形机器人 电气安全要求（工信部首批 9 项强标立项序列）', status: '立项', org: '工业和信息化部' },
        { code: 'GB 11291.1-2011', title: '工业环境用机器人 安全要求 第1部分：机器人', status: '现行', org: '全国自动化系统与集成标委会' },
      ],
    },
    {
      rule_id: 'CN-FE-MECH-02',
      title: '双足跌倒失稳保护、动态碰撞限力与关节防夹范围验证',
      severity: 'mandatory',
      morphologies: ['biped_humanoid', 'service_interactive'],
      markets: ['cn'],
      subsystems: ['safety_electrical'],
      pillar_code: 'FE',
      action: '建立断电抱闸/阻尼缓降与跌倒姿态保护策略；对人机近距接触区域做准静态夹持力与瞬态碰撞冲击标定。',
      standard_refs: [
        { code: '工信部联科〔2026〕285号·FB/FE', title: '国家人形机器人产业标准体系建设指南（2026版）物理本体与行为安全', status: '现行', org: '工信部等九部门' },
        { code: 'GB/T 36008-2018', title: '机器人与机器人装备 协作机器人', status: '现行', org: 'SAC/TC591' },
      ],
    },
    {
      rule_id: 'CN-FD-OTA-03',
      title: '端侧模型权重 OTA 签名验签、50Hz 运控算力隔离与算法迭代审计台账',
      severity: 'mandatory',
      morphologies: ['biped_humanoid', 'wheeled_dual_arm', 'dexterous_hand', 'industrial_mobile', 'service_interactive'],
      markets: ['cn'],
      subsystems: ['model_ota'],
      pillar_code: 'FD',
      action: '将高层视觉动作模型推理与底层 50Hz–1kHz 运控线程隔离调度（确保控制 P99 < 10ms），建立每次模型权重下发的版本号、评测集通过率与秒级回滚审计日志。',
      standard_refs: [
        { code: '2026006743', title: '工业智能模型与系统 世界模型 第3部分：核心能力与分级要求', status: '拟立项', deadline: '2027-01-01', org: 'SAC/TC28' },
        { code: '工信部联科〔2026〕285号·FD', title: '模型算法安全：自主决策可控与算法迭代审计要求', status: '现行', org: '工信部等九部门' },
      ],
    },
    {
      rule_id: 'CN-BB-DATA-04',
      title: '训练场真机采集数据字段对齐、个人生物信息脱敏与场内安全规范',
      severity: 'high',
      morphologies: ['biped_humanoid', 'wheeled_dual_arm', 'dexterous_hand', 'service_interactive'],
      markets: ['cn'],
      subsystems: ['data_training'],
      pillar_code: 'BB',
      action: '按行业统一帧同步时间戳、关节力矩/触觉记录与坐标系元数据规范组织数采管线；涉人脸/声纹/家庭环境图像须在边缘侧完成匿名化脱敏。',
      standard_refs: [
        { code: '2026-0576T-SJ', title: '人形机器人 数据采集技术要求（66家起草报批公示）', status: '正在审批', deadline: '2027-01-21', org: 'HEIS / 工信部电子标准院' },
        { code: 'SJ/T 12353-2026', title: '人形机器人 训练场构建技术规范', status: '已发布', org: '工业和信息化部' },
      ],
    },
    {
      rule_id: 'CN-AB-GRADE-05',
      title: '整机智能化能力分级对标与异构肢体分类备案',
      severity: 'recommended',
      morphologies: ['biped_humanoid', 'wheeled_dual_arm', 'industrial_mobile', 'service_interactive'],
      markets: ['cn'],
      subsystems: ['model_ota', 'safety_electrical'],
      pillar_code: 'AB',
      action: '对照国标《分类分级指南》与工信部智能化分级条款明确产品所处自主等级（L1–L5），避免招标技术偏离；轮式双臂产品按 CB 异构肢体类目建立企标映射。',
      standard_refs: [
        { code: 'GB/Z 312-2026', title: '人形机器人 分类分级指南', status: '现行', org: '全国机器人标准化技术委员会' },
      ],
    },
    {
      rule_id: 'CN-CI-CONN-06',
      title: '高动态腕部/前臂盲插连接器与一体化关节寿命可靠性验证',
      severity: 'recommended',
      morphologies: ['biped_humanoid', 'wheeled_dual_arm', 'dexterous_hand'],
      markets: ['cn', 'global'],
      subsystems: ['actuators_connectors'],
      pillar_code: 'CI',
      action: '针对肩、肘、腕高频弯折与模块化快换接口，依据仿生机器人盲插连接器系列行标验证插拔寿命、抗振微动磨损与传动间隙一致性。',
      standard_refs: [
        { code: '拟立项·连接器1-5部分', title: '仿生机器人用连接器 第1-5部分（通用要求及 RMA/RMC/RMD/RMJ 系列）', status: '拟立项', deadline: '2027-01-16', org: '电子设备用机电元件口' },
      ],
    },
    {
      rule_id: 'ALL-CH-BATT-07',
      title: '高倍率脉冲放电动力电池包 BMS 保护与 UN 38.3 跨境海空运强制认证',
      severity: 'mandatory',
      morphologies: ['biped_humanoid', 'wheeled_dual_arm', 'industrial_mobile', 'service_interactive'],
      markets: ['cn', 'eu', 'global'],
      subsystems: ['battery_power'],
      pillar_code: 'CH',
      action: '针对 180A–280A 瞬态起停脉冲放电工况验证电芯温升、热失控阻隔与跌落冲击；整机样机出境参展或批量海空运前必须取得每批次 UN 38.3 测试摘要。',
      standard_refs: [
        { code: 'UN 38.3', title: '联合国《关于危险货物运输的建议书·试验和标准手册》第 38.3 节锂电池强制试验', status: '现行', org: 'UNECE', url: 'https://unece.org/transport/dangerous-goods' },
        { code: 'GB 31241 / IEC 62133-2', title: '便携式与动力锂离子电池和电池组安全技术规范', status: '现行', org: '国家市场监督管理总局 / IEC' },
      ],
    },
    {
      rule_id: 'EU-FA-MACH-08',
      title: '欧盟新机械法规 (EU) 2023/1230 与 ISO 10218-1/-2:2025 功能安全及网络安全红线',
      severity: 'mandatory',
      morphologies: ['biped_humanoid', 'wheeled_dual_arm', 'dexterous_hand', 'industrial_mobile'],
      markets: ['eu', 'global'],
      subsystems: ['safety_electrical', 'actuators_connectors'],
      pillar_code: 'FA',
      action: '2027年1月20日起欧盟机械法规 (EU) 2023/1230 全面强制取代旧机械指令 2006/42/EC；须同步满足新版 ISO 10218:2025 功能安全 PL=d / SIL 2 及防恶意篡改控制链路要求。',
      standard_refs: [
        { code: 'Regulation (EU) 2023/1230', title: 'EU Machinery Regulation（2027-01-20 强制生效，含自主移动与AI安全组件）', status: '即将实施', deadline: '2027-01-20', org: 'European Union', url: 'https://eur-lex.europa.eu/eli/reg/2023/1230/oj' },
        { code: 'ISO 10218-1/-2:2025', title: 'Robotics — Safety requirements Part 1 (Robots) & Part 2 (Robot systems & integration)', status: '现行', org: 'ISO/TC 299', url: 'https://www.iso.org/standard/73933.html' },
      ],
    },
    {
      rule_id: 'EU-FG-AIACT-09',
      title: '欧盟 AI Act 高风险安全组件合格评定与生成式多模态交互禁令合规',
      severity: 'mandatory',
      morphologies: ['biped_humanoid', 'wheeled_dual_arm', 'service_interactive'],
      markets: ['eu'],
      subsystems: ['model_ota', 'data_training'],
      pillar_code: 'FG',
      action: '作为机械安全组件的端侧 AI 系统须建立风险管理文档、训练数据治理摘要与人工监督接管接口；搭载语音/视觉生成模型的导览与家庭机器人须落实 Art. 5 违法内容生成拦截。',
      standard_refs: [
        { code: 'EU AI Act (EU) 2024/1689', title: 'European Artificial Intelligence Act (Art. 5 禁令及 Annex I 高风险机械 AI 组件条款)', status: '正在审批', deadline: '2027-01-08', org: 'European Commission', url: 'https://eur-lex.europa.eu/eli/reg/2024/1689/oj' },
      ],
    },
    {
      rule_id: 'GLB-FE-COLLAB-10',
      title: '人机协作功率与力限制（PFL）生物力学阈值及末端夹爪断电保持校核',
      severity: 'high',
      morphologies: ['dexterous_hand', 'wheeled_dual_arm', 'biped_humanoid', 'industrial_mobile'],
      markets: ['eu', 'global', 'cn'],
      subsystems: ['safety_electrical', 'actuators_connectors'],
      pillar_code: 'CD',
      action: '灵巧手与夹爪须消除锐边剪切点，验证断电/气源中断时负载防坠落机械自锁（如永磁或蜗轮自锁），并按人体 29 个部位疼痛阈值限制接触压强与速度。',
      standard_refs: [
        { code: 'ISO/TS 15066', title: 'Robots and robotic devices — Collaborative robots (Biomechanical force & pressure limits)', status: '现行', org: 'ISO/TC 299', url: 'https://www.iso.org/standard/62996.html' },
      ],
    },
  ],
};

export const AI_PROTOCOL_ENDPOINTS = [
  {
    path: '/llms.txt',
    format: 'Markdown · Index',
    title: 'llms.txt 站点结构目录',
    desc: '遵循 llmstxt.org 规范的精简目录，方便 Claude、ChatGPT、Perplexity 与本地脚本快速定位行业判断、出货台账与标准索引。',
  },
  {
    path: '/llms-full.txt',
    format: 'Markdown · Corpus',
    title: 'llms-full.txt 单文件公开资料汇总',
    desc: '汇总四条分析主线、厂商实际出货与融资台账、关键辩题正反实证、50 子门类标准体系与公开标准摘要。',
  },
  {
    path: '/data/standards.json',
    format: 'JSON · Standards',
    title: '国家与行业标准公开全库快照',
    desc: '免费开放全部 189 项核心标准、起草单位名单、历次生命周期节点、18 项正在公示截止窗口与归口标委会统计。',
  },
  {
    path: '/data/framework.json',
    format: 'JSON · Framework',
    title: '行业判断、每小时汇总与出货融资台账',
    desc: '结构化输出赛道逐项判断、全球与中国厂商实际交付对比台账、投融资动向、政策解读与各栏目最新动态汇总。',
  },
  {
    path: '/data/theses.json',
    format: 'JSON · Theses',
    title: '核心辩题与正反方实证库',
    desc: '结构化收录模型路线、世界模型、端侧算力、硬件构型、订单核实与投资回报周期辩题及 2027 跟踪指标。',
  },
  {
    path: '/data/taxonomy.json',
    format: 'JSON · Taxonomy',
    title: '九部门标准体系 6 板块 50 子门类数据',
    desc: '结构化输出《国家人形机器人产业标准体系建设指南（2026版）》A–F 六大板块、50 子门类在研标准分布、空白子门类与产品合规规则库。',
  },
  {
    path: '/feed.xml',
    format: 'Atom 1.0 · XML',
    title: 'Atom / RSS 动态订阅源',
    desc: '支持 RSS 阅读器、飞书群机器人与自动化脚本订阅最新入库模型论文、产业融资事件、部委政策与标准公示。',
  },
  {
    path: '/openapi.json',
    format: 'OpenAPI 3.1.0',
    title: 'REST API v1 接口定义文件',
    desc: '完整描述 /api/v1/standards、/api/v1/framework、/api/v1/market 等公开端点参数与返回字段结构。',
  },
];

export const MCP_TOOLS_CATALOG = [
  { name: 'radar_framework_diagnose', args: 'diagnosis?, chain?', desc: '查询行业判断：四条分析主线、热门赛道落地进度分类与典型问题拆解' },
  { name: 'radar_market_ledger', args: 'section?, query?', desc: '检索全球与中国本体厂商实际出货交付台账、一二级投融资动向与大模型能力边界' },
  { name: 'radar_search', args: 'query, track?, status?, limit?', desc: '多条件检索技术论文、产业融资、部委政策、国家与行业标准及人物访谈' },
  { name: 'radar_theses', args: 'category?, query?', desc: '检索核心路线辩题、支持与反方实证出处及 2027 跟踪指标' },
  { name: 'radar_latest_digest', args: 'period?', desc: '读取最新免费专题报告与周期周报摘要结论' },
  { name: 'radar_deadlines', args: 'max_days?', desc: '获取正在公示的政策与标准拟立项/报批截止倒计时清单' },
  { name: 'radar_standard_detail', args: 'id_or_code', desc: '按文号、标准号或条目 ID 查询完整起草单位名单与历次生命周期节点' },
  { name: 'radar_taxonomy_matrix', args: 'pillar?, filter?', desc: '查询九部门标准体系 A–F 六大板块与 50 子门类分布及标准空白区' },
  { name: 'radar_compliance_check', args: 'morphology, market, subsystems[]', desc: '按机器人构型、目标市场与关键子系统生成产品强制安全与合规核对清单' },
  { name: 'radar_coalition_org', args: 'org_name', desc: '反查指定整机厂、检测院所或标委会参编/归口的全部核心标准明细' },
];

export const PLAYGROUND_ENDPOINTS = [
  { path: '/api/v1/pulse', label: 'GET /api/v1/pulse — 最新动态概览、各栏目计数与最新入库动态' },
  { path: '/api/v1/standards', label: 'GET /api/v1/standards — 公开标准全库检索与起草单位统计' },
  { path: '/api/v1/framework', label: 'GET /api/v1/framework — 行业判断与热门赛道落地进度分类' },
  { path: '/api/v1/market?section=shipments', label: 'GET /api/v1/market?section=shipments — 全球与中国厂商实际出货对比台账' },
  { path: '/api/v1/theses', label: 'GET /api/v1/theses — 核心辩题与正反方实证库' },
  { path: '/api/v1/taxonomy', label: 'GET /api/v1/taxonomy — 九部门标准体系 6 大板块 50 子门类数据' },
  { path: '/api/v1/compliance?morphology=biped_humanoid&market=cn', label: 'GET /api/v1/compliance?morphology=biped_humanoid&market=cn — 产品准入合规自检接口' },
  { path: '/api/v1/deadlines', label: 'GET /api/v1/deadlines — 正在公示截止倒计时清单' },
];

export const SUBSCRIPTION_TIERS = [
  { id: 'free', name: '全站免费开放', price_cny: 0, period: '永久', seats: 1 },
  { id: 'pro_annual', name: '深度研报个人订阅', price_cny: 299, period: '年', seats: 1 },
  { id: 'team_enterprise', name: '机构研报与团队版', price_cny: 2999, period: '年', seats: 10 },
];

export const EDITORIAL_POSTER_FALLBACK_SVG =
  "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 640 360'%3E" +
  "%3Crect width='640' height='360' fill='%23111215'/%3E" +
  "%3Cg stroke='%231F2128' stroke-width='1'%3E" +
  "%3Cline x1='0' y1='90' x2='640' y2='90'/%3E%3Cline x1='0' y1='180' x2='640' y2='180'/%3E%3Cline x1='0' y1='270' x2='640' y2='270'/%3E" +
  "%3Cline x1='160' y1='0' x2='160' y2='360'/%3E%3Cline x1='320' y1='0' x2='320' y2='360'/%3E%3Cline x1='480' y1='0' x2='480' y2='360'/%3E" +
  "%3C/g%3E" +
  "%3Ccircle cx='320' cy='180' r='96' fill='none' stroke='%232A2C35' stroke-width='1' stroke-dasharray='4 4'/%3E" +
  "%3Ccircle cx='320' cy='180' r='62' fill='none' stroke='%23E28B5B' stroke-width='1.6' stroke-opacity='0.82'/%3E" +
  "%3Ctext x='32' y='42' fill='%23E28B5B' font-family='monospace' font-size='12' letter-spacing='2'%3EVIDEO INTERVIEW%3C/text%3E" +
  "%3Ctext x='32' y='330' fill='%23636570' font-family='monospace' font-size='11' letter-spacing='1.2'%3EROBOTICS.ELIZEN.ME // SCREENING ROOM%3C/text%3E" +
  "%3C/svg%3E";

/* --------------------------------------------------------------------------
   Pure Exported Helpers (Unit-tested in tests/test_ui.mjs)
   -------------------------------------------------------------------------- */

export function isLocalHostname(hostname) {
  if (!hostname || typeof hostname !== 'string') return false;
  const h = hostname.trim().toLowerCase();
  return h === 'localhost' || h === '127.0.0.1';
}

export function safeExternalUrl(raw) {
  if (typeof raw !== 'string') return null;
  const trimmed = raw.trim();
  if (!trimmed || /[\u0000-\u001f\u007f\\]/.test(trimmed)) return null;
  try {
    const u = new URL(trimmed);
    if (u.protocol !== 'http:' && u.protocol !== 'https:') return null;
    if (u.username || u.password || (u.href.includes('@') && u.origin.includes('@'))) return null;
    if (/@/.test(trimmed.split('://')[1]?.split('/')[0] || '')) return null;
    return u.href;
  } catch {
    return null;
  }
}

export function isValidLeadEmail(raw) {
  if (typeof raw !== 'string') return false;
  const s = raw.trim();
  if (!s || s.length > 160) return false;
  return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(s);
}

export function parseYouTubeId(rawUrl) {
  if (typeof rawUrl !== 'string') return '';
  const m = rawUrl.match(/(?:youtube\.com\/watch\?v=|youtu\.be\/)([A-Za-z0-9_-]{11})/);
  return m ? m[1] : '';
}

export function getYouTubeThumbUrl(vid, { highRes = false } = {}) {
  const clean = String(vid || '').trim();
  if (!/^[A-Za-z0-9_-]{11}$/.test(clean)) return '';
  return `/thumb/${clean}.jpg${highRes ? '?q=max' : ''}`;
}

export function getYouTubeThumbFallbackChain(vid, { highRes = false } = {}) {
  const clean = String(vid || '').trim();
  if (!/^[A-Za-z0-9_-]{11}$/.test(clean)) return [EDITORIAL_POSTER_FALLBACK_SVG];
  const suffix = highRes ? '?q=max' : '';
  return [
    `/thumb/${clean}.jpg${suffix}`,
    `https://robotics.elizen.me/thumb/${clean}.jpg${suffix}`,
    EDITORIAL_POSTER_FALLBACK_SVG,
  ];
}

export function formatDateShort(raw) {
  if (!raw) return '';
  const s = String(raw).trim();
  const iso = s.match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})/);
  if (iso && !s.includes('T')) {
    return `${iso[1]}-${iso[2].padStart(2, '0')}-${iso[3].padStart(2, '0')}`;
  }
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s.slice(0, 10);
  const cst = new Date(d.getTime() + 8 * 3600 * 1000);
  const pad = (n) => String(n).padStart(2, '0');
  return `${cst.getUTCFullYear()}-${pad(cst.getUTCMonth() + 1)}-${pad(cst.getUTCDate())}`;
}

export function formatTimeHHMM(raw) {
  if (!raw) return '--:--';
  const s = String(raw).trim();
  const hmOnly = s.match(/^(\d{1,2}):(\d{2})$/);
  if (hmOnly) return `${hmOnly[1].padStart(2, '0')}:${hmOnly[2]}`;
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) {
    const m = s.match(/(\d{2}):(\d{2})/);
    return m ? `${m[1]}:${m[2]}` : '--:--';
  }
  const cst = new Date(d.getTime() + 8 * 3600 * 1000);
  const pad = (n) => String(n).padStart(2, '0');
  return `${pad(cst.getUTCHours())}:${pad(cst.getUTCMinutes())}`;
}

export function shortOrgName(name) {
  return String(name || '')
    .replace(/科技股份有限公司$/, '')
    .replace(/股份有限公司$/, '')
    .replace(/技术有限公司$/, '')
    .replace(/有限公司$/, '')
    .replace(/深圳市/, '')
    .replace(/^北京小米机器人/, '小米机器人')
    .replace(/北京机械工业自动化研究所/, '北自所')
    .replace(/中国电子技术标准化研究院/, '电子标准院')
    .replace(/人形机器人（上海）/, '上海人形中心')
    .replace(/北京人形机器人创新中心/, '北京人形中心')
    .replace(/上海人工智能研究院/, '上海AI研究院')
    .replace(/中国信息通信研究院/, '中国信通院')
    .replace(/中移（杭州）信息技术/, '中移杭州信息')
    .replace(/蚂蚁科技集团/, '蚂蚁集团');
}

export function computeItemTracks(it) {
  if (Array.isArray(it?.tracks) && it.tracks.length > 0) {
    return it.tracks.filter((t) => Boolean(TRACK_SHORT[t])).slice(0, 3);
  }
  const out = [];
  const add = (t) => {
    if (TRACK_SHORT[t] && !out.includes(t)) out.push(t);
  };
  add(it?.track);
  const hay = `${it?.title || ''} ${it?.summary || ''} ${it?.org || ''} ${(it?.tags || []).join(' ')}`;
  if (/标准体系|国标|行标|立项|报批|征求意见|GB\/|YD\/|SJ\/|\b(?:ISO|IEC)\b/.test(hay)) add('standard');
  if (/标委会|\bTC\d+\b|\bWG\d+\b|工作组|IEEE\s+RAS/.test(hay)) add('committee');
  if (/部委|工信部|市场监管|市监|发改委|行动方案|指导意见|政策|九部门|办公厅|通知/i.test(hay)) add('policy');
  if (/量产|融资|出货|产线|整机|本体|优必选|宇树|智元|Figure|1X|Tesla|Agility|Boston\s+Dynamics|企业|产业|商业化/i.test(hay)) add('industry');
  if (/世界模型|VLA|灵巧手|触觉|强化学习|论文|arXiv|Hugging\s+Face|World\s+Model|Manipulation|Humanoid|Physical\s+Intelligence|Dwarkesh/i.test(hay)) add('tech');
  return out.length ? out.slice(0, 3) : ['standard'];
}

export function extractItemDeadline(it) {
  if (!it || typeof it !== 'object') return '';
  if (typeof it.deadline === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(it.deadline.trim())) {
    return it.deadline.trim();
  }
  const dm = String(it.summary || '').match(/截止\s*(\d{4}-\d{2}-\d{2})/);
  return dm ? dm[1] : '';
}

export function normalizeItem(raw) {
  const it = raw && typeof raw === 'object' ? raw : {};
  const url = safeExternalUrl(it.url) || '';
  const vid = it.video_id || parseYouTubeId(url);
  const isVideo = it.media_type === 'video' || Boolean(vid) || it.level === '视频';
  const tracks = computeItemTracks(it);
  const effectiveDate = formatDateShort(it.published_at || it.first_seen || '');
  const status = String(it.status || '').trim();
  const videoCategory = it.video_category || (
    status === '真机与系统' ? 'demo' : ((status === '前沿圆桌' || status === '技术讨论') ? 'talk' : 'interview')
  );
  const deadline = extractItemDeadline(it);
  return {
    ...it,
    id: String(it.id || it.project_key || url || it.title || ''),
    project_key: String(it.project_key || it.id || ''),
    title: String(it.title || '').trim(),
    summary: String(it.summary || '').trim(),
    url,
    track: String(it.track || tracks[0] || 'standard'),
    tracks,
    relevance: it.relevance === 'core' ? 'core' : 'related',
    status,
    deadline,
    effective_date: effectiveDate,
    ingested_at: String(it.ingested_at || it.first_seen || it.updated_at || it.published_at || ''),
    media_type: isVideo ? 'video' : (it.media_type || (url.includes('mp.weixin.qq.com') ? 'wechat' : 'doc')),
    video_id: vid,
    video_category: videoCategory,
    drafting_orgs: Array.isArray(it.drafting_orgs) ? it.drafting_orgs : [],
    drafting_orgs_preview: Array.isArray(it.drafting_orgs_preview)
      ? it.drafting_orgs_preview
      : (Array.isArray(it.drafting_orgs) ? it.drafting_orgs.slice(0, 3) : []),
    drafting_orgs_count: Number.isFinite(Number(it.drafting_orgs_count))
      ? Number(it.drafting_orgs_count)
      : (Array.isArray(it.drafting_orgs) ? it.drafting_orgs.length : 0),
    events: Array.isArray(it.events) ? it.events : [],
  };
}

export function normalizeStdSub(raw) {
  const s = String(raw || '').trim().toLowerCase();
  if (!s || s === 'lifecycle' || s === 'all' || s === 'atlas') return 'all';
  if (s === 'policy-lens' || s === 'policy') return 'all';
  if (['compliance', 'matrix', 'deadlines', 'coalitions', 'committees'].includes(s)) return s;
  return 'all';
}

export function normalizeTechSub(raw) {
  const s = String(raw || '').trim().toLowerCase();
  if (['agi', 'theses', 'videos'].includes(s)) return s;
  return 'agi';
}

export function normalizeIndustrySub(raw) {
  const s = String(raw || '').trim().toLowerCase();
  if (['matrix', 'shipments', 'funding', 'cases'].includes(s)) return s;
  if (s === 'cross') return 'matrix';
  if (s === 'chains') return 'matrix';
  return 'matrix';
}

export function normalizePolicySub(raw) {
  const s = String(raw || '').trim().toLowerCase();
  if (s === 'news') return 'news';
  return 'lens';
}

export function normalizeFrameworkSub(raw) {
  const s = String(raw || '').trim().toLowerCase();
  if (s === 'cross' || s === 'matrix') return 'matrix';
  if (s === 'method' || s === 'chains') return 'chains';
  if (s === 'cases') return 'cases';
  return 'matrix';
}

export function normalizeMarketSub(raw) {
  const s = String(raw || '').trim().toLowerCase();
  if (['shipments', 'funding', 'agi'].includes(s)) return s;
  return 'shipments';
}

export function normalizeDiagnosisLabel(code, fallbackText = '') {
  if (code && DIAGNOSIS_PLAIN_LABELS[code]) return DIAGNOSIS_PLAIN_LABELS[code];
  const raw = String(fallbackText || '').trim();
  if (raw && Object.values(DIAGNOSIS_PLAIN_LABELS).includes(raw)) return raw;
  return '行业判断';
}

export function normalizeAgiZoneLabel(rawText = '') {
  const s = String(rawText || '').trim();
  if (AGI_IMPACT_ZONES.includes(s)) return s;
  if (/硬门槛|护城河|真机|接触/.test(s)) return '真机与物理硬门槛';
  if (/软硬|范式|平权|工具|改造/.test(s)) return '需要软硬结合改造';
  return '通用模型就能做';
}

export function inferThesisLens(th) {
  const raw = String(th?.lens || '').trim().toLowerCase();
  if (raw === 'agi' || raw === 'agi_to_ceiling') return 'agi';
  if (raw === 'tech_industry' || raw === 'tech_to_industry') return 'tech_industry';
  if (raw === 'market' || raw === 'market_to_reality') return 'market';
  if (raw === 'standard_policy' || raw === 'standard_to_policy') return 'standard_policy';

  const hay = `${th?.category || ''} ${th?.title || ''}`;
  if (/标准|合规|OTA|审计|政策|法规/.test(hay)) return 'standard_policy';
  if (/商业|ROI|出货|订单|资本|融资|账本/.test(hay)) return 'market';
  if (/硬件|形态|算力|触觉|灵巧手|部组件|供应链|电芯/.test(hay)) return 'tech_industry';
  return 'agi';
}

export function normalizeFrontpagePillars(rawPillars, frameworkData = null) {
  if (Array.isArray(rawPillars) && rawPillars.length >= 4) {
    return rawPillars.slice(0, 4).map((p, idx) => {
      const fb = FRONTPAGE_PILLARS_FALLBACK[idx] || FRONTPAGE_PILLARS_FALLBACK[0];
      const metricRaw = String(p.headline_metric || fb.headline_metric || '进入查看').replace(/\s*→\s*$/, '');
      return {
        id: p.id || fb.id,
        code: p.code || String(idx + 1).padStart(2, '0'),
        name: p.name || p.title || fb.name,
        support_formula: p.support_formula || fb.support_formula,
        essence: p.essence || p.essence_rule || fb.essence,
        headline_metric: metricRaw,
        target_view: p.target_view || fb.target_view,
        target_sub: p.target_sub || fb.target_sub,
      };
    });
  }
  const chains = Array.isArray(frameworkData?.chains) ? frameworkData.chains : [];
  if (chains.length >= 4) {
    return FRONTPAGE_PILLARS_FALLBACK.map((fb, idx) => {
      const ch = chains[idx] || {};
      const sigCnt = Number(ch.signal_count) || 0;
      return {
        ...fb,
        essence: ch.essence_rule || fb.essence,
        headline_metric: sigCnt > 0 ? `${fb.headline_metric} · ${sigCnt} 条动态` : fb.headline_metric,
      };
    });
  }
  return FRONTPAGE_PILLARS_FALLBACK.map((p) => ({ ...p }));
}

/* --------------------------------------------------------------------------
   Round 4: Hourly Incremental Engine, Watchlist, .ics & Daily Brief Helpers
   -------------------------------------------------------------------------- */

function classifyItemTabBucket(it) {
  if (!it) return 'agi_tech';
  if (it.media_type === 'video' || it.video_id) return 'video';
  const trs = it.tracks || [it.track];
  if (trs.includes('standard') || trs.includes('policy') || trs.includes('committee')) return 'policy_standard';
  if (trs.includes('industry')) return 'market';
  return 'agi_tech';
}

export function buildClientHourlyPulseFallback(items = [], generatedAt = '', refDate = '2026-12-29') {
  const list = Array.isArray(items) ? items : [];
  const refMs = Date.parse(`${refDate}T23:59:59+08:00`);
  const dayMs = 86400000;

  const by24 = { agi_tech: 0, market: 0, policy_standard: 0, video: 0 };
  const by7d = { agi_tech: 0, market: 0, policy_standard: 0, video: 0 };
  let new24 = 0;
  let chg24 = 0;
  let new7d = 0;
  let openDl = 0;

  const sortedByIngest = [...list].sort((a, b) => {
    const ka = String(a.ingested_at || a.first_seen || a.effective_date || '');
    const kb = String(b.ingested_at || b.first_seen || b.effective_date || '');
    return kb.localeCompare(ka);
  });

  for (const it of list) {
    const dStr = formatDateShort(it.ingested_at || it.first_seen || it.effective_date || '');
    const itMs = dStr ? Date.parse(`${dStr}T12:00:00+08:00`) : NaN;
    const diffDays = (!Number.isNaN(refMs) && !Number.isNaN(itMs)) ? Math.max(0, (refMs - itMs) / dayMs) : 99;
    const bucket = classifyItemTabBucket(it);
    if (diffDays <= 1.6) {
      new24 += 1;
      by24[bucket] = (by24[bucket] || 0) + 1;
      if ((it.events?.length || 0) > 1) chg24 += 1;
    }
    if (diffDays <= 7.6) {
      new7d += 1;
      by7d[bucket] = (by7d[bucket] || 0) + 1;
    }
    const dl = extractItemDeadline(it);
    if (dl && daysUntilDeadline(dl, refDate) >= 0) openDl += 1;
  }

  const recentIncrements = sortedByIngest.slice(0, 12).map((it) => {
    const evs = Array.isArray(it.events) ? it.events : [];
    const hasStatusChange = evs.length > 1;
    const prevType = hasStatusChange ? (evs[evs.length - 2]?.type || '') : '';
    const curType = it.status || (hasStatusChange ? (evs[evs.length - 1]?.type || '') : '');
    const deltaLabel = (hasStatusChange && prevType && curType && prevType !== curType)
      ? `状态更新：${prevType}→${curType}`
      : (hasStatusChange ? '状态更新' : '新入库');
    return {
      id: it.id,
      project_key: it.project_key || it.id,
      title: it.title,
      delta_kind: hasStatusChange ? 'status_change' : 'new',
      delta_label: deltaLabel,
      tab_bucket: classifyItemTabBucket(it),
      track: it.track,
      org: it.org || it.source_name || '',
      ingested_at: it.ingested_at || it.first_seen || it.effective_date || '',
      published_at: it.effective_date || '',
      std_code: it.std_code || it.plan_code || '',
      status: it.status || '',
      url: it.url || '',
    };
  });

  const headline = new24 > 0
    ? `最近 24 小时新收录 ${new24} 条动态（AI与技术 ${by24.agi_tech} · 出货与融资 ${by24.market} · 政策与标准 ${by24.policy_standard} · 访谈视频 ${by24.video}）${chg24 > 0 ? `，${chg24} 项标准进度更新` : ''}。`
    : `近 7 天累计新收录 ${new7d} 条动态（AI与技术 ${by7d.agi_tech} · 出货与融资 ${by7d.market} · 政策与标准 ${by7d.policy_standard} · 访谈视频 ${by7d.video}），当前有 ${openDl} 项标准正在公示。`;

  return {
    synced_at: generatedAt || `${refDate}T12:00:00+08:00`,
    total_projects: list.length,
    window_label: new24 > 0 ? '最近 24 小时' : '最近一批入库动态',
    window_24h: {
      new_count: new24,
      status_changes_count: chg24,
      by_tab: by24,
      headline_summary: headline,
    },
    window_7d: {
      new_count: new7d,
      by_tab: by7d,
      open_deadlines_count: openDl,
    },
    recent_increments: recentIncrements,
  };
}

export function countUnreadIncrements(hourlyPulse, items = [], lastSeenIso = '') {
  const pulse = hourlyPulse && typeof hourlyPulse === 'object' ? hourlyPulse : null;
  const incs = Array.isArray(pulse?.recent_increments) ? pulse.recent_increments : [];
  if (!lastSeenIso) {
    const n24 = Number(pulse?.window_24h?.new_count || 0) + Number(pulse?.window_24h?.status_changes_count || 0);
    if (n24 > 0) return n24;
    return incs.length || Math.min(items.length, 12);
  }
  const seenMs = Date.parse(lastSeenIso);
  if (Number.isNaN(seenMs)) {
    return Number(pulse?.window_24h?.new_count || incs.length || 0);
  }
  let unread = 0;
  const pool = incs.length > 0 ? incs : items.slice(0, 30);
  for (const row of pool) {
    const ts = String(row.ingested_at || row.first_seen || row.updated_at || row.published_at || row.effective_date || '');
    if (!ts) continue;
    const ms = ts.includes('T') ? Date.parse(ts) : Date.parse(`${ts.slice(0, 10)}T23:59:59+08:00`);
    if (!Number.isNaN(ms) && ms > seenMs) unread += 1;
  }
  return unread;
}

export function buildDailyBriefText({
  hourlyPulse = null,
  frontpage = null,
  deadlines = [],
  items = [],
  refDate = '2026-12-29',
  origin = 'https://robotics.elizen.me',
} = {}) {
  const pulse = hourlyPulse || buildClientHourlyPulseFallback(items, '', refDate);
  const hhmm = formatTimeHHMM(pulse.synced_at);
  const headline = pulse.window_24h?.headline_summary || `截至 ${refDate}，持续更新 AI 技术、实际出货与政策标准动态。`;
  const incs = (Array.isArray(pulse.recent_increments) && pulse.recent_increments.length > 0)
    ? pulse.recent_increments.slice(0, 3)
    : items.filter((x) => x.media_type !== 'video').slice(0, 3);
  const dls = (Array.isArray(deadlines) && deadlines.length > 0 ? deadlines : (frontpage?.deadlines || [])).slice(0, 2);

  const lines = [
    `【具身智能雷达 · 每日重点简报】${refDate}${hhmm !== '--:--' ? `（最近同步 ${hhmm}）` : ''}`,
    `1. 更新概览：${headline}`,
  ];

  if (incs.length > 0) {
    lines.push('2. 最新入库与进度变化：');
    incs.forEach((it) => {
      const badge = it.delta_label || it.status || '最新';
      const code = it.std_code || it.plan_code ? `[${it.std_code || it.plan_code}] ` : '';
      lines.push(`   - [${badge}] ${code}${it.title || ''}`);
    });
  }

  if (dls.length > 0) {
    lines.push('3. 近期征求意见截止提醒：');
    dls.forEach((d) => {
      lines.push(`   - 剩 ${d.days_left ?? 0} 天（止 ${d.deadline || ''}）：${d.code ? `[${d.code}] ` : ''}${d.title || ''}`);
    });
  }

  if (frontpage?.cover?.headline) {
    lines.push(`4. 本期深度专题：《${frontpage.cover.headline}》`);
  }

  const base = String(origin || 'https://robotics.elizen.me').replace(/\/+$/, '');
  lines.push(`5. 在线查阅（动态/出货台账/189项标准全库免费）：${base}/`);
  return lines.join('\n');
}

export function normalizeWatchlist(raw) {
  if (!Array.isArray(raw)) return [];
  const seen = new Set();
  const out = [];
  for (const item of raw) {
    if (!item || typeof item !== 'object') continue;
    const key = String(item.key || '').trim();
    if (!key || seen.has(key)) continue;
    seen.add(key);
    out.push({
      key,
      kind: ['item', 'standard', 'oem', 'track', 'video'].includes(item.kind) ? item.kind : 'item',
      id: String(item.id || key),
      label: String(item.label || key).trim(),
      sub: String(item.sub || '').trim(),
      deadline: String(item.deadline || '').trim(),
      code: String(item.code || '').trim(),
      url: String(item.url || '').trim(),
      added_at: String(item.added_at || ''),
    });
  }
  return out;
}

export function toggleWatchlistEntry(list, entry) {
  const clean = normalizeWatchlist(list);
  const key = String(entry?.key || '').trim();
  if (!key) return clean;
  if (clean.some((x) => x.key === key)) {
    return clean.filter((x) => x.key !== key);
  }
  const next = normalizeWatchlist([{
    ...entry,
    key,
    added_at: entry.added_at || new Date().toISOString(),
  }, ...clean]);
  return next;
}

function extractCompanyTokens(label) {
  const raw = String(label || '').trim();
  if (!raw) return [];
  const out = [];
  const mParen = raw.match(/^([^(（]+)[(（]([^)）]+)[)）]/);
  if (mParen) {
    out.push(mParen[1].trim());
    const inner = mParen[2].split(/[·/]/)[0].trim();
    if (inner && inner.length >= 2) out.push(inner);
  } else {
    out.push(raw);
  }
  return out
    .map((s) => s.replace(/(?:机器人|科技|智能|股份|有限|公司)/g, '').trim())
    .filter((s) => s.length >= 2);
}

export function matchesWatchlist(it, watchlist = []) {
  const list = normalizeWatchlist(watchlist);
  if (!it || list.length === 0) return false;
  const idKey = `item:${it.id}`;
  const stdKey = `standard:${it.id}`;
  const pkKey = it.project_key ? `item:${it.project_key}` : '';
  if (list.some((w) => w.key === idKey || w.key === stdKey || (pkKey && w.key === pkKey) || w.id === it.id)) {
    return true;
  }
  const hay = `${it.title || ''} ${it.summary || ''} ${it.org || ''} ${(it.drafting_orgs || []).join(' ')}`.toLowerCase();
  for (const w of list) {
    if (w.kind === 'oem') {
      const toks = extractCompanyTokens(w.label);
      if (toks.some((t) => hay.includes(t.toLowerCase()))) return true;
    } else if (w.kind === 'track') {
      const kws = String(w.label || '').split(/[+＋/、（）()\s]+/).filter((s) => s.length >= 2).slice(0, 3);
      if (kws.some((k) => hay.includes(k.toLowerCase()))) return true;
    }
  }
  return false;
}

function escapeIcsText(raw) {
  return String(raw || '')
    .replace(/\\/g, '\\\\')
    .replace(/;/g, '\\;')
    .replace(/,/g, '\\,')
    .replace(/\r?\n/g, '\\n')
    .trim();
}

function addOneDayYMD(ymd) {
  const d = new Date(`${ymd}T00:00:00Z`);
  if (Number.isNaN(d.getTime())) return ymd.replace(/-/g, '');
  const next = new Date(d.getTime() + 86400000);
  const pad = (n) => String(n).padStart(2, '0');
  return `${next.getUTCFullYear()}${pad(next.getUTCMonth() + 1)}${pad(next.getUTCDate())}`;
}

export function buildDeadlineIcs(entry = {}, origin = 'https://robotics.elizen.me') {
  const deadline = String(entry.deadline || extractItemDeadline(entry) || '').trim();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(deadline)) return '';
  const dtStart = deadline.replace(/-/g, '');
  const dtEnd = addOneDayYMD(deadline);
  const code = String(entry.code || entry.std_code || entry.plan_code || '').trim();
  const title = String(entry.title || '标准征求意见截止').trim();
  const org = String(entry.org || '').trim();
  const status = String(entry.status || '正在公示').trim();
  const uidBase = String(entry.id || code || dtStart).replace(/[^A-Za-z0-9_-]/g, '-');
  const deepUrl = entry.url && safeExternalUrl(entry.url)
    ? safeExternalUrl(entry.url)
    : buildDeepLinkUrl({ view: 'standards', stdSub: 'deadlines', openItemId: entry.id || '' }, origin);

  const summary = `【征求意见截止】${code ? `[${code}] ` : ''}${title}`;
  const descParts = [
    `状态：${status}`,
    org ? `归口/主管：${org}` : '',
    `截止日期：${deadline}`,
    `详情链接：${deepUrl}`,
  ].filter(Boolean).join('\n');

  const lines = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//Embodied AI Radar//robotics.elizen.me//CN',
    'CALSCALE:GREGORIAN',
    'METHOD:PUBLISH',
    'BEGIN:VEVENT',
    `UID:radar-deadline-${uidBase}-${dtStart}@robotics.elizen.me`,
    'DTSTAMP:20261229T000000Z',
    `DTSTART;VALUE=DATE:${dtStart}`,
    `DTEND;VALUE=DATE:${dtEnd}`,
    `SUMMARY:${escapeIcsText(summary)}`,
    `DESCRIPTION:${escapeIcsText(descParts)}`,
    `URL:${deepUrl}`,
    'BEGIN:VALARM',
    'TRIGGER:-P3D',
    'ACTION:DISPLAY',
    `DESCRIPTION:${escapeIcsText(`距离 ${title} 截止还有 3 天`)}`,
    'END:VALARM',
    'END:VEVENT',
    'END:VCALENDAR',
  ];
  return `${lines.join('\r\n')}\r\n`;
}

export function buildClientTabRollup(
  tabKey,
  { framework = null, hourlyPulse = null, items = [], videos = [], standardsPool = [], generatedAt = '', refDate = '2026-12-29' } = {},
) {
  const fromFw = framework?.tab_rollups?.[tabKey];
  if (fromFw && typeof fromFw === 'object' && (fromFw.summary || Array.isArray(fromFw.latest_items))) {
    return {
      synced_at: fromFw.synced_at || hourlyPulse?.synced_at || generatedAt,
      new_7d: Number(fromFw.new_7d ?? 0),
      summary: String(fromFw.summary || ''),
      latest_items: Array.isArray(fromFw.latest_items) ? fromFw.latest_items.slice(0, 4) : [],
    };
  }

  const pulse = hourlyPulse || buildClientHourlyPulseFallback(items, generatedAt, refDate);
  const syncedAt = pulse.synced_at || generatedAt;

  if (tabKey === 'videos') {
    const vList = videos.length > 0 ? videos : items.filter((x) => x.media_type === 'video');
    const n7 = Number(pulse.window_7d?.by_tab?.video ?? Math.min(vList.length, 6));
    return {
      synced_at: syncedAt,
      new_7d: n7,
      summary: `当前共收录 ${vList.length} 期人物访谈与真机演示视频，近 7 天新增 ${n7} 期。`,
      latest_items: vList.slice(0, 3).map((v) => ({
        id: v.id,
        video_id: v.video_id,
        title: v.title,
        published_at: v.effective_date,
        org: v.org || v.source_name || '',
        media_type: 'video',
      })),
    };
  }

  if (tabKey === 'standards') {
    const sPool = standardsPool.length > 0 ? standardsPool : items.filter((x) => x.track === 'standard' || x.track === 'policy');
    const n7 = Number(pulse.window_7d?.by_tab?.policy_standard ?? Math.min(sPool.length, 12));
    const dlCnt = Number(pulse.window_7d?.open_deadlines_count ?? sPool.filter((x) => Boolean(extractItemDeadline(x))).length);
    return {
      synced_at: syncedAt,
      new_7d: n7,
      summary: `政策与标准全库免费开放：近 7 天更新 ${n7} 条政策与标准动态，当前有 ${dlCnt} 项标准正在公开征求意见。`,
      latest_items: items
        .filter((x) => x.media_type !== 'video' && (x.tracks.includes('standard') || x.tracks.includes('policy') || x.tracks.includes('committee')))
        .slice(0, 3),
    };
  }

  if (tabKey === 'market') {
    const mMatches = items.filter((x) => x.media_type !== 'video' && x.tracks.includes('industry'));
    const n7 = Number(pulse.window_7d?.by_tab?.market ?? Math.min(mMatches.length, 10));
    return {
      synced_at: syncedAt,
      new_7d: n7,
      summary: `每小时从公开公告与商业报道跟进厂商交付、中标与投融资进展，近 7 天新收录 ${n7} 条产业与融资动态。`,
      latest_items: mMatches.slice(0, 3),
    };
  }

  const tMatches = items.filter((x) => x.media_type !== 'video' && (x.tracks.includes('tech') || x.tracks.includes('industry')));
  const n7 = Number(pulse.window_7d?.by_tab?.agi_tech ?? Math.min(tMatches.length, 12));
  return {
    synced_at: syncedAt,
    new_7d: n7,
    summary: `结合每小时新入库的论文实测、工厂试点与标准立项动态持续校准各赛道落地进度，近 7 天关联更新 ${n7} 条。`,
    latest_items: tMatches.slice(0, 3),
  };
}

/* --------------------------------------------------------------------------
   Deep-Link URL Routing & Citation Cards
   -------------------------------------------------------------------------- */

export function parseRouteParams(searchStr) {
  const qs = new URLSearchParams(String(searchStr || ''));
  const validTracks = TRACKS.map((t) => t.id);
  const validReportTabs = REPORT_TABS.map((t) => t.id);

  const rawView = (qs.get('view') || '').trim();
  const thesis = (qs.get('thesis') || '').trim();
  const rawSub = (qs.get('sub') || '').trim();
  const item = (qs.get('item') || '').trim();
  const key = (qs.get('key') || '').trim();
  const rawTab = (qs.get('tab') || '').trim();
  const rawTrack = (qs.get('track') || '').trim();
  const query = (qs.get('q') || '').trim();
  const mode = (qs.get('mode') || '').trim();
  const subscribe = qs.get('subscribe') === '1';
  const guest = qs.get('guest') === '1';
  const claimSession = (qs.get('claim_session') || '').trim();
  const morphology = (qs.get('morphology') || '').trim();
  const market = (qs.get('market') || '').trim();
  const subcat = (qs.get('subcat') || '').trim().toUpperCase();
  const diag = (qs.get('diag') || '').trim();
  const chain = (qs.get('chain') || '').trim();
  const rawLens = (qs.get('lens') || '').trim();
  const validLenses = THESIS_LENSES.map((l) => l.id);
  const thesisLens = validLenses.includes(rawLens) ? rawLens : 'all';

  let view = VALID_VIEWS.includes(rawView) ? rawView : 'feed';
  let techSub = normalizeTechSub(rawSub || rawTab);
  let industrySub = normalizeIndustrySub(rawSub || rawTab);
  let policySub = normalizePolicySub(rawSub || rawTab);

  // Seamless legacy route compatibility
  if (rawView === 'videos') {
    view = 'tech';
    techSub = 'videos';
  } else if (rawView === 'framework') {
    view = 'industry';
    industrySub = normalizeIndustrySub(rawSub || rawTab || 'matrix');
  } else if (rawView === 'market') {
    if ((rawSub || rawTab) === 'agi') {
      view = 'tech';
      techSub = 'agi';
    } else {
      view = 'industry';
      industrySub = (rawSub || rawTab) === 'funding' ? 'funding' : 'shipments';
    }
  } else if (rawView === 'reports' && (rawTab === 'theses' || thesis || rawLens)) {
    view = 'tech';
    techSub = 'theses';
  } else if (rawView === 'standards' && (rawSub === 'policy-lens' || rawSub === 'policy')) {
    view = 'policy';
    policySub = 'lens';
  } else if (!rawView && (thesis || rawLens)) {
    view = 'tech';
    techSub = 'theses';
  } else if (!rawView && (diag || chain)) {
    view = 'industry';
    industrySub = 'matrix';
  } else if (!rawView && rawSub) {
    if (['agi', 'theses', 'videos'].includes(rawSub)) {
      view = 'tech';
      techSub = rawSub;
    } else if (['shipments', 'funding', 'cases', 'matrix', 'chains', 'cross', 'method'].includes(rawSub)) {
      view = 'industry';
      industrySub = normalizeIndustrySub(rawSub);
    } else if (['policy-lens', 'policy', 'lens', 'news'].includes(rawSub)) {
      view = 'policy';
      policySub = rawSub === 'news' ? 'news' : 'lens';
    } else {
      view = 'standards';
    }
  }

  let reportTab = validReportTabs.includes(rawTab) ? rawTab : 'special';

  const track = validTracks.includes(rawTrack) ? rawTrack : (rawTrack === 'committee' ? 'standard' : 'all');
  const feedMode = FEED_MODES.some((m) => m.id === mode) ? mode : 'incremental';
  const stdSub = view === 'standards' ? normalizeStdSub(rawSub || rawTab) : normalizeStdSub(rawSub);
  const frameworkSub = view === 'industry' ? normalizeFrameworkSub(industrySub === 'cases' ? 'cases' : 'matrix') : 'matrix';
  const marketSub = view === 'tech' && techSub === 'agi' ? 'agi' : (industrySub === 'funding' ? 'funding' : 'shipments');

  return {
    view,
    techSub,
    industrySub,
    policySub,
    track,
    feedMode,
    query,
    reportTab,
    reportKey: key,
    thesis,
    thesisLens,
    stdSub,
    frameworkSub,
    frameworkDiag: FRAMEWORK_DIAGNOSES.some((d) => d.id === diag) ? diag : 'all',
    focusChain: chain,
    marketSub,
    item,
    subscribe,
    guest,
    claimSession,
    morphology,
    market,
    subcat,
  };
}

export function resolveRuntimeMode(hostname, searchStr = '') {
  const isLocalOrigin = isLocalHostname(hostname);
  const route = parseRouteParams(searchStr);
  const forceGuest = Boolean(route.guest);
  const isLocal = isLocalOrigin && !forceGuest;
  const isPro = isLocal;
  return { isLocalOrigin, forceGuest, isLocal, isPro };
}

export function buildRouteSearch(routeState = {}) {
  const view = VALID_VIEWS.includes(routeState.view) ? routeState.view : 'feed';
  const p = new URLSearchParams();

  if (view !== 'feed') {
    p.set('view', view);
  } else {
    if (routeState.track && routeState.track !== 'all') p.set('track', routeState.track);
    if (routeState.feedMode && routeState.feedMode !== 'incremental') p.set('mode', routeState.feedMode);
    if (routeState.query && routeState.query.trim()) p.set('q', routeState.query.trim());
  }

  if (view === 'tech') {
    const tSub = normalizeTechSub(routeState.techSub);
    if (tSub !== 'agi') p.set('sub', tSub);
    if (tSub === 'theses') {
      if (routeState.thesisLens && routeState.thesisLens !== 'all') p.set('lens', routeState.thesisLens);
      if (routeState.thesis) p.set('thesis', routeState.thesis);
    }
  } else if (view === 'industry') {
    const iSub = normalizeIndustrySub(routeState.industrySub);
    if (iSub !== 'matrix') p.set('sub', iSub);
    if (routeState.frameworkDiag && routeState.frameworkDiag !== 'all') p.set('diag', routeState.frameworkDiag);
  } else if (view === 'policy') {
    const pSub = normalizePolicySub(routeState.policySub);
    if (pSub !== 'lens') p.set('sub', pSub);
  } else if (view === 'reports') {
    const tab = routeState.reportTab || 'special';
    p.set('tab', tab);
    if (routeState.reportKey) {
      p.set('key', routeState.reportKey);
    }
  } else if (view === 'standards') {
    const sub = normalizeStdSub(routeState.stdSub || 'all');
    if (sub !== 'all') p.set('sub', sub);
    if (sub === 'compliance') {
      if (routeState.morphology && routeState.morphology !== 'biped_humanoid') p.set('morphology', routeState.morphology);
      if (routeState.market && routeState.market !== 'cn') p.set('market', routeState.market);
    } else if (sub === 'matrix' && routeState.subcat) {
      p.set('subcat', routeState.subcat);
    }
  } else if (view === 'videos') {
    if (routeState.videoCat && routeState.videoCat !== 'all') p.set('tab', routeState.videoCat);
  }

  if (routeState.openItemId) {
    p.set('item', routeState.openItemId);
  }
  if (routeState.subscribeModalOpen) {
    p.set('subscribe', '1');
  }
  if (routeState.forceGuest) {
    p.set('guest', '1');
  }

  const s = p.toString();
  return s ? `?${s}` : '';
}

function truncateWithEllipsis(text, maxLen = 84) {
  const s = String(text || '').trim();
  if (s.length <= maxLen) return s;
  return `${s.slice(0, maxLen - 1).trimEnd()}…`;
}

export function buildDeepLinkUrl(routeState = {}, origin = 'https://robotics.elizen.me') {
  const base = String(origin || 'https://robotics.elizen.me').replace(/\/+$/, '');
  const qs = buildRouteSearch(routeState);
  return `${base}/${qs}`;
}

export function buildCitationCard(kind, payload = {}, origin = 'https://robotics.elizen.me') {
  if (kind === 'framework') {
    const sub = payload._sub || 'matrix';
    const diag = payload.diagnosis_code || '';
    const url = buildDeepLinkUrl({ view: 'industry', industrySub: sub === 'cases' ? 'cases' : 'matrix', frameworkDiag: sub === 'matrix' ? diag : 'all' }, origin);
    const title = payload.track_name || payload.title || '产业与资本';
    const badge = normalizeDiagnosisLabel(payload.diagnosis_code, payload.diagnosis || payload.kicker || '综合评估');
    const summary = truncateWithEllipsis(payload.essence_verdict || payload.essence_rule || payload.essence_takeaway || '', 120);
    return [
      '【具身纪要 · 产业与资本引用】',
      `方向/问题：${title}`,
      `当前判断：${badge}`,
      summary ? `核心结论：${summary}` : '',
      `查看链接：${url}`,
    ].filter(Boolean).join('\n');
  }

  if (kind === 'market') {
    const sub = payload._sub || 'shipments';
    const url = sub === 'agi'
      ? buildDeepLinkUrl({ view: 'tech', techSub: 'agi' }, origin)
      : buildDeepLinkUrl({ view: 'industry', industrySub: sub === 'funding' ? 'funding' : 'shipments' }, origin);
    const title = payload.company
      ? `${payload.company} · ${payload.flagship_product || ''}`
      : (payload.milestone || payload.entity || '产业与资本台账');
    const summary = truncateWithEllipsis(
      payload.verified_delivery
        ? `核实交付：${payload.verified_delivery}（${payload.essence_note || ''}）`
        : (payload.essence_note || payload.remaining_moat || ''),
      124,
    );
    return [
      '【具身纪要 · 厂商与资本引用】',
      `项目：${title}`,
      summary ? `核实结论：${summary}` : '',
      `台账链接：${url}`,
    ].filter(Boolean).join('\n');
  }

  if (kind === 'policy-lens') {
    const url = buildDeepLinkUrl({ view: 'policy', policySub: 'lens' }, origin);
    return [
      '【具身纪要 · 政策法规解读】',
      `政策要点：${payload.policy_intent_title || ''}`,
      payload.underlying_policy_goal ? `实际导向：${truncateWithEllipsis(payload.underlying_policy_goal, 116)}` : '',
      `查看链接：${url}`,
    ].filter(Boolean).join('\n');
  }

  if (kind === 'report') {
    const tab = payload.period || payload.tab || 'special';
    const key = payload.key || '';
    const url = buildDeepLinkUrl({ view: 'reports', reportTab: tab, reportKey: key }, origin);
    const title = payload.headline || payload.title || '深度研报';
    const meta = [payload.kicker || '深度研报', payload.date_range || key].filter(Boolean).join(' · ');
    const summary = truncateWithEllipsis(payload.deck || payload.summary || '', 116);
    return [
      '【具身纪要 · 深度研报引用】',
      `标题：${title}`,
      meta ? `栏目：${meta}` : '',
      summary ? `核心判断：${summary}` : '',
      `原文链接：${url}`,
    ].filter(Boolean).join('\n');
  }

  if (kind === 'thesis') {
    const slug = payload.slug || payload.id || '';
    const url = buildDeepLinkUrl({ view: 'reports', reportTab: 'theses', thesis: slug }, origin);
    const meta = [payload.category || '核心辩题', payload.confidence ? `确定度：${payload.confidence}` : ''].filter(Boolean).join(' · ');
    const verdict = truncateWithEllipsis(payload.verdict || payload.core_question || '', 120);
    return [
      '【具身纪要 · 核心路线辩题】',
      `问题：${payload.title || ''}`,
      meta ? `分类：${meta}` : '',
      verdict ? `当前结论：${verdict}` : '',
      `辩题链接：${url}`,
    ].filter(Boolean).join('\n');
  }

  if (kind === 'video') {
    const itemId = payload.id || payload.video_id || '';
    const url = buildDeepLinkUrl({ view: 'videos', openItemId: itemId }, origin);
    const meta = [payload.org || payload.source_name, payload.effective_date].filter(Boolean).join(' · ');
    const summary = truncateWithEllipsis(payload.summary || '', 110);
    return [
      '【具身纪要 · 访谈与真机视频】',
      `标题：${payload.title || ''}`,
      meta ? `来源：${meta}` : '',
      summary ? `核心要点：${summary}` : '',
      `视频链接：${url}`,
    ].filter(Boolean).join('\n');
  }

  const codePrefix = (payload.std_code || payload.plan_code) ? `[${payload.std_code || payload.plan_code}] ` : '';
  const viewForItem = payload.track === 'standard' ? 'standards' : 'feed';
  const url = buildDeepLinkUrl({
    view: viewForItem,
    stdSub: viewForItem === 'standards' ? 'all' : undefined,
    openItemId: payload.id || payload.project_key || '',
  }, origin);
  const meta = [payload.status, payload.org || payload.source_name, payload.effective_date].filter(Boolean).join(' · ');
  const summary = truncateWithEllipsis(payload.summary || '', 110);
  return [
    '【具身纪要 · 动态档案引用】',
    `标题：${codePrefix}${payload.title || ''}`,
    meta ? `状态与来源：${meta}` : '',
    summary ? `摘要：${summary}` : '',
    `详情链接：${url}`,
  ].filter(Boolean).join('\n');
}

export function filterFrameworkMatrix(crossMatrix, { diagnosis = 'all', query = '' } = {}) {
  const list = Array.isArray(crossMatrix) ? crossMatrix : [];
  const toks = String(query || '').trim().toLowerCase().split(/\s+/).filter(Boolean);
  return list.filter((row) => {
    if (diagnosis && diagnosis !== 'all') {
      if (row.diagnosis_code !== diagnosis && row.diagnosis !== diagnosis) return false;
    }
    if (toks.length > 0) {
      const sigStr = [row.agi_signal, row.tech_industry_signal, row.market_signal, row.policy_standard_signal]
        .map((s) => (typeof s === 'object' && s ? `${s.level || ''} ${s.detail || ''}` : String(s || '')))
        .join(' ');
      const plainDiag = normalizeDiagnosisLabel(row.diagnosis_code, row.diagnosis);
      const hay = `${row.track_name || ''} ${plainDiag} ${row.diagnosis || ''} ${row.essence_verdict || ''} ${row.action_implication || ''} ${sigStr}`.toLowerCase();
      if (!toks.every((tk) => hay.includes(tk))) return false;
    }
    return true;
  });
}

export function filterMarketShipments(shipments, { filter = 'all', query = '', watchlist = [] } = {}) {
  const list = Array.isArray(shipments) ? shipments : [];
  const toks = String(query || '').trim().toLowerCase().split(/\s+/).filter(Boolean);
  const watchedKeys = new Set(normalizeWatchlist(watchlist).map((w) => w.key));
  return list.filter((s) => {
    if (filter === 'cn' && !/中国/.test(s.region || '')) return false;
    if (filter === 'global' && /中国/.test(s.region || '')) return false;
    if (filter === 'commercial' && !/规模|商业|批量|在岗|回款|RaaS/i.test(`${s.commercial_stage || ''} ${s.verified_delivery || ''}`)) return false;
    if (filter === 'watched' && !watchedKeys.has(`oem:${s.company}`)) return false;
    if (toks.length > 0) {
      const hay = [
        s.company,
        s.region,
        s.flagship_product,
        s.morphology,
        s.claimed_orders || s.claimed_narrative,
        s.verified_delivery,
        s.customer_type,
        s.commercial_stage,
        s.unit_economics,
        s.essence_note,
      ].join(' ').toLowerCase();
      if (!toks.every((tk) => hay.includes(tk))) return false;
    }
    return true;
  });
}

function escapeCsvCell(val) {
  const s = String(val ?? '').replace(/\r?\n/g, ' ').trim();
  if (/[",]/.test(s)) return `"${s.replace(/"/g, '""')}"`;
  return s;
}

export function buildMarketShipmentsMarkdown(shipments, refDate = '2026-12-29') {
  const rows = Array.isArray(shipments) ? shipments : [];
  const lines = [
    '# 具身智能与人形机器人厂商实际出货与商业交付核实台账',
    '',
    `- **核对日期**：${refDate}`,
    `- **收录厂商**：${rows.length} 家全球与中国代表性整机及工程智能化企业`,
    '- **核对口径**：严格区分“战略合作意向/远期产能规划”与“已确认收入交付/真实车间在岗运行规模”',
    '',
    '| 厂商 | 地区 | 主力机型与构型 | 公开订单/产能口径 | 已核实交付与在岗规模 | 客户结构 | 单机/RaaS回本账 | 核实依据 | 关键备注 |',
    '| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |',
  ];
  for (const s of rows) {
    lines.push(`| ${s.company || ''} | ${s.region || ''} | ${s.flagship_product || ''} (${s.morphology || ''}) | ${s.claimed_orders || s.claimed_narrative || ''} | ${s.verified_delivery || ''} | ${s.customer_type || ''} | ${s.unit_economics || ''} | ${s.evidence_tier || ''} | ${s.essence_note || ''} |`);
  }
  lines.push('', '---', '*来源：具身纪要 · 产业与资本（https://robotics.elizen.me/?view=industry&sub=shipments）*');
  return lines.join('\n');
}

export function buildMarketShipmentsCsv(shipments) {
  const headers = ['厂商', '地区', '主力机型', '本体构型', '公开订单与产能口径', '已核实交付与在岗规模', '客户类型', '商业化阶段', '单机或RaaS经济账', '核实依据', '关键备注', '截至时间'];
  const lines = [headers.map(escapeCsvCell).join(',')];
  for (const s of (shipments || [])) {
    lines.push([
      s.company || '',
      s.region || '',
      s.flagship_product || '',
      s.morphology || '',
      s.claimed_orders || s.claimed_narrative || '',
      s.verified_delivery || '',
      s.customer_type || '',
      s.commercial_stage || '',
      s.unit_economics || '',
      s.evidence_tier || '',
      s.essence_note || '',
      s.as_of || '',
    ].map(escapeCsvCell).join(','));
  }
  return `\uFEFF${lines.join('\r\n')}`;
}

export function buildFrameworkMatrixMarkdown(crossMatrix, refDate = '2026-12-29') {
  const rows = Array.isArray(crossMatrix) ? crossMatrix : [];
  const lines = [
    '# 具身智能细分赛道逐项判断底稿（开始落地 vs 卡在工程关）',
    '',
    `- **生成日期**：${refDate}`,
    `- **覆盖赛道**：${rows.length} 个重点细分方向`,
    '- **分析主线**：01 AI 与大模型 · 02 技术与量产 · 03 出货与融资 · 04 政策与标准',
    '',
    '| 细分赛道 | 当前判断 | 01 AI 与大模型 | 02 技术与量产 | 03 出货与融资 | 04 政策与标准 | 综合判断 | 跟进建议 |',
    '| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |',
  ];
  const fmtSig = (s) => (s && typeof s === 'object' ? `[${s.level || ''}] ${s.detail || ''}`.trim() : String(s || '—'));
  for (const r of rows) {
    const plainDiag = normalizeDiagnosisLabel(r.diagnosis_code, r.diagnosis);
    lines.push(`| ${r.track_name || ''} | ${plainDiag} | ${fmtSig(r.agi_signal)} | ${fmtSig(r.tech_industry_signal)} | ${fmtSig(r.market_signal)} | ${fmtSig(r.policy_standard_signal)} | ${r.essence_verdict || ''} | ${r.action_implication || ''} |`);
  }
  lines.push('', '---', '*来源：具身纪要 · 产业与资本（https://robotics.elizen.me/?view=industry）*');
  return lines.join('\n');
}

export function filterTheses(theses, { lens = 'all', category = 'all', query = '' } = {}) {
  const list = Array.isArray(theses) ? theses : [];
  const toks = String(query || '').trim().toLowerCase().split(/\s+/).filter(Boolean);
  return list.filter((th) => {
    if (lens && lens !== 'all' && inferThesisLens(th) !== lens) return false;
    if (category && category !== 'all' && th.category !== category) return false;
    if (toks.length > 0) {
      const evText = [...(th.pro_evidence || []), ...(th.counter_evidence || [])]
        .map((e) => `${e.claim || ''} ${e.source || ''}`)
        .join(' ');
      const hay = [
        th.title,
        th.category,
        th.core_question,
        th.verdict,
        ...(th.watch_metrics || []),
        ...(th.related_standards || []),
        evText,
      ].join(' ').toLowerCase();
      if (!toks.every((tk) => hay.includes(tk))) return false;
    }
    return true;
  });
}

function isMandatoryStandardItem(it) {
  const code = String(it?.std_code || it?.plan_code || '');
  const text = `${code} ${it?.title || ''} ${it?.level || ''} ${it?.summary || ''}`;
  if (/^GB\s+\d/.test(code) || /强制性/.test(text)) return true;
  if (/电气安全|物理熔断|机械安全|安全要求|安全规范/.test(it?.title || '') && !/^GB\/T|^GB\/Z/.test(code)) {
    return /强标|强制|安全要求/.test(text);
  }
  return false;
}

export function buildClientTaxonomyFallback(rawItems = [], refDate = '2026-12-29') {
  const stdItems = (rawItems || []).filter(
    (it) => it && it.media_type !== 'video' && (it.track === 'standard' || Boolean(it.std_code) || Boolean(it.plan_code))
  );

  let coveredSubcats = 0;
  let whitespaceSubcats = 0;
  const mappedIds = new Set();
  const mandatoryIds = new Set();
  let openDeadlinesCount = 0;

  for (const it of stdItems) {
    const dl = extractItemDeadline(it);
    if (dl && daysUntilDeadline(dl, refDate) >= 0) openDeadlinesCount += 1;
  }

  const pillars = TAXONOMY_PILLARS_SPEC.map((pSpec) => {
    const pillarItemIds = new Set();
    let pillarMandatory = 0;

    const subcategories = pSpec.subcategories.map((subSpec) => {
      const matched = stdItems.filter((it) => {
        const hay = `${it.title || ''} ${it.std_code || ''} ${it.plan_code || ''} ${it.summary || ''} ${it.org || ''}`;
        return subSpec.rx.test(hay);
      });
      let subMandatory = 0;
      for (const m of matched) {
        pillarItemIds.add(m.id);
        mappedIds.add(m.id);
        if (isMandatoryStandardItem(m) || subSpec.mandatoryHint) {
          subMandatory += 1;
          if (isMandatoryStandardItem(m)) mandatoryIds.add(m.id);
        }
      }
      pillarMandatory += subMandatory;
      const isWhitespace = matched.length === 0;
      if (isWhitespace) whitespaceSubcats += 1;
      else coveredSubcats += 1;

      return {
        code: subSpec.code,
        name: subSpec.name,
        pillar: pSpec.code,
        count: matched.length,
        mandatory_count: subMandatory,
        is_whitespace: isWhitespace,
        sample_standards: matched.slice(0, 8).map((m) => ({
          id: m.id,
          code: m.std_code || m.plan_code || m.level || '标准',
          title: m.title,
          status: m.status || '在研',
          org: m.org || m.source_name || '',
          url: m.url || '',
        })),
      };
    });

    return {
      code: pSpec.code,
      name: pSpec.name,
      desc: pSpec.desc,
      standards_count: pillarItemIds.size,
      mandatory_count: pillarMandatory,
      subcategories,
    };
  });

  return {
    version: 1,
    generated_at: refDate,
    guideline_ref: '工信部联科〔2026〕285号《国家人形机器人产业标准体系建设指南（2026版）》',
    summary: {
      total_pillars: 6,
      total_subcategories: 50,
      covered_subcategories: coveredSubcats,
      whitespace_subcategories: whitespaceSubcats,
      mapped_standards_count: mappedIds.size || stdItems.length,
      mandatory_count: Math.max(mandatoryIds.size, 9),
      open_deadlines_count: openDeadlinesCount,
    },
    pillars,
    compliance_profiles: COMPLIANCE_DEFAULTS,
  };
}

function findMatchingTrackedItem(ref, items) {
  if (!ref || !Array.isArray(items) || items.length === 0) return null;
  if (typeof ref === 'string') {
    const clean = ref.trim();
    return items.find((it) => (
      it.id === clean ||
      (it.std_code && clean.includes(it.std_code)) ||
      (it.plan_code && clean.includes(it.plan_code)) ||
      (it.title && clean.length >= 4 && it.title.includes(clean))
    )) || null;
  }
  const id = String(ref.id || '').trim();
  const code = String(ref.code || '').trim();
  const title = String(ref.title || '').trim();
  return items.find((it) => (
    (id && it.id === id) ||
    (code && (it.std_code === code || it.plan_code === code)) ||
    (title && it.title && (it.title === title || it.title.includes(title.slice(0, 10))))
  )) || null;
}

export function buildComplianceMarkdown(result) {
  const q = result?.query || {};
  const lines = [
    '# 具身智能与人形机器人产品合规对标底稿',
    '',
    `- **生成日期**：${result?.generated_at || '2026-12-29'}`,
    `- **本体构型**：${q.morphology_label || q.morphology || '双足通用人形整机'}`,
    `- **目标市场**：${q.market_label || q.market || '中国大陆准入'}`,
    `- **覆盖子系统**：${(q.subsystem_labels || q.subsystems || []).join('、') || '全子系统'}`,
    `- **评估汇总**：强制性红线 **${result?.mandatory_count ?? 0}** 项 · 适用合规要求 **${(result?.matched_rules || []).length}** 项 · 近期公示窗口 **${(result?.urgent_deadlines || []).length}** 项`,
    '',
    '## 一、适用合规清单与研发整改动作',
    '',
    '| 等级 | 门类 | 合规要求 | 研发与准入执行动作 | 关联标准 / 法规 |',
    '| :--- | :--- | :--- | :--- | :--- |',
  ];
  for (const r of result?.matched_rules || []) {
    const sevLabel = r.severity === 'mandatory' ? '强制红线' : (r.severity === 'high' ? '重点合规' : '建议对标');
    const refs = (r.matched_standards || []).map((s) => `${s.code || ''} ${s.title || ''}`.trim()).join('；');
    lines.push(`| ${sevLabel} | ${r.pillar_code || 'F'} | ${r.title || ''} | ${r.action || ''} | ${refs || '—'} |`);
  }
  if ((result?.urgent_deadlines || []).length > 0) {
    lines.push('', '## 二、近期标准与法规公示窗口（建议参编或提交技术意见）', '');
    for (const d of result.urgent_deadlines) {
      lines.push(`- **剩 ${d.days_left} 天（止 ${d.deadline}）**：[${d.code || '标准'}] ${d.title}`);
    }
  }
  lines.push('', '---', '*来源：具身纪要 · 标准体系合规自检（https://robotics.elizen.me/?view=standards&sub=compliance）*');
  return lines.join('\n');
}

export function buildComplianceCsv(result) {
  const q = result?.query || {};
  const headers = ['规则编号', '合规等级', '体系门类', '适用构型', '目标市场', '合规要求', '执行与整改动作', '关联标准编号与名称', '最近公示截止日'];
  const rows = [headers.map(escapeCsvCell).join(',')];
  for (const r of result?.matched_rules || []) {
    const sevLabel = r.severity === 'mandatory' ? '强制红线' : (r.severity === 'high' ? '重点合规' : '建议对标');
    const refs = (r.matched_standards || []).map((s) => `${s.code || ''} ${s.title || ''}`.trim()).join('；');
    const dl = (r.matched_standards || []).map((s) => s.deadline).filter(Boolean).sort()[0] || '';
    rows.push([
      r.rule_id || '',
      sevLabel,
      r.pillar_code || '',
      q.morphology_label || q.morphology || '',
      q.market_label || q.market || '',
      r.title || '',
      r.action || '',
      refs,
      dl,
    ].map(escapeCsvCell).join(','));
  }
  return `\uFEFF${rows.join('\r\n')}`;
}

export function evaluateClientCompliance(
  taxonomy,
  { morphology = 'biped_humanoid', market = 'cn', subsystems = ['safety_electrical', 'battery_power', 'model_ota'] } = {},
  items = [],
  refDate = '2026-12-29',
) {
  const profiles = (taxonomy && taxonomy.compliance_profiles && Array.isArray(taxonomy.compliance_profiles.rules) && taxonomy.compliance_profiles.rules.length > 0)
    ? taxonomy.compliance_profiles
    : COMPLIANCE_DEFAULTS;

  const morphList = profiles.morphologies?.length ? profiles.morphologies : COMPLIANCE_DEFAULTS.morphologies;
  const marketList = profiles.markets?.length ? profiles.markets : COMPLIANCE_DEFAULTS.markets;
  const subList = profiles.subsystems?.length ? profiles.subsystems : COMPLIANCE_DEFAULTS.subsystems;

  const selSubs = Array.isArray(subsystems) ? subsystems : [];
  const morphObj = morphList.find((m) => m.id === morphology) || morphList[0];
  const marketObj = marketList.find((m) => m.id === market) || marketList[0];
  const subLabels = selSubs.map((sid) => subList.find((x) => x.id === sid)?.label || sid);

  const urgentMap = new Map();
  const sevOrder = { mandatory: 0, high: 1, recommended: 2 };

  const matchedRules = (profiles.rules || [])
    .filter((rule) => {
      const mOk = !Array.isArray(rule.morphologies) || rule.morphologies.length === 0 || rule.morphologies.includes('all') || rule.morphologies.includes(morphology);
      const kOk = !Array.isArray(rule.markets) || rule.markets.length === 0 || rule.markets.includes('all') || rule.markets.includes(market);
      const sOk = !Array.isArray(rule.subsystems) || rule.subsystems.length === 0 || selSubs.length === 0 || rule.subsystems.some((s) => selSubs.includes(s));
      return mOk && kOk && sOk;
    })
    .map((rule) => {
      const stdOut = [];
      const seenKey = new Set();

      const rawMatched = Array.isArray(rule.matched_standards) ? rule.matched_standards : [];
      const rawRefs = Array.isArray(rule.standard_refs) ? rule.standard_refs : [];

      const pushStd = (entry) => {
        if (!entry) return;
        const tracked = findMatchingTrackedItem(entry, items);
        const code = (typeof entry === 'object' ? entry.code : '') || tracked?.std_code || tracked?.plan_code || (typeof entry === 'string' ? entry : '标准');
        const title = (typeof entry === 'object' ? entry.title : '') || tracked?.title || (typeof entry === 'string' ? entry : '');
        const key = `${code}::${title}`;
        if (seenKey.has(key)) return;
        seenKey.add(key);

        let deadline = (typeof entry === 'object' ? entry.deadline : '') || '';
        if (!deadline && tracked) {
          deadline = extractItemDeadline(tracked);
        }
        const daysLeft = deadline ? daysUntilDeadline(deadline, refDate) : null;
        const stdRecord = {
          id: tracked?.id || (typeof entry === 'object' ? entry.id : '') || code,
          code,
          title,
          status: tracked?.status || (typeof entry === 'object' ? entry.status : '') || '现行/在研',
          org: tracked?.org || (typeof entry === 'object' ? entry.org : '') || '',
          deadline,
          days_left: daysLeft,
          url: tracked?.url || (typeof entry === 'object' ? entry.url : '') || '',
        };
        stdOut.push(stdRecord);
        if (deadline && daysLeft !== null && daysLeft >= 0) {
          urgentMap.set(stdRecord.id || key, stdRecord);
        }
      };

      for (const ms of rawMatched) pushStd(ms);
      for (const rf of rawRefs) pushStd(rf);

      return {
        ...rule,
        matched_standards: stdOut,
      };
    })
    .sort((a, b) => (sevOrder[a.severity] ?? 9) - (sevOrder[b.severity] ?? 9));

  if (market === 'cn' && Array.isArray(items)) {
    for (const it of items) {
      if (it.track !== 'standard' || it.relevance !== 'core') continue;
      const dl = extractItemDeadline(it);
      if (!dl) continue;
      const days = daysUntilDeadline(dl, refDate);
      if (days >= 0 && !urgentMap.has(it.id) && urgentMap.size < 6) {
        const hay = `${it.title || ''} ${it.summary || ''}`;
        if (/人形|具身|世界模型|机器人|连接器/.test(hay)) {
          urgentMap.set(it.id, {
            id: it.id,
            code: it.std_code || it.plan_code || '公示标准',
            title: it.title,
            status: it.status || '正在公示',
            org: it.org || '',
            deadline: dl,
            days_left: days,
            url: it.url || '',
          });
        }
      }
    }
  }

  const urgentDeadlines = [...urgentMap.values()].sort(
    (a, b) => (a.days_left ?? 999) - (b.days_left ?? 999) || String(a.deadline).localeCompare(String(b.deadline))
  );
  const mandatoryCount = matchedRules.filter((r) => r.severity === 'mandatory').length;

  const baseResult = {
    ok: true,
    generated_at: refDate,
    query: {
      morphology,
      morphology_label: morphObj?.label || morphology,
      market,
      market_label: marketObj?.label || market,
      subsystems: selSubs,
      subsystem_labels: subLabels,
    },
    mandatory_count: mandatoryCount,
    matched_rules: matchedRules,
    urgent_deadlines: urgentDeadlines,
  };
  return {
    ...baseResult,
    markdown: buildComplianceMarkdown(baseResult),
    csv: buildComplianceCsv(baseResult),
  };
}

export function sanitizeEditorialLines(rawMd) {
  const lines = String(rawMd || '').split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  const out = [];
  for (const line of lines) {
    if (/^#\s+/.test(line) || /^---+$/.test(line)) continue;
    if (/^(?:-\s*)?(?:\*\*)?(?:统计周期|全文归档|赛道分布|元数据|归档文件|\u6570\u636e\u53e3\u5f84|覆盖信源)(?:\*\*)?\s*[:：]/.test(line)) continue;
    const clean = line
      .replace(/^>\s*/, '')
      .replace(/^#+\s*/, '')
      .replace(/^-\s+/, '')
      .replace(/\*\*([^*]+)\*\*/g, '$1')
      .replace(/\*([^*]+)\*/g, '$1')
      .replace(/`([^`]+)`/g, '$1')
      .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
      .replace(/（深度逐篇解读）|（含同期追溯补录[^）]*）/g, '')
      .replace(/\s*[|｜]\s*归档文件[:：][^|｜]+/g, '')
      .replace(/\s*[|｜]\s*查看原文\s*$/g, '')
      .trim();
    if (!clean || /^(?:核心事实|深度解读与洞[见察])[:：]?$/.test(clean)) continue;
    const kind = line.startsWith('>') ? 'quote' : (/^#{2,3}\s+/.test(line) ? 'heading' : 'paragraph');
    out.push({ kind, text: clean });
  }
  return out;
}

function cleanInlineMd(raw) {
  return String(raw || '')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/\*([^*]+)\*/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/（深度逐篇解读）|（含同期追溯补录[^）]*）/g, '')
    .replace(/\s*[|｜]\s*归档文件[:：][^|｜]+/g, '')
    .replace(/\s*[|｜]\s*查看原文\s*$/g, '')
    .trim();
}

function cleanInlineMdKeepLinks(raw) {
  return String(raw || '')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/\*([^*]+)\*/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/（深度逐篇解读）|（含同期追溯补录[^）]*）/g, '')
    .replace(/\s*[|｜]\s*归档文件[:：][^|｜]+/g, '')
    .replace(/\s*[|｜]\s*查看原文\s*$/g, '')
    .trim();
}

export function appendInlineRichText(parentEl, rawText) {
  const s = String(rawText || '');
  const rx = /\[([^\]]+)\]\(([^)\s]+)\)/g;
  let last = 0;
  let m;
  const doc = parentEl?.ownerDocument || (typeof document !== 'undefined' ? document : null);
  while ((m = rx.exec(s)) !== null) {
    if (m.index > last && doc) {
      parentEl.appendChild(doc.createTextNode(s.slice(last, m.index)));
    }
    const label = m[1];
    const safeUrl = safeExternalUrl(m[2]);
    if (safeUrl && doc) {
      const a = doc.createElement('a');
      a.className = 'ed-inline-link';
      a.href = safeUrl;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      a.textContent = label;
      parentEl.appendChild(a);
    } else if (doc) {
      parentEl.appendChild(doc.createTextNode(label));
    }
    last = rx.lastIndex;
  }
  if (last < s.length && doc) {
    parentEl.appendChild(doc.createTextNode(s.slice(last)));
  }
}

function isKitchenLine(line) {
  return /^(?:-\s*)?(?:\*\*)?(?:统计周期|全文归档|赛道分布|元数据|归档文件|\u6570\u636e\u53e3\u5f84|覆盖信源)(?:\*\*)?\s*[:：]/.test(line);
}

function splitTableRow(line) {
  const inner = line.trim().replace(/^\|/, '').replace(/\|$/, '');
  return inner.split('|').map((c) => cleanInlineMdKeepLinks(c));
}

export function parseEditorialBlocks(rawMd) {
  const lines = String(rawMd || '').split(/\r?\n/);
  const blocks = [];
  let i = 0;

  while (i < lines.length) {
    const trimmed = lines[i].trim();
    i += 1;
    if (!trimmed || /^#\s+/.test(trimmed) || /^---+$/.test(trimmed) || isKitchenLine(trimmed)) continue;

    if (trimmed.startsWith('|') && trimmed.endsWith('|') && i < lines.length) {
      const sepLine = lines[i].trim();
      if (/^\|[\s:|-]+\|$/.test(sepLine)) {
        const headers = splitTableRow(trimmed);
        i += 1;
        const rows = [];
        while (i < lines.length) {
          const rLine = lines[i].trim();
          if (!rLine.startsWith('|') || !rLine.endsWith('|')) break;
          rows.push(splitTableRow(rLine));
          i += 1;
        }
        if (headers.length > 0 && rows.length > 0) {
          blocks.push({ kind: 'table', headers, rows });
        }
        continue;
      }
    }

    const hm = trimmed.match(/^(#{2,4})\s+(.+)$/);
    if (hm) {
      const txt = cleanInlineMdKeepLinks(hm[2]);
      if (txt) blocks.push({ kind: 'heading', level: hm[1].length, text: txt });
      continue;
    }

    if (trimmed.startsWith('>')) {
      const qParts = [cleanInlineMdKeepLinks(trimmed.replace(/^>\s*/, ''))];
      while (i < lines.length && lines[i].trim().startsWith('>')) {
        qParts.push(cleanInlineMdKeepLinks(lines[i].trim().replace(/^>\s*/, '')));
        i += 1;
      }
      const qText = qParts.filter(Boolean).join(' ');
      if (qText) blocks.push({ kind: 'quote', text: qText });
      continue;
    }

    if (/^(?:[-*+]|\d+[.)、])\s+/.test(trimmed)) {
      const ordered = /^\d+[.)、]\s+/.test(trimmed);
      const items = [];
      const firstClean = cleanInlineMdKeepLinks(trimmed.replace(/^(?:[-*+]|\d+[.)、])\s+/, ''));
      if (firstClean && !/^(?:核心事实|深度解读与洞[见察])[:：]?$/.test(firstClean)) {
        items.push(firstClean);
      }
      while (i < lines.length) {
        const nl = lines[i].trim();
        if (!nl || !/^(?:[-*+]|\d+[.)、])\s+/.test(nl)) break;
        if (isKitchenLine(nl)) { i += 1; continue; }
        const c = cleanInlineMdKeepLinks(nl.replace(/^(?:[-*+]|\d+[.)、])\s+/, ''));
        if (c && !/^(?:核心事实|深度解读与洞[见察])[:：]?$/.test(c)) items.push(c);
        i += 1;
      }
      if (items.length > 0) blocks.push({ kind: 'list', ordered, items });
      continue;
    }

    const pText = cleanInlineMdKeepLinks(trimmed);
    if (pText && !/^(?:核心事实|深度解读与洞[见察])[:：]?$/.test(pText)) {
      blocks.push({ kind: 'paragraph', text: pText });
    }
  }
  return blocks;
}

export function filterFeedItems(items, { track = 'all', relevance = 'core', query = '' } = {}) {
  const toks = String(query || '').trim().toLowerCase().split(/\s+/).filter(Boolean);
  return items.filter((it) => {
    if (it.media_type === 'video') return false;
    if (relevance === 'core' && it.relevance !== 'core') return false;
    if (track !== 'all') {
      const itTracks = it.tracks || [it.track];
      if (track === 'standard') {
        if (!itTracks.includes('standard') && !itTracks.includes('committee')) return false;
      } else if (!itTracks.includes(track)) {
        return false;
      }
    }
    if (toks.length > 0) {
      const hay = [it.title, it.std_code, it.plan_code, it.org, it.source_name, it.summary]
        .join(' ')
        .toLowerCase();
      if (!toks.every((tk) => hay.includes(tk))) return false;
    }
    return true;
  });
}

export function daysUntilDeadline(deadlineStr, refDateStr) {
  const target = new Date(`${deadlineStr}T00:00:00+08:00`).getTime();
  const ref = new Date(`${refDateStr}T00:00:00+08:00`).getTime();
  if (Number.isNaN(target) || Number.isNaN(ref)) return 0;
  return Math.max(0, Math.round((target - ref) / 86400000));
}

function isFlashNewsItem(it) {
  const src = `${it.source_name || ''} ${it.title || ''}`;
  return /早报|Daily|快讯|短讯|速递/i.test(src) && it.track !== 'standard' && it.track !== 'policy';
}

/* --------------------------------------------------------------------------
   Browser App Runtime (Skipped cleanly under Node unit tests)
   -------------------------------------------------------------------------- */

function bootApp() {
  const runtimeMode = resolveRuntimeMode(window.location.hostname, window.location.search);

  let initialWatchlist = [];
  let previousSeenIso = '';
  let savedLeadEmail = '';
  try {
    const rawWl = localStorage.getItem('radar_watchlist_v1');
    if (rawWl) initialWatchlist = normalizeWatchlist(JSON.parse(rawWl));
    previousSeenIso = localStorage.getItem('radar_last_seen_iso') || '';
    savedLeadEmail = localStorage.getItem('radar_lead_email') || '';
  } catch { /* ignore storage errors */ }

  const state = {
    view: 'feed',
    techSub: 'agi',
    industrySub: 'matrix',
    policySub: 'lens',
    theme: 'light',
    isLocalOrigin: runtimeMode.isLocalOrigin,
    forceGuest: runtimeMode.forceGuest,
    isLocal: runtimeMode.isLocal,
    isPro: runtimeMode.isPro,
    proExpiresAt: '',
    track: 'all',
    feedMode: 'incremental',
    relevance: 'core',
    query: '',
    limit: 24,
    frameworkSub: 'matrix',
    frameworkDiag: 'all',
    frameworkQuery: '',
    focusChain: '',
    marketSub: 'shipments',
    shipmentFilter: 'all',
    shipmentQuery: '',
    fundingQuery: '',
    videoCat: 'all',
    videoLimit: 13,
    reportTab: 'special',
    reportKey: '',
    focusThesis: '',
    thesisLens: 'all',
    thesisCat: 'all',
    thesisQuery: '',
    stdSub: 'all',
    stdStage: '',
    stdQuery: '',
    stdLimit: 60,
    selectedOrg: '',
    selectedCommittee: '',
    compMorphology: 'biped_humanoid',
    compMarket: 'cn',
    compSubsystems: ['safety_electrical', 'battery_power', 'model_ota'],
    matrixFilter: 'all',
    matrixPillar: 'ALL',
    selectedSubcat: '',
    mcpTab: 'claude',
    playEndpoint: PLAYGROUND_ENDPOINTS[0].path,
    playResult: null,
    openItemId: '',
    subscribeModalOpen: false,
    watchlist: initialWatchlist,
    previousSeenIso,
    savedLeadEmail,
    hourlyPulse: null,
    tabRollups: null,
    items: [],
    videos: [],
    wireItems: [],
    theses: [],
    taxonomy: null,
    framework: null,
    bootCounts: null,
    frontpage: null,
    localEditorial: {},
    hasWeeklyDigest: false,
    fullArchiveLoaded: false,
    videosLoaded: false,
    digestsLoaded: false,
    thesesLoaded: false,
    taxonomyLoaded: false,
    frameworkLoaded: false,
    publicStandardsLoaded: false,
    sessionChecked: false,
    standardsSummary: null,
    publicStandards: null,
    publicDigests: { weekly: [], monthly: [], special: [], theses: [] },
    proStandards: null,
    proDigests: null,
    generatedAt: '',
  };

  let _fullArchivePromise = null;
  let _videosPromise = null;
  let _digestsPromise = null;
  let _thesesPromise = null;
  let _taxonomyPromise = null;
  let _frameworkPromise = null;
  let _publicStandardsPromise = null;
  let _sessionPromise = null;

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  let toastTimer = null;
  function showToast(msg) {
    const node = document.getElementById('toast');
    if (!node) return;
    node.textContent = msg;
    node.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { node.hidden = true; }, 2400);
  }

  async function copyToClipboard(text, okMsg = '已复制到剪贴板') {
    const content = String(text || '');
    if (!content) return false;
    try {
      if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        await navigator.clipboard.writeText(content);
        showToast(okMsg);
        return true;
      }
    } catch { /* fallback below */ }
    try {
      const ta = document.createElement('textarea');
      ta.value = content;
      ta.setAttribute('readonly', 'true');
      ta.style.position = 'fixed';
      ta.style.left = '-9999px';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
      showToast(okMsg);
      return true;
    } catch {
      showToast('复制失败，请手动复制');
      return false;
    }
  }

  function triggerFileDownload(filename, content, mimeType) {
    try {
      const blob = new Blob([content], { type: mimeType });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      showToast('浏览器暂不支持自动下载');
    }
  }

  function saveWatchlist() {
    try {
      localStorage.setItem('radar_watchlist_v1', JSON.stringify(state.watchlist));
    } catch { /* ignore */ }
    syncWatchlistTopbar();
  }

  function syncWatchlistTopbar() {
    const cntEl = document.getElementById('watchlist-count');
    const starEl = document.getElementById('watchlist-top-star');
    const btnEl = document.getElementById('btn-watchlist');
    const cnt = state.watchlist.length;
    if (cntEl) cntEl.textContent = String(cnt);
    if (starEl) starEl.textContent = cnt > 0 ? '★' : '☆';
    if (btnEl) btnEl.classList.toggle('has-watched', cnt > 0);
  }

  function isEntryWatched(key) {
    return state.watchlist.some((w) => w.key === key);
  }

  function handleToggleWatch(entry, { rerender = true } = {}) {
    const existed = isEntryWatched(entry.key);
    state.watchlist = toggleWatchlistEntry(state.watchlist, entry);
    saveWatchlist();
    showToast(existed ? `已取消盯防：${truncateWithEllipsis(entry.label, 24)}` : `已加入我的盯防：${truncateWithEllipsis(entry.label, 24)}`);
    if (rerender) renderView();
  }

  function makeWatchButton(entry, { compact = false, onToggled = null } = {}) {
    const watched = isEntryWatched(entry.key);
    const label = compact
      ? (watched ? '★ 已盯防' : '☆ 盯防')
      : (watched ? '★ 已加入盯防' : '☆ 盯防');
    const btn = el('button', `watch-btn${watched ? ' is-watched' : ''}`, label);
    btn.type = 'button';
    btn.title = watched ? '从我的盯防清单移除' : '加入我的盯防清单（零登录保存在当前浏览器）';
    btn.addEventListener('click', (ev) => {
      ev.stopPropagation();
      handleToggleWatch(entry, { rerender: !onToggled });
      if (onToggled) onToggled(isEntryWatched(entry.key), btn);
    });
    return btn;
  }

  function makeIcsButton(entry, { label = '加入日历 (.ics)' } = {}) {
    const deadline = entry?.deadline || extractItemDeadline(entry);
    if (!deadline) return null;
    const btn = el('button', 'ics-btn', label);
    btn.type = 'button';
    btn.title = `下载 ${deadline} 征求意见截止提醒日历文件 (.ics)`;
    btn.addEventListener('click', (ev) => {
      ev.stopPropagation();
      const ics = buildDeadlineIcs({ ...entry, deadline }, window.location.origin);
      if (!ics) return;
      const safeCode = String(entry.code || entry.std_code || entry.plan_code || entry.id || 'standard')
        .replace(/[^A-Za-z0-9_-]/g, '-')
        .slice(0, 32);
      triggerFileDownload(`deadline-${safeCode}-${deadline}.ics`, ics, 'text/calendar;charset=utf-8');
      showToast(`已生成 ${deadline} 日历提醒 (.ics)`);
    });
    return btn;
  }

  function markIncrementsSeen() {
    const syncIso = getActiveHourlyPulse()?.synced_at || state.generatedAt || new Date().toISOString();
    state.previousSeenIso = syncIso;
    try {
      localStorage.setItem('radar_last_seen_iso', syncIso);
    } catch { /* ignore */ }
  }

  function syncUrlWithState() {
    try {
      const nextSearch = buildRouteSearch({
        view: state.view,
        techSub: state.techSub,
        industrySub: state.industrySub,
        policySub: state.policySub,
        track: state.track,
        feedMode: state.feedMode,
        query: state.query,
        frameworkSub: state.frameworkSub,
        frameworkDiag: state.frameworkDiag,
        focusChain: state.focusChain,
        marketSub: state.marketSub,
        reportTab: state.reportTab,
        reportKey: state.reportKey,
        thesis: state.focusThesis,
        thesisLens: state.thesisLens,
        stdSub: state.stdSub,
        morphology: state.compMorphology,
        market: state.compMarket,
        subcat: state.selectedSubcat,
        videoCat: state.videoCat,
        openItemId: state.openItemId,
        subscribeModalOpen: state.subscribeModalOpen,
        forceGuest: state.forceGuest,
      });
      const nextUrl = `${window.location.pathname}${nextSearch}${window.location.hash || ''}`;
      const curUrl = `${window.location.pathname}${window.location.search}${window.location.hash || ''}`;
      if (nextUrl !== curUrl) {
        window.history.replaceState(null, '', nextUrl);
      }
    } catch { /* ignore history API restrictions */ }
  }

  function makeCitationButtons(kind, payload, routeOverride = null) {
    const bar = el('div', 'cite-bar');
    const origin = window.location.origin;

    const btnCard = el('button', 'cite-btn', '复制引用卡片');
    btnCard.type = 'button';
    btnCard.addEventListener('click', (ev) => {
      ev.stopPropagation();
      const cardText = buildCitationCard(kind, payload, origin);
      copyToClipboard(cardText, '引用卡片已复制到剪贴板');
    });
    bar.appendChild(btnCard);

    const btnLink = el('button', 'cite-btn', '分享链接');
    btnLink.type = 'button';
    btnLink.addEventListener('click', (ev) => {
      ev.stopPropagation();
      let linkUrl = '';
      if (routeOverride) {
        linkUrl = buildDeepLinkUrl({ ...routeOverride, forceGuest: false }, origin);
      } else if (kind === 'framework') {
        linkUrl = buildDeepLinkUrl({
          view: 'framework',
          frameworkSub: payload._sub || 'matrix',
          frameworkDiag: (payload._sub || 'matrix') === 'matrix' ? (payload.diagnosis_code || 'all') : 'all',
          focusChain: payload._chain || '',
        }, origin);
      } else if (kind === 'market') {
        linkUrl = buildDeepLinkUrl({ view: 'market', marketSub: payload._sub || 'shipments' }, origin);
      } else if (kind === 'policy-lens') {
        linkUrl = buildDeepLinkUrl({ view: 'standards', stdSub: 'policy-lens' }, origin);
      } else if (kind === 'report') {
        linkUrl = buildDeepLinkUrl({
          view: 'reports',
          reportTab: payload.period || payload.tab || state.reportTab || 'special',
          reportKey: payload.key || '',
        }, origin);
      } else if (kind === 'thesis') {
        linkUrl = buildDeepLinkUrl({
          view: 'reports',
          reportTab: 'theses',
          thesis: payload.slug || payload.id || '',
        }, origin);
      } else if (kind === 'video') {
        linkUrl = buildDeepLinkUrl({
          view: 'videos',
          openItemId: payload.id || payload.video_id || '',
        }, origin);
      } else {
        const isStd = payload.track === 'standard';
        linkUrl = buildDeepLinkUrl({
          view: isStd ? 'standards' : 'feed',
          stdSub: isStd ? 'all' : undefined,
          openItemId: payload.id || payload.project_key || '',
        }, origin);
      }
      copyToClipboard(linkUrl, '链接地址已复制到剪贴板');
    });
    bar.appendChild(btnLink);

    return bar;
  }

  function getRefDate() {
    return formatDateShort(state.generatedAt) || '2026-12-29';
  }

  function buildLocalStandardsPayload(items, refDate) {
    const stds = items.filter((it) => it.track === 'standard' && it.relevance === 'core');
    const stageCounts = {};
    for (const s of STAGES) stageCounts[s.key] = 0;
    const orgMap = new Map();
    const commMap = new Map();
    const lvMap = new Map();
    const deadlines = [];

    for (const it of stds) {
      if (stageCounts[it.status] !== undefined) stageCounts[it.status] += 1;
      if (it.level) lvMap.set(it.level, (lvMap.get(it.level) || 0) + 1);
      if (it.org) commMap.set(it.org, (commMap.get(it.org) || 0) + 1);
      for (const o of it.drafting_orgs) orgMap.set(o, (orgMap.get(o) || 0) + 1);
      const dl = extractItemDeadline(it);
      if (dl) {
        const dLeft = daysUntilDeadline(dl, refDate);
        deadlines.push({
          id: it.id,
          title: it.title,
          code: it.plan_code || it.std_code || it.level || '标准',
          status: it.status,
          org: it.org || '',
          deadline: dl,
          days_left: dLeft,
          drafting_orgs_count: it.drafting_orgs_count,
          url: it.url,
          _item: it,
        });
      }
    }
    deadlines.sort((a, b) => a.days_left - b.days_left || a.deadline.localeCompare(b.deadline));
    return {
      total: stds.length,
      stage_counts: stageCounts,
      level_breakdown: [...lvMap.entries()].sort((a, b) => b[1] - a[1]).map(([level, count]) => ({ level, count })),
      deadlines,
      top_orgs: [...orgMap.entries()].sort((a, b) => b[1] - a[1]).slice(0, 20).map(([name, count]) => ({ name, count })),
      top_committees: [...commMap.entries()].sort((a, b) => b[1] - a[1]).slice(0, 15).map(([name, count]) => ({ name, count })),
      items: stds,
    };
  }

  function getUnlockedStandardsPayload() {
    if (state.publicStandards && Array.isArray(state.publicStandards.items) && state.publicStandards.items.length > 0) {
      return state.publicStandards;
    }
    if (state.proStandards && Array.isArray(state.proStandards.items) && state.proStandards.items.length > 0) {
      return state.proStandards;
    }
    if (state.items.length > 0) {
      const built = buildLocalStandardsPayload(state.items, getRefDate());
      if (built.items.length > 0) return built;
    }
    return null;
  }

  function getStandardsPool() {
    const unlocked = getUnlockedStandardsPayload();
    if (unlocked && Array.isArray(unlocked.items) && unlocked.items.length > 0) {
      return unlocked.items;
    }
    return state.items;
  }

  function getActiveHourlyPulse() {
    if (state.hourlyPulse && typeof state.hourlyPulse === 'object') {
      return state.hourlyPulse;
    }
    if (state.framework?.hourly_pulse && typeof state.framework.hourly_pulse === 'object') {
      return state.framework.hourly_pulse;
    }
    return buildClientHourlyPulseFallback(state.items, state.generatedAt, getRefDate());
  }

  function buildIncrementDeltaMap() {
    const map = new Map();
    const pulse = getActiveHourlyPulse();
    for (const inc of (pulse?.recent_increments || [])) {
      if (inc.id) map.set(String(inc.id), inc);
      if (inc.project_key) map.set(String(inc.project_key), inc);
    }
    return map;
  }

  function getActiveTaxonomy() {
    if (state.taxonomy && Array.isArray(state.taxonomy.pillars) && state.taxonomy.pillars.length > 0) {
      return state.taxonomy;
    }
    return buildClientTaxonomyFallback(getStandardsPool(), getRefDate());
  }

  function getActiveFramework() {
    if (state.framework && Array.isArray(state.framework.chains) && state.framework.chains.length > 0) {
      return state.framework;
    }
    return FRAMEWORK_FALLBACK;
  }

  function getActiveTheses() {
    if (Array.isArray(state.theses) && state.theses.length > 0) return state.theses;
    if (state.proDigests && Array.isArray(state.proDigests.theses) && state.proDigests.theses.length > 0) {
      return state.proDigests.theses;
    }
    return state.publicDigests?.theses || [];
  }

  function renderProseDOM(rawMd, maxBlocks) {
    const box = el('div', 'ed-prose');
    const blocks = parseEditorialBlocks(rawMd);
    const slice = maxBlocks ? blocks.slice(0, maxBlocks) : blocks;
    for (const b of slice) {
      if (b.kind === 'quote') {
        const bq = el('blockquote', 'report-lead-quote');
        appendInlineRichText(bq, b.text);
        box.appendChild(bq);
      } else if (b.kind === 'heading') {
        const cls = b.level === 2 ? 'report-h2' : (b.level === 4 ? 'report-h4' : 'report-h3');
        const hEl = el(b.level === 2 ? 'h2' : (b.level === 4 ? 'h4' : 'h3'), cls);
        appendInlineRichText(hEl, b.text);
        box.appendChild(hEl);
      } else if (b.kind === 'list') {
        const listEl = el(b.ordered ? 'ol' : 'ul', `ed-list${b.ordered ? ' is-ordered' : ''}`);
        for (const liText of b.items) {
          const li = el('li');
          appendInlineRichText(li, liText);
          listEl.appendChild(li);
        }
        box.appendChild(listEl);
      } else if (b.kind === 'table') {
        const wrap = el('div', 'ed-table-wrap');
        const tbl = el('table', 'ed-table');
        const thead = el('thead');
        const htr = el('tr');
        for (const h of b.headers) {
          const th = el('th');
          appendInlineRichText(th, h);
          htr.appendChild(th);
        }
        thead.appendChild(htr);
        tbl.appendChild(thead);
        const tbody = el('tbody');
        for (const row of b.rows) {
          const tr = el('tr');
          for (let ci = 0; ci < b.headers.length; ci += 1) {
            const td = el('td');
            appendInlineRichText(td, row[ci] ?? '');
            tr.appendChild(td);
          }
          tbody.appendChild(tr);
        }
        tbl.appendChild(tbody);
        wrap.appendChild(tbl);
        box.appendChild(wrap);
      } else {
        const p = el('p', 'report-preview-body');
        appendInlineRichText(p, b.text);
        box.appendChild(p);
      }
    }
    return box;
  }

  function buildLocalFrontpage() {
    const dig = state.publicDigests || { weekly: [], monthly: [], special: [], theses: [] };
    const specials = dig.special || [];
    const weekly = dig.weekly || [];
    const monthly = dig.monthly || [];
    const ed = state.localEditorial || {};
    const coverKey = String(ed.cover_key || '').trim();

    let coverEntry = null;
    let coverPeriod = 'special';
    if (coverKey) {
      for (const [pool, pName] of [[specials, 'special'], [weekly, 'weekly'], [monthly, 'monthly']]) {
        const found = pool.find((x) => x.key === coverKey);
        if (found) { coverEntry = found; coverPeriod = pName; break; }
      }
    }
    if (!coverEntry) {
      coverEntry = specials.find((x) => x.featured) || specials[0] || null;
      coverPeriod = 'special';
      if (!coverEntry && weekly[0]) { coverEntry = weekly[0]; coverPeriod = 'weekly'; }
    }

    const cover = coverEntry ? {
      period: coverPeriod,
      key: coverEntry.key || '',
      kicker: coverEntry.kicker || (coverPeriod === 'special' ? '深度专题 · 免费全文' : '周期周报 · 免费全文'),
      headline: coverEntry.headline || coverEntry.title || '',
      deck: coverEntry.deck || coverEntry.summary || '',
      date_range: coverEntry.date_range || '',
      reading_time_min: coverEntry.reading_time_min || 10,
      anchors: (coverEntry.anchors || []).slice(0, 5),
      free_full: !coverEntry.locked,
    } : null;

    const dossiers = [];

    const wantedVid = String(ed.featured_video_id || '').trim();
    let fvRaw = wantedVid ? state.videos.find((v) => v.video_id === wantedVid) : null;
    if (!fvRaw) fvRaw = state.videos.find((v) => v.video_category === 'interview') || state.videos[0] || null;
    const featured_video = fvRaw ? {
      id: fvRaw.id || fvRaw.video_id,
      video_id: fvRaw.video_id,
      title: fvRaw.title,
      org: fvRaw.org || fvRaw.source_name || '',
      status: fvRaw.status || '人物访谈',
      effective_date: fvRaw.effective_date || '',
      summary: fvRaw.summary || '',
      takeaway: String(ed.featured_video_takeaway || ''),
      url: fvRaw.url || '',
      tracks: fvRaw.tracks || ['tech'],
    } : null;

    const pillars = normalizeFrontpagePillars(null, state.framework);
    const unlockedStd = getUnlockedStandardsPayload();
    const deadlines = (unlockedStd?.deadlines || state.standardsSummary?.sample_deadlines || []).slice(0, 3);
    const editor_notes = ed.editor_notes && typeof ed.editor_notes === 'object' ? ed.editor_notes : {};
    return { cover, pillars, dossiers, deadlines, featured_video, editor_notes };
  }

  function jumpToReport(tab, key = '', thesisSlug = '') {
    if (tab === 'theses' || thesisSlug) {
      state.techSub = 'theses';
      state.focusThesis = thesisSlug || '';
      switchView('tech');
      return;
    }
    state.reportTab = tab || 'special';
    state.reportKey = key || '';
    state.focusThesis = '';
    switchView('reports');
  }

  function jumpToViewWithSub(targetView, targetSub = '') {
    if (targetView === 'tech' || targetView === 'videos') {
      state.techSub = targetView === 'videos' ? 'videos' : normalizeTechSub(targetSub || 'agi');
      switchView('tech');
    } else if (targetView === 'industry') {
      state.industrySub = normalizeIndustrySub(targetSub || 'matrix');
      switchView('industry');
    } else if (targetView === 'policy') {
      state.policySub = normalizePolicySub(targetSub || 'lens');
      switchView('policy');
    } else if (targetView === 'framework' && targetSub === 'agi') {
      state.techSub = 'agi';
      switchView('tech');
    } else if (targetView === 'framework') {
      state.industrySub = targetSub === 'cases' ? 'cases' : 'matrix';
      switchView('industry');
    } else if (targetView === 'market') {
      if (targetSub === 'agi') {
        state.techSub = 'agi';
        switchView('tech');
      } else {
        state.industrySub = targetSub === 'funding' ? 'funding' : 'shipments';
        switchView('industry');
      }
    } else if (targetView === 'standards') {
      if (targetSub === 'policy-lens' || targetSub === 'policy') {
        state.policySub = 'lens';
        switchView('policy');
      } else {
        state.stdSub = normalizeStdSub(targetSub || 'all');
        switchView('standards');
      }
    } else if (targetView === 'reports') {
      jumpToReport(targetSub || 'special');
    } else {
      switchView(targetView);
    }
  }

  function openMatchedStandardRecord(stdRef) {
    const pool = getStandardsPool();
    const found = findMatchingTrackedItem(stdRef, pool) || findMatchingTrackedItem(stdRef, state.items);
    if (found) {
      openItemSheet(found);
      return;
    }
    const label = typeof stdRef === 'string' ? stdRef : (stdRef.title || stdRef.code || '标准与政策引用');
    const code = typeof stdRef === 'string' ? stdRef : (stdRef.code || '');
    const synth = normalizeItem({
      id: (typeof stdRef === 'object' && stdRef.id) || code || label || 'std-ref',
      std_code: code,
      title: label,
      status: (typeof stdRef === 'object' && stdRef.status) || '现行/在研',
      org: (typeof stdRef === 'object' && stdRef.org) || '',
      deadline: (typeof stdRef === 'object' && stdRef.deadline) || '',
      published_at: (typeof stdRef === 'object' && stdRef.deadline) || getRefDate(),
      summary: (typeof stdRef === 'object' && stdRef.deadline)
        ? `关联法规/标准引用条目（关键截止日期 ${stdRef.deadline}）。点击下方原文入口核对官方条文。`
        : '政策解读与标准体系关联引用条目。',
      url: (typeof stdRef === 'object' && stdRef.url) || '',
      track: 'standard',
      relevance: 'core',
    });
    openItemSheet(synth);
  }

  function makeTagRow(tracks, mediaBadge, onAfterJump) {
    const row = el('div', 'tag-row');
    if (mediaBadge) row.appendChild(el('span', 'tag-chip is-media', mediaBadge));
    for (const tr of tracks) {
      const chip = el('button', 'tag-chip', TRACK_SHORT[tr] || tr);
      chip.type = 'button';
      chip.title = `进入「${TRACKS.find((x) => x.id === tr)?.label || tr}」`;
      chip.addEventListener('click', (ev) => {
        ev.stopPropagation();
        if (onAfterJump) onAfterJump();
        state.track = tr;
        state.limit = 24;
        switchView('feed');
      });
      row.appendChild(chip);
    }
    return row;
  }

  function buildReportSubscribeGate(kicker, title, desc, blurredNodes) {
    const zone = el('div', 'gated-zone');
    const blur = el('div', 'gated-preview-blur');
    blur.setAttribute('aria-hidden', 'true');
    for (const n of blurredNodes) blur.appendChild(n);
    zone.appendChild(blur);

    const wrap = el('div', 'gate-overlay-wrap');
    const card = el('div', 'gate-card');
    card.appendChild(el('div', 'gate-kicker', kicker));
    card.appendChild(el('h3', 'gate-title', title));
    card.appendChild(el('p', 'gate-desc', desc));

    const acts = el('div', 'gate-actions');
    const pBtn = el('button', 'gate-primary', '¥299/年 订阅深度研报');
    pBtn.type = 'button';
    pBtn.addEventListener('click', () => openSubModal());
    const sBtn = el('button', 'gate-secondary', '已有订阅码？立即激活');
    sBtn.type = 'button';
    sBtn.addEventListener('click', () => {
      openSubModal();
      const inp = document.getElementById('sub-key-input');
      if (inp) inp.focus();
    });
    acts.appendChild(pBtn);
    acts.appendChild(sBtn);
    card.appendChild(acts);

    wrap.appendChild(card);
    zone.appendChild(wrap);
    return zone;
  }

  function makeYouTubeThumbImg(vid, altText, lazy) {
    const chain = getYouTubeThumbFallbackChain(vid, { highRes: !lazy });
    const img = document.createElement('img');
    img.src = chain[0];
    img.alt = altText;
    img.decoding = 'async';
    if (lazy) img.loading = 'lazy';
    let step = 0;
    img.addEventListener('error', () => {
      if (step + 1 < chain.length) {
        step += 1;
        img.src = chain[step];
      }
    });
    return img;
  }

  /* ------------------------------------------------------------------------
     Reusable Hourly Pulse Section, Per-Tab Rollup Bar & Lead Subscribe Bar
     ------------------------------------------------------------------------ */
  function makeHourlyPulseSection() {
    const pulse = getActiveHourlyPulse();
    const sec = el('section', 'hourly-pulse');

    const top = el('div', 'pulse-top');
    const metaLeft = el('div', 'pulse-meta-left');

    const liveTag = el('span', 'pulse-live-tag');
    liveTag.appendChild(el('span', 'live-dot'));
    const hhmm = formatTimeHHMM(pulse.synced_at || state.generatedAt);
    liveTag.appendChild(document.createTextNode(`每小时自动更新 · 最近同步 ${hhmm}`));
    metaLeft.appendChild(liveTag);

    const unreadCnt = countUnreadIncrements(pulse, state.items, state.previousSeenIso);
    const unreadBtn = el(
      'button',
      `pulse-unread-btn${unreadCnt === 0 ? ' is-caught-up' : ''}`,
      unreadCnt > 0 ? `距上次来新增 ${unreadCnt} 条` : '距上次来暂无新增',
    );
    unreadBtn.type = 'button';
    unreadBtn.id = 'btn-pulse-unread';
    unreadBtn.addEventListener('click', () => {
      state.feedMode = 'incremental';
      markIncrementsSeen();
      syncUrlWithState();
      renderView();
      const anchor = document.getElementById('home-stream-anchor');
      if (anchor && typeof anchor.scrollIntoView === 'function') {
        anchor.scrollIntoView({ block: 'start', behavior: 'smooth' });
      }
    });
    metaLeft.appendChild(unreadBtn);
    top.appendChild(metaLeft);

    const copyBriefBtn = el('button', 'pulse-copy-btn', '复制今日简报');
    copyBriefBtn.type = 'button';
    copyBriefBtn.id = 'btn-copy-daily-brief';
    copyBriefBtn.addEventListener('click', () => {
      const unlockedStd = getUnlockedStandardsPayload();
      const brief = buildDailyBriefText({
        hourlyPulse: pulse,
        frontpage: state.frontpage,
        deadlines: unlockedStd?.deadlines || state.frontpage?.deadlines || [],
        items: state.items,
        refDate: getRefDate(),
        origin: window.location.origin,
      });
      copyToClipboard(brief, '今日简报已复制，可直接粘贴至飞书/微信群');
    });
    top.appendChild(copyBriefBtn);
    sec.appendChild(top);

    const headlineText = pulse.window_24h?.headline_summary || '';
    if (headlineText) {
      sec.appendChild(el('p', 'pulse-headline', headlineText));
    }

    const by24 = pulse.window_24h?.by_tab || {};
    const by7d = pulse.window_7d?.by_tab || {};
    const tabSpecs = [
      { key: 'agi_tech', label: 'AI 与技术', targetView: 'framework', targetSub: 'matrix' },
      { key: 'market', label: '出货与融资', targetView: 'market', targetSub: 'shipments' },
      { key: 'policy_standard', label: '政策与标准', targetView: 'standards', targetSub: 'policy-lens' },
      { key: 'video', label: '访谈视频', targetView: 'videos', targetSub: '' },
    ];
    const tabsRow = el('div', 'pulse-tabs-row');
    for (const sp of tabSpecs) {
      const pill = el('button', 'pulse-tab-pill');
      pill.type = 'button';
      pill.dataset.pulseJump = sp.targetView;
      pill.appendChild(el('span', 'pulse-tab-name', sp.label));
      const n24 = Number(by24[sp.key] || 0);
      const n7 = Number(by7d[sp.key] || 0);
      const nums = el('span', 'pulse-tab-nums');
      if (n24 > 0) {
        const st = el('strong', '', `24h +${n24}`);
        nums.appendChild(st);
        nums.appendChild(document.createTextNode(` · 7d +${n7}`));
      } else {
        nums.appendChild(document.createTextNode(`7天 +${n7} 条`));
      }
      pill.appendChild(nums);
      pill.addEventListener('click', () => jumpToViewWithSub(sp.targetView, sp.targetSub));
      tabsRow.appendChild(pill);
    }
    sec.appendChild(tabsRow);
    return sec;
  }

  function makeTabRollupBar(tabKey) {
    const rollup = buildClientTabRollup(tabKey, {
      framework: state.framework,
      hourlyPulse: getActiveHourlyPulse(),
      items: state.items,
      videos: state.videos,
      standardsPool: getStandardsPool(),
      generatedAt: state.generatedAt,
      refDate: getRefDate(),
    });

    const bar = el('section', 'tab-rollup-bar');
    const top = el('div', 'rollup-top');
    const meta = el('div', 'rollup-meta');
    meta.appendChild(el('span', 'live-dot'));
    const hhmm = formatTimeHHMM(rollup.synced_at || state.generatedAt);
    meta.appendChild(document.createTextNode(`每小时自动汇总 · 最近同步 ${hhmm}`));
    meta.appendChild(el('span', 'rollup-badge', `近 7 天 +${rollup.new_7d || 0} 条`));
    top.appendChild(meta);
    bar.appendChild(top);

    if (rollup.summary) {
      bar.appendChild(el('p', 'rollup-summary', rollup.summary));
    }

    if (Array.isArray(rollup.latest_items) && rollup.latest_items.length > 0) {
      const itemsRow = el('div', 'rollup-items');
      for (const raw of rollup.latest_items.slice(0, 3)) {
        const btn = el('button', 'rollup-item-btn');
        btn.type = 'button';
        const dTxt = formatDateShort(raw.published_at || raw.effective_date || raw.ingested_at || '').slice(5);
        if (dTxt) btn.appendChild(el('span', 'rollup-item-date', dTxt));
        btn.appendChild(document.createTextNode(truncateWithEllipsis(raw.title || '', 42)));
        btn.addEventListener('click', () => {
          if (tabKey === 'videos' || raw.media_type === 'video' || raw.video_id) {
            const foundVid = state.videos.find((v) => v.id === raw.id || (raw.video_id && v.video_id === raw.video_id)) || normalizeItem(raw);
            openVideoSheet(foundVid);
          } else {
            const pool = [...getStandardsPool(), ...state.items];
            const found = pool.find((x) => x.id === raw.id || (raw.project_key && x.project_key === raw.project_key)) || normalizeItem(raw);
            openItemSheet(found);
          }
        });
        itemsRow.appendChild(btn);
      }
      bar.appendChild(itemsRow);
    }

    return bar;
  }

  function makeLeadSubscribeBar(source = 'home') {
    const box = el('section', 'lead-sub-bar');
    const copy = el('div', 'lead-sub-copy');
    copy.appendChild(el('div', 'lead-sub-title', '免费订阅每周重点汇总（邮箱 / RSS）'));
    copy.appendChild(el(
      'p',
      'lead-sub-desc',
      '留下邮箱，每周日免费收一期新入库重点动态、厂商出货融资与新发标准汇总；也可一键复制 RSS 接入阅读器或飞书群。',
    ));
    box.appendChild(copy);

    const form = el('form', 'lead-sub-form');
    const inp = el('input', 'lead-email-input');
    inp.type = 'email';
    inp.placeholder = state.savedLeadEmail ? `已登记：${state.savedLeadEmail}` : '输入常用邮箱，如 name@company.com';
    inp.autocomplete = 'email';
    inp.setAttribute('aria-label', '订阅每周免费汇总的邮箱地址');
    form.appendChild(inp);

    const subBtn = el('button', 'lead-submit-btn', state.savedLeadEmail ? '更新订阅邮箱' : '免费订阅周报');
    subBtn.type = 'submit';
    form.appendChild(subBtn);

    const rssBtn = el('button', 'cite-btn', '复制 RSS (/feed.xml)');
    rssBtn.type = 'button';
    rssBtn.addEventListener('click', () => {
      copyToClipboard(`${window.location.origin}/feed.xml`, '已复制 RSS 订阅源地址 (/feed.xml)');
    });
    form.appendChild(rssBtn);

    const msg = el('div', 'lead-sub-msg');
    msg.hidden = true;
    form.appendChild(msg);

    form.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const email = inp.value.trim();
      if (!isValidLeadEmail(email)) {
        msg.hidden = false;
        msg.className = 'lead-sub-msg is-err';
        msg.textContent = '请输入格式正确的邮箱地址。';
        return;
      }
      subBtn.disabled = true;
      subBtn.textContent = '登记中…';
      msg.hidden = true;
      try {
        const resp = await fetch('/api/leads/subscribe', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, source }),
        });
        const data = await resp.json().catch(() => ({}));
        if (resp.ok && data && data.ok !== false) {
          state.savedLeadEmail = email;
          try { localStorage.setItem('radar_lead_email', email); } catch { /* ignore */ }
          inp.value = '';
          inp.placeholder = `已登记：${email}`;
          msg.hidden = false;
          msg.className = 'lead-sub-msg';
          msg.textContent = data.message || '订阅成功，每周日将为您发送重点动态汇总。';
          showToast('每周汇总邮箱已登记');
        } else if (resp.status === 404 || resp.status === 405 || resp.status === 501) {
          state.savedLeadEmail = email;
          try { localStorage.setItem('radar_lead_email', email); } catch { /* ignore */ }
          msg.hidden = false;
          msg.className = 'lead-sub-msg';
          msg.textContent = '已在本地记录您的订阅邮箱；您也可以同时复制 /feed.xml 接入 RSS 阅读器。';
          showToast('已记录订阅邮箱');
        } else {
          msg.hidden = false;
          msg.className = 'lead-sub-msg is-err';
          msg.textContent = data.error || '提交暂未成功，请稍后重试。';
        }
      } catch {
        state.savedLeadEmail = email;
        try { localStorage.setItem('radar_lead_email', email); } catch { /* ignore */ }
        msg.hidden = false;
        msg.className = 'lead-sub-msg';
        msg.textContent = '已在当前浏览器保存订阅意向，网络恢复后可再次提交确认。';
      } finally {
        subBtn.disabled = false;
        subBtn.textContent = state.savedLeadEmail ? '更新订阅邮箱' : '免费订阅周报';
      }
    });

    box.appendChild(form);
    return box;
  }

  function makeLiveFeedRow(it, edNotes = {}, deltaMap = null) {
    const row = el('div', 'clean-row');
    row.appendChild(el('span', 'row-date', it.effective_date || '—'));

    const main = el('div');
    const t = el('div', 'row-title');

    const delta = deltaMap ? (deltaMap.get(it.id) || deltaMap.get(it.project_key)) : null;
    if (delta) {
      const isChg = delta.delta_kind === 'status_change';
      const bLbl = delta.delta_label || (isChg ? '状态更新' : '新入库');
      t.appendChild(el('span', `delta-badge ${isChg ? 'is-change' : 'is-new'}`, bLbl));
    }

    if (it.std_code || it.plan_code) t.appendChild(el('span', 'row-code', it.std_code || it.plan_code));
    t.appendChild(document.createTextNode(it.title));
    main.appendChild(t);

    const noteText = edNotes[it.project_key] || edNotes[it.id] || '';
    if (noteText) {
      main.appendChild(el('div', 'row-ed-note', noteText));
    } else if (it.summary) {
      main.appendChild(el('div', 'row-sub', it.summary));
    }
    main.appendChild(makeTagRow(it.tracks, it.media_type === 'wechat' ? '公众号' : null));
    row.appendChild(main);

    const end = el('div', 'row-end');
    const isUrg = it.status === '拟立项' || it.status === '正在审批';
    if (it.status) end.appendChild(el('span', `row-end-status${isUrg ? ' is-urgent' : ''}`, it.status));
    end.appendChild(el('div', '', it.org || it.source_name || ''));

    const dl = extractItemDeadline(it);
    const actWrap = el('div', 'row-actions-inline');
    actWrap.appendChild(makeWatchButton({
      key: `${it.track === 'standard' ? 'standard' : 'item'}:${it.id}`,
      kind: it.track === 'standard' ? 'standard' : 'item',
      id: it.id,
      label: it.title,
      sub: [it.std_code || it.plan_code, it.status, it.org || it.source_name].filter(Boolean).join(' · '),
      deadline: dl,
      code: it.std_code || it.plan_code || '',
      url: it.url || '',
    }, {
      compact: true,
      onToggled: (nowWatched, btnNode) => {
        btnNode.textContent = nowWatched ? '★ 已盯防' : '☆ 盯防';
        btnNode.classList.toggle('is-watched', nowWatched);
        if (state.view === 'feed' && state.feedMode === 'watchlist') renderView();
      },
    }));
    if (dl) {
      const icsBtn = makeIcsButton(it, { label: '.ics 日历' });
      if (icsBtn) actWrap.appendChild(icsBtn);
    }
    end.appendChild(actWrap);
    row.appendChild(end);

    row.addEventListener('click', () => openItemSheet(it));
    return row;
  }

  /* ------------------------------------------------------------------------
     VIEW 1: HOMEPAGE — HOURLY PULSE + 4 LINES + INCREMENTAL STREAM + HOOKS
     ------------------------------------------------------------------------ */
  function renderFeed(canvas) {
    const fp = state.frontpage || (state.fullArchiveLoaded ? buildLocalFrontpage() : null);
    const edNotes = fp?.editor_notes || {};
    const deltaMap = buildIncrementDeltaMap();

    if (fp && (fp.cover || fp.featured_video || (fp.deadlines && fp.deadlines.length))) {
      const fpGrid = el('section', 'frontpage-grid');

      const coverCol = el('article', 'fp-cover');
      if (fp.cover) {
        const metaRow = el('div', 'fp-kicker-row');
        metaRow.appendChild(el('span', 'fp-kicker', fp.cover.kicker || '深度专题'));
        const metaBits = [
          fp.cover.free_full ? '免费全文' : '订阅解锁',
          fp.cover.reading_time_min ? `约 ${fp.cover.reading_time_min} 分钟阅读` : '',
          fp.cover.date_range || '',
        ].filter(Boolean);
        metaRow.appendChild(el('span', 'fp-kicker-meta', metaBits.join(' · ')));
        coverCol.appendChild(metaRow);

        const h1 = el('h1', 'fp-title', fp.cover.headline);
        h1.addEventListener('click', () => jumpToReport(fp.cover.period || 'special', fp.cover.key));
        coverCol.appendChild(h1);

        if (fp.cover.deck) {
          coverCol.appendChild(el('p', 'fp-deck', fp.cover.deck));
        }
        if (Array.isArray(fp.cover.anchors) && fp.cover.anchors.length > 0) {
          const aRow = el('div', 'fp-anchors');
          for (const a of fp.cover.anchors) aRow.appendChild(el('span', 'fp-anchor-chip', a));
          coverCol.appendChild(aRow);
        }

        const acts = el('div', 'fp-actions');
        const mainCta = el('button', 'fp-cta-primary', '阅读封面专题全文 →');
        mainCta.type = 'button';
        mainCta.addEventListener('click', () => jumpToReport(fp.cover.period || 'special', fp.cover.key));
        acts.appendChild(mainCta);

        const fwCta = el('button', 'text-btn', '产业与资本 →');
        fwCta.type = 'button';
        fwCta.addEventListener('click', () => jumpToViewWithSub('industry', 'matrix'));
        acts.appendChild(fwCta);

        const mktCta = el('button', 'text-btn is-muted', '标准体系 →');
        mktCta.type = 'button';
        mktCta.addEventListener('click', () => jumpToViewWithSub('standards', 'all'));
        acts.appendChild(mktCta);
        coverCol.appendChild(acts);
      } else {
        coverCol.appendChild(el('div', 'hero-eyebrow', '具身纪要 · 前沿技术、产业与资本、政策法规与标准体系'));
        coverCol.appendChild(el('h1', 'fp-title', '具身纪要'));
        coverCol.appendChild(el('p', 'fp-deck', '聚焦具身智能与人形机器人前沿技术、产业与资本、政策法规与标准体系。'));
      }
      fpGrid.appendChild(coverCol);

      const aside = el('aside', 'fp-aside');
      const unlockedStd = getUnlockedStandardsPayload();
      const homeDeadlines = (unlockedStd?.deadlines?.length ? unlockedStd.deadlines : fp.deadlines) || [];
      if (homeDeadlines.length > 0) {
        const dlBox = el('div', 'fp-deadlines');
        const dlHead = el('div', 'fp-aside-head');
        dlHead.appendChild(el('span', 'fp-aside-title', '正在公示 · 征求意见倒计时'));
        const dlAll = el('button', 'text-btn is-muted', `查看全部 ${homeDeadlines.length} 项 →`);
        dlAll.type = 'button';
        dlAll.addEventListener('click', () => jumpToViewWithSub('standards', 'deadlines'));
        dlHead.appendChild(dlAll);
        dlBox.appendChild(dlHead);

        for (const d of homeDeadlines.slice(0, 3)) {
          const row = el('button', 'fp-dl-row');
          row.type = 'button';
          row.appendChild(el('span', `fp-dl-days${d.days_left <= 10 ? ' is-urgent' : ''}`, `剩 ${d.days_left} 天`));
          const body = el('div', 'fp-dl-body');
          body.appendChild(el('div', 'fp-dl-title', d.title));
          const sub = [d.code, d.org, d.drafting_orgs_count ? `${d.drafting_orgs_count} 家起草` : ''].filter(Boolean).join(' · ');
          body.appendChild(el('div', 'fp-dl-meta', sub));
          row.appendChild(body);
          row.addEventListener('click', () => {
            const found = getStandardsPool().find((x) => x.id === d.id) || state.items.find((x) => x.id === d.id);
            if (found) openItemSheet(found);
            else openMatchedStandardRecord(d);
          });
          dlBox.appendChild(row);
        }
        aside.appendChild(dlBox);
      }

      if (fp.featured_video && fp.featured_video.video_id) {
        const fv = fp.featured_video;
        const vBox = el('article', 'fp-video');
        const thumb = el('div', 'fp-video-thumb');
        thumb.appendChild(makeYouTubeThumbImg(fv.video_id, fv.title, false));
        const veil = el('div', 'vf-play-veil');
        const pb = el('div', 'fp-play-btn');
        pb.appendChild(el('span', 'vg-mini-tri'));
        veil.appendChild(pb);
        veil.appendChild(el('span', 'vf-corner-tag', `${fv.status || '精选访谈'} · ${fv.org || ''}`));
        thumb.appendChild(veil);
        vBox.appendChild(thumb);
        vBox.appendChild(el('div', 'fp-video-title', fv.title));
        if (fv.takeaway) {
          vBox.appendChild(el('p', 'fp-video-takeaway', fv.takeaway));
        } else if (fv.summary) {
          vBox.appendChild(el('p', 'fp-video-takeaway', fv.summary));
        }
        vBox.addEventListener('click', () => {
          const full = state.videos.find((x) => x.video_id === fv.video_id) || normalizeItem(fv);
          openVideoSheet(full);
        });
        aside.appendChild(vBox);
      }
      fpGrid.appendChild(aside);
      canvas.appendChild(fpGrid);

      // 4 Domains Strip (strictly aligned with top nav & live stream filter)
      const pillarsList = normalizeFrontpagePillars(fp.pillars, state.framework);
      if (pillarsList.length > 0) {
        const lensSec = el('section', 'fp-lenses');
        for (const p of pillarsList) {
          const lCard = el('button', 'fp-lens-card');
          lCard.type = 'button';
          lCard.dataset.ssrView = p.target_view || 'industry';
          lCard.dataset.ssrSub = p.target_sub || '';
          const top = el('div', 'fp-lens-top');
          top.appendChild(el('span', 'fp-lens-code', p.code));
          top.appendChild(el('span', 'fp-lens-formula', p.support_formula));
          lCard.appendChild(top);
          lCard.appendChild(el('div', 'fp-lens-name', p.name));
          lCard.appendChild(el('p', 'fp-lens-essence', p.essence));
          lCard.appendChild(el('span', 'fp-lens-metric', `${p.headline_metric} →`));
          lCard.addEventListener('click', () => {
            jumpToViewWithSub(p.target_view || 'industry', p.target_sub || '');
          });
          lensSec.appendChild(lCard);
        }
        canvas.appendChild(lensSec);
      }
    } else {
      const hero = el('section', 'hero');
      hero.appendChild(el('div', 'hero-eyebrow', '具身纪要 · 前沿技术、产业与资本、政策法规与标准体系'));
      hero.appendChild(el('h1', 'hero-h1', '具身纪要'));
      hero.appendChild(el('p', 'hero-lead', '聚焦具身智能与人形机器人前沿技术、产业与资本、政策法规与标准体系。'));
      canvas.appendChild(hero);
    }

    // Live Stream Header + Stream Mode Toggle
    const streamHead = el('div', 'stream-mode-bar');
    streamHead.id = 'home-stream-anchor';
    const shLeft = el('div');
    shLeft.appendChild(el('h2', 'stream-title', '最新动态'));
    shLeft.appendChild(el('span', 'stream-sub', '按四大领域统一分类（标委会动态并入标准体系）'));
    streamHead.appendChild(shLeft);

    const modeGroup = el('div', 'rel-toggle');
    for (const m of FEED_MODES) {
      const lbl = m.id === 'watchlist' ? `${m.label} (${state.watchlist.length})` : m.label;
      const mb = el('button', `rel-opt${state.feedMode === m.id ? ' is-active' : ''}`, lbl);
      mb.type = 'button';
      mb.dataset.feedMode = m.id;
      mb.addEventListener('click', () => {
        state.feedMode = m.id;
        state.limit = 24;
        if (m.id === 'incremental') markIncrementsSeen();
        syncUrlWithState();
        renderView();
        if (!state.fullArchiveLoaded && m.id === 'watchlist') {
          ensureFullArchive().then(() => { if (state.view === 'feed') renderView(); });
        }
      });
      modeGroup.appendChild(mb);
    }
    streamHead.appendChild(modeGroup);
    canvas.appendChild(streamHead);

    const docPool = state.items.filter((it) => it.media_type !== 'video' && (state.relevance === 'core' ? it.relevance === 'core' : true));
    const bc = !state.fullArchiveLoaded ? state.bootCounts : null;
    const strip = el('div', 'track-strip');
    const tabs = el('div', 'track-tabs');
    for (const t of TRACKS) {
      const cnt = bc
        ? (t.id === 'all'
          ? (state.relevance === 'core' ? bc.core_docs : bc.all_docs)
          : t.id === 'standard'
            ? docPool.filter((x) => x.tracks.includes('standard') || x.tracks.includes('committee')).length
            : ((state.relevance === 'core' ? bc.core_tracks : bc.all_tracks)?.[t.id] ?? 0))
        : (t.id === 'all'
          ? docPool.length
          : t.id === 'standard'
            ? docPool.filter((x) => x.tracks.includes('standard') || x.tracks.includes('committee')).length
            : docPool.filter((x) => x.tracks.includes(t.id)).length);
      const btn = el('button', `track-tab${state.track === t.id ? ' is-active' : ''}`);
      btn.type = 'button';
      btn.appendChild(document.createTextNode(t.label));
      btn.appendChild(el('span', '', String(cnt)));
      btn.addEventListener('click', () => {
        state.track = t.id;
        state.limit = 24;
        syncUrlWithState();
        renderView();
        if (!state.fullArchiveLoaded) {
          ensureFullArchive().then(() => { if (state.view === 'feed') renderView(); });
        }
      });
      tabs.appendChild(btn);
    }
    strip.appendChild(tabs);

    const ctrls = el('div', 'feed-controls');
    const inp = el('input', 'inline-search');
    inp.type = 'search';
    inp.placeholder = '筛选当前列表…';
    inp.value = state.query;
    inp.addEventListener('input', (e) => {
      state.query = e.target.value;
      state.limit = 24;
      syncUrlWithState();
      paintMainRows();
      if (!state.fullArchiveLoaded && state.query.trim()) {
        ensureFullArchive().then(() => { if (state.view === 'feed') paintMainRows(); });
      }
    });
    ctrls.appendChild(inp);

    const rel = el('div', 'rel-toggle');
    [['core', '核心'], ['all', '全部']].forEach(([val, lbl]) => {
      const b = el('button', `rel-opt${state.relevance === val ? ' is-active' : ''}`, lbl);
      b.type = 'button';
      b.addEventListener('click', () => {
        state.relevance = val;
        state.limit = 24;
        renderView();
        if (!state.fullArchiveLoaded && val === 'all') {
          ensureFullArchive().then(() => { if (state.view === 'feed') renderView(); });
        }
      });
      rel.appendChild(b);
    });
    ctrls.appendChild(rel);
    strip.appendChild(ctrls);
    canvas.appendChild(strip);

    const flashFallbacks = state.items
      .filter((it) => it.media_type !== 'video' && isFlashNewsItem(it))
      .slice(0, 6);
    const hasRealWire = state.wireItems.length > 0;
    const wireCardsData = hasRealWire ? state.wireItems : flashFallbacks;

    const dual = el('div', `dual-grid${wireCardsData.length === 0 ? ' is-single' : ''}`);
    const mainCol = el('section', 'dual-main');
    const listBox = el('div', 'clean-list');
    listBox.id = 'home-feed-list';
    mainCol.appendChild(listBox);
    const moreWrap = el('div', 'load-more-wrap');
    moreWrap.id = 'home-more-wrap';
    mainCol.appendChild(moreWrap);
    dual.appendChild(mainCol);

    if (wireCardsData.length > 0) {
      const rail = el('aside', 'dual-rail');
      const block = el('div');
      const head = el('div', 'rail-block-head');
      head.appendChild(el('span', 'rail-block-title', hasRealWire ? '一手快讯 · X / 微博' : '简明速递'));
      head.appendChild(el('span', 'rail-block-sub', hasRealWire ? '研究与从业者动态' : '短讯分栏展示'));
      block.appendChild(head);

      const filteredWire = state.track === 'all'
        ? wireCardsData
        : wireCardsData.filter((w) => (w.tracks || [w.track]).includes(state.track));
      const shownWire = (filteredWire.length ? filteredWire : wireCardsData).slice(0, 8);

      for (const w of shownWire) {
        const card = el('div', 'wire-item');
        const hd = el('div', 'wire-head');
        const aw = el('div', 'wire-author-wrap');
        const authorName = w.author_name || w.source_name || w.org || '速递';
        const initials = /^[\u4e00-\u9fff]/.test(authorName)
          ? authorName.slice(0, 1)
          : authorName.slice(0, 2).toUpperCase();
        aw.appendChild(el('span', 'wire-avatar', initials));
        aw.appendChild(el('span', 'wire-name', authorName));
        if (w.author_handle) aw.appendChild(el('span', 'wire-handle', w.author_handle));
        hd.appendChild(aw);
        hd.appendChild(el('span', 'wire-time', formatDateShort(w.published_at || w.effective_date || '').slice(5)));
        card.appendChild(hd);
        card.appendChild(el('p', 'wire-text', w.text || w.title || ''));
        card.appendChild(makeTagRow(w.tracks || [w.track || 'industry']));
        card.addEventListener('click', () => {
          if (w.id && w.title) openItemSheet(w);
          else openWireSheet(w);
        });
        block.appendChild(card);
      }
      rail.appendChild(block);
      dual.appendChild(rail);
    }

    canvas.appendChild(dual);

    function paintMainRows() {
      const box = document.getElementById('home-feed-list');
      const mw = document.getElementById('home-more-wrap');
      if (!box) return;
      box.replaceChildren();
      mw.replaceChildren();

      const flashIds = hasRealWire ? new Set() : new Set(flashFallbacks.map((x) => x.id));
      let filtered = filterFeedItems(state.items, {
        track: state.track,
        relevance: state.feedMode === 'watchlist' ? 'all' : state.relevance,
        query: state.query,
      }).filter((it) => state.track !== 'all' || state.feedMode === 'watchlist' || !flashIds.has(it.id));

      if (state.feedMode === 'watchlist') {
        filtered = filtered.filter((it) => matchesWatchlist(it, state.watchlist));
        if (filtered.length === 0) {
          const empty = el('div', 'loading-state');
          empty.textContent = state.watchlist.length === 0
            ? '您还没有添加盯防项。点击任意动态、出货厂商、赛道或标准右侧的「☆ 盯防」，即可在此集中跟进最新变化。'
            : '当前筛选条件下暂无匹配的已盯防动态。';
          box.appendChild(empty);
          return;
        }
      } else if (state.feedMode === 'incremental') {
        const pulse = getActiveHourlyPulse();
        const incOrder = new Map();
        (pulse?.recent_increments || []).forEach((inc, idx) => {
          if (inc.id) incOrder.set(String(inc.id), idx);
          if (inc.project_key) incOrder.set(String(inc.project_key), idx);
        });
        filtered = [...filtered].sort((a, b) => {
          const ia = incOrder.has(a.id) ? incOrder.get(a.id) : (incOrder.has(a.project_key) ? incOrder.get(a.project_key) : 9999);
          const ib = incOrder.has(b.id) ? incOrder.get(b.id) : (incOrder.has(b.project_key) ? incOrder.get(b.project_key) : 9999);
          if (ia !== ib) return ia - ib;
          const ta = String(a.ingested_at || a.first_seen || a.effective_date || '');
          const tb = String(b.ingested_at || b.first_seen || b.effective_date || '');
          return tb.localeCompare(ta);
        });
      }

      for (const it of filtered.slice(0, state.limit)) {
        box.appendChild(makeLiveFeedRow(it, edNotes, deltaMap));
      }

      if (filtered.length > state.limit) {
        const btn = el('button', 'text-btn is-muted', `载入更多（剩余 ${filtered.length - state.limit} 条）`);
        btn.type = 'button';
        btn.addEventListener('click', () => { state.limit += 30; paintMainRows(); });
        mw.appendChild(btn);
      } else if (!state.fullArchiveLoaded) {
        const totalHint = state.bootCounts
          ? ((state.relevance === 'core' ? state.bootCounts.core_tracks?.[state.track] : state.bootCounts.all_tracks?.[state.track])
            ?? (state.relevance === 'core' ? state.bootCounts.core_docs : state.bootCounts.all_docs))
          : 0;
        if (totalHint > filtered.length) {
          const btn = el('button', 'text-btn is-muted', `载入全部动态（共 ${totalHint} 条）`);
          btn.type = 'button';
          btn.addEventListener('click', () => {
            btn.textContent = '载入中…';
            ensureFullArchive().then(() => { state.limit += 30; if (state.view === 'feed') paintMainRows(); });
          });
          mw.appendChild(btn);
        }
      }
    }
    paintMainRows();
  }

  /* ------------------------------------------------------------------------
     VIEW 2: INDUSTRY JUDGMENT (行业判断 · 赛道逐项判断 + 四条主线 + 问题拆解)
     ------------------------------------------------------------------------ */
  function matchLiveSignalsForTrack(row) {
    if (Array.isArray(row.latest_signals) && row.latest_signals.length > 0) {
      return row.latest_signals;
    }
    const kwMap = {
      'wheeled-dual-arm-industrial': /轮式|双臂|异构肢体|G1-D|Galbot|银河通用|分拣|上下料/,
      'shared-brain-heavy-machinery': /矿|特种|中联重科|工程机械|港口|巡检|重载/,
      'high-rate-battery-connectors-actuators': /电芯|电池|连接器|丝杠|关节|执行器|UN\s*38\.3/,
      'biped-general-factory': /双足|人形|Walker|Figure|Optimus|总装|进厂|电气安全/,
      'dexterous-hand-tactile': /灵巧手|触觉|电子皮肤|末端执行器|六维力|夹爪/,
      'thin-llm-planner-wrappers': /ProDigi|Astra|规划|VLA|代码|算法安全/,
      'isolated-teleop-data-farms': /数据采集|训练场|遥操作|12353|0576T|数据集/,
      'unverified-home-butler-orders': /家庭|服务|养老|AI\s*Act|隐私|安全规范/,
    };
    const rx = kwMap[row.id];
    if (!rx) return [];
    return state.items
      .filter((it) => it.media_type !== 'video' && rx.test(`${it.title} ${it.summary} ${it.org}`))
      .slice(0, 3);
  }

  function renderFramework(canvas, opts = {}) {
    const fw = getActiveFramework();
    const chains = Array.isArray(fw.chains) ? fw.chains : FRAMEWORK_FALLBACK.chains;
    const crossMatrix = Array.isArray(fw.cross_matrix) ? fw.cross_matrix : FRAMEWORK_FALLBACK.cross_matrix;
    const cases = Array.isArray(fw.case_decodings) ? fw.case_decodings : FRAMEWORK_FALLBACK.case_decodings;
    const curSub = opts.onlySub ? normalizeFrameworkSub(opts.onlySub) : normalizeFrameworkSub(state.frameworkSub);
    state.frameworkSub = curSub;

    if (!opts.hideChrome) {
      const hero = el('section', 'hero');
      hero.style.marginBottom = '20px';
      hero.appendChild(el('div', 'hero-eyebrow', 'INDUSTRY & CAPITAL · 方向判断 · 厂商进展 · 资本动向 · 案例拆解'));
      hero.appendChild(el('h1', 'hero-h1', '产业与资本'));
      hero.appendChild(el('p', 'hero-lead', fw.thesis_statement || FRAMEWORK_FALLBACK.thesis_statement));
      canvas.appendChild(hero);

      const subNav = el('div', 'sub-nav');
      const counts = {
        matrix: crossMatrix.length,
        chains: chains.length,
        cases: cases.length,
      };
      for (const sv of FRAMEWORK_SUBVIEWS) {
        const b = el('button', `sub-tab${curSub === sv.id ? ' is-active' : ''}`);
        b.type = 'button';
        b.dataset.frameworkSub = sv.id;
      b.appendChild(document.createTextNode(sv.label));
      if (counts[sv.id]) b.appendChild(el('span', '', String(counts[sv.id])));
      b.addEventListener('click', () => {
        state.frameworkSub = sv.id;
        if (sv.id !== 'chains') state.focusChain = '';
        syncUrlWithState();
        renderView();
      });
      subNav.appendChild(b);
    }
    canvas.appendChild(subNav);
    }

    // TAB 1: TRACK-BY-TRACK JUDGMENT (赛道逐项判断)
    if (curSub === 'matrix') {
      const diagCounts = new Map();
      for (const row of crossMatrix) {
        const dc = row.diagnosis_code || 'inflection';
        diagCounts.set(dc, (diagCounts.get(dc) || 0) + 1);
      }

      const toolbar = el('div', 'thesis-toolbar');
      const pillGroup = el('div', 'matrix-pill-group');
      for (const d of FRAMEWORK_DIAGNOSES) {
        const cnt = d.id === 'all' ? crossMatrix.length : (diagCounts.get(d.id) || 0);
        const pb = el('button', `matrix-pill${state.frameworkDiag === d.id ? ' is-active' : ''}`, `${d.label} (${cnt})`);
        pb.type = 'button';
        pb.dataset.diagnosis = d.id;
        pb.addEventListener('click', () => {
          state.frameworkDiag = d.id;
          syncUrlWithState();
          renderView();
        });
        pillGroup.appendChild(pb);
      }
      toolbar.appendChild(pillGroup);

      const rightTools = el('div', 'comp-exports');
      const sInp = el('input', 'inline-search');
      sInp.type = 'search';
      sInp.placeholder = '筛选赛道或判断依据…';
      sInp.value = state.frameworkQuery;
      sInp.addEventListener('input', (e) => {
        state.frameworkQuery = e.target.value;
        paintMatrixCards();
      });
      rightTools.appendChild(sInp);

      const btnExportFw = el('button', 'comp-export-btn', '下载赛道判断底稿 (.md)');
      btnExportFw.type = 'button';
      btnExportFw.addEventListener('click', () => {
        const rows = filterFrameworkMatrix(crossMatrix, { diagnosis: state.frameworkDiag, query: state.frameworkQuery });
        triggerFileDownload('industry-tracks-judgment.md', buildFrameworkMatrixMarkdown(rows, getRefDate()), 'text/markdown;charset=utf-8');
        showToast('已下载赛道逐项判断底稿 (.md)');
      });
      rightTools.appendChild(btnExportFw);
      toolbar.appendChild(rightTools);
      canvas.appendChild(toolbar);

      const listBox = el('div');
      listBox.id = 'fw-matrix-box';
      canvas.appendChild(listBox);

      function renderSignalBox(kicker, sigObj) {
        const box = el('div', 'fw-sig-box');
        const top = el('div', 'fw-sig-top');
        top.appendChild(el('span', 'fw-sig-k', kicker));
        const lvl = (sigObj && typeof sigObj === 'object') ? sigObj.level : '';
        if (lvl) top.appendChild(el('span', 'fw-sig-lvl', lvl));
        box.appendChild(top);
        const detail = (sigObj && typeof sigObj === 'object') ? sigObj.detail : String(sigObj || '—');
        box.appendChild(el('p', 'fw-sig-detail', detail));
        return box;
      }

      function paintMatrixCards() {
        const box = document.getElementById('fw-matrix-box');
        if (!box) return;
        box.replaceChildren();
        const filtered = filterFrameworkMatrix(crossMatrix, {
          diagnosis: state.frameworkDiag,
          query: state.frameworkQuery,
        });
        if (filtered.length === 0) {
          box.appendChild(el('div', 'loading-state', '当前筛选条件下无匹配赛道。'));
          return;
        }
        for (const row of filtered) {
          const card = el('article', 'fw-track-card');
          const head = el('div', 'fw-card-head');
          const titleWrap = el('div', 'fw-card-title-wrap');
          const dCode = row.diagnosis_code || 'inflection';
          const plainDiag = normalizeDiagnosisLabel(dCode, row.diagnosis);
          titleWrap.appendChild(el('span', `diag-pill is-${dCode}`, plainDiag));
          titleWrap.appendChild(el('h2', 'fw-card-title', row.track_name));

          const matchedSignals = matchLiveSignalsForTrack(row);
          const recentCnt = Number(row.recent_signal_count_7d ?? matchedSignals.length);
          if (recentCnt > 0) {
            titleWrap.appendChild(el('span', 'track-delta-pill', `近7天 +${recentCnt} 条新动态`));
          }
          head.appendChild(titleWrap);

          const headRight = el('div', 'cite-bar');
          headRight.appendChild(makeWatchButton({
            key: `track:${row.id || row.track_name}`,
            kind: 'track',
            id: row.id || row.track_name,
            label: row.track_name,
            sub: `赛道判断：${plainDiag}`,
          }, { compact: true }));
          headRight.appendChild(makeCitationButtons('framework', { ...row, diagnosis: plainDiag, _sub: 'matrix' }));
          head.appendChild(headRight);
          card.appendChild(head);

          const sGrid = el('div', 'fw-signals-grid');
          sGrid.appendChild(renderSignalBox('01 · AI 与大模型', row.agi_signal));
          sGrid.appendChild(renderSignalBox('02 · 技术与量产', row.tech_industry_signal));
          sGrid.appendChild(renderSignalBox('03 · 产业与资本', row.market_signal));
          sGrid.appendChild(renderSignalBox('04 · 政策与标准', row.policy_standard_signal));
          card.appendChild(sGrid);

          const vBox = el('div', 'fw-verdict-box');
          const v1 = el('div', 'fw-v-col');
          v1.appendChild(el('div', 'fw-v-lbl', '综合判断'));
          v1.appendChild(el('p', 'fw-v-txt', row.essence_verdict || ''));
          vBox.appendChild(v1);

          const v2 = el('div', 'fw-v-col');
          v2.appendChild(el('div', 'fw-v-lbl', '实际跟进建议'));
          v2.appendChild(el('p', 'fw-v-txt is-sub', row.action_implication || ''));
          vBox.appendChild(v2);
          card.appendChild(vBox);

          if (matchedSignals.length > 0) {
            const liveBox = el('div', 'track-live-signals');
            liveBox.appendChild(el('div', 'track-live-head', '数据库最新关联动态（点击查看原始档案）：'));
            const liveList = el('div', 'track-live-list');
            for (const sig of matchedSignals.slice(0, 3)) {
              const sBtn = el('button', 'track-live-row');
              sBtn.type = 'button';
              const codePrefix = (sig.std_code || sig.plan_code) ? `[${sig.std_code || sig.plan_code}] ` : '';
              sBtn.appendChild(el('span', 'track-live-title', `${codePrefix}${sig.title || ''}`));
              const dShort = formatDateShort(sig.published_at || sig.effective_date || '');
              sBtn.appendChild(el('span', 'track-live-meta', [sig.status, dShort].filter(Boolean).join(' · ')));
              sBtn.addEventListener('click', () => {
                const full = [...getStandardsPool(), ...state.items].find((x) => x.id === sig.id) || normalizeItem(sig);
                openItemSheet(full);
              });
              liveList.appendChild(sBtn);
            }
            liveBox.appendChild(liveList);
            card.appendChild(liveBox);
          }

          box.appendChild(card);
        }
      }
      paintMatrixCards();
      return;
    }

    // TAB 2: FOUR ANALYTICAL LINES (四条分析主线)
    if (curSub === 'chains') {
      for (const ch of chains) {
        const isFocused = state.focusChain === ch.id;
        const card = el('article', `chain-card${isFocused ? ' is-focused' : ''}`);
        card.id = `chain-${ch.id}`;

        const head = el('div', 'fw-card-head');
        const tw = el('div', 'fw-card-title-wrap');
        tw.appendChild(el('span', 'thesis-cat', ch.kicker || `0${ch.order}`));
        tw.appendChild(el('h2', 'fw-card-title', ch.title));
        head.appendChild(tw);
        head.appendChild(makeCitationButtons('framework', { ...ch, _sub: 'chains', _chain: ch.id }));
        card.appendChild(head);

        const split = el('div', 'chain-split');
        const pSurf = el('div', 'chain-pane');
        pSurf.appendChild(el('div', 'fw-v-lbl', '常见宣传与表面现象'));
        pSurf.appendChild(el('p', 'fw-sig-detail', ch.phenomenon || ''));
        split.appendChild(pSurf);

        const pEss = el('div', 'chain-pane is-essence');
        pEss.appendChild(el('div', 'fw-v-lbl', '实际工程与商业规律'));
        pEss.appendChild(el('p', 'fw-v-txt', ch.essence_rule || ''));
        split.appendChild(pEss);
        card.appendChild(split);

        if (Array.isArray(ch.support_variables) && ch.support_variables.length > 0) {
          const vWrap = el('div', 'fp-anchors');
          vWrap.style.marginTop = '8px';
          vWrap.style.marginBottom = '14px';
          for (const sv of ch.support_variables) vWrap.appendChild(el('span', 'fp-anchor-chip', sv));
          card.appendChild(vWrap);
        }

        if (Array.isArray(ch.falsification_questions) && ch.falsification_questions.length > 0) {
          const qWrap = el('div');
          qWrap.appendChild(el('div', 'fw-v-lbl', '调研核实：三个关键追问'));
          const ol = el('ol', 'chain-q-list');
          for (const q of ch.falsification_questions) ol.appendChild(el('li', '', q));
          qWrap.appendChild(ol);
          card.appendChild(qWrap);
        }

        const relTracks = Array.isArray(ch.related_tracks) ? ch.related_tracks : [];
        const liveMatches = (Array.isArray(ch.recent_signals) && ch.recent_signals.length > 0)
          ? ch.recent_signals
          : state.items.filter((it) => it.media_type !== 'video' && it.relevance === 'core' && relTracks.some((t) => it.tracks.includes(t))).slice(0, 3);

        if (liveMatches.length > 0) {
          const lWrap = el('div');
          lWrap.style.marginTop = '16px';
          lWrap.style.paddingTop = '12px';
          lWrap.style.borderTop = '1px solid var(--rule)';
          lWrap.appendChild(el('div', 'fw-v-lbl', '本主线最新入库动态（点击查看详情）'));
          const list = el('div', 'clean-list');
          for (const m of liveMatches.slice(0, 3)) {
            const full = state.items.find((x) => x.id === m.id) || normalizeItem(m);
            list.appendChild(makeLiveFeedRow(full));
          }
          lWrap.appendChild(list);
          card.appendChild(lWrap);
        }

        canvas.appendChild(card);
      }
      if (state.focusChain) {
        requestAnimationFrame(() => {
          const node = document.getElementById(`chain-${state.focusChain}`);
          if (node && typeof node.scrollIntoView === 'function') {
            node.scrollIntoView({ block: 'start', behavior: 'instant' });
          }
        });
      }
      return;
    }

    // TAB 3: TYPICAL QUESTION BREAKDOWNS (典型问题拆解)
    for (const cs of cases) {
      const card = el('article', 'case-card');
      const head = el('div', 'fw-card-head');
      const tw = el('div', 'fw-card-title-wrap');
      const chainLabel = chains.find((c) => c.id === cs.primary_chain)?.kicker || cs.primary_chain || '问题拆解';
      tw.appendChild(el('span', 'thesis-cat', `${chainLabel}${cs.date ? ` · ${cs.date}` : ''}`));
      head.appendChild(tw);
      head.appendChild(makeCitationButtons('framework', { ...cs, _sub: 'cases' }));
      card.appendChild(head);

      card.appendChild(el('h2', 'fw-card-title', cs.title));
      card.lastChild.style.marginBottom = '14px';

      const split = el('div', 'chain-split');
      const p1 = el('div', 'chain-pane');
      p1.appendChild(el('div', 'fw-v-lbl', '01 / 常见现象'));
      p1.appendChild(el('p', 'fw-sig-detail', cs.surface_phenomenon || ''));
      split.appendChild(p1);

      const p2 = el('div', 'chain-pane');
      p2.appendChild(el('div', 'fw-v-lbl', '02 / 具体事实与数据核对'));
      p2.appendChild(el('p', 'fw-sig-detail', `${cs.structural_breakdown || ''}${cs.cross_check ? ` ${cs.cross_check}` : ''}`));
      split.appendChild(p2);
      card.appendChild(split);

      const p3 = el('div', 'chain-pane is-essence');
      p3.appendChild(el('div', 'fw-v-lbl', '03 / 实际判断标准'));
      p3.appendChild(el('p', 'fw-v-txt', cs.essence_takeaway || ''));
      card.appendChild(p3);

      canvas.appendChild(card);
    }
  }

  /* ------------------------------------------------------------------------
     VIEW 3: SHIPMENTS & FUNDING LEDGERS (出货与融资)
     ------------------------------------------------------------------------ */
  function matchOemLiveSignals(oemRow) {
    if (Array.isArray(oemRow.recent_signals) && oemRow.recent_signals.length > 0) {
      return oemRow.recent_signals.slice(0, 2);
    }
    const toks = extractCompanyTokens(oemRow.company);
    if (toks.length === 0) return [];
    return state.items
      .filter((it) => {
        if (it.media_type === 'video') return false;
        const hay = `${it.title} ${it.summary} ${it.org} ${(it.drafting_orgs || []).join(' ')}`.toLowerCase();
        return toks.some((t) => hay.includes(t.toLowerCase()));
      })
      .slice(0, 2);
  }

  function renderLiveCommercialStreamSection(canvas, ledgers) {
    const rawStream = Array.isArray(ledgers?.live_deals_stream) && ledgers.live_deals_stream.length > 0
      ? ledgers.live_deals_stream.map(normalizeItem)
      : state.items.filter(
        (it) => it.media_type !== 'video' && it.tracks.includes('industry') && /融资|轮|IPO|估值|出货|量产|交付|订单|中标|产线/.test(`${it.title} ${it.summary}`)
      ).slice(0, 12);

    if (rawStream.length === 0) return;
    const deltaMap = buildIncrementDeltaMap();
    const lSec = el('section', 'ed-section');
    const r = el('div');
    r.appendChild(el('div', 'ed-num', 'LIVE COMMERCIAL & FUNDING'));
    r.appendChild(el('h2', 'ed-title', '最新抓取融资与商业动态'));
    r.appendChild(el('p', 'ed-desc', '从每小时自动同步的公开报道与招标公告中提取最新融资、量产下线、车厂试用与订单进展。'));
    lSec.appendChild(r);
    const list = el('div', 'clean-list');
    for (const it of rawStream.slice(0, 12)) {
      const full = state.items.find((x) => x.id === it.id) || it;
      list.appendChild(makeLiveFeedRow(full, {}, deltaMap));
    }
    lSec.appendChild(list);
    canvas.appendChild(lSec);
  }

  function renderMarket(canvas, opts = {}) {
    const fw = getActiveFramework();
    const ledgers = fw.market_ledgers || FRAMEWORK_FALLBACK.market_ledgers;
    const shipments = Array.isArray(ledgers?.shipments) ? ledgers.shipments : FRAMEWORK_FALLBACK.market_ledgers.shipments;
    const funding = ledgers?.funding || FRAMEWORK_FALLBACK.market_ledgers.funding;
    const rotation = Array.isArray(funding?.rotation_summary) ? funding.rotation_summary : FRAMEWORK_FALLBACK.market_ledgers.funding.rotation_summary;
    const deals = Array.isArray(funding?.deals) ? funding.deals : FRAMEWORK_FALLBACK.market_ledgers.funding.deals;
    const agiItems = Array.isArray(ledgers?.agi_impact || ledgers?.agi_spillover)
      ? (ledgers.agi_impact || ledgers.agi_spillover)
      : FRAMEWORK_FALLBACK.market_ledgers.agi_spillover;
    const curSub = opts.onlySub ? normalizeMarketSub(opts.onlySub) : normalizeMarketSub(state.marketSub);
    state.marketSub = curSub;

    if (!opts.hideChrome) {
      const hero = el('section', 'hero');
      hero.style.marginBottom = '20px';
      hero.appendChild(el('div', 'hero-eyebrow', 'INDUSTRY & CAPITAL · 厂商进展 · 实际交付 · 资本动向'));
      hero.appendChild(el('h1', 'hero-h1', '产业与资本台账'));
      hero.appendChild(el('p', 'hero-lead', '区分合作意向书与真实确认收入交付：并排核对国内外主要厂商的实际交付进展、客户类型、回本周期与一二级资本投向。'));
      canvas.appendChild(hero);

      const subNav = el('div', 'sub-nav');
      const counts = {
        shipments: shipments.length,
        funding: deals.length,
        agi: agiItems.length,
      };
      for (const sv of MARKET_SUBVIEWS) {
        const b = el('button', `sub-tab${curSub === sv.id ? ' is-active' : ''}`);
        b.type = 'button';
        b.dataset.marketSub = sv.id;
        b.appendChild(document.createTextNode(sv.label));
        if (counts[sv.id]) b.appendChild(el('span', '', String(counts[sv.id])));
        b.addEventListener('click', () => {
          state.marketSub = sv.id;
          syncUrlWithState();
          renderView();
        });
        subNav.appendChild(b);
      }
      canvas.appendChild(subNav);
    }

    // SUB-TAB 1: SHIPMENTS & DELIVERY LEDGER (出货与交付台账)
    if (curSub === 'shipments') {
      const watchedOemCount = shipments.filter((s) => isEntryWatched(`oem:${s.company}`)).length;
      const toolbar = el('div', 'thesis-toolbar');
      const fGroup = el('div', 'matrix-pill-group');
      [
        ['all', `全部厂商 (${shipments.length})`],
        ['cn', '中国厂商'],
        ['global', '海外厂商'],
        ['commercial', '已商业在岗 / RaaS'],
        ['watched', `我的盯防厂商 (${watchedOemCount})`],
      ].forEach(([fid, flbl]) => {
        const pb = el('button', `matrix-pill${state.shipmentFilter === fid ? ' is-active' : ''}`, flbl);
        pb.type = 'button';
        pb.addEventListener('click', () => { state.shipmentFilter = fid; renderView(); });
        fGroup.appendChild(pb);
      });
      toolbar.appendChild(fGroup);

      const rightTools = el('div', 'comp-exports');
      const sInp = el('input', 'inline-search');
      sInp.type = 'search';
      sInp.placeholder = '搜索厂商、机型或客户…';
      sInp.value = state.shipmentQuery;
      sInp.addEventListener('input', (e) => {
        state.shipmentQuery = e.target.value;
        paintShipmentsTable();
      });
      rightTools.appendChild(sInp);

      const btnCsv = el('button', 'comp-export-btn is-primary', '导出出货台账 (.csv)');
      btnCsv.type = 'button';
      btnCsv.id = 'btn-export-shipments-csv';
      btnCsv.addEventListener('click', () => {
        const rows = filterMarketShipments(shipments, { filter: state.shipmentFilter, query: state.shipmentQuery, watchlist: state.watchlist });
        triggerFileDownload('embodied-shipments-ledger.csv', buildMarketShipmentsCsv(rows), 'text/csv;charset=utf-8');
        showToast('已导出厂商出货核实台账 (.csv)');
      });
      rightTools.appendChild(btnCsv);

      const btnMd = el('button', 'comp-export-btn', '下载核实底稿 (.md)');
      btnMd.type = 'button';
      btnMd.id = 'btn-export-shipments-md';
      btnMd.addEventListener('click', () => {
        const rows = filterMarketShipments(shipments, { filter: state.shipmentFilter, query: state.shipmentQuery, watchlist: state.watchlist });
        triggerFileDownload('embodied-shipments-ledger.md', buildMarketShipmentsMarkdown(rows, getRefDate()), 'text/markdown;charset=utf-8');
        showToast('已下载厂商出货核实底稿 (.md)');
      });
      rightTools.appendChild(btnMd);
      toolbar.appendChild(rightTools);
      canvas.appendChild(toolbar);

      const tblWrap = el('div', 'ed-table-wrap');
      tblWrap.id = 'shipments-table-box';
      canvas.appendChild(tblWrap);

      function paintShipmentsTable() {
        const box = document.getElementById('shipments-table-box');
        if (!box) return;
        box.replaceChildren();
        const rows = filterMarketShipments(shipments, {
          filter: state.shipmentFilter,
          query: state.shipmentQuery,
          watchlist: state.watchlist,
        });
        if (rows.length === 0) {
          box.appendChild(el('div', 'loading-state', state.shipmentFilter === 'watched'
            ? '尚未盯防任何厂商。点击厂商名称旁的「☆ 盯防」即可加入长期跟踪。'
            : '未找到匹配该筛选条件的厂商记录。'));
          return;
        }
        const tbl = el('table', 'ed-table');
        const thead = el('thead');
        const htr = el('tr');
        ['厂商、主力机型与最新动态', '公开订单 / 产能口径', '已核实交付与在岗规模', '买单客户与单机回本账', '关键备注与核实出处'].forEach((h) => htr.appendChild(el('th', '', h)));
        thead.appendChild(htr);
        tbl.appendChild(thead);

        const tbody = el('tbody');
        for (const s of rows) {
          const tr = el('tr');

          const td1 = el('td');
          const headRow = el('div', 'oem-head-row');
          const cName = el('div');
          cName.style.fontWeight = '600';
          cName.style.color = 'var(--ink)';
          cName.textContent = `${s.company || ''} (${s.region || ''})`;
          headRow.appendChild(cName);
          headRow.appendChild(makeWatchButton({
            key: `oem:${s.company}`,
            kind: 'oem',
            id: s.company,
            label: s.company,
            sub: `${s.flagship_product || ''} · ${s.commercial_stage || ''}`,
          }, { compact: true }));
          td1.appendChild(headRow);
          td1.appendChild(el('div', '', s.flagship_product || ''));
          if (s.morphology) td1.appendChild(el('div', 'ed-num', s.morphology));

          const oemSignals = matchOemLiveSignals(s);
          if (oemSignals.length > 0) {
            const sigBox = el('div', 'oem-live-signals');
            sigBox.appendChild(el('span', 'oem-live-lbl', '最新动态：'));
            for (const sig of oemSignals) {
              const sLink = el('button', 'oem-live-link');
              sLink.type = 'button';
              const dTxt = formatDateShort(sig.published_at || sig.effective_date || '').slice(5);
              sLink.textContent = `${dTxt ? `[${dTxt}] ` : ''}${truncateWithEllipsis(sig.title || '', 38)}`;
              sLink.addEventListener('click', () => {
                const full = [...getStandardsPool(), ...state.items].find((x) => x.id === sig.id) || normalizeItem(sig);
                openItemSheet(full);
              });
              sigBox.appendChild(sLink);
            }
            td1.appendChild(sigBox);
          }
          tr.appendChild(td1);

          const td2 = el('td');
          td2.appendChild(el('div', '', s.claimed_orders || s.claimed_narrative || '—'));
          tr.appendChild(td2);

          const td3 = el('td');
          const vTxt = el('div');
          vTxt.style.color = 'var(--ink)';
          vTxt.style.fontWeight = '500';
          vTxt.textContent = s.verified_delivery || '—';
          td3.appendChild(vTxt);
          if (s.commercial_stage) td3.appendChild(el('div', 'ed-num', s.commercial_stage));
          if (s.evidence_tier) {
            const isCaution = /意向|框架|预警|待核/.test(s.evidence_tier);
            td3.appendChild(el('span', `ev-tier-pill${isCaution ? ' is-caution' : ' is-verified'}`, s.evidence_tier));
          }
          tr.appendChild(td3);

          const td4 = el('td');
          if (s.customer_type) td4.appendChild(el('div', '', `买单方：${s.customer_type}`));
          if (s.unit_economics) {
            const ue = el('div');
            ue.style.marginTop = '4px';
            ue.style.color = 'var(--ink)';
            ue.textContent = `经济账：${s.unit_economics}`;
            td4.appendChild(ue);
          }
          tr.appendChild(td4);

          const td5 = el('td');
          td5.appendChild(el('div', '', s.essence_note || ''));
          const metaLine = el('div');
          metaLine.style.marginTop = '6px';
          metaLine.style.display = 'flex';
          metaLine.style.alignItems = 'center';
          metaLine.style.gap = '10px';
          metaLine.style.flexWrap = 'wrap';
          if (s.as_of) metaLine.appendChild(el('span', 'ed-num', `截至 ${s.as_of}`));
          const href = safeExternalUrl(s.source_url);
          if (href) {
            const a = el('a', 'thesis-ev-src', '核实出处 ↗');
            a.href = href; a.target = '_blank'; a.rel = 'noopener noreferrer';
            metaLine.appendChild(a);
          }
          const copyBtn = el('button', 'text-btn is-muted', '复制引用');
          copyBtn.type = 'button';
          copyBtn.style.fontSize = '11.5px';
          copyBtn.addEventListener('click', () => {
            copyToClipboard(buildCitationCard('market', { ...s, _sub: 'shipments' }, window.location.origin), '厂商出货引用已复制');
          });
          metaLine.appendChild(copyBtn);
          td5.appendChild(metaLine);
          tr.appendChild(td5);

          tbody.appendChild(tr);
        }
        tbl.appendChild(tbody);
        box.appendChild(tbl);
      }
      paintShipmentsTable();

      // Live SQLite Commercial & Funding Stream right below Shipments Ledger
      renderLiveCommercialStreamSection(canvas, ledgers);
      return;
    }

    // SUB-TAB 2: FUNDING & CAPITAL FLOWS (投融资动向)
    if (curSub === 'funding') {
      const rHead = el('div', 'stream-head');
      rHead.appendChild(el('h2', 'stream-title', '五个环节的资金流向对比（钱往哪投、从哪收缩）'));
      canvas.appendChild(rHead);

      const rGrid = el('div', 'rotation-grid');
      for (const rot of rotation) {
        const card = el('article', 'rotation-card');
        const top = el('div', 'rot-top');
        top.appendChild(el('span', 'rot-layer', rot.layer || ''));
        const trTxt = rot.trend || '';
        const trCls = /升温|集中|确定|上升/.test(trTxt) ? ' is-up' : (/降温|分化|收缩|洗牌/.test(trTxt) ? ' is-down' : '');
        top.appendChild(el('span', `rot-trend${trCls}`, trTxt));
        card.appendChild(top);
        if (rot.share_hint) card.appendChild(el('div', 'rot-share', rot.share_hint));
        card.appendChild(el('p', 'rot-desc', rot.essence || ''));
        rGrid.appendChild(card);
      }
      canvas.appendChild(rGrid);

      const dHead = el('div', 'thesis-toolbar');
      dHead.appendChild(el('h2', 'stream-title', '代表性一二级融资与上市进展台账'));
      const dInp = el('input', 'inline-search');
      dInp.type = 'search';
      dInp.placeholder = '筛选企业、赛道环节或投资方…';
      dInp.value = state.fundingQuery;
      dInp.addEventListener('input', (e) => {
        state.fundingQuery = e.target.value;
        paintDealsTable();
      });
      dHead.appendChild(dInp);
      canvas.appendChild(dHead);

      const dBox = el('div', 'ed-table-wrap');
      dBox.id = 'funding-deals-box';
      canvas.appendChild(dBox);

      function paintDealsTable() {
        const box = document.getElementById('funding-deals-box');
        if (!box) return;
        box.replaceChildren();
        const toks = state.fundingQuery.trim().toLowerCase().split(/\s+/).filter(Boolean);
        const filtered = deals.filter((d) => {
          if (toks.length === 0) return true;
          const hay = `${d.entity} ${d.region} ${d.layer} ${d.round_and_amount} ${d.key_backers} ${d.essence_note}`.toLowerCase();
          return toks.every((tk) => hay.includes(tk));
        });
        const tbl = el('table', 'ed-table');
        const thead = el('thead');
        const htr = el('tr');
        ['企业与地区', '所属环节', '轮次与金额', '估值 / 规模', '主要投资方', '投向分析'].forEach((h) => htr.appendChild(el('th', '', h)));
        thead.appendChild(htr);
        tbl.appendChild(thead);
        const tbody = el('tbody');
        for (const d of filtered) {
          const tr = el('tr');
          const td1 = el('td');
          const nm = el('div');
          nm.style.fontWeight = '600';
          nm.style.color = 'var(--ink)';
          nm.textContent = d.entity || '';
          td1.appendChild(nm);
          td1.appendChild(el('div', 'ed-num', `${d.region || ''}${d.date ? ` · ${d.date}` : ''}`));
          tr.appendChild(td1);
          tr.appendChild(el('td', '', d.layer || ''));
          tr.appendChild(el('td', '', d.round_and_amount || ''));
          tr.appendChild(el('td', '', d.valuation_or_scale || '—'));
          tr.appendChild(el('td', '', d.key_backers || ''));
          const td6 = el('td');
          td6.appendChild(el('div', '', d.essence_note || ''));
          const href = safeExternalUrl(d.source_url);
          if (href) {
            const a = el('a', 'thesis-ev-src', '出处 ↗');
            a.href = href; a.target = '_blank'; a.rel = 'noopener noreferrer';
            td6.appendChild(a);
          }
          tr.appendChild(td6);
          tbody.appendChild(tr);
        }
        tbl.appendChild(tbody);
        box.appendChild(tbl);
      }
      paintDealsTable();

      renderLiveCommercialStreamSection(canvas, ledgers);
      return;
    }

    // SUB-TAB 3: LLM / FOUNDATION MODEL CAPABILITY BOUNDARY (大模型能力边界)
    const zoneLegend = el('div', 'fp-anchors');
    zoneLegend.style.marginBottom = '18px';
    for (const z of AGI_IMPACT_ZONES) {
      zoneLegend.appendChild(el('span', 'fp-anchor-chip', `分区标尺：${z}`));
    }
    canvas.appendChild(zoneLegend);

    for (const ag of agiItems) {
      const card = el('article', 'agi-card');
      const head = el('div', 'fw-card-head');
      const tw = el('div', 'fw-card-title-wrap');
      const zoneLbl = normalizeAgiZoneLabel(ag.impact_zone || ag.impact_level);
      tw.appendChild(el('span', 'diag-pill is-stack_shift', zoneLbl));
      tw.appendChild(el('h2', 'fw-card-title', ag.milestone || ''));
      head.appendChild(tw);
      const rightMeta = el('div', 'cite-bar');
      rightMeta.appendChild(el('span', 'ed-num', `${ag.org || ''}${ag.date ? ` · ${ag.date}` : ''}`));
      const href = safeExternalUrl(ag.source_url);
      if (href) {
        const a = el('a', 'cite-btn', '原始论文/视频 ↗');
        a.href = href; a.target = '_blank'; a.rel = 'noopener noreferrer';
        a.style.textDecoration = 'none';
        rightMeta.appendChild(a);
      }
      head.appendChild(rightMeta);
      card.appendChild(head);

      const leap = el('p', 'report-preview-body', `实测进展：${ag.capability_leap || ''}`);
      leap.style.marginBottom = '14px';
      card.appendChild(leap);

      const split = el('div', 'agi-split');
      const pAbs = el('div', 'chain-pane is-absorbed');
      pAbs.appendChild(el('div', 'fw-v-lbl', '通用模型就能做（易被直接替代的软件层）'));
      pAbs.appendChild(el('p', 'fw-sig-detail', ag.replaced_layer || ag.absorbed_stack || ''));
      split.appendChild(pAbs);

      const pMoat = el('div', 'chain-pane is-moat');
      pMoat.appendChild(el('div', 'fw-v-lbl', '需要软硬结合改造 · 真机与物理硬门槛'));
      pMoat.appendChild(el('p', 'fw-v-txt', ag.hard_barrier || ag.remaining_moat || ''));
      split.appendChild(pMoat);
      card.appendChild(split);

      canvas.appendChild(card);
    }

    const liveTech = state.items.filter((it) => it.media_type !== 'video' && it.tracks.includes('tech') && it.relevance === 'core').slice(0, 8);
    if (liveTech.length > 0) {
      const lSec = el('section', 'ed-section');
      const r = el('div');
      r.appendChild(el('div', 'ed-num', 'LIVE TECH & PAPERS'));
      r.appendChild(el('h2', 'ed-title', '最新模型与论文实测动态'));
      r.appendChild(el('p', 'ed-desc', '跟进 arXiv 与头部实验室最新动作模型、世界模型、灵巧操作与端侧延迟评测结果。'));
      lSec.appendChild(r);
      const list = el('div', 'clean-list');
      for (const it of liveTech) list.appendChild(makeLiveFeedRow(it));
      lSec.appendChild(list);
      canvas.appendChild(lSec);
    }
  }

  /* ------------------------------------------------------------------------
     VIEW 4: POLICY & STANDARDS (100% Unlocked Free Public Standards Library)
     ------------------------------------------------------------------------ */
  function renderStandards(canvas, opts = {}) {
    const unlocked = getUnlockedStandardsPayload();
    const pubSum = state.standardsSummary;
    const taxonomy = getActiveTaxonomy();
    const fw = getActiveFramework();
    const policyDecodings = Array.isArray(fw.policy_via_standards) && fw.policy_via_standards.length > 0
      ? fw.policy_via_standards
      : FRAMEWORK_FALLBACK.policy_via_standards;
    const totalCount = unlocked?.total ?? pubSum?.total ?? taxonomy.summary?.mapped_standards_count ?? 0;
    const dlRows = unlocked?.deadlines?.length ? unlocked.deadlines : (pubSum?.sample_deadlines || []);
    const dlCount = unlocked?.deadlines?.length ?? pubSum?.open_deadlines_count ?? taxonomy.summary?.open_deadlines_count ?? dlRows.length;
    const stageCounts = unlocked?.stage_counts ?? pubSum?.stage_counts ?? {};
    const levelBreakdown = unlocked?.level_breakdown ?? pubSum?.level_breakdown ?? [];
    const topOrgs = unlocked?.top_orgs?.length ? unlocked.top_orgs : (pubSum?.top_orgs_preview || []);
    const topComms = unlocked?.top_committees?.length ? unlocked.top_committees : (pubSum?.top_committees_preview || []);
    const curSub = opts.onlySub ? opts.onlySub : normalizeStdSub(state.stdSub);
    if (!opts.onlySub) state.stdSub = curSub;

    if (!opts.hideChrome) {
      const hero = el('section', 'hero');
      hero.style.marginBottom = '20px';
      hero.appendChild(el('div', 'hero-eyebrow', 'STANDARDS SYSTEM · 标委会 · 189 项全库免费开放 · 合规自检 · 公示日历'));
      hero.appendChild(el('h1', 'hero-h1', '标准体系'));
      hero.appendChild(el('p', 'hero-lead', '整合标委会动态与全部国家/行业标准检索，提供完整起草单位反查、九部门 50 子门类分布、产品合规自检与公示截止提醒。'));
      canvas.appendChild(hero);

      const subNav = el('div', 'sub-nav');
      const counts = {
        all: totalCount || '',
        matrix: taxonomy.summary?.total_subcategories || 50,
        compliance: '',
        deadlines: dlCount || '',
        coalitions: topOrgs.length || '',
        committees: topComms.length || '',
      };
      for (const st of STD_SUBVIEWS) {
        const b = el('button', `sub-tab${curSub === st.id ? ' is-active' : ''}`);
        b.type = 'button';
        b.dataset.stdSub = st.id;
        b.appendChild(document.createTextNode(st.label));
        if (counts[st.id] !== '') b.appendChild(el('span', '', String(counts[st.id])));
        b.addEventListener('click', () => {
          state.stdSub = st.id;
          syncUrlWithState();
          renderView();
        });
        subNav.appendChild(b);
      }
      canvas.appendChild(subNav);
    }

    const makeStdRow = (it) => {
      const row = el('div', 'clean-row');
      const isUrg = it.status === '拟立项' || it.status === '正在审批';
      row.appendChild(el('span', `row-lead-col${isUrg ? ' is-urgent' : ''}`, it.status || '标准'));
      const main = el('div');
      const t = el('div', 'row-title');
      if (it.std_code || it.plan_code) t.appendChild(el('span', 'row-code', it.std_code || it.plan_code));
      t.appendChild(document.createTextNode(it.title));
      main.appendChild(t);
      const subParts = [it.org, it.drafting_orgs_count ? `${it.drafting_orgs_count} 家起草单位` : null, it.summary].filter(Boolean);
      main.appendChild(el('div', 'row-sub', subParts.join(' · ')));
      row.appendChild(main);

      const end = el('div', 'row-end');
      end.appendChild(el('div', '', formatDateShort(it.published_at || it.effective_date || '')));
      const dl = extractItemDeadline(it);
      const actWrap = el('div', 'row-actions-inline');
      actWrap.appendChild(makeWatchButton({
        key: `standard:${it.id}`,
        kind: 'standard',
        id: it.id,
        label: it.title,
        sub: [it.std_code || it.plan_code, it.status, it.org].filter(Boolean).join(' · '),
        deadline: dl,
        code: it.std_code || it.plan_code || '',
        url: it.url || '',
      }, { compact: true }));
      if (dl) {
        const icsBtn = makeIcsButton(it, { label: '.ics 日历' });
        if (icsBtn) actWrap.appendChild(icsBtn);
      }
      end.appendChild(actWrap);
      row.appendChild(end);

      row.addEventListener('click', () => {
        const full = getStandardsPool().find((x) => x.id === it.id) || state.items.find((x) => x.id === it.id) || normalizeItem(it);
        openItemSheet(full);
      });
      return row;
    };

    // DEFAULT SUB-TAB: POLICY HIGHLIGHTS (政策要点解读)
    if (curSub === 'policy-lens') {
      policyDecodings.forEach((pd, idx) => {
        const card = el('article', 'policy-lens-card');
        const head = el('div', 'fw-card-head');
        const tw = el('div', 'fw-card-title-wrap');
        tw.appendChild(el('span', 'thesis-cat', `政策解读 0${idx + 1}`));
        tw.appendChild(el('h2', 'fw-card-title', pd.policy_intent_title || ''));
        head.appendChild(tw);
        head.appendChild(makeCitationButtons('policy-lens', pd));
        card.appendChild(head);

        const pGrid = el('div', 'policy-lens-grid');
        const c1 = el('div', 'chain-pane');
        c1.appendChild(el('div', 'fw-v-lbl', '01 / 具体文件与标准动作'));
        c1.appendChild(el('p', 'fw-sig-detail', pd.surface_standard_signal || ''));
        pGrid.appendChild(c1);

        const c2 = el('div', 'chain-pane is-essence');
        c2.appendChild(el('div', 'fw-v-lbl', '02 / 解决什么实际问题'));
        c2.appendChild(el('p', 'fw-v-txt', pd.underlying_policy_goal || ''));
        pGrid.appendChild(c2);

        const c3 = el('div', 'chain-pane is-moat');
        c3.appendChild(el('div', 'fw-v-lbl', '03 / 受益方向与准入要求'));
        c3.appendChild(el('p', 'fw-sig-detail', pd.beneficiaries_and_barriers || ''));
        pGrid.appendChild(c3);
        card.appendChild(pGrid);

        if (Array.isArray(pd.linked_standard_codes) && pd.linked_standard_codes.length > 0) {
          const chips = el('div', 'fp-anchors');
          chips.style.marginTop = '8px';
          for (const code of pd.linked_standard_codes) {
            const b = el('button', 'fp-anchor-chip', code);
            b.type = 'button';
            b.title = '查看关联标准或政策原文档案';
            b.addEventListener('click', () => openMatchedStandardRecord(code));
            chips.appendChild(b);
          }
          card.appendChild(chips);
        }
        canvas.appendChild(card);
      });

      const toolsBanner = el('div', 'std-tools-banner');
      toolsBanner.style.marginTop = '26px';
      const tMat = el('button', 'std-tool-entry');
      tMat.type = 'button';
      tMat.appendChild(el('span', 'std-tool-kicker', '工具 01 · 50 子门类与空白区'));
      tMat.appendChild(el('span', 'std-tool-title', '九部门标准体系全景与空白子门类 →'));
      tMat.appendChild(el('span', 'std-tool-desc', '对照《国家人形机器人产业标准体系建设指南（2026版）》A–F 六大板块 50 个二级子门类，查看在研标准分布与立项机会。'));
      tMat.addEventListener('click', () => { state.stdSub = 'matrix'; syncUrlWithState(); renderView(); });
      toolsBanner.appendChild(tMat);

      const tComp = el('button', 'std-tool-entry');
      tComp.type = 'button';
      tComp.appendChild(el('span', 'std-tool-kicker', '工具 02 · 研发与出口准入核对'));
      tComp.appendChild(el('span', 'std-tool-title', '产品准入合规自检与台账导出 →'));
      tComp.appendChild(el('span', 'std-tool-desc', '按机器人构型与目标市场拉出国内外强制安全要求，一键导出 .md 底稿与 .csv 台账。'));
      tComp.addEventListener('click', () => { state.stdSub = 'compliance'; syncUrlWithState(); renderView(); });
      toolsBanner.appendChild(tComp);
      canvas.appendChild(toolsBanner);

      const livePol = state.items.filter(
        (it) => it.media_type !== 'video' && (it.tracks.includes('policy') || it.tracks.includes('committee')) && it.relevance === 'core'
      ).slice(0, 10);
      if (livePol.length > 0) {
        const lSec = el('section', 'ed-section');
        const r = el('div');
        r.appendChild(el('div', 'ed-num', 'MINISTRY & TC UPDATES'));
        r.appendChild(el('h2', 'ed-title', '近期部委政策与标委会动态'));
        r.appendChild(el('p', 'ed-desc', '跟进工信部、国标委、发改委及 HEIS / TC591 / TC28 等机构最新政策文件与工作组进展。'));
        lSec.appendChild(r);
        const list = el('div', 'clean-list');
        for (const it of livePol) list.appendChild(makeLiveFeedRow(it));
        lSec.appendChild(list);
        canvas.appendChild(lSec);
      }
      return;
    }

    // SUB-TAB: COMPLIANCE CHECKER (产品合规自检)
    if (curSub === 'compliance') {
      const profiles = taxonomy.compliance_profiles || COMPLIANCE_DEFAULTS;
      const morphs = profiles.morphologies?.length ? profiles.morphologies : COMPLIANCE_DEFAULTS.morphologies;
      const markets = profiles.markets?.length ? profiles.markets : COMPLIANCE_DEFAULTS.markets;
      const subsystems = profiles.subsystems?.length ? profiles.subsystems : COMPLIANCE_DEFAULTS.subsystems;

      const panel = el('section', 'comp-panel');
      const grid = el('div', 'comp-grid');

      const gMorph = el('div', 'comp-group');
      gMorph.appendChild(el('div', 'comp-label', '01 / 选择机器人本体构型'));
      const morphOpts = el('div', 'comp-opts');
      for (const m of morphs) {
        const b = el('button', `comp-opt${state.compMorphology === m.id ? ' is-active' : ''}`, m.label);
        b.type = 'button';
        b.dataset.morphology = m.id;
        b.addEventListener('click', () => {
          state.compMorphology = m.id;
          syncUrlWithState();
          renderView();
        });
        morphOpts.appendChild(b);
      }
      gMorph.appendChild(morphOpts);
      grid.appendChild(gMorph);

      const gMkt = el('div', 'comp-group');
      gMkt.appendChild(el('div', 'comp-label', '02 / 目标准入市场'));
      const mktOpts = el('div', 'comp-opts');
      for (const mk of markets) {
        const b = el('button', `comp-opt${state.compMarket === mk.id ? ' is-active' : ''}`, mk.label);
        b.type = 'button';
        b.dataset.market = mk.id;
        b.addEventListener('click', () => {
          state.compMarket = mk.id;
          syncUrlWithState();
          renderView();
        });
        mktOpts.appendChild(b);
      }
      gMkt.appendChild(mktOpts);
      grid.appendChild(gMkt);

      const gSub = el('div', 'comp-group is-full');
      gSub.appendChild(el('div', 'comp-label', '03 / 涉及关键子系统（点击多选或取消过滤）'));
      const subOpts = el('div', 'comp-opts');
      for (const sb of subsystems) {
        const active = state.compSubsystems.includes(sb.id);
        const b = el('button', `comp-chip${active ? ' is-active' : ''}`, sb.label);
        b.type = 'button';
        b.dataset.subsystem = sb.id;
        b.addEventListener('click', () => {
          if (state.compSubsystems.includes(sb.id)) {
            state.compSubsystems = state.compSubsystems.filter((x) => x !== sb.id);
          } else {
            state.compSubsystems = [...state.compSubsystems, sb.id];
          }
          renderView();
        });
        subOpts.appendChild(b);
      }
      gSub.appendChild(subOpts);
      grid.appendChild(gSub);

      panel.appendChild(grid);
      canvas.appendChild(panel);

      const evalRes = evaluateClientCompliance(
        taxonomy,
        {
          morphology: state.compMorphology,
          market: state.compMarket,
          subsystems: state.compSubsystems,
        },
        getStandardsPool(),
        getRefDate(),
      );

      const sumBar = el('div', 'comp-summary-bar');
      const kpis = el('div', 'comp-kpis');

      const k1 = el('div', 'comp-kpi');
      k1.appendChild(el('span', 'comp-kpi-val is-danger', String(evalRes.mandatory_count)));
      k1.appendChild(el('span', 'comp-kpi-lbl', '强制性红线'));
      kpis.appendChild(k1);

      const k2 = el('div', 'comp-kpi');
      k2.appendChild(el('span', 'comp-kpi-val', String(evalRes.matched_rules.length)));
      k2.appendChild(el('span', 'comp-kpi-lbl', '适用合规要求'));
      kpis.appendChild(k2);

      const k3 = el('div', 'comp-kpi');
      k3.appendChild(el('span', `comp-kpi-val${evalRes.urgent_deadlines.length ? ' is-danger' : ''}`, String(evalRes.urgent_deadlines.length)));
      k3.appendChild(el('span', 'comp-kpi-lbl', '近期公示窗口'));
      kpis.appendChild(k3);
      sumBar.appendChild(kpis);

      const expBox = el('div', 'comp-exports');
      const btnMd = el('button', 'comp-export-btn is-primary', '下载合规底稿 (.md)');
      btnMd.type = 'button';
      btnMd.id = 'btn-export-compliance-md';
      btnMd.addEventListener('click', () => {
        const fname = `compliance-${state.compMorphology}-${state.compMarket}.md`;
        triggerFileDownload(fname, evalRes.markdown, 'text/markdown;charset=utf-8');
        showToast('已下载合规对标底稿 (.md)');
      });
      expBox.appendChild(btnMd);

      const btnCsv = el('button', 'comp-export-btn', '导出对标台账 (.csv)');
      btnCsv.type = 'button';
      btnCsv.id = 'btn-export-compliance-csv';
      btnCsv.addEventListener('click', () => {
        const fname = `compliance-${state.compMorphology}-${state.compMarket}.csv`;
        triggerFileDownload(fname, evalRes.csv, 'text/csv;charset=utf-8');
        showToast('已导出合规对标台账 (.csv)');
      });
      expBox.appendChild(btnCsv);

      const btnShare = el('button', 'cite-btn', '分享配置链接');
      btnShare.type = 'button';
      btnShare.addEventListener('click', () => {
        const u = buildDeepLinkUrl({
          view: 'standards',
          stdSub: 'compliance',
          morphology: state.compMorphology,
          market: state.compMarket,
        }, window.location.origin);
        copyToClipboard(u, '当前合规配置链接已复制');
      });
      expBox.appendChild(btnShare);

      sumBar.appendChild(expBox);
      canvas.appendChild(sumBar);

      if (evalRes.urgent_deadlines.length > 0) {
        const urgBox = el('div', 'comp-urgent-box');
        urgBox.appendChild(el('div', 'comp-urgent-head', `近期公示与生效倒计时（${evalRes.urgent_deadlines.length} 项窗口可一键加入日历）`));
        const dlList = el('div', 'clean-list');
        for (const d of evalRes.urgent_deadlines.slice(0, 5)) {
          const r = el('div', 'clean-row');
          r.appendChild(el('span', 'row-lead-col is-urgent', `剩 ${d.days_left} 天`));
          const b = el('div');
          b.appendChild(el('div', 'row-title', `${d.code ? `[${d.code}] ` : ''}${d.title}`));
          b.appendChild(el('div', 'row-sub', `${d.status || '公示中'} · 截止 ${d.deadline}${d.org ? ` · ${d.org}` : ''}`));
          r.appendChild(b);
          const end = el('div', 'row-end');
          const acts = el('div', 'row-actions-inline');
          const icsBtn = makeIcsButton(d);
          if (icsBtn) acts.appendChild(icsBtn);
          end.appendChild(acts);
          r.appendChild(end);
          r.addEventListener('click', () => openMatchedStandardRecord(d));
          dlList.appendChild(r);
        }
        urgBox.appendChild(dlList);
        canvas.appendChild(urgBox);
      }

      const tblWrap = el('div', 'ed-table-wrap');
      const tbl = el('table', 'ed-table');
      const thead = el('thead');
      const htr = el('tr');
      ['等级', '门类', '合规要求与工程整改动作', '关联标准与法规（点击查看档案）'].forEach((h) => htr.appendChild(el('th', '', h)));
      thead.appendChild(htr);
      tbl.appendChild(thead);

      const tbody = el('tbody');
      for (const rule of evalRes.matched_rules) {
        const tr = el('tr');
        const tdSev = el('td');
        const sevLabel = rule.severity === 'mandatory' ? '强制红线' : (rule.severity === 'high' ? '重点合规' : '建议对标');
        const sevCls = rule.severity === 'mandatory' ? ' is-mandatory' : (rule.severity === 'high' ? ' is-high' : '');
        tdSev.appendChild(el('span', `sev-pill${sevCls}`, sevLabel));
        tr.appendChild(tdSev);

        const tdPil = el('td');
        tdPil.appendChild(el('code', '', rule.pillar_code || 'F'));
        tr.appendChild(tdPil);

        const tdAct = el('td');
        const reqTitle = el('div');
        reqTitle.style.fontWeight = '600';
        reqTitle.style.color = 'var(--ink)';
        reqTitle.style.marginBottom = '4px';
        reqTitle.textContent = rule.title;
        tdAct.appendChild(reqTitle);
        if (rule.action) tdAct.appendChild(el('div', '', rule.action));
        tr.appendChild(tdAct);

        const tdRefs = el('td');
        const refBox = el('div', 'std-ref-list');
        for (const ms of rule.matched_standards || []) {
          const sb = el('button', 'std-ref-btn');
          sb.type = 'button';
          const labelTxt = `${ms.code ? `${ms.code} · ` : ''}${ms.title}`;
          sb.appendChild(document.createTextNode(truncateWithEllipsis(labelTxt, 56)));
          if (ms.deadline && ms.days_left !== null && ms.days_left >= 0) {
            sb.appendChild(el('span', 'std-ref-dl', `剩 ${ms.days_left} 天`));
          }
          sb.addEventListener('click', () => openMatchedStandardRecord(ms));
          refBox.appendChild(sb);
        }
        tdRefs.appendChild(refBox);
        tr.appendChild(tdRefs);

        tbody.appendChild(tr);
      }
      tbl.appendChild(tbody);
      tblWrap.appendChild(tbl);
      canvas.appendChild(tblWrap);
      return;
    }

    // SUB-TAB: 50-SUBCATEGORY MATRIX (标准体系 · 50子门类)
    if (curSub === 'matrix') {
      const sum = taxonomy.summary || {};
      const headBox = el('div', 'matrix-head-box');
      headBox.appendChild(el('div', 'matrix-guideline', String(taxonomy.guideline_ref || '《国家人形机器人产业标准体系建设指南（2026版）》').replace(/^工信部联科〔2026〕285号/, '')));
      const stats = el('div', 'matrix-stats');
      stats.appendChild(el('span', '', `${sum.total_pillars || 6} 大板块 · ${sum.total_subcategories || 50} 个子门类`));
      stats.appendChild(el('span', '', `已覆盖 ${sum.covered_subcategories ?? 0} 类`));
      stats.appendChild(el('span', '', `空白区 ${sum.whitespace_subcategories ?? 0} 类（立项机会）`));
      headBox.appendChild(stats);
      canvas.appendChild(headBox);

      const filterBar = el('div', 'matrix-filters');
      const modeGroup = el('div', 'matrix-pill-group');
      [
        ['all', '全部子门类'],
        ['mandatory', '强制性红线'],
        ['whitespace', '标准空白区（立项机会）'],
      ].forEach(([fid, flbl]) => {
        const b = el('button', `matrix-pill${state.matrixFilter === fid ? ' is-active' : ''}`, flbl);
        b.type = 'button';
        b.dataset.matrixFilter = fid;
        b.addEventListener('click', () => { state.matrixFilter = fid; renderView(); });
        modeGroup.appendChild(b);
      });
      filterBar.appendChild(modeGroup);

      const pilGroup = el('div', 'matrix-pill-group');
      const allPilBtn = el('button', `matrix-pill${state.matrixPillar === 'ALL' ? ' is-active' : ''}`, '全部板块');
      allPilBtn.type = 'button';
      allPilBtn.addEventListener('click', () => { state.matrixPillar = 'ALL'; renderView(); });
      pilGroup.appendChild(allPilBtn);
      for (const p of taxonomy.pillars || []) {
        const pb = el('button', `matrix-pill${state.matrixPillar === p.code ? ' is-active' : ''}`, `${p.code} ${p.name}`);
        pb.type = 'button';
        pb.addEventListener('click', () => { state.matrixPillar = p.code; renderView(); });
        pilGroup.appendChild(pb);
      }
      filterBar.appendChild(pilGroup);
      canvas.appendChild(filterBar);

      let visibleSubCount = 0;
      for (const pillar of taxonomy.pillars || []) {
        if (state.matrixPillar !== 'ALL' && pillar.code !== state.matrixPillar) continue;
        const subs = (pillar.subcategories || []).filter((sc) => {
          const cnt = sc.count ?? sc.standards_count ?? (sc.sample_standards?.length || 0);
          const isGap = sc.is_whitespace ?? (cnt === 0);
          const mand = (sc.mandatory_count ?? 0) > 0 || pillar.code === 'F';
          if (state.matrixFilter === 'whitespace') return isGap;
          if (state.matrixFilter === 'mandatory') return mand && !isGap;
          return true;
        });
        if (subs.length === 0) continue;
        visibleSubCount += subs.length;

        const pSec = el('section', 'pillar-section');
        const pHead = el('div', 'pillar-head');
        const pTitleWrap = el('div', 'pillar-title-wrap');
        pTitleWrap.appendChild(el('span', 'pillar-code', pillar.code));
        pTitleWrap.appendChild(el('h2', 'pillar-name', pillar.name));
        if (pillar.desc) pTitleWrap.appendChild(el('span', 'pillar-desc', pillar.desc));
        pHead.appendChild(pTitleWrap);
        const pCnt = pillar.standards_count ?? pillar.count ?? 0;
        pHead.appendChild(el('span', 'pillar-meta', `${subs.length} 个子门类 · 关联 ${pCnt} 项标准`));
        pSec.appendChild(pHead);

        const sGrid = el('div', 'matrix-subgrid');
        let activeSubObj = null;

        for (const sc of subs) {
          const cnt = sc.count ?? sc.standards_count ?? (sc.sample_standards?.length || 0);
          const isGap = sc.is_whitespace ?? (cnt === 0);
          const isSel = state.selectedSubcat === sc.code;
          if (isSel) activeSubObj = sc;

          const card = el('button', `matrix-subcard${isGap ? ' is-whitespace' : ''}${isSel ? ' is-active' : ''}`);
          card.type = 'button';
          card.dataset.subcat = sc.code;

          const top = el('div', 'msub-top');
          top.appendChild(el('span', 'msub-code', sc.code));
          if (isGap) {
            top.appendChild(el('span', 'msub-tag is-gap', '空白区 · 立项机会'));
          } else if ((sc.mandatory_count ?? 0) > 0) {
            top.appendChild(el('span', 'msub-tag is-mand', `${cnt} 项 · 含强标/安全`));
          } else {
            top.appendChild(el('span', 'msub-tag', `${cnt} 项标准`));
          }
          card.appendChild(top);
          card.appendChild(el('div', 'msub-name', sc.name));

          card.addEventListener('click', () => {
            state.selectedSubcat = state.selectedSubcat === sc.code ? '' : sc.code;
            syncUrlWithState();
            renderView();
          });
          sGrid.appendChild(card);
        }
        pSec.appendChild(sGrid);

        if (activeSubObj) {
          const drawer = el('div', 'matrix-drawer');
          const dHead = el('div', 'matrix-drawer-head');
          dHead.appendChild(el('span', 'matrix-drawer-title', `${activeSubObj.code} · ${activeSubObj.name}`));
          const clsBtn = el('button', 'text-btn is-muted', '收起 ✕');
          clsBtn.type = 'button';
          clsBtn.addEventListener('click', () => {
            state.selectedSubcat = '';
            syncUrlWithState();
            renderView();
          });
          dHead.appendChild(clsBtn);
          drawer.appendChild(dHead);

          const samples = activeSubObj.sample_standards || activeSubObj.standards || [];
          const specSub = TAXONOMY_PILLARS_SPEC
            .flatMap((p) => p.subcategories)
            .find((x) => x.code === activeSubObj.code);
          const extraMatched = specSub
            ? getStandardsPool().filter((it) => (
              (it.track === 'standard' || it.std_code || it.plan_code) &&
              specSub.rx.test(`${it.title || ''} ${it.std_code || ''} ${it.plan_code || ''} ${it.summary || ''}`)
            ))
            : [];

          const merged = [];
          const seen = new Set();
          for (const s of [...samples, ...extraMatched]) {
            const k = s.id || s.code || s.title;
            if (!k || seen.has(k)) continue;
            seen.add(k);
            merged.push(s);
          }

          if (merged.length === 0) {
            drawer.appendChild(el(
              'p',
              'report-preview-body',
              `当前标准库在该二级子门类（${activeSubObj.code} ${activeSubObj.name}）尚未检索到已公开挂网的专项国标或行标，属于《指南（2026版）》框架下的标准空白区。具备工程测试数据的整机厂、零部件企业或检测机构可通过 HEIS、SAC/TC591 或 SAC/TC28 提前准备团标或行标预研提案。`
            ));
          } else {
            const list = el('div', 'clean-list');
            for (const stItem of merged.slice(0, 20)) {
              const tracked = findMatchingTrackedItem(stItem, getStandardsPool());
              if (tracked) {
                list.appendChild(makeStdRow(tracked));
              } else {
                const r = el('div', 'clean-row');
                r.appendChild(el('span', 'row-lead-col', stItem.status || '标准'));
                const m = el('div');
                const t = el('div', 'row-title');
                if (stItem.code) t.appendChild(el('span', 'row-code', stItem.code));
                t.appendChild(document.createTextNode(stItem.title || ''));
                m.appendChild(t);
                if (stItem.org) m.appendChild(el('div', 'row-sub', stItem.org));
                r.appendChild(m);
                r.appendChild(el('span', 'row-end', '查看 →'));
                r.addEventListener('click', () => openMatchedStandardRecord(stItem));
                list.appendChild(r);
              }
            }
            drawer.appendChild(list);
          }
          pSec.appendChild(drawer);
        }

        canvas.appendChild(pSec);
      }

      if (visibleSubCount === 0) {
        canvas.appendChild(el('div', 'loading-state', '当前筛选条件下无匹配子门类。'));
      }
      return;
    }

    // SUB-TAB: ALL / LIFECYCLE (全库检索 — 100% Free & Unlocked for All Visitors)
    if (curSub === 'all') {
      const ruler = el('section', 'pipe-ruler');
      const track = el('div', 'pipe-track');
      const tot = Math.max(totalCount, 1);
      for (const s of STAGES) {
        const cnt = stageCounts[s.key] || 0;
        const seg = el('div', `pipe-seg${s.key === '拟立项' ? ' is-urgent' : (s.key === '正在审批' ? ' is-focus' : '')}`);
        seg.style.width = `${Math.max(3, (cnt / tot) * 100)}%`;
        track.appendChild(seg);
      }
      ruler.appendChild(track);

      const leg = el('div', 'pipe-legend');
      for (const s of STAGES) {
        const cnt = stageCounts[s.key] || 0;
        const node = el('button', `pipe-node${s.key === '拟立项' ? ' is-urgent' : ''}${state.stdStage === s.key ? ' is-active' : ''}`);
        node.type = 'button';
        node.appendChild(el('div', 'pipe-n', String(cnt)));
        node.appendChild(el('div', 'pipe-l', s.label));
        node.addEventListener('click', () => {
          state.stdStage = state.stdStage === s.key ? '' : s.key;
          state.stdLimit = 60;
          renderView();
        });
        leg.appendChild(node);
      }
      ruler.appendChild(leg);
      canvas.appendChild(ruler);

      const allStdItems = (unlocked?.items?.length ? unlocked.items : state.items.filter((x) => x.track === 'standard'));
      if (allStdItems.length === 0 && !state.publicStandardsLoaded) {
        canvas.appendChild(el('div', 'loading-state', '正在载入公开标准全库…'));
        return;
      }

      const bar = el('div', 'track-strip');
      const inp = el('input', 'inline-search is-wide');
      inp.type = 'search';
      inp.placeholder = '按标准号、计划号、起草单位或关键词免费检索全库…';
      inp.value = state.stdQuery;
      inp.addEventListener('input', (e) => {
        state.stdQuery = e.target.value;
        state.stdLimit = 60;
        paintUnlockedStds();
      });
      bar.appendChild(inp);
      if (state.stdStage) {
        const clr = el('button', 'text-btn is-muted', `已筛选阶段：${state.stdStage}（点击清除）`);
        clr.type = 'button';
        clr.addEventListener('click', () => { state.stdStage = ''; renderView(); });
        bar.appendChild(clr);
      }
      canvas.appendChild(bar);

      const list = el('div', 'clean-list');
      list.id = 'unlocked-std-list';
      canvas.appendChild(list);
      const moreWrap = el('div', 'load-more-wrap');
      moreWrap.id = 'unlocked-std-more';
      canvas.appendChild(moreWrap);

      function paintUnlockedStds() {
        const box = document.getElementById('unlocked-std-list');
        const mw = document.getElementById('unlocked-std-more');
        if (!box || !mw) return;
        box.replaceChildren();
        mw.replaceChildren();
        const toks = state.stdQuery.trim().toLowerCase().split(/\s+/).filter(Boolean);
        const filtered = allStdItems.filter((it) => {
          if (state.stdStage && it.status !== state.stdStage) return false;
          if (toks.length > 0) {
            const hay = [it.title, it.std_code, it.plan_code, it.org, it.summary, ...(it.drafting_orgs || [])].join(' ').toLowerCase();
            if (!toks.every((tk) => hay.includes(tk))) return false;
          }
          return true;
        });
        if (filtered.length === 0) {
          box.appendChild(el('div', 'loading-state', '未找到匹配该筛选条件的标准条目。'));
          return;
        }
        for (const it of filtered.slice(0, state.stdLimit)) {
          box.appendChild(makeStdRow(it));
        }
        if (filtered.length > state.stdLimit) {
          const moreBtn = el('button', 'text-btn is-muted', `载入更多标准（剩余 ${filtered.length - state.stdLimit} 项）`);
          moreBtn.type = 'button';
          moreBtn.addEventListener('click', () => {
            state.stdLimit += 80;
            paintUnlockedStds();
          });
          mw.appendChild(moreBtn);
        }
      }
      paintUnlockedStds();
      return;
    }

    // SUB-TAB: DEADLINES (正在公示 — All Open Deadlines Unlocked + .ics Calendar Alerts)
    if (curSub === 'deadlines') {
      if (dlRows.length === 0 && !state.publicStandardsLoaded) {
        canvas.appendChild(el('div', 'loading-state', '正在载入全部公示截止窗口…'));
        return;
      }
      const list = el('div', 'clean-list');
      for (const d of dlRows) {
        const row = el('div', 'clean-row');
        row.appendChild(el('span', `row-lead-col${d.days_left <= 10 ? ' is-urgent' : ''}`, `剩 ${d.days_left} 天`));
        const main = el('div');
        main.appendChild(el('div', 'row-title', d.title));
        main.appendChild(el('div', 'row-sub', `${d.status || '正在公示'} · ${d.org || ''}${d.drafting_orgs_count ? ` · ${d.drafting_orgs_count} 家起草单位` : ''}`));
        row.appendChild(main);

        const end = el('div', 'row-end');
        end.appendChild(el('div', '', `${d.code || ''} · 止 ${d.deadline}`));
        const acts = el('div', 'row-actions-inline');
        acts.appendChild(makeWatchButton({
          key: `standard:${d.id || d.code || d.title}`,
          kind: 'standard',
          id: d.id || d.code || d.title,
          label: d.title,
          sub: `${d.code || ''} · 截止 ${d.deadline}`,
          deadline: d.deadline,
          code: d.code || '',
          url: d.url || '',
        }, { compact: true }));
        const icsBtn = makeIcsButton(d, { label: '加入日历 (.ics)' });
        if (icsBtn) acts.appendChild(icsBtn);
        end.appendChild(acts);
        row.appendChild(end);

        row.addEventListener('click', () => {
          const found = getStandardsPool().find((x) => x.id === d.id) || state.items.find((x) => x.id === d.id);
          if (found) openItemSheet(found);
          else openMatchedStandardRecord(d);
        });
        list.appendChild(row);
      }
      canvas.appendChild(list);
      return;
    }

    // SUB-TAB: COALITIONS (主要起草单位 — Top 20 + Reverse Lookup 100% Free)
    if (curSub === 'coalitions') {
      const maxC = topOrgs[0]?.count || 1;
      const sec = el('section', 'ed-section');
      sec.style.borderTop = '0';
      sec.style.paddingTop = '8px';
      const r = el('div');
      r.appendChild(el('div', 'ed-num', `TOP ${topOrgs.length} · 点击任意单位反查参编标准`));
      r.appendChild(el('h2', 'ed-title', '主要起草单位参编排行'));
      r.appendChild(el('p', 'ed-desc', '点击任意整机厂、检测院所或高校，即可免费拉出该机构参与起草的全部国家标准与行业标准明细。'));
      sec.appendChild(r);

      const col = el('div');
      const list = el('div', 'clean-list');
      topOrgs.forEach((o, i) => {
        const row = el('button', `coalition-row${state.selectedOrg === o.name ? ' is-active' : ''}`);
        row.type = 'button';
        row.title = o.name;
        row.appendChild(el('span', 'c-idx', String(i + 1).padStart(2, '0')));
        row.appendChild(el('span', 'c-name', shortOrgName(o.name)));
        const tr = el('span', 'c-track');
        const fl = el('div', 'c-fill');
        fl.style.width = `${Math.round((o.count / maxC) * 100)}%`;
        tr.appendChild(fl);
        row.appendChild(tr);
        row.appendChild(el('span', 'c-cnt', `${o.count} 项`));
        row.addEventListener('click', () => {
          state.selectedOrg = state.selectedOrg === o.name ? '' : o.name;
          renderView();
        });
        list.appendChild(row);
      });
      col.appendChild(list);
      sec.appendChild(col);
      canvas.appendChild(sec);

      if (state.selectedOrg) {
        const pool = getStandardsPool();
        const matches = pool.filter((it) => (it.drafting_orgs || []).includes(state.selectedOrg));
        const secM = el('section', 'ed-section');
        secM.id = 'org-reverse-lookup-results';
        const rM = el('div');
        rM.appendChild(el('div', 'ed-num', `${matches.length} 项参编标准`));
        rM.appendChild(el('h2', 'ed-title', shortOrgName(state.selectedOrg)));
        rM.appendChild(el('p', 'ed-desc', state.selectedOrg));
        secM.appendChild(rM);
        const lM = el('div', 'clean-list');
        for (const it of matches) lM.appendChild(makeStdRow(it));
        secM.appendChild(lM);
        canvas.appendChild(secM);
      }
      return;
    }

    // SUB-TAB: COMMITTEES & LEVEL BREAKDOWN (归口标委会 — 100% Free)
    const totLv = Math.max(totalCount, 1);
    if (levelBreakdown.length > 0) {
      const splitBar = el('div', 'level-split-bar');
      const splitMeta = el('div', 'level-split-meta');
      levelBreakdown.forEach((lv, i) => {
        const seg = el('div', `level-split-seg${i === 1 ? ' is-mid' : (i >= 2 ? ' is-low' : '')}`);
        seg.style.width = `${Math.max(2, (lv.count / totLv) * 100)}%`;
        splitBar.appendChild(seg);
        splitMeta.appendChild(el('span', '', `${lv.level} ${lv.count} 项 (${Math.round((lv.count / totLv) * 100)}%)`));
      });
      canvas.appendChild(splitBar);
      canvas.appendChild(splitMeta);
    }

    const maxK = topComms[0]?.count || 1;
    const sec = el('section', 'ed-section');
    const r = el('div');
    r.appendChild(el('div', 'ed-num', `TOP ${topComms.length} · 点击查看归口标准`));
    r.appendChild(el('h2', 'ed-title', '归口标委会与主管部门分布'));
    r.appendChild(el('p', 'ed-desc', '按归口标委会与发布主管部门统计，点击任意机构即可免费展开其管辖的全部标准条目。'));
    sec.appendChild(r);

    const col = el('div');
    const list = el('div', 'clean-list');
    topComms.forEach((c, i) => {
      const row = el('button', `coalition-row${state.selectedCommittee === c.name ? ' is-active' : ''}`);
      row.type = 'button';
      row.title = c.name;
      row.appendChild(el('span', 'c-idx', String(i + 1).padStart(2, '0')));
      row.appendChild(el('span', 'c-name', c.name));
      const tr = el('span', 'c-track');
      const fl = el('div', 'c-fill');
      fl.style.width = `${Math.round((c.count / maxK) * 100)}%`;
      tr.appendChild(fl);
      row.appendChild(tr);
      row.appendChild(el('span', 'c-cnt', `${c.count} 项`));
      row.addEventListener('click', () => {
        state.selectedCommittee = state.selectedCommittee === c.name ? '' : c.name;
        renderView();
      });
      list.appendChild(row);
    });
    col.appendChild(list);
    sec.appendChild(col);
    canvas.appendChild(sec);

    if (state.selectedCommittee) {
      const matches = getStandardsPool().filter((it) => it.org === state.selectedCommittee);
      const secM = el('section', 'ed-section');
      const rM = el('div');
      rM.appendChild(el('div', 'ed-num', `${matches.length} 项归口标准`));
      rM.appendChild(el('h2', 'ed-title', state.selectedCommittee));
      secM.appendChild(rM);
      const lM = el('div', 'clean-list');
      for (const it of matches) lM.appendChild(makeStdRow(it));
      secM.appendChild(lM);
      canvas.appendChild(secM);
    }
  }

  /* ------------------------------------------------------------------------
     VIEW 5: DEEP REPORTS (Special Dossiers + Weekly + Monthly + Core Theses)
     * ONLY locked Deep Reports require ¥299/yr subscription; 30% real preview hook!
     ------------------------------------------------------------------------ */
  function renderReports(canvas, opts = {}) {
    const digSrc = (state.isPro && state.proDigests) ? state.proDigests : state.publicDigests;
    const specials = digSrc.special || state.publicDigests.special || [];
    const weekly = digSrc.weekly || [];
    const monthly = digSrc.monthly || [];
    const theses = getActiveTheses();

    if (opts.onlyTheses) {
      if (!state.thesesLoaded && theses.length === 0) {
        ensureTheses().then(() => { if (state.view === 'tech') renderView(); });
        canvas.appendChild(el('div', 'loading-state', '核心路线辩题载入中…'));
        return;
      }
    } else if (!state.digestsLoaded && specials.length === 0 && weekly.length === 0 && monthly.length === 0) {
      canvas.appendChild(el('div', 'loading-state', '深度研报载入中…'));
      return;
    }

    let activeTab = opts.onlyTheses ? 'theses' : state.reportTab;
    if (!opts.onlyTheses && !['special', 'weekly', 'monthly'].includes(activeTab)) activeTab = 'special';
    if (!opts.onlyTheses && activeTab === 'special' && state.digestsLoaded && specials.length === 0) activeTab = 'weekly';
    if (!opts.onlyTheses && state.digestsLoaded) {
      state.reportTab = activeTab;
    }

    if (!opts.hideChrome) {
      const hero = el('section', 'hero');
      hero.style.marginBottom = '26px';
      hero.appendChild(el(
        'div',
        'hero-eyebrow',
        state.isPro
          ? 'DEEP REPORTS SUBSCRIBER · 已解锁全部深度专题、周报与月度复盘全文'
          : 'DEEP REPORTS · 仅保留 1 篇封面专题免费体验 · 订阅解锁全部研报全文与数据接口',
      ));
      hero.appendChild(el('h1', 'hero-h1', '深度研报'));
      hero.appendChild(el('p', 'hero-lead', '将模型论文实验数据、访谈原始记录、厂商实际交付核实与标准条文交叉核对，形成深度专题、周期周报与月度复盘。'));
      canvas.appendChild(hero);

      const subNav = el('div', 'sub-nav');
      const tabCounts = {
        special: specials.length,
        weekly: weekly.length,
        monthly: monthly.length,
      };
      for (const rt of REPORT_TABS) {
        if (tabCounts[rt.id] === 0 && rt.id !== 'weekly') continue;
        const b = el('button', `sub-tab${activeTab === rt.id ? ' is-active' : ''}`);
        b.type = 'button';
        b.dataset.reportTab = rt.id;
        b.appendChild(document.createTextNode(rt.label));
        if (tabCounts[rt.id] > 0) b.appendChild(el('span', '', String(tabCounts[rt.id])));
        b.addEventListener('click', () => {
          state.reportTab = rt.id;
          state.reportKey = '';
          syncUrlWithState();
          renderView();
        });
        subNav.appendChild(b);
      }
      canvas.appendChild(subNav);
    }

    const renderSingleReport = (rep, badgeText, forceFull, tabName) => {
      const isLocked = !state.isPro && (!forceFull || Boolean(rep.locked) || rep.free_full === false || tabName === 'weekly' || tabName === 'monthly');
      const sec = el('article', 'ed-report-article');
      const head = el('header', 'ed-report-header');

      const topRow = el('div', 'ed-report-toprow');
      const leftMeta = el('div');
      const effectiveBadge = isLocked ? '免费试读前 30% 正文与核心表格' : badgeText;
      if (effectiveBadge) leftMeta.appendChild(el('div', 'trial-badge', effectiveBadge));
      const meta = [rep.kicker || (tabName === 'special' ? '深度专题' : tabName), rep.date_range, rep.reading_time_min ? `约 ${rep.reading_time_min} 分钟阅读` : ''].filter(Boolean).join(' · ');
      leftMeta.appendChild(el('div', 'ed-num', meta));
      topRow.appendChild(leftMeta);
      topRow.appendChild(makeCitationButtons('report', { ...rep, period: tabName }));
      head.appendChild(topRow);

      head.appendChild(el('h2', 'ed-report-h1', rep.headline || rep.title || '深度研报'));
      if (rep.deck && rep.deck !== rep.summary) head.appendChild(el('p', 'ed-report-deck', rep.deck));
      if (Array.isArray(rep.anchors) && rep.anchors.length > 0) {
        const aRow = el('div', 'fp-anchors');
        for (const a of rep.anchors) aRow.appendChild(el('span', 'fp-anchor-chip', a));
        head.appendChild(aRow);
      }
      sec.appendChild(head);

      if (isLocked) {
        // Hook C: Render full 30% real preview_markdown (~1,100 chars opening analysis & table)
        const hasRealPreview = Boolean(rep.preview_markdown && rep.preview_markdown.trim());
        const prevText = hasRealPreview ? rep.preview_markdown : (rep.markdown || rep.summary || '');
        sec.appendChild(hasRealPreview ? renderProseDOM(prevText) : renderProseDOM(prevText, 6));

        const blurBox = el('div');
        blurBox.appendChild(el('p', 'report-preview-body', '后续章节逐项拆解头部整机厂与核心零部件供应商的实测参数、产线节拍成本账、强制性国标与海外认证核对清单……'));
        blurBox.appendChild(el('p', 'report-preview-body', '完整正文包含分场景投产回本测算表、关键风险排查项与下一阶段重点跟踪指标。'));
        sec.appendChild(buildReportSubscribeGate(
          'SUBSCRIPTION · 订阅专享研报全文',
          '订阅具身纪要（¥299/年），解锁全部深度研报与数据接口',
          '全站四大领域与标准全库免费开放；深度研报仅保留 1 篇封面专题免费体验，订阅后可阅读全部专题、周报、月报全文并调用全部 REST API / MCP 数据接口。',
          [blurBox],
        ));
      } else {
        sec.appendChild(renderProseDOM(rep.markdown || rep.preview_markdown || rep.summary || ''));
      }
      return sec;
    };

    if (activeTab === 'special') {
      const target = (state.reportKey && specials.find((s) => s.key === state.reportKey)) || specials.find((s) => s.featured) || specials[0];
      if (!target) {
        canvas.appendChild(el('div', 'loading-state', '深度专题载入中…'));
        return;
      }
      const targetFree = !target.locked && target.free_full !== false;
      canvas.appendChild(renderSingleReport(target, targetFree ? '免费全文 · 唯一免费样板' : '', targetFree, 'special'));
      if (specials.length > 1) {
        const more = el('section', 'ed-section');
        const r = el('div');
        r.appendChild(el('div', 'ed-num', '专题目录'));
        r.appendChild(el('h2', 'ed-title', '更多深度专题'));
        r.appendChild(el('p', 'ed-desc', '除 1 篇封面样板免费全文外，其余专题提供开头试读，完整正文需订阅解锁。'));
        more.appendChild(r);
        const list = el('div', 'clean-list');
        for (const sp of specials.filter((x) => x.key !== target.key)) {
          const row = el('div', 'clean-row');
          row.appendChild(el('span', 'row-date', sp.date_range || sp.key || '—'));
          const m = el('div');
          m.appendChild(el('div', 'row-title', sp.headline || sp.title));
          if (sp.deck) m.appendChild(el('div', 'row-sub', sp.deck));
          row.appendChild(m);
          const isSpLocked = (sp.locked || sp.free_full === false) && !state.isPro;
          row.appendChild(el('span', 'row-end', isSpLocked ? '订阅解锁' : '免费全文'));
          row.addEventListener('click', () => jumpToReport('special', sp.key));
          list.appendChild(row);
        }
        more.appendChild(list);
        canvas.appendChild(more);
      }
      return;
    }

    if (activeTab === 'weekly') {
      const target = (state.reportKey && weekly.find((w) => w.key === state.reportKey)) || weekly[0];
      if (!target) {
        canvas.appendChild(el('div', 'loading-state', '暂无周报记录。'));
        return;
      }
      canvas.appendChild(renderSingleReport(target, state.isPro ? '已解锁 · 周报全文' : '', state.isPro, 'weekly'));
      if (weekly.length > 1) {
        const more = el('section', 'ed-section');
        const r = el('div');
        r.appendChild(el('div', 'ed-num', '往期周报'));
        r.appendChild(el('h2', 'ed-title', '周报归档'));
        more.appendChild(r);
        const list = el('div', 'clean-list');
        for (const w of weekly) {
          if (w.key === target.key) continue;
          const row = el('div', 'clean-row');
          row.appendChild(el('span', 'row-date', w.key));
          const m = el('div');
          m.appendChild(el('div', 'row-title', w.headline || w.title));
          if (w.deck) m.appendChild(el('div', 'row-sub', w.deck));
          row.appendChild(m);
          row.appendChild(el('span', 'row-end', state.isPro ? '全文阅读' : '订阅解锁'));
          row.addEventListener('click', () => jumpToReport('weekly', w.key));
          list.appendChild(row);
        }
        more.appendChild(list);
        canvas.appendChild(more);
      }
      return;
    }

    if (activeTab === 'monthly') {
      if (monthly.length === 0) {
        canvas.appendChild(el('div', 'loading-state', '暂无月度复盘记录。'));
        return;
      }
      const target = (state.reportKey && monthly.find((m) => m.key === state.reportKey)) || monthly[0];
      canvas.appendChild(renderSingleReport(target, state.isPro ? '已解锁 · 月度全文' : '', state.isPro, 'monthly'));
      return;
    }

    // Core Theses Bank (核心辩题 · 100% Free)
    const lensCounts = new Map();
    const catCounts = new Map();
    for (const th of theses) {
      const lid = inferThesisLens(th);
      lensCounts.set(lid, (lensCounts.get(lid) || 0) + 1);
      if (state.thesisLens === 'all' || state.thesisLens === lid) {
        const c = th.category || '关键议题';
        catCounts.set(c, (catCounts.get(c) || 0) + 1);
      }
    }

    const lensBar = el('div', 'matrix-filters');
    const lensGroup = el('div', 'matrix-pill-group');
    for (const ln of THESIS_LENSES) {
      const cnt = ln.id === 'all' ? theses.length : (lensCounts.get(ln.id) || 0);
      const lb = el('button', `matrix-pill${state.thesisLens === ln.id ? ' is-active' : ''}`, `${ln.label} (${cnt})`);
      lb.type = 'button';
      lb.dataset.thesisLens = ln.id;
      lb.addEventListener('click', () => {
        state.thesisLens = ln.id;
        state.thesisCat = 'all';
        syncUrlWithState();
        renderView();
      });
      lensGroup.appendChild(lb);
    }
    lensBar.appendChild(lensGroup);
    canvas.appendChild(lensBar);

    const toolbar = el('div', 'thesis-toolbar');
    const catGroup = el('div', 'matrix-pill-group');
    const lensFilteredCount = state.thesisLens === 'all' ? theses.length : (lensCounts.get(state.thesisLens) || 0);
    const allBtn = el('button', `matrix-pill${state.thesisCat === 'all' ? ' is-active' : ''}`, `全部类别 (${lensFilteredCount})`);
    allBtn.type = 'button';
    allBtn.addEventListener('click', () => { state.thesisCat = 'all'; renderView(); });
    catGroup.appendChild(allBtn);

    for (const [catName, cnt] of catCounts.entries()) {
      const cb = el('button', `matrix-pill${state.thesisCat === catName ? ' is-active' : ''}`, `${catName} (${cnt})`);
      cb.type = 'button';
      cb.addEventListener('click', () => { state.thesisCat = catName; renderView(); });
      catGroup.appendChild(cb);
    }
    toolbar.appendChild(catGroup);

    const sInp = el('input', 'inline-search');
    sInp.type = 'search';
    sInp.placeholder = '检索问题、论文或跟踪指标…';
    sInp.value = state.thesisQuery;
    sInp.addEventListener('input', (e) => {
      state.thesisQuery = e.target.value;
      paintThesisCards();
    });
    toolbar.appendChild(sInp);
    canvas.appendChild(toolbar);

    const grid = el('div', 'thesis-grid');
    grid.id = 'thesis-grid-box';
    canvas.appendChild(grid);

    function paintThesisCards() {
      const box = document.getElementById('thesis-grid-box');
      if (!box) return;
      box.replaceChildren();
      const filtered = filterTheses(theses, {
        lens: state.thesisLens,
        category: state.thesisCat,
        query: state.thesisQuery,
      });
      if (filtered.length === 0) {
        box.appendChild(el('div', 'loading-state', '未找到匹配该筛选条件的问题记录。'));
        return;
      }

      for (const th of filtered) {
        const slug = th.slug || th.id || '';
        const lensKey = inferThesisLens(th);
        const isFocused = Boolean(state.focusThesis && state.focusThesis === slug);
        const card = el('article', `thesis-card${isFocused ? ' is-focused' : ''}`);
        if (slug) card.id = `thesis-${slug}`;

        const top = el('div', 'thesis-top');
        const metaLeft = el('div', 'thesis-meta-left');
        metaLeft.appendChild(el('span', 'thesis-conf', THESIS_LENS_SHORT[lensKey] || '主线分类'));
        metaLeft.appendChild(el('span', 'thesis-cat', th.category || '关键问题'));
        metaLeft.appendChild(el('span', 'thesis-conf', `确定度：${th.confidence || '中等'}`));
        if (th.updated_at) metaLeft.appendChild(el('span', 'ed-num', `更新于 ${th.updated_at}`));
        top.appendChild(metaLeft);
        top.appendChild(makeCitationButtons('thesis', th));
        card.appendChild(top);

        card.appendChild(el('h2', 'thesis-title', th.title));
        if (th.core_question) card.appendChild(el('p', 'thesis-q', th.core_question));
        if (th.verdict) {
          const vb = el('div', 'thesis-verdict');
          vb.appendChild(el('span', 'thesis-v-label', '当前阶段结论'));
          vb.appendChild(el('p', 'thesis-v-text', th.verdict));
          card.appendChild(vb);
        }

        const cols = el('div', 'thesis-cols');
        const proCol = el('div', 'thesis-ev-col');
        proCol.appendChild(el('div', 'thesis-ev-head is-pro', '支持实证 (Pro Evidence)'));
        for (const ev of th.pro_evidence || []) {
          const item = el('div', 'thesis-ev-item');
          item.appendChild(el('div', 'thesis-ev-claim', ev.claim));
          const metaTxt = [ev.source, ev.date].filter(Boolean).join(' · ');
          const href = safeExternalUrl(ev.url);
          if (href && metaTxt) {
            const a = el('a', 'thesis-ev-src', `${metaTxt} ↗`);
            a.href = href; a.target = '_blank'; a.rel = 'noopener noreferrer';
            item.appendChild(a);
          } else if (metaTxt) {
            item.appendChild(el('div', 'thesis-ev-src', metaTxt));
          }
          proCol.appendChild(item);
        }
        cols.appendChild(proCol);

        const conCol = el('div', 'thesis-ev-col');
        conCol.appendChild(el('div', 'thesis-ev-head is-con', '反方与边界实证 (Counter Evidence)'));
        for (const ev of th.counter_evidence || []) {
          const item = el('div', 'thesis-ev-item');
          item.appendChild(el('div', 'thesis-ev-claim', ev.claim));
          const metaTxt = [ev.source, ev.date].filter(Boolean).join(' · ');
          const href = safeExternalUrl(ev.url);
          if (href && metaTxt) {
            const a = el('a', 'thesis-ev-src', `${metaTxt} ↗`);
            a.href = href; a.target = '_blank'; a.rel = 'noopener noreferrer';
            item.appendChild(a);
          } else if (metaTxt) {
            item.appendChild(el('div', 'thesis-ev-src', metaTxt));
          }
          conCol.appendChild(item);
        }
        cols.appendChild(conCol);
        card.appendChild(cols);

        if ((th.watch_metrics || []).length > 0 || (th.open_questions || []).length > 0 || (th.related_standards || []).length > 0) {
          const foot = el('div', 'thesis-foot');
          if ((th.watch_metrics || []).length > 0) {
            const wm = el('div');
            wm.appendChild(el('span', 'thesis-foot-k', '2027 盯防指标：'));
            wm.appendChild(document.createTextNode(th.watch_metrics.join('；')));
            foot.appendChild(wm);
          }
          if ((th.open_questions || []).length > 0) {
            const oq = el('div');
            oq.appendChild(el('span', 'thesis-foot-k', '待验证问题：'));
            oq.appendChild(document.createTextNode(th.open_questions.join(' ')));
            foot.appendChild(oq);
          }
          if ((th.related_standards || []).length > 0) {
            const rs = el('div', 'fp-anchors');
            rs.style.marginTop = '4px';
            for (const st of th.related_standards) {
              const chip = el('button', 'fp-anchor-chip', st);
              chip.type = 'button';
              chip.title = '查看关联政策或标准档案';
              chip.addEventListener('click', () => {
                const codeHint = (String(st).match(/[A-Z]{2}\/[A-Z]\s*[\d.-]+|\d{4}-\d+[A-Z]-[A-Z]+|\d{10}|〔\d{4}〕\d+号/) || [''])[0];
                const found = findMatchingTrackedItem(codeHint || st, getStandardsPool());
                if (found) openItemSheet(found);
                else jumpToViewWithSub('standards', 'policy-lens');
              });
              rs.appendChild(chip);
            }
            foot.appendChild(rs);
          }
          card.appendChild(foot);
        }
        box.appendChild(card);
      }
    }

    paintThesisCards();
    if (state.focusThesis) {
      requestAnimationFrame(() => {
        const targetNode = document.getElementById(`thesis-${state.focusThesis}`);
        if (targetNode && typeof targetNode.scrollIntoView === 'function') {
          targetNode.scrollIntoView({ block: 'start', behavior: 'instant' });
        }
      });
    }
  }

  /* ------------------------------------------------------------------------
     VIEW 6: INTERVIEWS & VIDEOS SCREENING ROOM (访谈视频)
     ------------------------------------------------------------------------ */
  function renderVideos(canvas, opts = {}) {
    if (!opts.hideChrome) {
      const hero = el('section', 'hero');
      hero.style.marginBottom = '20px';
      hero.appendChild(el('div', 'hero-eyebrow', 'INTERVIEWS & DEMOS · 研究者与创始人长访谈及真机实测'));
      hero.appendChild(el('h1', 'hero-h1', '访谈与真机视频'));
      hero.appendChild(el('p', 'hero-lead', '持续收录全球人工智能、具身智能与机器人核心创始人、研究者的深度访谈与重点真机演示，点击封面即可站内播放。'));
      canvas.appendChild(hero);
    }

    const strip = el('div', 'track-strip');
    const tabs = el('div', 'track-tabs');
    for (const c of VIDEO_CATS) {
      const cnt = c.id === 'all' ? state.videos.length : state.videos.filter((v) => v.video_category === c.id).length;
      const b = el('button', `track-tab${state.videoCat === c.id ? ' is-active' : ''}`);
      b.type = 'button';
      b.appendChild(document.createTextNode(c.label));
      b.appendChild(el('span', '', String(cnt)));
      b.addEventListener('click', () => {
        state.videoCat = c.id;
        state.videoLimit = 13;
        syncUrlWithState();
        renderView();
      });
      tabs.appendChild(b);
    }
    strip.appendChild(tabs);
    canvas.appendChild(strip);

    const pool = state.videoCat === 'all'
      ? state.videos
      : state.videos.filter((v) => v.video_category === state.videoCat);

    if (pool.length === 0) {
      canvas.appendChild(el('div', 'loading-state', state.videosLoaded ? '暂无该分类视频记录。' : '视频档案载入中…'));
      return;
    }

    const lead = state.videoCat === 'all'
      ? (pool.find((v) => v.video_category === 'interview') || pool[0])
      : pool[0];
    const rest = pool.filter((v) => v.id !== lead.id);

    const feat = el('section', 'video-featured');
    const playerBox = el('div', 'vf-player-box');
    playerBox.appendChild(makeYouTubeThumbImg(lead.video_id, lead.title, false));
    const veil = el('div', 'vf-play-veil');
    const pbtn = el('div', 'vf-play-btn');
    pbtn.appendChild(el('span', 'vf-play-tri'));
    veil.appendChild(pbtn);
    veil.appendChild(el('span', 'vf-corner-tag', `${lead.status || '精选视频'} · ${lead.org || lead.source_name}`));
    playerBox.appendChild(veil);
    playerBox.addEventListener('click', () => {
      playerBox.replaceChildren();
      const iframe = document.createElement('iframe');
      iframe.src = `https://www.youtube-nocookie.com/embed/${lead.video_id}?autoplay=1&rel=0`;
      iframe.title = lead.title;
      iframe.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture';
      iframe.allowFullscreen = true;
      playerBox.appendChild(iframe);
    });
    feat.appendChild(playerBox);

    const info = el('div');
    info.appendChild(el('div', 'vf-kicker', `精选访谈 · ${lead.org || lead.source_name} · ${lead.effective_date}`));
    info.appendChild(el('h2', 'vf-title', lead.title));
    if (lead.summary) info.appendChild(el('p', 'vf-summary', lead.summary));
    info.appendChild(makeTagRow(lead.tracks));

    const acts = el('div', 'vf-actions');
    const bPlay = el('button', 'text-btn', '展开视频详情 →');
    bPlay.type = 'button';
    bPlay.addEventListener('click', () => openVideoSheet(lead));
    acts.appendChild(bPlay);
    if (lead.url) {
      const aYt = el('a', 'text-btn is-muted', 'YouTube 原片 ↗');
      aYt.href = lead.url;
      aYt.target = '_blank';
      aYt.rel = 'noopener noreferrer';
      aYt.style.textDecoration = 'none';
      acts.appendChild(aYt);
    }
    acts.appendChild(makeCitationButtons('video', lead));
    info.appendChild(acts);
    feat.appendChild(info);
    canvas.appendChild(feat);

    const grid = el('section', 'video-grid');
    for (const v of rest.slice(0, state.videoLimit - 1)) {
      const card = el('article', 'vg-card');
      const thumb = el('div', 'vg-thumb');
      thumb.appendChild(makeYouTubeThumbImg(v.video_id, v.title, true));
      const tv = el('div', 'vg-thumb-veil');
      const mp = el('span', 'vg-mini-play');
      mp.appendChild(el('span', 'vg-mini-tri'));
      tv.appendChild(mp);
      tv.appendChild(el('span', 'vg-cat-pill', v.status || '视频'));
      thumb.appendChild(tv);
      card.appendChild(thumb);

      card.appendChild(el('div', 'vg-meta', `${v.org || v.source_name} · ${v.effective_date}`));
      card.appendChild(el('h3', 'vg-title', v.title));
      if (v.summary) card.appendChild(el('p', 'vg-desc', v.summary));
      card.appendChild(makeTagRow(v.tracks));
      card.addEventListener('click', () => openVideoSheet(v));
      grid.appendChild(card);
    }
    canvas.appendChild(grid);

    if (rest.length > state.videoLimit - 1) {
      const mw = el('div', 'load-more-wrap');
      const btn = el('button', 'text-btn is-muted', `载入更多视频（剩余 ${rest.length - (state.videoLimit - 1)} 条）`);
      btn.type = 'button';
      btn.addEventListener('click', () => { state.videoLimit += 12; renderView(); });
      mw.appendChild(btn);
      canvas.appendChild(mw);
    }
  }

  /* ------------------------------------------------------------------------
     VIEW 7: DATA INTERFACES & MCP TOOLS (数据接口)
     ------------------------------------------------------------------------ */
  async function synthesizeStaticApiFallback(endpointPath) {
    const u = new URL(endpointPath, window.location.origin);
    const p = u.pathname;
    if (p === '/api/v1/standards') {
      await ensurePublicStandards();
      const unlocked = getUnlockedStandardsPayload() || { total: 0, stage_counts: {}, items: [], deadlines: [], top_orgs: [] };
      const stage = u.searchParams.get('stage') || '';
      const q = (u.searchParams.get('q') || '').trim().toLowerCase();
      const org = (u.searchParams.get('org') || '').trim();
      const items = (unlocked.items || []).filter((it) => {
        if (stage && it.status !== stage) return false;
        if (org && !(it.drafting_orgs || []).some((o) => o.includes(org))) return false;
        if (q && !`${it.title} ${it.std_code} ${it.plan_code} ${it.org}`.toLowerCase().includes(q)) return false;
        return true;
      });
      return {
        ok: true,
        total: unlocked.total,
        count: items.length,
        stage_counts: unlocked.stage_counts,
        top_orgs: (unlocked.top_orgs || []).slice(0, 10),
        items: items.slice(0, 30),
      };
    }
    if (p === '/api/v1/framework') {
      await ensureFramework();
      const fw = getActiveFramework();
      const diag = u.searchParams.get('diagnosis') || 'all';
      const chain = u.searchParams.get('chain') || '';
      const matrix = filterFrameworkMatrix(fw.cross_matrix || [], { diagnosis: diag });
      const chains = chain ? (fw.chains || []).filter((c) => c.id === chain) : (fw.chains || []);
      return {
        ok: true,
        updated_at: fw.updated_at || getRefDate(),
        thesis_statement: fw.thesis_statement,
        chains,
        cross_matrix: matrix,
        case_decodings: fw.case_decodings || [],
      };
    }
    if (p === '/api/v1/market') {
      await ensureFramework();
      const fw = getActiveFramework();
      const section = u.searchParams.get('section') || 'shipments';
      const q = u.searchParams.get('q') || '';
      const ledgers = fw.market_ledgers || FRAMEWORK_FALLBACK.market_ledgers;
      if (section === 'funding') return { ok: true, section: 'funding', funding: ledgers.funding };
      if (section === 'agi') return { ok: true, section: 'agi', agi_spillover: ledgers.agi_impact || ledgers.agi_spillover };
      const rows = filterMarketShipments(ledgers.shipments || [], { query: q });
      return { ok: true, section: 'shipments', count: rows.length, shipments: rows };
    }
    if (p === '/api/v1/theses') {
      await ensureTheses();
      const theses = getActiveTheses();
      return { ok: true, count: theses.length, theses };
    }
    if (p === '/api/v1/taxonomy') {
      await ensureTaxonomy();
      const tax = getActiveTaxonomy();
      return { ok: true, guideline_ref: tax.guideline_ref, summary: tax.summary, pillars: tax.pillars };
    }
    if (p === '/api/v1/compliance') {
      await ensureTaxonomy();
      const morph = u.searchParams.get('morphology') || 'biped_humanoid';
      const market = u.searchParams.get('market') || 'cn';
      const subsRaw = u.searchParams.get('subsystems');
      const subs = subsRaw ? subsRaw.split(',').filter(Boolean) : ['safety_electrical', 'battery_power', 'model_ota'];
      const res = evaluateClientCompliance(getActiveTaxonomy(), { morphology: morph, market, subsystems: subs }, getStandardsPool(), getRefDate());
      return {
        ok: true,
        query: res.query,
        mandatory_count: res.mandatory_count,
        urgent_deadlines: res.urgent_deadlines,
        matched_rules: res.matched_rules,
      };
    }
    if (p === '/api/v1/deadlines') {
      await ensurePublicStandards();
      const unlocked = getUnlockedStandardsPayload();
      const dls = unlocked?.deadlines || state.standardsSummary?.sample_deadlines || [];
      return { ok: true, count: dls.length, deadlines: dls };
    }
    return {
      ok: true,
      generated_at: state.generatedAt || getRefDate(),
      hourly_pulse: getActiveHourlyPulse(),
      standards_summary: state.standardsSummary ? {
        total: state.standardsSummary.total,
        open_deadlines_count: state.standardsSummary.open_deadlines_count,
        stage_counts: state.standardsSummary.stage_counts,
      } : null,
      cover: state.frontpage?.cover || null,
      open_deadlines: (getUnlockedStandardsPayload()?.deadlines || state.frontpage?.deadlines || []).slice(0, 5),
      top_signals: state.items.filter((x) => x.media_type !== 'video' && x.relevance === 'core').slice(0, 5).map((x) => ({
        id: x.id,
        date: x.effective_date,
        code: x.std_code || x.plan_code || '',
        title: x.title,
        status: x.status,
        org: x.org,
      })),
    };
  }

  function getMcpSnippet(tabId) {
    const origin = window.location.origin || 'https://robotics.elizen.me';
    if (tabId === 'cursor') {
      return JSON.stringify({
        mcpServers: {
          'robotics-radar': {
            command: 'python3',
            args: ['tracker.py', 'mcp', '--data-dir', 'site/data'],
          },
        },
      }, null, 2);
    }
    if (tabId === 'rest') {
      return [
        '# 1. 公开标准全库检索（免费开放，无需鉴权）',
        `curl -s "${origin}/api/v1/standards?stage=正在审批" | python3 -m json.tool`,
        '',
        '# 2. 行业判断与出货融资核实台账',
        `curl -s "${origin}/api/v1/framework?diagnosis=inflection"`,
        `curl -s "${origin}/api/v1/market?section=shipments"`,
        '',
        '# 3. 最新动态概览与付费研报团队接口',
        `curl -s "${origin}/api/v1/pulse"`,
        `curl -s -H "Authorization: Bearer rbt_live_your_key" "${origin}/api/v1/pro/digests"`,
      ].join('\n');
    }
    return JSON.stringify({
      mcpServers: {
        'robotics-radar': {
          command: 'python3',
          args: ['/path/to/具身X/tracker.py', 'mcp'],
        },
      },
    }, null, 2);
  }

  function renderTech(canvas) {
    const curSub = normalizeTechSub(state.techSub);
    state.techSub = curSub;

    const hero = el('section', 'hero');
    hero.style.marginBottom = '20px';
    hero.appendChild(el('div', 'hero-eyebrow', 'FRONTIER TECH · 大模型边界 · 核心路线辩题 · 人物访谈与视频'));
    hero.appendChild(el('h1', 'hero-h1', '前沿技术'));
    hero.appendChild(el('p', 'hero-lead', '聚焦具身大模型能力边界、行业核心路线分歧的正反实证，以及全球研究者与创始人的长访谈和真机演示。'));
    canvas.appendChild(hero);

    const subNav = el('div', 'sub-nav');
    const fw = getActiveFramework();
    const agiCnt = ((fw.market_ledgers?.agi_impact || fw.market_ledgers?.agi_spillover) || []).length;
    const thCnt = getActiveTheses().length;
    const counts = { agi: agiCnt || '', theses: thCnt || '', videos: state.videos.length || '' };
    for (const sv of TECH_SUBVIEWS) {
      const b = el('button', `sub-tab${curSub === sv.id ? ' is-active' : ''}`);
      b.type = 'button';
      b.dataset.techSub = sv.id;
      b.appendChild(document.createTextNode(sv.label));
      if (counts[sv.id] !== '') b.appendChild(el('span', '', String(counts[sv.id])));
      b.addEventListener('click', () => {
        state.techSub = sv.id;
        syncUrlWithState();
        renderView();
      });
      subNav.appendChild(b);
    }
    canvas.appendChild(subNav);

    if (curSub === 'agi') renderMarket(canvas, { onlySub: 'agi', hideChrome: true });
    else if (curSub === 'theses') renderReports(canvas, { onlyTheses: true, hideChrome: true });
    else renderVideos(canvas, { hideChrome: true });
  }

  function renderIndustry(canvas) {
    const curSub = normalizeIndustrySub(state.industrySub);
    state.industrySub = curSub;

    const fw = getActiveFramework();
    const matrixCnt = (fw.cross_matrix || []).length;
    const shipCnt = (fw.market_ledgers?.shipments || []).length;
    const dealCnt = (fw.market_ledgers?.funding?.deals || []).length;
    const caseCnt = (fw.case_decodings || []).length;

    const hero = el('section', 'hero');
    hero.style.marginBottom = '20px';
    hero.appendChild(el('div', 'hero-eyebrow', 'INDUSTRY & CAPITAL · 方向判断 · 厂商进展 · 资本动向 · 案例拆解'));
    hero.appendChild(el('h1', 'hero-h1', '产业与资本'));
    hero.appendChild(el('p', 'hero-lead', '评估重点方向落地进度，逐家核实厂商实际交付与客户复购，梳理一二级投融资、并购动向与典型案例。'));
    canvas.appendChild(hero);

    const subNav = el('div', 'sub-nav');
    const counts = { matrix: matrixCnt || '', shipments: shipCnt || '', funding: dealCnt || '', cases: caseCnt || '' };
    for (const sv of INDUSTRY_SUBVIEWS) {
      const b = el('button', `sub-tab${curSub === sv.id ? ' is-active' : ''}`);
      b.type = 'button';
      b.dataset.industrySub = sv.id;
      b.appendChild(document.createTextNode(sv.label));
      if (counts[sv.id] !== '') b.appendChild(el('span', '', String(counts[sv.id])));
      b.addEventListener('click', () => {
        state.industrySub = sv.id;
        syncUrlWithState();
        renderView();
      });
      subNav.appendChild(b);
    }
    canvas.appendChild(subNav);

    if (curSub === 'matrix') renderFramework(canvas, { onlySub: 'matrix', hideChrome: true });
    else if (curSub === 'cases') renderFramework(canvas, { onlySub: 'cases', hideChrome: true });
    else if (curSub === 'shipments') renderMarket(canvas, { onlySub: 'shipments', hideChrome: true });
    else renderMarket(canvas, { onlySub: 'funding', hideChrome: true });
  }

  function renderPolicy(canvas) {
    const curSub = normalizePolicySub(state.policySub);
    state.policySub = curSub;

    const hero = el('section', 'hero');
    hero.style.marginBottom = '20px';
    hero.appendChild(el('div', 'hero-eyebrow', 'POLICY & REGULATION · 部委规划 · 海外法规 · 政策动态'));
    hero.appendChild(el('h1', 'hero-h1', '政策法规'));
    hero.appendChild(el('p', 'hero-lead', '独立梳理各国部委政策导向、财政支持重心、欧盟机械与 AI 法规生效时间表及最新政策动态（与技术标准体系分离呈现）。'));
    canvas.appendChild(hero);

    const polItems = state.items.filter((it) => it.media_type !== 'video' && (it.tracks || []).includes('policy'));
    const fw = getActiveFramework();
    const lensCnt = (fw.policy_via_standards || []).length;
    const subNav = el('div', 'sub-nav');
    const counts = { lens: lensCnt || '', news: polItems.length || '' };
    for (const sv of POLICY_SUBVIEWS) {
      const b = el('button', `sub-tab${curSub === sv.id ? ' is-active' : ''}`);
      b.type = 'button';
      b.dataset.policySub = sv.id;
      b.appendChild(document.createTextNode(sv.label));
      if (counts[sv.id] !== '') b.appendChild(el('span', '', String(counts[sv.id])));
      b.addEventListener('click', () => {
        state.policySub = sv.id;
        syncUrlWithState();
        renderView();
      });
      subNav.appendChild(b);
    }
    canvas.appendChild(subNav);

    if (curSub === 'lens') {
      renderStandards(canvas, { onlySub: 'policy-lens', hideChrome: true });
      return;
    }
    const list = el('div', 'clean-list');
    if (polItems.length === 0) {
      list.appendChild(el('div', 'empty-state', '政策法规动态载入中…'));
    } else {
      for (const it of polItems.slice(0, 80)) list.appendChild(makeLiveFeedRow(it));
    }
    canvas.appendChild(list);
  }

  function renderAgent(canvas) {
    const hero = el('section', 'hero');
    hero.style.marginBottom = '24px';
    hero.appendChild(el('div', 'hero-eyebrow', state.isPro ? 'API & MCP SUBSCRIBER · 已解锁全部接口与工具' : 'SUBSCRIBER ONLY · 订阅专享数据接口与 MCP 服务'));
    hero.appendChild(el('h1', 'hero-h1', '数据接口'));
    hero.appendChild(el('p', 'hero-lead', state.isPro
      ? '已验证订阅权限，可直接调用具身纪要 REST API v1、MCP 工具与在线调试台。'
      : 'REST API v1、MCP 10 项工具及结构化数据接口仅对具身纪要订阅用户开放。'));
    canvas.appendChild(hero);

    if (!state.isPro) {
      const previewList = el('div', 'proto-grid');
      [
        { tag: 'REST API v1', title: '结构化查询接口', desc: '通过 Bearer 凭证调用产业与资本台账、方向判断、标准体系全库、50 子门类与合规自检端点。' },
        { tag: 'MCP · 10 工具', title: 'AI 助手直连服务', desc: '对接 Claude Desktop、Cursor 等本地 AI 工具，实时检索标准条款、起草单位与厂商交付核实记录。' },
        { tag: '研报全文 API', title: '深度研报归档接口', desc: '支持团队内部系统按鉴权凭证拉取全部深度专题、周报与月度复盘完整内容。' },
      ].forEach((c) => {
        const card = el('article', 'proto-card');
        const top = el('div', 'proto-top');
        top.appendChild(el('span', 'proto-fmt', c.tag));
        card.appendChild(top);
        const t = el('div', '', c.title);
        t.style.fontWeight = '600';
        t.style.fontSize = '14px';
        t.style.margin = '8px 0 6px';
        card.appendChild(t);
        card.appendChild(el('p', 'proto-desc', c.desc));
        previewList.appendChild(card);
      });
      canvas.appendChild(buildReportSubscribeGate(
        'API & MCP ACCESS · 订阅专享服务',
        '订阅具身纪要（¥299/年），开通全部数据接口与 MCP 接入',
        '个人订阅 ¥299/年（单席位）与团队订阅 ¥2,999/年（10 席位）均包含全部深度研报全文与全部数据接口调用权限。',
        [previewList],
      ));
      return;
    }

    // Section 1: Open Machine-Readable Files & Feeds
    const sec1 = el('section', 'agent-block');
    const h1Wrap = el('div', 'agent-block-head');
    const h1Left = el('div');
    h1Left.appendChild(el('div', 'agent-kicker', '01 / OPEN DATA FILES & RSS'));
    h1Left.appendChild(el('h2', 'agent-h2', '公开数据文件与订阅源'));
    h1Left.appendChild(el('p', 'agent-sub', '所有公开文件均支持跨域读取（CORS）与 ETag 缓存校验，可直接接入数据分析脚本、飞书群机器人或阅读器。'));
    h1Wrap.appendChild(h1Left);
    sec1.appendChild(h1Wrap);

    const pGrid = el('div', 'proto-grid');
    for (const ep of AI_PROTOCOL_ENDPOINTS) {
      const card = el('article', 'proto-card');
      const topWrap = el('div');
      const top = el('div', 'proto-top');
      top.appendChild(el('span', 'proto-path', ep.path));
      top.appendChild(el('span', 'proto-fmt', ep.format));
      topWrap.appendChild(top);
      const titleEl = el('div');
      titleEl.style.fontWeight = '600';
      titleEl.style.fontSize = '13.5px';
      titleEl.style.margin = '8px 0 6px';
      titleEl.textContent = ep.title;
      topWrap.appendChild(titleEl);
      topWrap.appendChild(el('p', 'proto-desc', ep.desc));
      card.appendChild(topWrap);

      const acts = el('div', 'proto-actions');
      const openLink = el('a', 'proto-btn', '打开文件 ↗');
      openLink.href = ep.path;
      openLink.target = '_blank';
      openLink.rel = 'noopener noreferrer';
      acts.appendChild(openLink);

      const copyBtn = el('button', 'proto-btn', '复制 URL');
      copyBtn.type = 'button';
      copyBtn.addEventListener('click', () => {
        copyToClipboard(`${window.location.origin}${ep.path}`, `已复制 ${ep.path} 完整链接`);
      });
      acts.appendChild(copyBtn);
      card.appendChild(acts);
      pGrid.appendChild(card);
    }
    sec1.appendChild(pGrid);
    canvas.appendChild(sec1);

    // Section 2: MCP Server One-Click Integration & 10 Tools Table
    const sec2 = el('section', 'agent-block');
    const h2Wrap = el('div', 'agent-block-head');
    const h2Left = el('div');
    h2Left.appendChild(el('div', 'agent-kicker', '02 / MODEL CONTEXT PROTOCOL (STDIO & REST)'));
    h2Left.appendChild(el('h2', 'agent-h2', 'MCP Server 本地接入（10 项工具 · 零第三方依赖）'));
    h2Left.appendChild(el('p', 'agent-sub', '纯 Python 3 标准库实现（python3 tracker.py mcp），支持赛道判断、出货与融资查询、标准明细及起草单位反查。'));
    h2Wrap.appendChild(h2Left);
    sec2.appendChild(h2Wrap);

    const mcpBox = el('div', 'mcp-box');
    const mcpHead = el('div', 'mcp-head');
    const mcpTabs = el('div', 'mcp-tabs');
    [
      ['claude', 'Claude Desktop'],
      ['cursor', 'Cursor / Antigravity'],
      ['rest', 'REST curl / Python'],
    ].forEach(([tid, tlbl]) => {
      const b = el('button', `mcp-tab${state.mcpTab === tid ? ' is-active' : ''}`, tlbl);
      b.type = 'button';
      b.dataset.mcpTab = tid;
      b.addEventListener('click', () => {
        state.mcpTab = tid;
        renderView();
      });
      mcpTabs.appendChild(b);
    });
    mcpHead.appendChild(mcpTabs);

    const snippetText = getMcpSnippet(state.mcpTab);
    const copyMcpBtn = el('button', 'cite-btn', '复制配置代码');
    copyMcpBtn.type = 'button';
    copyMcpBtn.addEventListener('click', () => copyToClipboard(snippetText, '接入配置代码已复制'));
    mcpHead.appendChild(copyMcpBtn);
    mcpBox.appendChild(mcpHead);

    const codePre = el('pre', 'agent-code-pre', snippetText);
    mcpBox.appendChild(codePre);
    sec2.appendChild(mcpBox);

    const toolsWrap = el('div', 'ed-table-wrap');
    const toolsTbl = el('table', 'ed-table');
    const thead = el('thead');
    const htr = el('tr');
    ['MCP 工具名', '主要参数', '功能说明'].forEach((h) => htr.appendChild(el('th', '', h)));
    thead.appendChild(htr);
    toolsTbl.appendChild(thead);
    const tbody = el('tbody');
    for (const tool of MCP_TOOLS_CATALOG) {
      const tr = el('tr');
      const tdName = el('td');
      tdName.appendChild(el('code', '', tool.name));
      tr.appendChild(tdName);
      const tdArgs = el('td');
      tdArgs.appendChild(el('code', '', tool.args));
      tr.appendChild(tdArgs);
      tr.appendChild(el('td', '', tool.desc));
      tbody.appendChild(tr);
    }
    toolsTbl.appendChild(tbody);
    toolsWrap.appendChild(toolsTbl);
    sec2.appendChild(toolsWrap);
    canvas.appendChild(sec2);

    // Section 3: Live API v1 Playground
    const sec3 = el('section', 'agent-block');
    const h3Wrap = el('div', 'agent-block-head');
    const h3Left = el('div');
    h3Left.appendChild(el('div', 'agent-kicker', '03 / LIVE API PLAYGROUND'));
    h3Left.appendChild(el('h2', 'agent-h2', '在线接口实测台'));
    h3Left.appendChild(el('p', 'agent-sub', '直接测试 /api/v1/pulse、/api/v1/standards、/api/v1/framework、/api/v1/market 等公开接口响应耗时与返回 JSON。'));
    h3Wrap.appendChild(h3Left);
    sec3.appendChild(h3Wrap);

    const playBox = el('div', 'playground-box');
    const playBar = el('div', 'playground-bar');
    const ctrls = el('div', 'play-controls');

    const sel = el('select', 'play-select');
    sel.id = 'playground-endpoint-select';
    sel.setAttribute('aria-label', '选择实测 API 端点');
    for (const ep of PLAYGROUND_ENDPOINTS) {
      const opt = el('option', '', ep.label);
      opt.value = ep.path;
      if (state.playEndpoint === ep.path) opt.selected = true;
      sel.appendChild(opt);
    }
    sel.addEventListener('change', (e) => {
      state.playEndpoint = e.target.value;
    });
    ctrls.appendChild(sel);

    const runBtn = el('button', 'play-run-btn', '发送实测请求');
    runBtn.type = 'button';
    runBtn.id = 'btn-run-playground';
    ctrls.appendChild(runBtn);
    playBar.appendChild(ctrls);

    const copyJsonBtn = el('button', 'cite-btn', '复制响应 JSON');
    copyJsonBtn.type = 'button';
    copyJsonBtn.addEventListener('click', () => {
      const txt = document.getElementById('playground-json-out')?.textContent || '';
      if (txt) copyToClipboard(txt, '响应 JSON 已复制');
    });
    playBar.appendChild(copyJsonBtn);
    playBox.appendChild(playBar);

    const metaBar = el('div', 'play-meta-bar');
    const statusPill = el('span', 'play-status-pill', state.playResult ? state.playResult.statusText : 'READY · 点击「发送实测请求」获取实时响应');
    statusPill.id = 'playground-status-pill';
    const sizeSpan = el('span', '', state.playResult ? state.playResult.metaRight : state.playEndpoint);
    sizeSpan.id = 'playground-meta-right';
    metaBar.appendChild(statusPill);
    metaBar.appendChild(sizeSpan);
    playBox.appendChild(metaBar);

    const defaultPreview = state.playResult
      ? state.playResult.jsonText
      : JSON.stringify({
        endpoint: state.playEndpoint,
        hint: '点击上方「发送实测请求」发起实时 HTTP GET 调用并测量响应耗时。',
        available_endpoints: PLAYGROUND_ENDPOINTS.map((x) => x.path),
      }, null, 2);
    const jsonPre = el('pre', 'agent-json-pre', defaultPreview);
    jsonPre.id = 'playground-json-out';
    playBox.appendChild(jsonPre);

    runBtn.addEventListener('click', async () => {
      const ep = sel.value || state.playEndpoint;
      state.playEndpoint = ep;
      runBtn.disabled = true;
      runBtn.textContent = '请求中…';
      statusPill.className = 'play-status-pill';
      statusPill.textContent = `GET ${ep} …`;

      const t0 = performance.now();
      let payload = null;
      let modeLabel = 'Live API';
      try {
        const resp = await fetch(ep, { headers: { Accept: 'application/json' } });
        const ct = resp.headers.get('content-type') || '';
        if (resp.ok && ct.includes('json')) {
          payload = await resp.json();
        } else {
          payload = await synthesizeStaticApiFallback(ep);
          modeLabel = 'Static Snapshot Fallback';
        }
      } catch {
        payload = await synthesizeStaticApiFallback(ep);
        modeLabel = 'Static Snapshot Fallback';
      }
      const elapsed = Math.max(1, Math.round(performance.now() - t0));
      const pretty = JSON.stringify(payload, null, 2);
      const byteLen = new TextEncoder().encode(pretty).length;
      const statusText = `200 OK · ${modeLabel} · ${elapsed} ms`;
      const metaRight = `${ep} · ${(byteLen / 1024).toFixed(1)} KB`;

      state.playResult = { statusText, metaRight, jsonText: pretty };
      statusPill.textContent = statusText;
      sizeSpan.textContent = metaRight;
      jsonPre.textContent = pretty;
      runBtn.disabled = false;
      runBtn.textContent = '发送实测请求';
    });

    sec3.appendChild(playBox);
    canvas.appendChild(sec3);
  }

  /* ------------------------------------------------------------------------
     DRAWERS (Unlocked Item Sheet, Watchlist Sheet, Video Sheet), CMD & SUB MODAL
     ------------------------------------------------------------------------ */
  function setSheetBarCitation(kind, payload) {
    const acts = document.getElementById('sheet-bar-actions');
    const closeBtn = document.getElementById('sheet-close');
    if (!acts || !closeBtn) return;
    acts.replaceChildren();
    if (kind && payload) {
      acts.appendChild(makeCitationButtons(kind, payload));
    }
    acts.appendChild(closeBtn);
  }

  function openItemSheet(rawIt) {
    const unlockedPool = getStandardsPool();
    const it = unlockedPool.find((x) => x.id === rawIt.id) || rawIt;

    if (!state.publicStandardsLoaded && (it.track === 'standard' || it.drafting_orgs_count > it.drafting_orgs.length)) {
      ensurePublicStandards().then(() => {
        if (state.openItemId && (state.openItemId === it.id || state.openItemId === it.project_key)) {
          const enriched = getStandardsPool().find((x) => x.id === it.id);
          if (enriched && enriched !== it) openItemSheet(enriched);
        }
      });
    }

    state.openItemId = it.id || it.project_key || '';
    syncUrlWithState();

    document.getElementById('sheet-meta').textContent = `${TRACK_SHORT[it.track] || it.track} · ${it.effective_date || '—'}`;
    setSheetBarCitation('item', it);

    const body = document.getElementById('sheet-scroll');
    body.replaceChildren();
    body.appendChild(el('h2', 'sh-title', it.title));
    body.appendChild(makeTagRow(it.tracks || [it.track], null, closeSheet));

    const meta = el('div', 'sh-meta-grid');
    if (it.std_code) meta.appendChild(el('span', '', `标准号 ${it.std_code}`));
    if (it.plan_code) meta.appendChild(el('span', '', `计划号 ${it.plan_code}`));
    if (it.status) meta.appendChild(el('span', '', it.status));
    if (it.org) meta.appendChild(el('span', '', it.org));
    const dl = extractItemDeadline(it);
    if (dl) meta.appendChild(el('span', '', `征求意见截止 ${dl}`));
    body.appendChild(meta);

    if (it.summary) {
      const b = el('div', 'sh-block');
      b.appendChild(el('div', 'sh-block-k', '内容摘要'));
      b.appendChild(el('p', 'sh-copy', it.summary));
      body.appendChild(b);
    }

    // 100% Unlocked Lifecycle Events & Full Drafting Organizations for All Visitors!
    if (Array.isArray(it.events) && it.events.length > 0) {
      const b = el('div', 'sh-block');
      b.appendChild(el('div', 'sh-block-k', `历次生命周期节点 (${it.events.length})`));
      b.appendChild(el('p', 'sh-copy', it.events.map((e) => `${e.date || '—'}   ${e.type || '节点'} · ${e.source_name || ''}`).join('\n')));
      body.appendChild(b);
    }

    const orgList = (Array.isArray(it.drafting_orgs) && it.drafting_orgs.length > 0)
      ? it.drafting_orgs
      : (it.drafting_orgs_preview || []);
    if (orgList.length > 0) {
      const b = el('div', 'sh-block');
      const totalOrgCnt = Math.max(orgList.length, it.drafting_orgs_count || 0);
      b.appendChild(el('div', 'sh-block-k', `主要起草单位 (${totalOrgCnt} 家 · 点击可反查该单位全部参编标准)`));
      const wrap = el('div', 'fp-anchors');
      for (const o of orgList) {
        const chip = el('button', 'fp-anchor-chip', o);
        chip.type = 'button';
        chip.addEventListener('click', () => {
          closeSheet();
          state.stdSub = 'coalitions';
          state.selectedOrg = o;
          switchView('standards');
        });
        wrap.appendChild(chip);
      }
      if (totalOrgCnt > orgList.length) {
        wrap.appendChild(el('span', 'fp-anchor-chip', `共 ${totalOrgCnt} 家起草单位`));
      }
      b.appendChild(wrap);
      body.appendChild(b);
    }

    const actRow = el('div', 'sh-actions-row');
    if (it.url) {
      const a = el('a', 'sh-ext', '前往官方原文 ↗');
      a.href = it.url;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      actRow.appendChild(a);
    }
    actRow.appendChild(makeWatchButton({
      key: `${it.track === 'standard' ? 'standard' : 'item'}:${it.id}`,
      kind: it.track === 'standard' ? 'standard' : 'item',
      id: it.id,
      label: it.title,
      sub: [it.std_code || it.plan_code, it.status, it.org || it.source_name].filter(Boolean).join(' · '),
      deadline: dl,
      code: it.std_code || it.plan_code || '',
      url: it.url || '',
    }, {
      onToggled: (nowWatched, btnNode) => {
        btnNode.textContent = nowWatched ? '★ 已加入盯防' : '☆ 盯防';
        btnNode.classList.toggle('is-watched', nowWatched);
      },
    }));
    if (dl) {
      const icsBtn = makeIcsButton(it, { label: '加入日历 (.ics)' });
      if (icsBtn) actRow.appendChild(icsBtn);
    }
    actRow.appendChild(makeCitationButtons('item', it));
    body.appendChild(actRow);

    if (state.isLocal && it.project_key) {
      const fbBar = el('div', 'local-fb-bar');
      fbBar.appendChild(el('span', '', '本机偏好校准：'));
      const curVote = it.feedback?.vote || '';
      const upBtn = el('button', `fb-btn${curVote === 'up' ? ' is-active' : ''}`, '👍 重点关注');
      upBtn.type = 'button';
      const dnBtn = el('button', `fb-btn${curVote === 'down' ? ' is-active' : ''}`, '👎 降权/不看');
      dnBtn.type = 'button';
      const sendVote = async (vote) => {
        const nextVote = curVote === vote ? 'clear' : vote;
        try {
          const resp = await fetch('/api/feedback', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ project_key: it.project_key, vote: nextVote, reason: nextVote === 'down' ? '非关注领域' : '' }),
          });
          if (resp.ok) {
            showToast(nextVote === 'clear' ? '已清除偏好标记' : (nextVote === 'up' ? '已标记为重点关注' : '已记录降权反馈'));
            closeSheet();
          }
        } catch {
          showToast('本机反馈接口暂不可用');
        }
      };
      upBtn.addEventListener('click', () => sendVote('up'));
      dnBtn.addEventListener('click', () => sendVote('down'));
      fbBar.appendChild(upBtn);
      fbBar.appendChild(dnBtn);
      body.appendChild(fbBar);
    }

    showSheet();
  }

  function openWatchlistSheet() {
    state.openItemId = '';
    syncUrlWithState();
    document.getElementById('sheet-meta').textContent = `我的盯防清单 · 共 ${state.watchlist.length} 项`;
    setSheetBarCitation(null, null);

    const body = document.getElementById('sheet-scroll');
    body.replaceChildren();
    body.appendChild(el('h2', 'sh-title', '我的盯防清单与公示截止提醒'));
    body.appendChild(el(
      'p',
      'report-preview-body',
      '无需注册，盯防记录保存在当前浏览器。您可以盯防重点本体厂商、细分赛道或正在公示的国家/行业标准，并一键下载 .ics 日历提醒。',
    ));

    if (state.watchlist.length === 0) {
      const emptyBox = el('div', 'comp-urgent-box');
      emptyBox.appendChild(el('div', 'comp-urgent-head', '当前清单为空'));
      emptyBox.appendChild(el('p', 'report-preview-body', '在首页动态、行业判断赛道卡片、出货台账厂商行或政策标准列表中点击「☆ 盯防」，即可将关注对象收入此处。'));
      body.appendChild(emptyBox);
      showSheet();
      return;
    }

    const topActs = el('div', 'sh-actions-row');
    topActs.style.marginTop = '12px';
    const filterFeedBtn = el('button', 'comp-export-btn is-primary', '在首页仅看我的盯防动态 →');
    filterFeedBtn.type = 'button';
    filterFeedBtn.addEventListener('click', () => {
      closeSheet();
      state.feedMode = 'watchlist';
      state.track = 'all';
      switchView('feed');
    });
    topActs.appendChild(filterFeedBtn);
    body.appendChild(topActs);

    const groups = [
      ['oem', '盯防厂商（厂商进展台账）'],
      ['track', '盯防赛道（行业判断）'],
      ['standard', '盯防标准与征求意见截止'],
      ['item', '盯防动态与视频'],
    ];

    for (const [gKind, gTitle] of groups) {
      const entries = state.watchlist.filter((w) => (gKind === 'item' ? (w.kind === 'item' || w.kind === 'video') : w.kind === gKind));
      if (entries.length === 0) continue;
      const gSec = el('div', 'watch-sheet-group');
      gSec.appendChild(el('div', 'sh-block-k', `${gTitle} (${entries.length})`));

      for (const entry of entries) {
        const row = el('div', 'watch-sheet-row');
        const mainBtn = el('button', 'watch-sheet-main');
        mainBtn.type = 'button';
        mainBtn.appendChild(el('div', 'watch-sheet-title', entry.label));
        const subBits = [entry.sub, entry.deadline ? `截止 ${entry.deadline}` : ''].filter(Boolean).join(' · ');
        if (subBits) mainBtn.appendChild(el('div', 'watch-sheet-sub', subBits));
        mainBtn.addEventListener('click', () => {
          closeSheet();
          if (entry.kind === 'oem') {
            state.marketSub = 'shipments';
            state.shipmentFilter = 'watched';
            switchView('market');
          } else if (entry.kind === 'track') {
            state.frameworkSub = 'matrix';
            switchView('framework');
          } else {
            resolveDeepLinkedItem(entry.id);
          }
        });
        row.appendChild(mainBtn);

        const rightBtns = el('div', 'cite-bar');
        if (entry.deadline) {
          const icsBtn = makeIcsButton({ ...entry, title: entry.label }, { label: '.ics 日历' });
          if (icsBtn) rightBtns.appendChild(icsBtn);
        }
        const rmBtn = el('button', 'watch-btn is-watched', '取消');
        rmBtn.type = 'button';
        rmBtn.addEventListener('click', () => {
          state.watchlist = toggleWatchlistEntry(state.watchlist, entry);
          saveWatchlist();
          openWatchlistSheet();
          renderView();
        });
        rightBtns.appendChild(rmBtn);
        row.appendChild(rightBtns);
        gSec.appendChild(row);
      }
      body.appendChild(gSec);
    }

    showSheet();
  }

  function openVideoSheet(v) {
    state.openItemId = v.id || v.video_id || '';
    syncUrlWithState();

    document.getElementById('sheet-meta').textContent = `${v.org || v.source_name} · ${v.effective_date}`;
    setSheetBarCitation('video', v);

    const body = document.getElementById('sheet-scroll');
    body.replaceChildren();

    if (v.video_id) {
      const embedWrap = el('div', 'theater-embed');
      const iframe = document.createElement('iframe');
      iframe.src = `https://www.youtube-nocookie.com/embed/${v.video_id}?autoplay=1&rel=0`;
      iframe.title = v.title;
      iframe.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture';
      iframe.allowFullscreen = true;
      embedWrap.appendChild(iframe);
      body.appendChild(embedWrap);
    }

    body.appendChild(el('h2', 'sh-title', v.title));
    body.appendChild(makeTagRow(v.tracks, v.status || '视频', closeSheet));
    if (v.summary) {
      const b = el('div', 'sh-block');
      b.appendChild(el('div', 'sh-block-k', '内容简介'));
      b.appendChild(el('p', 'sh-copy', v.summary));
      body.appendChild(b);
    }
    const actRow = el('div', 'sh-actions-row');
    if (v.url) {
      const ext = el('a', 'sh-ext', '前往 YouTube 原视频 ↗');
      ext.href = v.url;
      ext.target = '_blank';
      ext.rel = 'noopener noreferrer';
      actRow.appendChild(ext);
    }
    actRow.appendChild(makeWatchButton({
      key: `item:${v.id || v.video_id}`,
      kind: 'video',
      id: v.id || v.video_id,
      label: v.title,
      sub: `${v.org || v.source_name || ''} · ${v.effective_date || ''}`,
      url: v.url || '',
    }, {
      onToggled: (nowWatched, btnNode) => {
        btnNode.textContent = nowWatched ? '★ 已加入盯防' : '☆ 盯防';
        btnNode.classList.toggle('is-watched', nowWatched);
      },
    }));
    actRow.appendChild(makeCitationButtons('video', v));
    body.appendChild(actRow);
    showSheet();
  }

  function openWireSheet(w) {
    setSheetBarCitation(null, null);

    document.getElementById('sheet-meta').textContent = `${w.author_handle || '快讯'} · ${formatDateShort(w.published_at || '')}`;
    const body = document.getElementById('sheet-scroll');
    body.replaceChildren();
    body.appendChild(el('h2', 'sh-title', w.author_name || '一手快讯'));
    body.appendChild(makeTagRow(w.tracks || ['tech'], null, closeSheet));
    const b = el('div', 'sh-block');
    b.appendChild(el('p', 'sh-copy', w.text || ''));
    body.appendChild(b);
    const href = safeExternalUrl(w.url);
    if (href) {
      const actRow = el('div', 'sh-actions-row');
      const ext = el('a', 'sh-ext', '查看原帖 ↗');
      ext.href = href;
      ext.target = '_blank';
      ext.rel = 'noopener noreferrer';
      actRow.appendChild(ext);
      body.appendChild(actRow);
    }
    showSheet();
  }

  function showSheet() {
    document.getElementById('sheet-overlay').hidden = false;
    const sh = document.getElementById('reading-sheet');
    sh.setAttribute('aria-hidden', 'false');
    requestAnimationFrame(() => sh.classList.add('is-open'));
  }

  function closeSheet() {
    const sh = document.getElementById('reading-sheet');
    if (!sh) return;
    if (state.openItemId) {
      state.openItemId = '';
      syncUrlWithState();
    }
    sh.classList.remove('is-open');
    sh.setAttribute('aria-hidden', 'true');
    setTimeout(() => {
      document.getElementById('sheet-overlay').hidden = true;
      document.getElementById('sheet-scroll').replaceChildren();
    }, 240);
  }

  function openCmd() {
    document.getElementById('cmd-overlay').hidden = false;
    document.getElementById('cmd-dialog').hidden = false;
    const inp = document.getElementById('cmd-input');
    inp.value = '';
    paintCmd('');
    inp.focus();
    if (!state.fullArchiveLoaded) {
      ensureFullArchive().then(() => {
        if (!document.getElementById('cmd-dialog').hidden) paintCmd(inp.value);
      });
    }
  }
  function closeCmd() {
    document.getElementById('cmd-overlay').hidden = true;
    document.getElementById('cmd-dialog').hidden = true;
  }
  function paintCmd(q) {
    const box = document.getElementById('cmd-list');
    box.replaceChildren();
    const toks = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const matches = state.items.filter((it) => {
      if (toks.length === 0) return it.relevance === 'core';
      const hay = [it.title, it.std_code, it.plan_code, it.org, it.source_name, it.summary].join(' ').toLowerCase();
      return toks.every((t) => hay.includes(t));
    }).slice(0, 12);
    for (const it of matches) {
      const btn = el('button', 'cmd-item');
      btn.type = 'button';
      btn.appendChild(el('span', 'cmd-t', it.title));
      btn.appendChild(el('span', 'cmd-m', `${it.media_type === 'video' ? '视频' : (TRACK_SHORT[it.track] || it.track)} · ${it.effective_date}`));
      btn.addEventListener('click', () => {
        closeCmd();
        if (it.media_type === 'video') openVideoSheet(it);
        else openItemSheet(it);
      });
      box.appendChild(btn);
    }
  }

  function syncSubUI() {
    document.documentElement.dataset.member = state.isPro ? 'pro' : 'guest';
    const subBtn = document.getElementById('btn-subscribe');
    if (subBtn) {
      subBtn.textContent = state.isLocal ? '本机全权' : (state.isPro ? '研报已订阅' : '订阅研报');
      subBtn.classList.toggle('is-member', state.isPro);
    }

    const keyBox = document.getElementById('sub-key-box');
    const memBox = document.getElementById('sub-member-box');
    if (keyBox && memBox) {
      keyBox.hidden = state.isPro;
      memBox.hidden = !state.isPro;
      const stEl = document.getElementById('sub-member-status');
      if (stEl) {
        stEl.textContent = state.isLocal
          ? '本机工作台模式：默认开放全部深度研报归档与偏好校准功能。'
          : `已激活深度研报订阅权限${state.proExpiresAt ? `（有效期至 ${formatDateShort(state.proExpiresAt)}）` : ''}。`;
      }
      const logoutBtn = document.getElementById('btn-logout-pro');
      if (logoutBtn) logoutBtn.hidden = state.isLocal;
    }
  }

  function openSubModal() {
    state.subscribeModalOpen = true;
    syncUrlWithState();
    syncSubUI();
    const msgEl = document.getElementById('sub-key-msg');
    if (msgEl) msgEl.textContent = '';
    document.getElementById('sub-overlay').hidden = false;
    document.getElementById('sub-modal').hidden = false;
  }

  function closeSubModal() {
    if (state.subscribeModalOpen) {
      state.subscribeModalOpen = false;
      syncUrlWithState();
    }
    document.getElementById('sub-overlay').hidden = true;
    document.getElementById('sub-modal').hidden = true;
  }

  function renderOrderConciergeBox({ plan, orderRef, message }) {
    const box = document.getElementById('sub-order-box');
    if (!box) return;
    box.replaceChildren();
    box.hidden = false;

    const isTeam = plan === 'team_enterprise';
    const planLabel = isTeam
      ? '机构研报与团队版（¥2,999 / 年 · 10 席位 + 付费研报 API + 增票）'
      : '深度研报个人订阅（¥299 / 年 · 单席位）';

    const head = el('div', 'sub-order-head');
    head.appendChild(el('span', 'sub-order-title', `订阅登记已生成 · ${isTeam ? '机构团队版' : '个人研报版'}`));
    head.appendChild(el('span', 'order-ref-code', `订单编号：${orderRef}`));
    box.appendChild(head);

    box.appendChild(el(
      'p',
      'sub-order-desc',
      message || '您可一键复制下方订阅单发送至企业采购或客服通道完成开通；获取 rbt_live_... 订阅码后在下方输入框即可即时解锁全部深度研报。'
    ));

    const acts = el('div', 'cite-bar');
    const copyBriefBtn = el('button', 'comp-export-btn is-primary', '一键复制订阅说明');
    copyBriefBtn.type = 'button';
    copyBriefBtn.addEventListener('click', () => {
      const brief = [
        '【具身纪要 · 订阅采购单】',
        `订单编号：${orderRef}`,
        `订阅方案：${planLabel}`,
        '免费说明：全站实时动态、行业判断、出货台账与 189 项标准全库均已免费开放；本订阅用于解锁全部付费深度专题与月度复盘归档。',
        isTeam ? '发票与交付：增值税专用发票 / 10席位及 /api/v1/pro/* 接口密钥签发' : '交付方式：专属 rbt_live_... 个人订阅码（即时解锁全部付费深度专题与月度复盘）',
        `站点地址：${window.location.origin}/`,
      ].join('\n');
      copyToClipboard(brief, '订阅说明已复制到剪贴板');
    });
    acts.appendChild(copyBriefBtn);
    box.appendChild(acts);

    const keyBox = document.getElementById('sub-key-box');
    if (keyBox) keyBox.hidden = false;
    const keyInput = document.getElementById('sub-key-input');
    if (keyInput) keyInput.focus();
  }

  async function startTierCheckout(planId, btnEl) {
    const origText = btnEl ? btnEl.textContent : '';
    if (btnEl) {
      btnEl.disabled = true;
      btnEl.textContent = '正在创建订单…';
    }
    try {
      const resp = await fetch('/api/billing/checkout', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ plan: planId }),
      });
      const data = await resp.json().catch(() => ({}));
      if (resp.ok && data && data.ok) {
        if (data.mode === 'redirect' && safeExternalUrl(data.checkout_url)) {
          window.location.assign(safeExternalUrl(data.checkout_url));
          return;
        }
        renderOrderConciergeBox({
          plan: planId,
          orderRef: data.order_ref || `ord_${Date.now().toString(36)}`,
          message: data.message || '',
        });
      } else {
        renderOrderConciergeBox({
          plan: planId,
          orderRef: `ord_${Date.now().toString(36)}`,
          message: data.error || '当前处于自助登记模式，已为您生成订阅参考编号。',
        });
      }
    } catch {
      renderOrderConciergeBox({
        plan: planId,
        orderRef: `ord_${Date.now().toString(36)}`,
        message: '已为您生成订阅登记单，复制说明即可办理开通，或直接在下方输入订阅码激活。',
      });
    } finally {
      if (btnEl) {
        btnEl.disabled = false;
        btnEl.textContent = origText;
      }
    }
  }

  async function handleClaimSessionOnBoot(sessionId) {
    if (!sessionId) return;
    try {
      const u = new URL(window.location.href);
      u.searchParams.delete('claim_session');
      window.history.replaceState(null, '', `${u.pathname}${u.search}${u.hash}`);
    } catch { /* ignore */ }

    openSubModal();
    const claimBox = document.getElementById('sub-claim-box');
    if (claimBox) {
      claimBox.replaceChildren(el('div', 'sub-claim-title', '正在核验支付凭证并签发专属订阅码…'));
      claimBox.hidden = false;
    }

    try {
      const resp = await fetch('/api/billing/claim', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId }),
      });
      const data = await resp.json().catch(() => ({}));
      if (resp.ok && data && data.ok && data.key) {
        state.isPro = true;
        state.proExpiresAt = data.expires_at || '';
        try { localStorage.setItem('radar_pro_hint', '1'); } catch { /* ignore */ }
        await loadProPayloads();
        syncSubUI();
        renderView();

        if (claimBox) {
          claimBox.replaceChildren();
          const planName = data.plan === 'team_enterprise' ? '机构研报与团队版' : '深度研报个人订阅';
          claimBox.appendChild(el('div', 'sub-claim-title', `已成功签发 ${planName} 订阅码（仅明文展示一次，请立即复制保存）`));
          const row = el('div', 'sub-claim-row');
          row.appendChild(el('div', 'sub-claim-key', data.key));
          const copyBtn = el('button', 'comp-export-btn is-primary', '一键复制订阅码');
          copyBtn.type = 'button';
          copyBtn.addEventListener('click', async () => {
            const ok = await copyToClipboard(data.key, '专属订阅码已复制，请妥善保存');
            if (ok) copyBtn.textContent = '已复制 ✓';
          });
          row.appendChild(copyBtn);
          claimBox.appendChild(row);
        }
        showToast('深度研报订阅已激活，请保存专属订阅码');
      } else if (claimBox) {
        claimBox.replaceChildren(el(
          'div',
          'sub-order-desc',
          data.error || '该支付会话订阅码已领取或尚在确认中；若您已保存 rbt_live_... 订阅码，可直接在下方输入激活。'
        ));
      }
    } catch {
      if (claimBox) {
        claimBox.replaceChildren(el('div', 'sub-order-desc', '支付凭证核验接口暂不可达，请稍后重试或直接输入已获取的订阅码。'));
      }
    }
  }

  async function loadProPayloads() {
    if (state.isLocal || (state.isLocalOrigin && state.isPro)) {
      const refDate = getRefDate();
      const built = buildLocalStandardsPayload(state.items, refDate);
      state.proStandards = built;
      if (!state.publicStandards) state.publicStandards = built;
      state.proDigests = state.publicDigests;
      return;
    }
    try {
      const dResp = await fetch('/api/pro/digests.json', { credentials: 'same-origin' });
      if (dResp.ok) {
        state.proDigests = await dResp.json();
      }
    } catch {
      // keep preview fallback gracefully
    }
  }

  function applyTheme(t, persist = true) {
    state.theme = t === 'dark' ? 'dark' : 'light';
    document.documentElement.dataset.theme = state.theme;
    const lbl = document.getElementById('theme-label');
    if (lbl) lbl.textContent = state.theme === 'dark' ? '白昼' : '暗夜';
    if (persist) {
      try { localStorage.setItem('radar_theme', state.theme); } catch { /* ignore */ }
    }
  }

  let _extFontsLoaded = false;
  function ensureExtendedFonts() {
    if (_extFontsLoaded) return;
    const href = document.querySelector('meta[name="radar-ext-fonts"]')?.getAttribute('content');
    if (!href) return;
    _extFontsLoaded = true;
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = href;
    document.head.appendChild(link);
  }

  function updateNavHighlight() {
    document.querySelectorAll('#primary-nav .nav-link, #mobile-nav .mnav-btn').forEach((btn) => {
      btn.classList.toggle('is-active', btn.dataset.view === state.view);
    });
  }

  function triggerViewFetches() {
    if (state.view !== 'feed') ensureExtendedFonts();
    if (state.view === 'tech') {
      if (!state.frameworkLoaded) ensureFramework().then(() => { if (state.view === 'tech') renderView(); });
      if (!state.thesesLoaded) ensureTheses().then(() => { if (state.view === 'tech') renderView(); });
      if (!state.videosLoaded) ensureVideos().then(() => { if (state.view === 'tech') renderView(); });
    } else if (state.view === 'industry') {
      if (!state.frameworkLoaded) ensureFramework().then(() => { if (state.view === 'industry') renderView(); });
      if (!state.fullArchiveLoaded) ensureFullArchive().then(() => { if (state.view === 'industry') renderView(); });
    } else if (state.view === 'policy') {
      if (!state.frameworkLoaded) ensureFramework().then(() => { if (state.view === 'policy') renderView(); });
      if (!state.fullArchiveLoaded) ensureFullArchive().then(() => { if (state.view === 'policy') renderView(); });
    } else if (state.view === 'reports') {
      if (!state.digestsLoaded) ensureDigests().then(() => { if (state.view === 'reports') renderView(); });
      ensureSessionChecked();
    } else if (state.view === 'standards') {
      if (!state.publicStandardsLoaded) ensurePublicStandards().then(() => { if (state.view === 'standards') renderView(); });
      if (!state.frameworkLoaded) ensureFramework().then(() => { if (state.view === 'standards') renderView(); });
      if (!state.taxonomyLoaded) ensureTaxonomy().then(() => { if (state.view === 'standards') renderView(); });
      if (!state.fullArchiveLoaded) ensureFullArchive().then(() => { if (state.view === 'standards') renderView(); });
    } else if (state.view === 'agent') {
      ensureSessionChecked();
      if (state.isPro) {
        ensurePublicStandards();
        ensureFramework();
        ensureTaxonomy();
        ensureTheses();
      }
    }
  }

  function switchView(v) {
    state.view = VALID_VIEWS.includes(v) ? v : 'feed';
    updateNavHighlight();
    syncUrlWithState();
    window.scrollTo({ top: 0, behavior: 'instant' });
    renderView();
    triggerViewFetches();
  }

  function applyItemsArray(rawList) {
    return (rawList || [])
      .filter((it) => !(it.feedback && it.feedback.vote === 'down'))
      .map(normalizeItem)
      .sort((a, b) => (b.effective_date || '').localeCompare(a.effective_date || ''));
  }

  function applyPublicStandardsData(rawStd) {
    if (!rawStd || typeof rawStd !== 'object') return false;
    const normalizedItems = Array.isArray(rawStd.items) ? rawStd.items.map(normalizeItem) : [];
    if (normalizedItems.length === 0 && !Array.isArray(rawStd.top_orgs)) return false;
    state.publicStandards = {
      ...rawStd,
      items: normalizedItems,
    };
    state.publicStandardsLoaded = true;
    return true;
  }

  function applyBootstrapPayload(boot) {
    if (!boot || !Array.isArray(boot.items)) return false;
    state.generatedAt = boot.generated_at || state.generatedAt;
    state.items = applyItemsArray(boot.items);
    if (Array.isArray(boot.wire)) state.wireItems = boot.wire;
    if (boot.counts) state.bootCounts = boot.counts;
    if (boot.frontpage && typeof boot.frontpage === 'object') state.frontpage = boot.frontpage;
    if (boot.has_weekly_digest !== undefined) state.hasWeeklyDigest = Boolean(boot.has_weekly_digest);
    if (boot.standards_summary) state.standardsSummary = boot.standards_summary;
    if (boot.hourly_pulse && typeof boot.hourly_pulse === 'object') state.hourlyPulse = boot.hourly_pulse;
    if (boot.tab_rollups && typeof boot.tab_rollups === 'object') state.tabRollups = boot.tab_rollups;
    if (boot.public_standards && typeof boot.public_standards === 'object') {
      applyPublicStandardsData(boot.public_standards);
    }
    return true;
  }

  function saveBootCache(boot) {
    try {
      localStorage.setItem('radar_boot_cache_v4', JSON.stringify(boot));
    } catch { /* ignore quota */ }
  }

  function loadBootCache() {
    try {
      const raw = localStorage.getItem('radar_boot_cache_v4');
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      return parsed && Array.isArray(parsed.items) ? parsed : null;
    } catch {
      return null;
    }
  }

  async function ensurePublicStandards() {
    if (state.publicStandardsLoaded) return;
    if (_publicStandardsPromise) return _publicStandardsPromise;
    _publicStandardsPromise = (async () => {
      try {
        const resp = await fetch('./data/standards.json');
        if (resp.ok) {
          const data = await resp.json();
          if (applyPublicStandardsData(data)) return;
        }
      } catch { /* fallback below */ }
      try {
        const apiResp = await fetch('/api/v1/standards');
        if (apiResp.ok) {
          const apiData = await apiResp.json();
          if (applyPublicStandardsData(apiData)) return;
        }
      } catch { /* fallback to full archive */ }
      await ensureFullArchive();
      if (!state.publicStandards && state.items.length > 0) {
        state.publicStandards = buildLocalStandardsPayload(state.items, getRefDate());
      }
      state.publicStandardsLoaded = true;
    })().finally(() => { _publicStandardsPromise = null; });
    return _publicStandardsPromise;
  }

  async function ensureFullArchive() {
    if (state.fullArchiveLoaded) return;
    if (_fullArchivePromise) return _fullArchivePromise;
    _fullArchivePromise = (async () => {
      try {
        const resp = await fetch('./data/radar.json');
        if (!resp.ok) return;
        const radar = await resp.json();
        state.generatedAt = radar.generated_at || state.generatedAt;
        state.items = applyItemsArray(radar.items || []);
        const vids = state.items.filter((it) => it.media_type === 'video' && it.video_id);
        if (vids.length > 0 || !state.videosLoaded) {
          state.videos = vids;
          state.videosLoaded = true;
        }
        if (radar.hourly_pulse && !state.hourlyPulse) state.hourlyPulse = radar.hourly_pulse;
        if (radar.public_standards && !state.publicStandards) {
          applyPublicStandardsData(radar.public_standards);
        }
        if (radar.standards_summary) state.standardsSummary = radar.standards_summary;
        state.fullArchiveLoaded = true;
        const built = buildLocalStandardsPayload(state.items, getRefDate());
        if (!state.publicStandards && built.items.length > 0) {
          state.publicStandards = built;
        }
        if (state.isLocal && !state.proStandards) {
          state.proStandards = state.publicStandards || built;
        }
        if (!state.standardsSummary) {
          state.standardsSummary = {
            total: built.total,
            stage_counts: built.stage_counts,
            open_deadlines_count: built.deadlines.length,
            level_breakdown: built.level_breakdown,
            top_orgs_preview: built.top_orgs.slice(0, 3),
            top_committees_preview: built.top_committees.slice(0, 3),
            sample_deadlines: built.deadlines.slice(0, 3),
            sample_standards: built.items.slice(0, 3),
          };
        }
      } catch {
        // non-fatal
      } finally {
        _fullArchivePromise = null;
      }
    })();
    return _fullArchivePromise;
  }

  async function ensureVideos() {
    if (state.videosLoaded) return;
    if (_videosPromise) return _videosPromise;
    _videosPromise = (async () => {
      try {
        const resp = await fetch('./data/videos.json');
        if (resp.ok) {
          const data = await resp.json();
          state.videos = applyItemsArray(data.items || []).filter((it) => it.media_type === 'video' && it.video_id);
          state.videosLoaded = true;
          return;
        }
      } catch { /* fallback below */ }
      await ensureFullArchive();
    })().finally(() => { _videosPromise = null; });
    return _videosPromise;
  }

  async function ensureDigests() {
    if (state.digestsLoaded) return;
    if (_digestsPromise) return _digestsPromise;
    _digestsPromise = (async () => {
      try {
        const resp = await fetch('./data/digests.json');
        if (resp.ok) {
          state.publicDigests = await resp.json();
          state.hasWeeklyDigest = Boolean(state.publicDigests.weekly?.[0]);
          if (Array.isArray(state.publicDigests.theses) && state.publicDigests.theses.length > 0 && state.theses.length === 0) {
            state.theses = state.publicDigests.theses;
          }
          if (state.isLocal) state.proDigests = state.publicDigests;
          state.digestsLoaded = true;
        }
      } catch { /* ignore */ }
    })().finally(() => { _digestsPromise = null; });
    return _digestsPromise;
  }

  async function ensureTheses() {
    if (state.thesesLoaded) return;
    if (_thesesPromise) return _thesesPromise;
    _thesesPromise = (async () => {
      try {
        const resp = await fetch('./data/theses.json');
        if (resp.ok) {
          const data = await resp.json();
          const list = Array.isArray(data) ? data : (Array.isArray(data?.theses) ? data.theses : []);
          if (list.length > 0) {
            state.theses = list;
            state.thesesLoaded = true;
            return;
          }
        }
      } catch { /* fallback to digests.json */ }
      await ensureDigests();
      state.thesesLoaded = true;
    })().finally(() => { _thesesPromise = null; });
    return _thesesPromise;
  }

  async function ensureTaxonomy() {
    if (state.taxonomyLoaded) return;
    if (_taxonomyPromise) return _taxonomyPromise;
    _taxonomyPromise = (async () => {
      try {
        const resp = await fetch('./data/taxonomy.json');
        if (resp.ok) {
          const data = await resp.json();
          if (data && Array.isArray(data.pillars) && data.pillars.length > 0) {
            state.taxonomy = data;
            state.taxonomyLoaded = true;
            return;
          }
        }
      } catch { /* graceful client-side fallback */ }
      state.taxonomyLoaded = true;
    })().finally(() => { _taxonomyPromise = null; });
    return _taxonomyPromise;
  }

  async function ensureFramework() {
    if (state.frameworkLoaded) return;
    if (_frameworkPromise) return _frameworkPromise;
    _frameworkPromise = (async () => {
      try {
        const resp = await fetch('./data/framework.json');
        if (resp.ok) {
          const data = await resp.json();
          if (data && Array.isArray(data.chains) && data.chains.length > 0) {
            state.framework = data;
            if (data.tab_rollups && !state.tabRollups) state.tabRollups = data.tab_rollups;
            if (data.hourly_pulse && !state.hourlyPulse) state.hourlyPulse = data.hourly_pulse;
            state.frameworkLoaded = true;
            return;
          }
        }
      } catch { /* graceful client-side fallback */ }
      if (state.isLocalOrigin) {
        try {
          const apiResp = await fetch('/api/v1/framework');
          if (apiResp.ok) {
            const apiData = await apiResp.json();
            if (apiData && Array.isArray(apiData.chains) && apiData.chains.length > 0) {
              state.framework = { ...FRAMEWORK_FALLBACK, ...apiData };
              state.frameworkLoaded = true;
              return;
            }
          }
        } catch { /* ignore */ }
      }
      state.frameworkLoaded = true;
    })().finally(() => { _frameworkPromise = null; });
    return _frameworkPromise;
  }

  async function ensureSessionChecked(force = false) {
    if (state.isLocal) return { pro: true };
    if (state.isLocalOrigin && state.forceGuest) {
      state.sessionChecked = true;
      return { pro: state.isPro };
    }
    if (state.sessionChecked && !force) return { pro: state.isPro };
    if (_sessionPromise) return _sessionPromise;
    _sessionPromise = fetch('/api/auth/session', { credentials: 'same-origin' })
      .then((r) => (r.ok ? r.json() : { pro: false }))
      .catch(() => ({ pro: false }))
      .then(async (sess) => {
        state.sessionChecked = true;
        if (sess && sess.pro) {
          state.isPro = true;
          state.proExpiresAt = sess.expires_at || '';
          try { localStorage.setItem('radar_pro_hint', '1'); } catch { /* ignore */ }
          await loadProPayloads();
          syncSubUI();
          if (state.view === 'reports') renderView();
        } else {
          try { localStorage.removeItem('radar_pro_hint'); } catch { /* ignore */ }
        }
        return sess;
      })
      .finally(() => { _sessionPromise = null; });
    return _sessionPromise;
  }

  async function resolveDeepLinkedItem(targetId) {
    if (!targetId) return;
    const findInCurrent = () => {
      const pools = [
        ...getStandardsPool(),
        ...state.items,
        ...state.videos,
      ];
      return pools.find((x) => (
        x.id === targetId ||
        x.project_key === targetId ||
        x.video_id === targetId ||
        x.std_code === targetId ||
        x.plan_code === targetId
      )) || null;
    };

    let found = findInCurrent();
    if (!found && !state.publicStandardsLoaded) {
      await ensurePublicStandards();
      found = findInCurrent();
    }
    if (!found && !state.fullArchiveLoaded) {
      await ensureFullArchive();
      found = findInCurrent();
    }
    if (!found && !state.videosLoaded) {
      await ensureVideos();
      found = findInCurrent();
    }
    if (found) {
      if (found.media_type === 'video') openVideoSheet(found);
      else openItemSheet(found);
    }
  }

  function applyRouteFromLocation() {
    const route = parseRouteParams(window.location.search);
    state.forceGuest = Boolean(route.guest);
    state.isLocal = state.isLocalOrigin && !state.forceGuest;
    state.view = route.view;
    state.techSub = route.techSub || 'agi';
    state.industrySub = route.industrySub || 'matrix';
    state.policySub = route.policySub || 'lens';
    state.track = route.track;
    state.feedMode = route.feedMode || 'incremental';
    if (route.query) state.query = route.query;
    state.frameworkSub = route.frameworkSub;
    state.frameworkDiag = route.frameworkDiag;
    state.focusChain = route.focusChain;
    state.marketSub = route.marketSub;
    state.reportTab = route.reportTab;
    state.reportKey = route.reportKey;
    state.focusThesis = route.thesis;
    state.thesisLens = route.thesisLens || 'all';
    state.stdSub = route.stdSub;
    if (route.morphology) state.compMorphology = route.morphology;
    if (route.market) state.compMarket = route.market;
    if (route.subcat) state.selectedSubcat = route.subcat;
    return route;
  }

  function scheduleIdlePrefetch() {
    const start = () => {
      setTimeout(() => {
        const run = () => {
          ensureExtendedFonts();
          ensurePublicStandards();
          ensureFullArchive().then(() => {
            const isDefaultSsrFeed =
              state.view === 'feed' &&
              state.track === 'all' &&
              state.feedMode === 'incremental' &&
              state.relevance === 'core' &&
              !state.query &&
              state.limit <= 24;
            if (state.view === 'feed' && !isDefaultSsrFeed) {
              const prevY = window.scrollY;
              renderView();
              if (prevY > 0) window.scrollTo({ top: prevY, behavior: 'instant' });
            }
          });
        };
        if (typeof window.requestIdleCallback === 'function') {
          window.requestIdleCallback(run, { timeout: 4000 });
        } else {
          run();
        }
      }, 2500);
    };
    if (document.readyState === 'complete') start();
    else window.addEventListener('load', start, { once: true });
  }

  function hydrateSsrFeed(canvas) {
    if (!canvas || canvas.dataset.ssr !== '1') return false;
    delete canvas.dataset.ssr;

    // Remove any legacy pulse bar or email subscribe bar if cached SSR served them
    canvas.querySelector('.hourly-pulse')?.remove();
    canvas.querySelector('.lead-sub-bar')?.remove();
    canvas.querySelector('.fp-dossiers')?.remove();

    canvas.querySelectorAll('[data-ssr-track]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.track = btn.dataset.ssrTrack || 'all';
        state.limit = 24;
        syncUrlWithState();
        renderView();
        if (!state.fullArchiveLoaded) {
          ensureFullArchive().then(() => { if (state.view === 'feed') renderView(); });
        }
      });
    });

    canvas.querySelectorAll('[data-ssr-rel]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const val = btn.dataset.ssrRel === 'all' ? 'all' : 'core';
        state.relevance = val;
        state.limit = 24;
        renderView();
        if (!state.fullArchiveLoaded && val === 'all') {
          ensureFullArchive().then(() => { if (state.view === 'feed') renderView(); });
        }
      });
    });

    canvas.querySelectorAll('[data-ssr-view]').forEach((btn) => {
      btn.addEventListener('click', () => {
        jumpToViewWithSub(btn.dataset.ssrView || 'framework', btn.dataset.ssrSub || '');
      });
    });

    canvas.querySelectorAll('[data-ssr-jump]').forEach((btn) => {
      btn.addEventListener('click', () => switchView(btn.dataset.ssrJump));
    });

    canvas.querySelectorAll('[data-ssr-report-tab]').forEach((btn) => {
      btn.addEventListener('click', () => {
        jumpToReport(btn.dataset.ssrReportTab || 'special', btn.dataset.ssrReportKey || '');
      });
    });

    canvas.querySelectorAll('[data-ssr-std-sub]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.stdSub = normalizeStdSub(btn.dataset.ssrStdSub || 'policy-lens');
        switchView('standards');
      });
    });

    canvas.querySelectorAll('[data-ssr-deadline-id]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const id = btn.dataset.ssrDeadlineId || '';
        const found = getStandardsPool().find((x) => x.id === id) || state.items.find((x) => x.id === id);
        if (found) openItemSheet(found);
        else {
          const dUrl = safeExternalUrl(btn.dataset.ssrDeadlineUrl || '');
          if (dUrl) window.open(dUrl, '_blank', 'noopener,noreferrer');
        }
      });
    });

    canvas.querySelectorAll('[data-ssr-featured-video]').forEach((box) => {
      box.addEventListener('click', () => {
        const vid = box.dataset.ssrFeaturedVideo || '';
        const fv = state.frontpage?.featured_video;
        const full = state.videos.find((x) => x.video_id === vid) || (fv ? normalizeItem(fv) : null);
        if (full) openVideoSheet(full);
      });
    });

    const inp = canvas.querySelector('.inline-search');
    if (inp) {
      inp.addEventListener('input', (e) => {
        state.query = e.target.value;
        state.limit = 24;
        syncUrlWithState();
        const pos = e.target.selectionStart ?? state.query.length;
        renderView();
        const nextInp = canvas.querySelector('.inline-search');
        if (nextInp) {
          nextInp.focus();
          try { nextInp.setSelectionRange(pos, pos); } catch { /* ignore */ }
        }
        if (!state.fullArchiveLoaded && state.query.trim()) {
          ensureFullArchive().then(() => { if (state.view === 'feed') renderView(); });
        }
      });
    }

    const byId = new Map(state.items.map((it) => [it.id, it]));
    canvas.querySelectorAll('[data-ssr-item-id]').forEach((row) => {
      row.addEventListener('click', () => {
        const it = byId.get(row.dataset.ssrItemId || '');
        if (it) openItemSheet(it);
      });
    });

    const flashFallbacks = state.items
      .filter((it) => it.media_type !== 'video' && isFlashNewsItem(it))
      .slice(0, 6);
    const hasRealWire = state.wireItems.length > 0;
    const wireCardsData = (hasRealWire ? state.wireItems : flashFallbacks).slice(0, 8);
    canvas.querySelectorAll('[data-ssr-wire-idx]').forEach((card) => {
      card.addEventListener('click', () => {
        const idx = Number(card.dataset.ssrWireIdx);
        const w = wireCardsData[idx];
        if (!w) return;
        if (w.id && w.title) openItemSheet(w);
        else openWireSheet(w);
      });
    });

    const moreBtn = canvas.querySelector('[data-ssr-more]');
    if (moreBtn) {
      moreBtn.addEventListener('click', () => {
        moreBtn.textContent = '载入中…';
        ensureFullArchive().then(() => {
          state.limit += 30;
          if (state.view === 'feed') renderView();
        });
      });
    }

    return true;
  }

  function renderView() {
    const canvas = document.getElementById('page-canvas');
    if (!canvas) return;
    canvas.replaceChildren();
    if (state.view === 'feed') renderFeed(canvas);
    else if (state.view === 'tech') renderTech(canvas);
    else if (state.view === 'industry') renderIndustry(canvas);
    else if (state.view === 'policy') renderPolicy(canvas);
    else if (state.view === 'standards') renderStandards(canvas);
    else if (state.view === 'reports') renderReports(canvas);
    else renderAgent(canvas);
  }

  async function init() {
    const qs = new URLSearchParams(window.location.search);
    let savedTheme = 'light';
    try { savedTheme = localStorage.getItem('radar_theme') || 'light'; } catch { /* ignore */ }
    applyTheme(qs.get('theme') || savedTheme, false);

    const initialRoute = applyRouteFromLocation();
    syncWatchlistTopbar();

    document.querySelectorAll('#primary-nav .nav-link, #mobile-nav .mnav-btn').forEach((btn) => {
      btn.classList.toggle('is-active', btn.dataset.view === state.view);
      btn.addEventListener('click', () => switchView(btn.dataset.view));
      btn.addEventListener('pointerenter', () => {
        const dv = btn.dataset.view;
        if (dv === 'tech') { ensureFramework(); ensureTheses(); ensureVideos(); }
        else if (dv === 'industry') ensureFramework();
        else if (dv === 'policy') ensureFramework();
        else if (dv === 'reports') { ensureDigests(); ensureSessionChecked(); }
        else if (dv === 'standards') { ensurePublicStandards(); ensureFramework(); ensureTaxonomy(); }
        else if (dv === 'agent') ensureSessionChecked();
      }, { once: true });
    });

    document.getElementById('brand-home').addEventListener('click', () => {
      state.track = 'all';
      state.query = '';
      switchView('feed');
    });
    document.querySelectorAll('[data-jump]').forEach((btn) => {
      btn.addEventListener('click', () => switchView(btn.dataset.jump));
    });
    document.getElementById('btn-theme').addEventListener('click', () => applyTheme(state.theme === 'light' ? 'dark' : 'light'));
    document.getElementById('btn-search').addEventListener('click', openCmd);
    const watchTopBtn = document.getElementById('btn-watchlist');
    if (watchTopBtn) {
      watchTopBtn.addEventListener('click', openWatchlistSheet);
    }
    document.getElementById('btn-subscribe').addEventListener('click', () => {
      openSubModal();
      ensureSessionChecked();
    });
    document.getElementById('sub-close').addEventListener('click', closeSubModal);
    document.getElementById('sub-overlay').addEventListener('click', closeSubModal);
    document.getElementById('cmd-overlay').addEventListener('click', closeCmd);
    document.getElementById('cmd-input').addEventListener('input', (e) => paintCmd(e.target.value));
    document.getElementById('sheet-close').addEventListener('click', closeSheet);
    document.getElementById('sheet-overlay').addEventListener('click', closeSheet);

    const btnCheckoutPro = document.getElementById('btn-checkout-pro');
    if (btnCheckoutPro) {
      btnCheckoutPro.addEventListener('click', () => startTierCheckout('pro_annual', btnCheckoutPro));
    }
    const btnCheckoutTeam = document.getElementById('btn-checkout-team');
    if (btnCheckoutTeam) {
      btnCheckoutTeam.addEventListener('click', () => startTierCheckout('team_enterprise', btnCheckoutTeam));
    }

    document.getElementById('btn-activate-key').addEventListener('click', async () => {
      const input = document.getElementById('sub-key-input');
      const msg = document.getElementById('sub-key-msg');
      const key = input.value.trim();
      if (!key) { msg.textContent = '请输入 rbt_live_... 订阅码。'; return; }
      msg.textContent = '验证中…';
      try {
        const resp = await fetch('/api/auth/activate', {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ key }),
        });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok || !data.ok) {
          msg.textContent = data.error || '订阅码无效或已过期。';
          return;
        }
        state.isPro = true;
        state.proExpiresAt = data.expires_at || '';
        try { localStorage.setItem('radar_pro_hint', '1'); } catch { /* ignore */ }
        input.value = '';
        await loadProPayloads();
        syncSubUI();
        closeSubModal();
        renderView();
        showToast('深度研报订阅权限已激活');
      } catch {
        msg.textContent = '验证服务暂不可用，请稍后重试。';
      }
    });

    document.getElementById('btn-logout-pro').addEventListener('click', async () => {
      try {
        await fetch('/api/auth/logout', { method: 'POST', credentials: 'same-origin' });
      } catch { /* ignore */ }
      state.isPro = false;
      state.proDigests = null;
      try { localStorage.removeItem('radar_pro_hint'); } catch { /* ignore */ }
      syncSubUI();
      closeSubModal();
      renderView();
      showToast('已退出订阅会员态');
    });

    document.addEventListener('keydown', (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); openCmd(); }
      else if (e.key === '/' && document.activeElement?.tagName !== 'INPUT' && document.activeElement?.tagName !== 'TEXTAREA') {
        e.preventDefault();
        openCmd();
      } else if (e.key === 'Escape') { closeCmd(); closeSheet(); closeSubModal(); }
    });

    window.addEventListener('popstate', () => {
      const r = applyRouteFromLocation();
      updateNavHighlight();
      if (!r.item && state.openItemId) closeSheet();
      if (!r.subscribe && state.subscribeModalOpen) closeSubModal();
      renderView();
      triggerViewFetches();
      if (r.item) resolveDeepLinkedItem(r.item);
      if (r.subscribe) openSubModal();
    });

    if (!state.isLocalOrigin && 'serviceWorker' in navigator) {
      navigator.serviceWorker.register('/sw.js').catch(() => {});
    }

    let bootLoaded = false;
    const bootTag = document.getElementById('__RADAR_BOOT__');
    if (bootTag && bootTag.textContent) {
      try {
        const inlineBoot = JSON.parse(bootTag.textContent);
        if (applyBootstrapPayload(inlineBoot)) {
          bootLoaded = true;
          saveBootCache(inlineBoot);
        }
      } catch { /* ignore malformed inline payload */ }
    }

    if (!bootLoaded && !state.isLocalOrigin) {
      const cached = loadBootCache();
      if (cached && applyBootstrapPayload(cached)) {
        bootLoaded = true;
        syncSubUI();
        renderView();
      }
      try {
        const bResp = await fetch('./data/bootstrap.json');
        if (bResp.ok) {
          const boot = await bResp.json();
          if (applyBootstrapPayload(boot)) {
            bootLoaded = true;
            saveBootCache(boot);
          }
        }
      } catch { /* fallback below */ }
    }

    if (!bootLoaded) {
      try {
        const [rResp, dResp, mResp, sResp, wResp, edResp] = await Promise.all([
          fetch('./data/radar.json').catch(() => null),
          fetch('./data/digests.json').catch(() => null),
          fetch('./data/meta.json').catch(() => null),
          fetch('./data/standards.json').catch(() => null),
          state.isLocalOrigin ? Promise.resolve(null) : fetch('./data/wire.json').catch(() => null),
          state.isLocalOrigin ? fetch('./data/editorial.json').catch(() => null) : Promise.resolve(null),
        ]);
        const radar = rResp && rResp.ok ? await rResp.json() : { items: [] };
        const digests = dResp && dResp.ok ? await dResp.json() : { weekly: [], monthly: [], special: [], theses: [] };
        const metaDoc = mResp && mResp.ok ? await mResp.json() : null;
        const stdDoc = sResp && sResp.ok ? await sResp.json() : null;
        const wire = wResp && wResp.ok ? await wResp.json() : { items: [] };
        const edCfg = edResp && edResp.ok ? await edResp.json() : {};

        state.generatedAt = radar.generated_at || metaDoc?.generated_at || '';
        state.items = applyItemsArray(radar.items || []);
        state.videos = state.items.filter((it) => it.media_type === 'video' && it.video_id);
        state.wireItems = Array.isArray(wire.items) ? wire.items : [];
        if (metaDoc?.hourly_pulse) state.hourlyPulse = metaDoc.hourly_pulse;
        else if (radar.hourly_pulse) state.hourlyPulse = radar.hourly_pulse;

        if (stdDoc && applyPublicStandardsData(stdDoc)) {
          // loaded unlocked standards.json
        } else if (radar.public_standards && applyPublicStandardsData(radar.public_standards)) {
          // loaded from radar.json
        } else if (state.items.length > 0) {
          state.publicStandards = buildLocalStandardsPayload(state.items, getRefDate());
          state.publicStandardsLoaded = true;
        }

        state.standardsSummary = radar.standards_summary || null;
        if (!state.standardsSummary && state.publicStandards) {
          const built = state.publicStandards;
          state.standardsSummary = {
            total: built.total,
            stage_counts: built.stage_counts,
            open_deadlines_count: built.deadlines.length,
            level_breakdown: built.level_breakdown,
            top_orgs_preview: built.top_orgs.slice(0, 3),
            top_committees_preview: built.top_committees.slice(0, 3),
            sample_deadlines: built.deadlines.slice(0, 3),
            sample_standards: built.items.slice(0, 3),
          };
        }
        state.publicDigests = digests;
        if (Array.isArray(digests.theses) && digests.theses.length > 0) {
          state.theses = digests.theses;
        }
        state.localEditorial = edCfg && typeof edCfg === 'object' ? edCfg : {};
        state.fullArchiveLoaded = true;
        state.videosLoaded = true;
        state.digestsLoaded = true;
        if (state.isLocal) {
          await loadProPayloads();
        }
        state.frontpage = buildLocalFrontpage();
      } catch {
        // Resilient empty fallback without crashing
      }
    }

    // Persist current sync timestamp on pagehide so current visit retains unread count badge,
    // while next visit compares against this visit's sync timestamp.
    const persistSeenOnLeave = () => {
      try {
        const syncIso = getActiveHourlyPulse()?.synced_at || state.generatedAt || new Date().toISOString();
        localStorage.setItem('radar_last_seen_iso', syncIso);
      } catch { /* ignore */ }
    };
    window.addEventListener('pagehide', persistSeenOnLeave);

    syncSubUI();
    const canvas = document.getElementById('page-canvas');
    const hydrated =
      state.view === 'feed' &&
      !state.query &&
      state.track === 'all' &&
      state.feedMode === 'incremental' &&
      state.relevance === 'core' &&
      hydrateSsrFeed(canvas);
    if (!hydrated) {
      renderView();
    }

    triggerViewFetches();
    if (state.view === 'feed' && !state.fullArchiveLoaded) {
      scheduleIdlePrefetch();
    }

    if (initialRoute.claimSession) {
      await handleClaimSessionOnBoot(initialRoute.claimSession);
    } else if (initialRoute.subscribe) {
      openSubModal();
    }
    if (initialRoute.item) {
      resolveDeepLinkedItem(initialRoute.item);
    }

    let proHint = false;
    try { proHint = localStorage.getItem('radar_pro_hint') === '1'; } catch { /* ignore */ }
    if (!state.isLocal && (proHint || state.view === 'reports')) {
      ensureSessionChecked();
    }
  }

  init().catch(() => {
    const canvas = document.getElementById('page-canvas');
    if (canvas) {
      canvas.replaceChildren();
      canvas.appendChild(el('div', 'loading-state', '数据加载暂缓，请稍后刷新重试。'));
    }
  });
}

if (typeof window !== 'undefined' && typeof document !== 'undefined') {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bootApp);
  } else {
    bootApp();
  }
}

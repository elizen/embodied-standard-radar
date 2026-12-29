# 信源实测审计报告（SOURCE AUDIT v2.0）

> 审计日期：2026-12-24（v1 首次审计：2026-12-16）  
> 验证环境：纯 Python 3 标准库 (`urllib.request` + `gzip` + `json` + `xml.etree.ElementTree` + `re`)，零外部依赖、无浏览器自动化、无 opencli/Twitter。  
> 审计目标：为「具身智能与标准动态雷达 v2.0」构建覆盖 **标委会 (`committee`)、标准全生命周期 (`standard`)、政策法规 (`policy`)、产业与资本 (`industry`, NEW)、前沿技术 (`tech`)** 五大轨道的高信噪比、低噪声、全球 CI 可达信源矩阵，**零死链、零空壳 SPA、零海外不可达生产源**。

---

## 一、v2.0 审计汇总

- **当前启用信源 (`enabled: true`)**：**68 个**（v1 留存 36 个 + v2.0 新增 28 个 + v2.1 新增 `std.miit.gov.cn` 逐条展开源 3 个 + v2.2 新增 `samr-gb-suggestion-publicity` 国标拟立项公示源 1 个）
  - **2026-12-25 v2.2 增量（全组织打包公告与国标检索覆盲治理，+1 个 `standard` 启用源 & 4 项架构增强）**：
    - 新增 `samr-gb-suggestion-publicity`（`std.samr.gov.cn/gb/search/gbSuggestionPlanPage?state=0`）：全量展开公示中国标拟立项项目（约 371 项），彻底堵住 `sac-zqyj`“等 112/108 项”打包拟立项公告漏抓盲区（首轮直接捕获强标《人工智能 智能体身份标识码》、《世界模型》第 1～3 部分、力触觉交互系统等 8 项）。
    - `std-miit-publicity` 扩展 `/kjsGbStandproject/`（`qgb_bpgs / tgb_bpgs / qgb_lxgs / tgb_lxgs`），实现工信部行标 + 归口国标公示全覆盖。
    - 扩充 `samr-gb-plans / standards / gbz / hb / db` 检索词至覆盖 `世界模型 / 外骨骼 / 仿生机器人 / 足式机器人 / 可穿戴机器人 / 智能体`（附负向前瞻过滤非关注垂直行业噪声），并将 `sac-tc591-plans` 翻页扩至 3 页。
    - 为 `sac-zqyj`、`miit-kjs-bzgf`、`sac-tc28-consult`、`tc260-news` 启用 `html_list` 打包公告正文附件钻取（`expand_batch_regex`），并上线 `python3 tracker.py audit` 自进化审计命令（接入每日 CI Job Summary）。
  - **2026-12-25 v2.1 增量（`std_miit_api` 适配器，+3 个 `standard` 启用源）**：
    - `std-miit-publicity`（工信部项目公示：`bpgs` 报批公示 / `lxgs` 立项公示 / `tgb` & `qgb` 国标立项报批）：展开打包公示至单条标准粒度，彻底消除“公告标题仅列首项标准、正文无清单”的漏抓盲区（首轮 804 抓 / 14 核心留存，直接捕获 2026-12-22 批 6 项人形机器人与具身智能标委会行标报批稿 + 7 项仿生机器人用连接器 + 1 项具身智能网络评测）。
    - `std-miit-plans`（工信部行业标准制修订计划下达：`bzlx` 最新 6 批）：按批次 `announcementNumber` 逐条展开，首轮 2,807 抓 / 26 核心留存（覆盖 2026 年第 1～5 批 20 项人形机器人/具身智能/世界模型新立项，并与报批公示按计划号自动归并生命周期）。
    - `std-miit-published`（工信部行业标准批准发布公告：`bzfb` 最新 8 批）：首轮 4,586 抓 / 9 核心留存（覆盖 2026 年第 30 号公告 `SJ/T 12353~12357-2026`、`SJ/T 12398-2026` 等正式发布行标）。
    - 三源均设 `min_relevance: "core"`，兼顾零漏抓（HEIS 标委会归口全部命中核心）与零钢铁/船舶/冶金行业噪声。
- **配置中保留但停用 (`enabled: false`)**：**3 个**
  - `guangdong-gdii-policy`：生产 Issue #1 故障源（海外 GitHub Actions 不可达）
  - `import-ai`：本地 HTTP 200（`20/0` 留存），但 `*.substack.com` Cloudflare WAF 对 GitHub Actions 海外 Azure IP 返回 HTTP 403 Forbidden（Run `#51500356942` 实测）
  - `synced-review`：HTTP 200 但官网与 RSS 均停更于 `2025-08-14`（2026 年 0 更新）
- **历史及本轮淘汰候选信源**：v1 淘汰 24 个 + v2 探测淘汰/改道 8 个（详列于第六节）

### 五大轨道实测分布（2026-12-24）

| 轨道 (`track`) | 启用信源数 | 较 v1 变化 | 原始抓取 | 精准留存 | 核心相关 (`core`) | 代表性实时命中样本 |
|---|---:|---|---:|---:|---:|---|
| `committee`（标委会） | **9** | `+2` | 155 | 94 | 44 | MIIT TC1/TC8、SAC/TC28/TC591、**TC260《智能体系统开发安全指南》**、**ITU-T FG-EAI-D2.1/D2.2 批准交付件**、IEEE RAS |
| `standard`（标准全生命周期） | **12** | `+1` | 272 | 200 | 111 | SAMR 国标计划/现行/GB/Z 登记/行标/地标、SAC《人形机器人 信息安全要求》（已修复列表日期提取）、**TC260 大模型安全网关/稳健性测评/语料库安全征求意见**、ISO/TC 299 & SC 42 |
| `policy`（政策法规） | **9** | `-1 +2` | 445 | 27 | 7 | 市监总局、工信部科技司/装备一司、国务院、**国家数据局《“人工智能+制造”专项行动》与高质量数据集方案**、北京/上海、NIST、**EU AI Office / AI Act** |
| `industry`（产业与资本，NEW） | **17** | `+17` | 262 | 139 | 121 | **A3**（Agile Robots 5 亿美元 F 轮/ISO 安全标准）、**IFR** 全球机器人统计、**Figure AI / 1X / Agility (AGLT 上市 & Digit 5) / 宇树 / 智元 / 北京人形（5 年 30 亿生态） / 银河通用** 7 家一手官网、**TechCrunch Robotics & Venture / Crunchbase / 量子位 / 钛媒体 / 中国机器人网 / Robotics & Automation News / SemiAnalysis** |
| `tech`（前沿技术） | **17** | `+6` | 522 | 126 | 126 | arXiv cs.RO、**Hugging Face Daily Papers**（VoxWM / WAMology / Mira-Action / Robot Policies）、5 大开源框架 Release、**Weekly Robotics / Interconnects / MIT Tech Review / ROS Discourse / Robohub**、DeepMind / NVIDIA / HF / BAIR / IEEE Spectrum |
| **合计** | **64** | **+27 净增** | **1,656** | **586** | **409** | **64/64 本地 + 海外 CI 全绿（HTTP 200），0 死链，反水文精准拦截娱乐/广告/软文** |

---

## 二、生产故障处置：`guangdong-gdii-policy`（GitHub Issue #1）

- **故障现象**：GitHub Actions `ubuntu-latest`（海外 Azure Runner）自 `2026-12-19T05:01:22Z` 起对 `https://gdii.gd.gov.cn/zwgk/tzgg1011/index.html` 连续 **15 次**失败，报错 `Request failed: <urlopen error [Errno 101] Network is unreachable>`；同期其余 36 个生产源全部正常（`36/37 ok`）。
- **根因诊断**：
  1. 本地国内网络测试 `gdii.gd.gov.cn` 返回 HTTP 200（310ms），说明站点未宕机。
  2. 通过公共 DNS（`8.8.8.8`）查得 `gdii.gd.gov.cn` 解析为 `103.116.93.141` (A) 与 `2402:f8c0:0:a8e:2f36:88f9:36f4:9371` (AAAA)。GitHub Actions Runner 仅具备 IPv4 出口，当广东政务云 `103.116.93.0/24` 防火墙屏蔽海外 Azure IPv4 后，Python `socket.create_connection` 回退尝试 AAAA 地址并抛出最后一次错误 `Errno 101 Network is unreachable`。
  3. 同步核查 `www.gd.gov.cn`，其解析位于完全相同的广东政务云网段（`103.116.93.229` / `2402:f8c0:0:a8e::`），存在同等海外不可达风险，故不选用 `gd.gov.cn` 作为替代。
- **处置方案**：
  1. 将 `guangdong-gdii-policy` 设为 `enabled: false`（保留记录与根因备注，确保 `enabled: true` 中 **0 海外不可达源**）。
  2. 新增 **`nda-policy`（国家数据局 · 政策发布）** 与 **`eu-digital-strategy`（欧盟数字战略 / EU AI Office）** 补强 `policy` 轨道。经 `dig @8.8.8.8` 与 GitHub Actions Run `#51500356942` 双重验证，`www.nda.gov.cn` 解析至 `211.100.18.215 / 218`——与 `www.gov.cn` 同集群，在海外 Runner 上稳定返回 HTTP 200。

---

## 三、v2.0 新增启用信源明细（28 个，分批次审计）

### Batch A — 标准 / 标委会 / 监管补充（+7 个启用）

| ID | 名称 | 轨道 | Adapter | 实测状态 | 耗时 | 抓取 / 留存 | 关键技术发现与结构核验 |
|---|---|---|---|---|---:|---:|---|
| `tc260-zqyj` | 全国网安标委（SAC/TC260）标准征求意见 | `standard` | `json_api` | HTTP 200 | 36ms | 40 / 9 | 原 `/front/bzzqyjList.html` 已跳转首页；定位新页 `/tc260/bzzqyj/yjzj_list.shtml` 并逆向真实 REST JSON `/tc260-webapp/api/projectOpinion/list`（`data.rows`，40 条含大模型安全网关/稳健性测评/AI 语料库安全草案；详情页 `bzkdetail.shtml?id={projectId}&type=gjbzjh` 实测 HTTP 200） |
| `tc260-news` | 全国网安标委（SAC/TC260）动态与通知公告 | `committee` | `html_list` | HTTP 200 | 89ms | 20 / 6 | 原 `/front/postList.html` 已跳转首页；抓取真实静态栏目 `/tc260/tzgg/list.shtml` + `extra_urls: [/tc260/xwdt1/list.shtml]`，`item_regex` 精准配对 `<div class="item">` 标题与 `YYYY-MM-DD` 日期，命中《智能体系统开发安全指南》与《人工智能安全治理框架 3.0》 |
| `itu-fgeai-deliverables` | ITU-T 具身智能焦点组（FG-EAI）批准交付件 | `committee` | `html_list` | HTTP 200 | 2.1s | 2 / 2 | `default.aspx` 含大量需登录的 extranet “Documents” 重复链接；改抓其官方子页 `deliverables.aspx` 表格，`item_regex` 精准提取 `FG-EAI-D2.1` / `FG-EAI-D2.2`、PDF handle 链接（自动解码 `http&#58;//`）及批准日期 `16 October 2026` |
| `nda-policy` | 国家数据局 · 政策发布 | `policy` | `html_list` | HTTP 200 | 102ms | 15 / 6 | 替代 `guangdong-gdii-policy`；同 `gov.cn` 全球可达节点；正则限定 `/sjj/zwgk/zcfb/\d{4}/\d+_pc\.html` 剔除一图读懂/专家解读重复项，直接命中《“人工智能+制造”专项行动实施意见》与高质量数据集方案 |
| `eu-digital-strategy` | 欧盟数字战略 / EU AI Office 官方动态 | `policy` | `atom_rss` | HTTP 200 | 3.2s | 10 / 2 | 官方 RSS 2.0，设 `min_relevance: core`，精准命中 EU AI Act 禁止实践征求意见与禁令生效通知，过滤 DSA/DMA 通信监管噪声 |
| `a3-robotics-news` | A3 自动化推进协会 · 机器人产业与标准动态 | `industry` | `html_list` | HTTP 200 | 2.8s | 25 / 17 | 归入 `industry`（级别 `协会`）；`item_regex` 精准解析 `<h3><a>` 标题、美式日期 `MM/DD/YYYY`（需后端 `parse_date` 支持）与摘要，自动剔除 Webinar 广告；命中 Agile Robots 5 亿美元 F 轮、Agile ONE SN 人形平台及 ISO/IEC TS 22440 安全标准 |
| `ifr-press-releases` | IFR 国际机器人联合会 · 官方新闻与全球统计 | `industry` | `html_list` | HTTP 200 | 1.3s | 6 / 6 | `item_regex` 精准提取底部 `<li><i>Mon DD, YYYY</i><br><a href="/ifr-press-releases/news/..."><h3>` 列表（6 篇全部含精确英文月份日期），避开顶部无日期新闻滚动条 |

### Batch B — 头部本体企业一手官网（`track: "industry"`，7/7 全部实测通过启用）

| ID | 名称 | Adapter | 实测状态 | 耗时 | 抓取 / 留存 | 关键技术发现与结构核验 |
|---|---|---|---|---:|---:|---|
| `oem-figure-ai` | Figure AI · 官方新闻室 | `html_list` (`__NEXT_DATA__`) | HTTP 200 | 0.9s | 25 / 25 | 嵌入式 `__NEXT_DATA__` 位于 `props.pageProps.page.sectionsCollection.items.0.articlePageCollection.items`，提取全部 25 篇官方新闻（`articleTitle` + `slug` + ISO `publicationDate`，0 导航链接、无标题日期前缀污染） |
| `oem-1x-tech` | 1X Technologies · 官方 Discover | `html_list` (`__NEXT_DATA__`) | HTTP 200 | 1.4s | 7 / 7 | 嵌入式 `__NEXT_DATA__` 位于 `props.pageProps.discoverHomePage.latestPosts`，提取 `title`、`slug.current`、ISO `date` 与 `excerpt`（含 NEO 灵巧手、World Model Lab、Hayward 工厂） |
| `oem-agility-robotics` | Agility Robotics · 官方新闻稿 | `html_list` (`item_regex`) | HTTP 200 | 4.1s | 12 / 12 | `/news` 301 重定向至 `/press-releases`；直接抓取 `/press-releases` Webflow 卡片，提取纯标题与英文日期 `Month DD, YYYY`（覆盖 Digit 5、纳斯达克上市 AGLT 与商业合约） |
| `oem-unitree` | 宇树科技 Unitree · 官方新闻中心 | `html_list` (`item_regex`) | HTTP 200 | 37ms | 20 / 17 | Nuxt SSR 列表 `/cn/news/`，`item_regex` 精准分离 `<p class="title">` 与 `<p class="date">`（`YYYY-MM-DD`）；全局反水文规则自动拦截春晚/达人秀等 3 条泛娱乐报道 |
| `oem-agibot` | 智元机器人 AgiBot · 官方新闻室 | `html_list` (`item_regex`) | HTTP 200 | 382ms | 7 / 7 | SSR 列表兼容置顶 `news-list__featured` 与常规 `news-list__card`（`/zh/news` 与 `/cn/news` 均 404，英文主频道含全部官方新闻稿与 ISO 日期） |
| `oem-xhumanoid` | 北京人形机器人创新中心（X-Humanoid） | `html_list` (`item_regex`) | HTTP 200 | 737ms | 9 / 8 | SSR 列表提取 `title` 属性与 `<time>` 中 `YYYY.MM.DD` 日期（覆盖天轶 3.0、5 年 30 亿生态扶持、慧思开物世界模型评测）；反水文自动过滤“甲亢哥”花边内容 |
| `oem-galbot` | 银河通用 Galbot · 官方动态 | `html_list` (`item_regex`) | HTTP 200 | 74ms | 6 / 6 | 注意 URL 需保留尾斜杠 `/news/` 避免降级至 HTTP；提取 `news-card` 官方微信文章标题、直链与中文日期 `YYYY年M月D日` |

### Batch C — 产业与投融资媒体（`track: "industry"`，7/7 全部实测通过启用）

| ID | 名称 | Adapter | 实测状态 | 耗时 | 抓取 / 留存 | 关键技术发现与过滤表现 |
|---|---|---|---|---:|---:|---|
| `techcrunch-robotics` | TechCrunch · Robotics 产业与融资频道 | `atom_rss` | HTTP 200 | 272ms | 20 / 17 | 覆盖 Genesis AI 5 亿美元融资、Agility 上市、Tesla Optimus 量产、Physical AI；反水文精准拦截 3 条 TechCrunch Founder Summit 活动推广 |
| `techcrunch-venture` | TechCrunch · Venture 投融资频道 | `atom_rss` | HTTP 200 | 275ms | 20 / 1 | 设 `min_relevance: core`，零泛创投噪声，仅命中物理 AI/具身核心交易 |
| `crunchbase-news` | Crunchbase News · 全球创投数据与交易 | `atom_rss` | HTTP 200 | 4.0s | 10 / 1 | 设 `min_relevance: core`，仅保留具身/物理 AI 创投趋势研判 |
| `qbitai-rss` | 量子位 QbitAI（具身与人形精选） | `atom_rss` | HTTP 200 | 111ms | 10 / 1 | 设 `min_relevance: core`，精准命中百度百舸物理 AI 基础设施等具身核心报道 |
| `tmtpost-rss` | 钛媒体 TMTPost（具身与产业资本精选） | `atom_rss` | HTTP 200 | 317ms | 17 / 2 | 设 `min_relevance: core`，精准命中宇树路线分析与具身智能拐点报道 |
| `robot-china-news` | 中国机器人网 / 机器人大讲堂 · 行业资讯 | `html_list` | HTTP 200 | 740ms | 33 / 10 | 实测 `/news/` 首页混杂 2020-2023 历史侧边栏；改用时间倒序专栏 `/news/list-937.html` 并限定 `2025+` 年份 + `min_relevance: core`，10/10 核心命中人形电池量产、世界模型、智平方商业化、灵巧手合作 |
| `robotics-automation-news` | Robotics & Automation News | `atom_rss` | HTTP 200 | 2.7s | 15 / 2 | 设 `min_relevance: core`，命中 Figure/动捕与速腾聚创 3D 传感器，反水文精准拦截 1 条人身伤害律师赞助软文 |

### Batch D — 硬核自媒体 / Newsletter 与精选学术（+7 个启用，2 个停用）

| ID | 名称 | 轨道 | Adapter | 实测状态 | 耗时 | 抓取 / 留存 | 关键技术发现与过滤表现 |
|---|---|---|---|---|---:|---:|---|
| `weekly-robotics` | Weekly Robotics · 全球硬核机器人工程周报 | `tech` | `atom_rss` | HTTP 200 | 623ms | 10 / 10 | `feed.xml` 301 跳转至 `atom.xml`；直连 `atom.xml`，最新 `#390 (2026-12-23)` |
| `interconnects-ai` | Interconnects · 大模型与后训练技术周报 | `tech` | `atom_rss` | HTTP 200 | 1.3s | 20 / 0 | 独立域名 Substack，海外 CI HTTP 200；设 `min_relevance: core` 零噪声守望 RL/机器人/世界模型专题 |
| `semianalysis` | SemiAnalysis · 算力芯片与硬科技供应链研报 | `industry` | `atom_rss` | HTTP 200 | 2.7s | 20 / 0 | 原 `www.semianalysis.com/feed` 停更于 `2025-09-16`；发现并切换至官方活跃源 `https://newsletter.semianalysis.com/feed`（最新 `2026-12-23`），设 `min_relevance: core` |
| `mit-tech-review` | MIT Technology Review | `tech` | `atom_rss` | HTTP 200 | 1.3s | 10 / 0 | 设 `min_relevance: core`，仅在标题/导语聚焦具身智能/人形/物理 AI 时触发 |
| `hf-daily-papers` | Hugging Face Daily Papers · 精选论文 API | `tech` | `json_api` | HTTP 200 | 690ms | 50 / 6 | 官方 JSON 列表 API，嵌套字段映射 `paper.id` / `paper.title` / `paper.summary` / `paper.publishedAt`，精准筛选 6 篇 VLA/世界模型/机器人策略论文（VoxWM、WAMology、Mira-Action 等） |
| `ros-discourse` | ROS Discourse · Projects & Announcements | `tech` | `atom_rss` | HTTP 200 | 2.6s | 25 / 5 | `/c/general/10.rss` 301 跳转至 `/c/projects/10.rss`；精准命中 gaitOS、Inspire RH56 灵巧手遥操作、Unitree ROS 2 Jazzy 等 5 条核心开源工程贴 |
| `robohub` | Robohub · 全球机器人学术与工程社区 | `tech` | `atom_rss` | HTTP 200 | 3.2s | 40 / 8 | 设 `min_relevance: core`，精准命中 Humanoids 2026 与具身基准报道，反水文自动拦截 `Happy holidays robot videos` |

---

## 四、v1 既有保留信源复测汇总（36 个，全量通过）

- **标委会 (`committee`, 7 个)**：`miit-tc1-news` (25/25)、`miit-tc1-plans` (11/11)、`miit-kjs-bzgf` (30/2)、`sac-tc28-news` (15/5)、`sac-tc591-plans` (30/30)、`ieee-ras-news` (10/10)、`itu-news` (12/3) — **7/7 HTTP 200**。
- **标准全生命周期 (`standard`, 11 个)**：`samr-gb-plans` (56/56)、`samr-gb-standards` (11/11)、`samr-gbz-registry` (37/37)、`samr-hb-standards` (3/3)、`samr-db-standards` (1/1)、`miit-tc1-standards` (34/34)、`sac-zqyj` (29/2，**v2 顺手修复 `<div class="lr">` 列表日期解析，从 0/2 提升至 2/2 精确日期**)、`sac-tc28-consult` (11/2)、`iso-tc299-standards` (20/20)、`iso-sc42-standards` (20/20)、`ieee-sa-news` (10/5) — **11/11 HTTP 200**。
  - *并发提示*：实测同时发起 10 并发打向 `std.samr.gov.cn` 时，其上游 nginx 可能瞬时返回 502；控制并发至 3 左右或依赖重试后 8/8 全部稳定返回 HTTP 200。
- **政策 (`policy`, 7 个)**：`samr-bzjss-tzgg` (30/3)、`miit-kjs-wjfb` (30/5)、`miit-zbys-wjfb` (30/5)、`gov-cn-policies` (250/2)、`beijing-jxj-policy` (20/2)、`shanghai-gov-policy` (20/1)、`nist-news` (40/1) — **7/7 HTTP 200**。
- **前沿技术 (`tech`, 11 个)**：`arxiv-embodied-humanoid` (30/30)、`gh-huggingface-lerobot` (8/8)、`gh-nvidia-isaaclab` (8/8)、`gh-deepmind-mujoco` (8/8)、`gh-genesis-embodied` (8/8)、`gh-nvidia-gr00t` (5/5)、`ieee-spectrum-robotics` (30/13)、`deepmind-blog` (80/4)、`nvidia-tech-blog` (80/8)、`huggingface-blog` (100/1)、`bair-blog` (10/4) — **11/11 HTTP 200**。

---

## 五、后端适配与过滤契约说明（供 `@backend-v2` 核对）

1. **`hf-daily-papers` 嵌套 JSON 映射契约**：
   - Endpoint：`GET https://huggingface.co/api/daily_papers`（顶层 JSON 数组，`items_path: ""`，50 条）。
   - 单条结构：`{ "paper": { "id": "2612.34691", "title": "...", "summary": "...", "publishedAt": "2026-12-21T00:00:00.000Z", "authors": [{"name": "..."}] }, "publishedAt": "...", "title": "...", "summary": "...", "submittedBy": {"fullname": "..."} }`。
   - `field_map` 已配置点路径：`"id": "paper.id"`、`"title": ["paper.title", "title"]`、`"url_template": "https://huggingface.co/papers/{id}"`、`"published_at": ["paper.publishedAt", "publishedAt"]`、`"summary": ["paper.summary", "summary"]`、`"org": ["paper.authors.0.name", "submittedBy.fullname"]`（已在现有 `adapters.py` 实测提取 6/6 核心论文并附精确日期）。
2. **Next.js `__NEXT_DATA__` 嵌入式 JSON 契约（`oem-figure-ai` / `oem-1x-tech`）**：
   - 复用 `html_list` 的 `embedded_json_regex` + 点路径 `items_path`（含列表下标 `.0.`），两源均实测 100% 精确提取纯标题与 ISO 日期。
3. **`parse_date()` 日期格式增量建议（`src/radar/models.py`）**：
   - 英文月份（`December 16, 2026`、`Nov 12, 2026`、`16 October 2026`）经实测已被 v2 `models.py` 完美解析（Agility 12/12、IFR 6/6、ITU FG-EAI 2/2）。
   - 建议额外补充 **2 条轻量正则** 实现 100% 日期覆盖：
     1. **美式数字日期 `MM/DD/YYYY`**（如 `12/23/2026` -> `2026-12-23`），用于 `a3-robotics-news`（当前 0/17 缺日期，补充后立即 17/17）。
     2. **紧凑斜杠路径 `/YYYYMM/DD/`**（如 `/news/202612/24/97862.html` -> `2026-12-24`），用于 `robot-china-news` 无日期标签条目兜底（当前 9/10，补充后 10/10）。
4. **过滤与自动打标契约（`config/sources.json` `filtering`）**：
   - `industry_tag_keywords`：覆盖 `融资`、`并购`、`IPO`、`量产`、`商业化`、`供应链`、`新品发布` 7 大中英文标签触发词，已在 v2 `pipeline.py` 实测自动打标生效。
   - `core_keywords`：补充宇树/智元/银河通用/优必选/傅利叶/北京人形/天工/天轶/逐际动力/众擎/智平方/Figure AI/1X Technologies/Agility Robotics/Unitree/AgiBot/Galbot/Physical Intelligence/Apptronik/Sanctuary AI/Boston Dynamics/Tesla Optimus/Agile Robots 等实体词；**刻意避免裸词 `Digit`**（防误匹配 `double-digit growth`），改用 `Digit humanoid` / `Digit robot` / `Digit 5`。
   - `exclude_title_patterns`：新增中英文反水文/反花边/反广告规则（`跳舞|整活|春晚|达人秀|网红|甲亢哥|恶搞|搞笑|花絮|Happy holidays|viral video|prank|TechCrunch Founder Summit|^WEBINAR|Injury Lawyer` 等），实测成功拦截宇树春晚/达人秀、北京人形甲亢哥、Robohub 节日视频、TechCrunch 峰会广告与律师软文。

---

## 六、停用、改道与淘汰信源记录

### A. v2.0 停用与探测淘汰/改道记录（2026-12-24）

| 候选信源 | 测试 URL | 实测结果 | 处置与替代方案 |
|---|---|---|---|
| 广东省工信厅（`guangdong-gdii-policy`） | `https://gdii.gd.gov.cn/zwgk/tzgg1011/index.html` | 本地 200 / **海外 CI 连续 15 次 `Errno 101`** | 置 `enabled: false`（Issue #1）；由全球可达 `nda-policy` + `eu-digital-strategy` 替代补充 |
| Import AI（`import-ai`） | `https://importai.substack.com/feed` | 本地 200（`20/0` 留存）/ **海外 CI `HTTP 403 Forbidden`** | 置 `enabled: false`（Run `#51500356942` 实测 `*.substack.com` Cloudflare WAF 拦截 GitHub Actions Azure IP；注：作者独立站 `https://jack-clark.net/feed/` 无 Cloudflare，后续按需可评估切换） |
| Synced Review（`synced-review`） | `https://syncedreview.com/feed/` | HTTP 200（**停更于 `2025-08-14`**） | 置 `enabled: false`，2026 年 0 更新，避免陈旧源占位 |
| 广东省政府全库 / 广州市政府 | `gd.gov.cn/zwgk/wjk/qbwj/`、`gz.gov.cn/...` | 同网段 `103.116.93.x` / HTTP 404 | 存在同等海外不可达或 404 风险，不纳入 |
| OECD.AI Policy Wonk RSS | `https://oecd.ai/en/wonk/feed` | **SSL `UNEXPECTED_EOF`** | TLS 握手异常，淘汰 |
| 香港政府创科局独立 RSS / 欧盟新闻子 RSS | `info.gov.hk/gia/rss/it_en.xml`、`digital-strategy.../en/news/rss.xml` | **HTTP 404** | 使用欧盟官方主 RSS `digital-strategy.ec.europa.eu/en/rss.xml` |
| SemiAnalysis 旧 WordPress RSS | `https://www.semianalysis.com/feed` | HTTP 200（停更于 `2025-09-16`） | **改道**至官方活跃 Substack 源 `https://newsletter.semianalysis.com/feed`（实时更新至 `2026-12-23`） |
| TC260 旧路径 | `tc260.org.cn/front/bzzqyjList.html`、`/front/postList.html` | 均重定向至首页 | **改道**至真实 API `/tc260-webapp/api/projectOpinion/list` 与静态列表 `/tc260/tzgg/list.shtml` + `/tc260/xwdt1/list.shtml` |
| AgiBot 中文路径 | `agibot.com/zh/news`、`agibot.com/cn/news` | **HTTP 404** | 保留英文官方主新闻室 `https://www.agibot.com/news`（完整 SSR 覆盖） |

### B. v1.0 历史淘汰信源记录（24 个，延续剔除）

| 候选信源 | 测试 URL | 实测结果 | 淘汰原因与替代方案 |
|---|---|---|---|
| ISO 官网（TC 299 / JTC 1 SC 42 / News RSS） | `https://www.iso.org/contents/data/committee/...rss` 等 7 个 URL | **HTTP 403 Forbidden** | Cloudflare Bot 防护拦截；已通过 `std.samr.gov.cn/search/isoPage` 官方同步镜像替代 |
| 全国团体标准信息平台 (`ttbz.org.cn`) | `https://www.ttbz.org.cn/` | **HTTP 504 Gateway Time-out** | 持续网关超时 |
| IEC 国际电工委员会 RSS | `https://www.iec.ch/rss.xml` | **HTTP 202 (0B 空响应)** | AWS WAF JS 质询拦截 |
| ANSI / W3C News RSS | `ansi.org/standards-news`、`w3.org/blog/news/feed` | **HTTP 403 Forbidden** | WAF 拦截 |
| 全国机器人标委会原门户 / 中国机器人产业联盟 | `cmif.org.cn`、`cria.mei.net.cn` | **HTTP 502 Bad Gateway** | 站点宕机；已由 `std.samr.gov.cn` `std_p16=TC591` 替代 |
| 中国信通院新闻动态 (`caict.ac.cn`) | `http://www.caict.ac.cn/xwdt/ynxw/` | **HTTP 412 Precondition Failed** | 反爬拦截；MIIT TC1 业务由 `miittc1.caict.ac.cn/api/...` 覆盖 |
| 中国电子技术标准化研究院 (`cesi.cn`) | `https://www.cesi.cn/` | **HTTP 200 (0 有效链接)** | 纯前端空壳 SPA；TC28 由 `nits.org.cn` 覆盖 |
| 浙江/杭州政务网、深圳工信/科创、安徽、四川 | `jxt.zj.gov.cn`、`gxj.sz.gov.cn`、`stic.sz.gov.cn`、`jx.ah.gov.cn`、`jxt.sc.gov.cn` | **SSL 超时/BAD_ECPOINT/521/403** | TLS 不兼容或 WAF 拦截 |
| 上海经信委旧通知 / 北京科委旧栏目 | `sheitc.sh.gov.cn/tzgg`、`kw.beijing.gov.cn/col/col736` | **2014 停更 / HTTP 404** | 由 `shanghai.gov.cn/nw12344/` 与 `jxj.beijing.gov.cn/zwgk/2024zcwj/` 覆盖 |
| The Robot Report / Boston Dynamics / NVIDIA Robotics Tag / GitHub 空 Release 仓 / 中国政府网搜索接口 | 详见 v1 记录 | **403 / 404 / 空 Feed / 校验失败** | 已由 IEEE Spectrum / NVIDIA 主 Feed / 国务院静态 JSON 等高稳定源替代 |

---

## 七、2026-12-28 增量：头部具身工程与研究博客（+7 个启用源）

为补充头部具身实验室与本体企业一手工程/研究博文（区别于已有的 `yt-*` 视频频道），完成本轮 7 个新增信源实测验证并写入 `config/sources.json`（均在独立临时库 `/tmp/src_audit_test.db` + `/tmp/src_audit_out` 完成 `tracker.py update --source ...` 实测，未覆盖线上库）：

### A. 新增启用信源（7/7 HTTP 200，共 67 条高质量留存）

| ID | 轨道 | Adapter | 实测 HTTP / 耗时 | 抓 / 留 | 日期覆盖 | 代表性样本标题 |
|---|---|---|---|---:|---:|---|
| `oem-apptronik` | `industry` | `html_list` | HTTP 200 / 316ms | 16 / 16 | 16/16 | `GXO and Apptronik Expand Partnership to Scale Humanoid Deployment` (`2026-11-17`) |
| `skild-ai-blog` | `tech` | `html_list` | HTTP 200 / 349ms | 16 / 16 | 15/16 | `Loops of Steel` (`2026-12-17`) / `Self-Improvement in the Physical World` (`2026-12-09`) |
| `tri-research-rss` | `tech` | `atom_rss` | HTTP 200 / 1067ms | 10 / 4 | 4/4 | `RoboDream: Compositional World Models for Scalable Robot Data Synthesis` (`2026-11-23`) |
| `tri-news` | `tech` | `html_list` | HTTP 200 / 1073ms | 8 / 1 | 1/1 | `Humanoid Robots Hit a Turning Point as Their Brains Catch Up` (`2026-04-02`) |
| `boston-dynamics-blog` | `tech` | `json_api` | HTTP 200 / 1246ms | 15 / 15 | 15/15 | `Atlas’ Evolution From Research Robot to Industrial Humanoid` (`2026-12-21`) |
| `generalist-ai-blog` | `tech` | `html_list` | HTTP 200 / 632ms | 11 / 11 | 11/11 | `GEN-1.6 / Accelerating Pretraining` (`2026-12-08`) |
| `sunday-robotics-blog` | `tech` | `html_list` | HTTP 200 / 725ms | 4 / 4 | 4/4 | `Bringing Intelligence Home` (`2026-12-03`) / `ACT-2 Preview: Generalizing Reliability` (`2026-07-17`) |

关键适配说明：
- 专用机器人实验室/本体博客（`oem-apptronik`、`skild-ai-blog`、`boston-dynamics-blog`、`generalist-ai-blog`、`sunday-robotics-blog`）设 `require_domain_match: false` 与 `default_relevance: "core"`，避免无字面 `robot/humanoid` 词的硬核博文（如 `Loops of Steel`、`GEN-1.6`、`ACT-2 Preview`、`Actions and Agents for Long-Horizon Work`）被误滤。
- 综合型机构 TRI（`tri-research-rss`、`tri-news`）保持 `require_domain_match: true` 与 `min_relevance: "core"`，精准剔除电动车/驾驶/材料科学等非机器人动态。
- `boston-dynamics-blog` 直连 WordPress 官方 REST API（`wp-json/wp/v2/blog`），并通过 `"status": "__none__"` / `"org": "__none__"` 回退至 `"前沿动态"` / `"Boston Dynamics"`（规避 WordPress 返回 `"publish"` 状态与数字 author ID）；`skild-ai-blog` 置顶文章 `Steel` 列表页仅标注 `Nov 2026` 无具体日期，其余 15/16 均含精确日期。

### B. 淘汰与改道候选记录

| 候选 URL | 实测结果 | 处置与原因 |
|---|---|---|
| `https://www.physicalintelligence.company/blog`（及 `/`、`/research`） | **HTTP 429 Too Many Requests** | `Server: Vercel`、`X-Vercel-Mitigated: challenge`，反爬质询拦截，严格跳过不绕过 |
| `https://www.therobotreport.com/feed/` | **HTTP 403 Forbidden** | `Server: cloudflare` WAF 拦截（与 v1 结论一致），跳过 |
| `https://covariant.ai/insights/` | **HTTP 404 Not Found** | `Server: Netlify`；首页 `https://covariant.ai/` 仅 2.6 KB 静态单页，无博客/新闻入口，跳过 |
| `https://apptronik.com/news`（及 `/feed/`、`/newsroom`、`/media`） | **HTTP 404 Not Found** | 改道至官方活跃页 `https://apptronik.com/company/press-releases`（16 条新闻稿，`oem-apptronik`）；`/blog` 仅 1 篇未单建 |
| `https://bostondynamics.com/blog/feed/` & `/feed/` | **HTTP 404** / **HTTP 200（0 条目空 RSS）** | 改道至 WordPress REST API `https://bostondynamics.com/wp-json/wp/v2/blog`（`boston-dynamics-blog`） |
| `https://www.skild.ai/rss.xml` | **HTTP 404 Not Found** | 改道至 SSR HTML 列表 `https://www.skild.ai/blogs`（`skild-ai-blog`） |
| `https://www.tri.global/feed` | **HTTP 404 Not Found** | 改道至官方 RSS 2.0 `https://www.tri.global/rss.xml`（`tri-research-rss`） |
| `https://generalistai.com/research` | **HTTP 404 Not Found** | 使用 `https://generalistai.com/blog`（`generalist-ai-blog`） |

---

## 八、2026-12-28 v2.4 自检闭环：泛 AI 播客噪声收紧、反馈闭环与 GEO 荐股软文拦截

运行 `python3 tracker.py audit` 对全库 **95 个启用信源、976 项归并项目（核心 795 项、标准赛道 270 项 / 核心标准 189 项）** 执行四维自检，结果与闭环处置如下：

1. **泛 AI 播客频道 `core` 噪声根因修复（8 个 `yt-*` 综合访谈源）**：
   - **问题定位**：`yt-dwarkesh`、`yt-no-priors`、`yt-lex-fridman`、`yt-latent-space`、`yt-sequoia`、`yt-stanford-hai`、`yt-mlst`、`yt-deepmind` 此前在 `require_domain_match: false` + `default_relevance: "core"` 下，将宽泛词 `"AI"` / `"AGI"` / `"LLM"` / `"agent"` 写入 `require_keywords`，导致纯软件开发与语言学访谈（如 `yt-latent-space` 的 `The Death of Human Code Review? — Greptile CEO`、`Do AI Models Know When They’re Cheating?` 及 `yt-mlst` 的 `Chomsky's Mentee on Language and AI`）被误标为 `core` 混入首页与放映室。
   - **修复与实测验证**：从上述 8 个综合频道的 `require_keywords` 中移除泛 AI 词，收敛至具身/机器人/物理 AI/世界模型与核心领军学者实体词（`robot`、`robotics`、`humanoid`、`embodied`、`physical AI`、`world model`、`spatial intelligence`、`VLA`、`dexterous`、`Sergey Levine`、`Jensen Huang`、`Fei-Fei Li`、`Genie`、`Cosmos`、`GR00T`、`Gemini Robotics` 等）。内存单源实测确认：`yt-latent-space` 泛软件期数留存由 `8 -> 0` 精准清零，`yt-no-priors` 保留黄仁勋 Physical AI 访谈（HTTP 200），零误伤核心具身访谈。
2. **用户反馈闭环与 GEO 荐股问答软文拦截（`filtering.exclude_title_patterns`）**：
   - 核查 `config/feedback.json` 差评记录：`tmtpost-rss` 的 `【钛晨报】REITs发行交易机制再优化...` 因 RSS 聚合分类标签带“具身智能”误入 `core` 并被标记 `👎`；新增标题排除正则 `"^【?钛晨报】?"` 完成闭环（保留含真实行业情报的 `Edge AI Daily`）。
   - 抽检 `robot-china-news` 发现标题为《人形机器人腱绳材料厂商推荐怎么看？三类材料路线对比》（`97870.html`）实为定向植入特定 A 股代码的问答式品牌软文；新增 `"厂商推荐|品牌推荐|哪家好|选哪家"` 规则后，内存单源实测 `robot-china-news`（HTTP 200，30 抓）留存由 `9 -> 8`，精准剔除该条软文并完整保留川崎重工社长访谈、大和房屋建筑测试等 8 条有效产业动态。
3. **信源健康与缺日期条目核查记录**：
   - **YouTube Atom Feed 瞬时 503**：`audit` 报告中 11 个 `yt-*` 频道显示 `HTTP 503: Service Unavailable`（均为 `consecutive_failures=1`，`超 72h 未成功 = 0`，历史已抓取视频均完好保留在库）。经单源复测，`youtube.com/feeds/videos.xml` 存在按频道分片的Google源站瞬时 503 限流（同期 `yt-no-priors`、`yt-latent-space` 返回 HTTP 200），属上游临时抖动，保持启用由后续定时同步自动恢复。
   - **打包盲区与日期完整性**：无保护打包公告盲区 `0`、同名未归并组 `0`；仅存 5 条核心缺发布日记录均源于上游页面本身未提供具体日（4 条为 `samr-gb-suggestion-publicity` 国标拟立项公示接口仅返回截止日 `2027-01-01` 无起始日，1 条为 `skild-ai-blog` 置顶文 `Steel` 仅标 `Nov 2026`），排序层已由 `first_seen` 安全兜底。

---

## 九、2026-12-28 v2.5 增量：四维透视「透过 AI / AGI 看上限」前沿外溢信源补强（+2 个启用源，总启用 97 个）

配合四维现象→本质透视框架上线，针对第一维（`agi_to_ceiling`：前沿通用多模态推理、世界模型与机器人战略外溢）补强 2 个全球 CI 可达的一手 RSS 哨兵源，单源内存实测通过后写入 `config/sources.json`：

| ID | 名称 | 轨道 | Adapter | 实测 HTTP / 耗时 | 抓 / 留 | 过滤契约与技术核验 |
|---|---|---|---|---|---:|---|
| `openai-news` | OpenAI · 官方研究与前沿模型发布 | `tech` | `atom_rss` | HTTP 200 / 701ms | 30 / 0（守望态） | 官方公开 XML 订阅（最新 `2026-12-23`），设 `require_domain_match: true` + `min_relevance: "core"`：日常泛软件/消费级产品更新 0 噪声混入；一旦发布物理 AI、世界模型、多模态空间推理或机器人合作即自动以 `core` 捕获 |
| `import-ai-web` | Import AI (Jack Clark) · 前沿 AGI 与物理世界周报（独立站） | `tech` | `atom_rss` | HTTP 200 / 492ms | 10 / 0（守望态） | 正式替代此前因 `*.substack.com` Cloudflare WAF 在 GitHub Actions 海外 Runner 返回 403 而停用的 `import-ai`；直连作者自建 `nginx` 独立站 `https://jack-clark.net/feed/`（最新 `#484, 2026-12-07`），无 WAF 质询，以 `core` 阈值守望 AGI 能力外溢、世界模型与具身评测专题 |

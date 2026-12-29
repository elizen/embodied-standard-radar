# 具身智能与标准动态雷达（Embodied AI & Standard Radar）

面向具身智能与人形机器人领域的**实时动态监测、行业判断与出货融资核实系统**。每小时自动抓取信源并写入中心 SQLite 数据库（`standards.db`），按四条清晰的分析主线同步更新到每一个栏目：

1. **AI 与大模型**（`agi_to_ceiling`）：通用多模态大模型与视频世界模型能直接解决哪些问题，在高频物理接触和毫秒级反应上还差在哪。
2. **技术与量产**（`tech_to_industry`）：抗干扰成功率、端侧共享芯片控制延迟与待机功耗、关节/电池/连接器寿命和物料成本如何决定哪种构型能进工厂。
3. **出货与融资**（`market_to_reality`）：区分框架意向单与**已核实实际交付台数**，持续跟踪老客户二次复购、18–24 个月回本周期与**一二级市场资金流向**。
4. **政策与标准**（`standard_to_policy`）：**全库免费开放**全部核心标准、完整起草单位名单、历次进度节点、征求意见截止 `.ics` 日历提醒、2026 九部门 50 子门类分布与多构型产品合规自检。

- **零依赖内核**：后端采集、SQLite 持久化、反馈权重学习、AI 全文归档与 CLI 全部基于 Python 3 标准库，前端为纯静态 HTML/CSS/JS，无构建步骤、无本地后台守护进程、无 macOS 弹窗打扰。
- **全生命周期追踪**：按标准号/计划号归并同一标准项目，持续沉淀 `拟立项 → 征求意见 → 正在审批 → 即将实施 → 现行` 状态迁移时间线，不因单次上游波动覆盖历史记录。
- **自适应 👍/👎 偏好学习**：支持逐条点赞/差评并记录原因，自动学习信源健康/相关度权重与负向关键词模式（内置核心领域词保护，避免误伤），本地支持实时写盘重算，静态站支持 `localStorage` + `feedback.json` 导出/GitHub 同步闭环。
- **深度周/月报与本地原文库**：均衡筛选五大赛道核心必读与防遗漏盲区，按 `Jina Reader → defuddle.md → 纯标准库直抓 HTML/SAMR/arXiv` 级联归档全文至本地 `library/`，原创精编 `REPORT.md` 自动同步至看板「周/月报」频道，第三方全文与 PDF 严格保留在本地不推公开库。
- **分层自动值守**：本地每小时静默同步一次（零弹窗、写入 `~/.local/share/standard-tracker/standards.db`）；云端 GitHub Actions 每日北京时间 `08:15` 自动巡检 64 个信源并推送 `gh-pages` 由 **Cloudflare Pages** 发布至 [https://robotics.elizen.me/](https://robotics.elizen.me/)；每周日自动触发周报（月末周日同步出月报）精编与本地 Jina 原文归档。

---

## 监测五大赛道（64 个启用信源）

| 赛道 | 标识 | 启用信源 | 覆盖方向 |
| :--- | :--- | :---: | :--- |
| **标委会** | `committee` | 9 | 工信部 AI / 人形机器人标委会（MIIT TC1/TC8）、全国信标委（SAC/TC28）、全国机器人标委会（SAC/TC591）、全国网安标委（SAC/TC260）、ITU-T FG-EAI 批准交付件、IEEE RAS 等 |
| **标准追踪** | `standard` | 12 | SAMR 国家标准计划/现行/GB/Z 登记/行业标准/地方标准、SAC 与 TC28/TC260 征求意见、ISO/TC 299 & SC 42、IEEE SA 全生命周期进展与附件线索 |
| **政策法规** | `policy` | 9 | 市场监管总局、工信部科技司/装备一司、国务院、国家数据局（NDA）、北京/上海政策源、NIST、欧盟数字战略 / EU AI Office |
| **产业与资本** | `industry` | 17 | A3、IFR、7 家头部本体企业一手官网（Figure AI、1X、Agility Robotics、宇树科技、智元机器人、北京人形、银河通用）及 TechCrunch Robotics/Venture、Crunchbase、量子位、钛媒体、中国机器人网、Robotics & Automation News、SemiAnalysis；自动标注 `融资`/`并购`/`IPO`/`量产`/`商业化`/`供应链`/`新品发布` 7 类标签并启用反水文过滤 |
| **前沿技术** | `tech` | 17 | arXiv cs.RO、Hugging Face Daily Papers、5 大核心开源框架 Release、Weekly Robotics、Interconnects、MIT Technology Review、ROS Discourse、Robohub、DeepMind/NVIDIA/HF/BAIR/IEEE Spectrum |

> 全部 64 个启用信源实测记录、3 个停用源说明及淘汰清单见 [`docs/SOURCE_AUDIT.md`](docs/SOURCE_AUDIT.md) 与 [`config/sources.json`](config/sources.json)。

---

## 目录结构

```text
.
├── config/
│   ├── sources.json             # 经过实测验证的五赛道 64 个启用信源、产业标签与反水文规则
│   ├── feedback.json            # （可选）用户 👍/👎 反馈原始记录（本地实时写入或由静态站导入）
│   └── feedback_profile.json    # （可选）由反馈记录派生的信源/标签/负向模式权重配置
├── library/                     # 周报/月报精编库与本地 AI 全文归档库
│   ├── weekly/<YYYY-Www>/       # REPORT.md + manifest.json（跟踪）; sources/（仅本地，.gitignore 忽略）
│   └── monthly/<YYYY-MM>/       # REPORT.md + manifest.json（跟踪）; sources/（仅本地，.gitignore 忽略）
├── src/radar/                   # Python 3 标准库核心模块
│   ├── adapters.py              # 多协议采集适配器（HTML/JSON API/RSS/SAMR/__NEXT_DATA__）
│   ├── pipeline.py              # 五赛道过滤、资本子标签标注、反水文规则与按域名限流并发抓取
│   ├── storage.py               # SQLite 规范化存储、每小时增量统计（hourly_pulse）与免费周报邮箱订阅表
│   ├── framework.py             # 行业判断（AI与大模型/技术与量产/出货与融资台账/政策与标准）及分栏目增量汇总引擎
│   ├── taxonomy.py              # 政策与标准支柱子工具：2026九部门50子门类矩阵、多构型合规自检与Pro密钥哈希
│   ├── mcp_server.py            # 纯标准库 stdio MCP Server（10项工具 + 4项资源，兼容换行与Content-Length帧）
│   ├── feedback.py              # 👍/👎 反馈持久化、负向模式提炼与自适应降权引擎
│   ├── archiver.py              # Jina Reader → defuddle.md → 直抓 HTML/SAMR/arXiv 全文归档器
│   ├── digest.py                # 五赛道均衡选篇、防遗漏盲区识别与周/月报清单生成
│   ├── exporter.py              # 原子化导出 site/data/*.json、脱敏 dist-public/ 及 llms.txt / feed.xml / openapi.json
│   └── cli.py                   # 终端 CLI 与本地 HTTP 服务（/api/v1/*, /api/billing/*, /llms.txt, /feed.xml）
├── tracker.py                   # 统一命令行入口
├── site/                        # 纯静态 Web 看板（可直接托管至 GitHub/Cloudflare Pages）
│   ├── index.html
│   ├── assets/                  # app.css / app.js（8 视图看板 + 反馈抽屉 + XSS 安全 Markdown 阅读器）
│   └── data/                    # meta / radar / sources / changes / feedback_profile / digests (.json)
├── tests/                       # Python 后端测试 + Node.js 前端与契约测试
├── docs/
│   ├── SOURCE_AUDIT.md          # 信源实测与审计记录（v2.0）
│   ├── DEPLOYMENT.md            # GitHub Actions 监控、Pages、反馈同步与 Cloudflare 部署指南
│   └── CODEX_MIGRATION.md       # 原 Codex 归档迁移路径说明
└── .github/workflows/
    └── monitor.yml              # 每日 4 次云端巡检、状态缓存、异常 Issue 自动告警/关闭与 Pages 发布
```

---

## 本地快速使用

环境要求：**Python 3.10+**（推荐 3.12，无需 `pip install`）。

默认本地 SQLite 数据库位于 **`~/.local/share/standard-tracker/standards.db`**（独立于 OneDrive 同步目录之外，避免同步锁冲突）。可通过 `--db <path>` 或环境变量 `STANDARD_TRACKER_DB` 自定义。

```bash
# 1. 抓取最新五赛道 64 个信源并刷新全部 6 份 site/data/*.json
python3 tracker.py update --max-workers 6

# 可选：仅刷新单个信源 / 补抓国标详情页与附件 / 严格模式（任一信源失败返回非零）
python3 tracker.py update --source <source_id>
python3 tracker.py update --enrich-details
python3 tracker.py update --strict

# 2. 查看各信源健康状态、HTTP 状态码、耗时与连续失败次数
python3 tracker.py status

# 3. 终端浏览监测列表（支持按五赛道、相关度、状态与条数筛选）
python3 tracker.py list
python3 tracker.py list --track industry --limit 20
python3 tracker.py list --track standard --relevance core --limit 30

# 4. 查看最近一次巡检的新增动态与状态变更
python3 tracker.py new --limit 20

# 5. 全文检索（匹配标题、标准号、计划号、归口单位、摘要与标签）
python3 tracker.py search 人形机器人

# 6. 仅从本地数据库、反馈与研报库重新导出 site/data/*.json（不触发网络抓取）
python3 tracker.py export

# 7. 启动本地 Web 看板（支持一键刷新与实时 👍/👎 反馈落盘，Ctrl+C 优雅退出）
python3 tracker.py serve --port 8765
```

打开浏览器访问 `http://127.0.0.1:8765` 即可使用完整交互看板（包含 `全部动态`、`标委会`、`标准追踪`、`政策法规`、`产业与资本`、`前沿技术`、`周/月报`、`信源监控` 共 8 个视图）。

---

## 👍/👎 偏好反馈与自适应权重

系统支持基于用户真实反馈自动对低质信源与噪声关键词模式降权（同时永久保护核心领域词如 `人形机器人`、`具身智能`、`强制性国家标准` 等不被降权）：

```bash
# 查看当前反馈统计、降权信源与提炼的负向关键词模式
python3 tracker.py feedback summary

# 终端直接标记关注（👍）或不相关/降权（👎，可选原因：偏花边水文 / 非关注领域 / 不相关 等）
python3 tracker.py feedback vote <project_key> --up
python3 tracker.py feedback vote <project_key> --down --reason "偏花边水文"

# 合并从线上静态看板导出的 feedback.json 并自动重新导出 site/data/*.json
python3 tracker.py feedback import ~/Downloads/feedback.json

# 清除某条项目的反馈记录
python3 tracker.py feedback clear <project_key>
```

**Web 看板双模式反馈闭环**：
- **本地实时模式**（`python3 tracker.py serve`）：页面仅在 `localhost` / `127.0.0.1` 下探测 `./api/health` 与 `./api/feedback`，每次点击 `👍`/`👎` 或差评原因标签即时通过 `POST /api/feedback` 写入 `config/feedback.json` 并重新导出 `site/data/*.json`。
- **静态托管模式**（GitHub Pages / Cloudflare Pages）：零 404 接口探测；浏览器将服务端导出的 `feedback_profile.json` 与本地 `localStorage` 合并实现即时降权，并可在顶部「偏好规则」抽屉一键 **导出 `feedback.json`**（本地 `feedback import` 合并后提交）或 **一键提交 GitHub 偏好同步**。

---

## 周报/月报与本地 AI 全文归档库

支持从五大赛道中均衡筛选核心必读（`core_must_read`）与防遗漏高信号盲区（`under_the_radar`），并将原文全文归档为干净 Markdown 供深度阅读与精编研报：

```bash
# 构建本周周报清单并拉取原文全文归档至 library/weekly/<YYYY-Www>/sources/
python3 tracker.py digest build --period weekly --archive

# 构建本月月报清单并拉取原文全文归档至 library/monthly/<YYYY-MM>/sources/
python3 tracker.py digest build --period monthly --archive

# 可选：指定期号 / 限制篇数 / 强制重抓原文 / 强制覆盖基线 REPORT.md（默认保护已精编的 REPORT.md）
python3 tracker.py digest build --period weekly --key 2026-W52 --limit 12 --archive
python3 tracker.py digest build --period monthly --key 2026-12 --archive --force

# 列出 library/ 下所有已生成的周报与月报
python3 tracker.py digest list
```

**归档策略与版权/隐私边界**：
- **三级全文抓取级联**：`Jina Reader (https://r.jina.ai/{url})` → `defuddle.md` → 纯标准库直抓 HTML 转 Markdown，并对 `std.samr.gov.cn` 详情页（`_initDetailedData` 起草单位/起草人/PDF 线索）与 `arxiv.org` 论文页做专项增强。
- **严格隔离本地全文与公开仓库**：`.gitignore` 明确忽略 `library/*/*/sources/`、`/library/**/sources/` 与 `*.pdf`，确保第三方原文全文和 PDF 附件仅保存在本地 OneDrive；仅将原创精编 `library/*/*/REPORT.md` 与结构化索引 `library/*/*/manifest.json` 纳入版本控制，并自动导出至 `site/data/digests.json` 供看板「周/月报」频道渲染阅读。

---

## 行业判断、出货与融资台账、MCP Server 与合规自检 CLI

内置**四线行业判断与 SQLite 实时关联引擎**（`framework.py`）、整机出货与投融资核实台账、零依赖 `stdio` MCP Server，以及`政策与标准`栏目下的 50 子门类与产品合规自检工具：

```bash
# 1. 终端查看行业判断、细分方向评估（开始落地/卡在工程关/路线在变/宣传过热）与出货融资核实台账
python3 tracker.py framework
python3 tracker.py framework --section matrix --diagnosis inflection
python3 tracker.py framework --section shipments --query 宇树
python3 tracker.py framework --section funding --format json

# 2. 启动本地 stdio MCP Server（兼容 Claude Desktop / Cursor / Antigravity，零第三方依赖）
python3 tracker.py mcp --data-dir site/data

# 3. 政策与标准工具：生成多构型产品准入合规对标底稿（5 类构型 × 3 大市场 × 5 类子系统）
python3 tracker.py compliance --morphology biped_humanoid --market cn
python3 tracker.py compliance --morphology wheeled_dual_arm --market eu --subsystems safety_electrical,model_ota --format json

# 4. 离线签发深度研报订阅码或计算 SHA-256 哈希（明文永不落库，KV 仅存 SHA-256）
python3 tracker.py pro-key issue --label "深度研报订阅" --expires 2027-12-31
python3 tracker.py pro-key hash rbt_live_0123456789abcdef0123456789abcdef
```

**Claude Desktop / Cursor MCP 配置示例**：

```json
{
  "mcpServers": {
    "embodied-standard-radar": {
      "command": "python3",
      "args": ["/Users/elizen/具身X/tracker.py", "mcp", "--data-dir", "/Users/elizen/具身X/site/data"]
    }
  }
}
```

- **10 项内置 MCP 工具**：`radar_framework_diagnose`、`radar_market_ledger`、`radar_search`、`radar_theses`、`radar_latest_digest`、`radar_deadlines`、`radar_standard_detail`、`radar_compliance_check`、`radar_taxonomy_matrix`、`radar_coalition_org`。
- **4 项内置 MCP 资源**：`radar://framework/4d-essence`、`radar://llms/overview`、`radar://theses/all`、`radar://taxonomy/2026-guidelines`。
- **开放数据文件与接口**（线上与本地 `tracker.py serve` 同构提供，严格排除后厨 `sources.json`/`feedback*.json` 与付费研报完整正文）：
  - `/data/framework.json`、`/api/v1/framework` 与 `/api/v1/market`（四个判断维度、细分方向评估、整机核实交付台账、投融资流向与大模型进展接口）
  - `/data/standards.json` 与 `/api/v1/standards`（免费开放全部核心标准、完整起草单位名单、历次状态变更节点与参与单位排行）
  - `/llms.txt` 与 `/llms-full.txt`（符合 llmstxt.org 规范的公开知识库，不含后厨采集源配置与加锁研报完整正文）
  - `/feed.xml` 与 `POST /api/leads/subscribe`（Atom 1.0 订阅流与免费每周重点汇总邮箱登记）
  - `/openapi.json`（OpenAPI 3.1.0 接口定义，覆盖 `/api/v1/pulse`、`/api/v1/framework`、`/api/v1/market`、`/api/v1/standards`、`/api/v1/theses`、`/api/v1/deadlines`、`/api/v1/taxonomy`、`/api/v1/compliance`、`/api/leads/subscribe`、`/api/v1/pro/digests`）

---

## 运行测试

```bash
# 后端单元测试（pytest 或 Python 标准库 unittest）
pytest -v
# 或
python3 -m unittest discover -s tests -p "test_*.py" -v

# 前端交互、Markdown XSS 安全与线上快照契约测试（Node.js 内置 test runner）
node --test tests/test_ui.mjs
```

---

## 云端自动监控与部署

- **定时巡检**：`.github/workflows/monitor.yml` 每日北京时间 `08:15 / 14:15 / 20:15 / 02:15` 自动运行 `tracker.py update --db .state/standards.db --output-dir site/data --max-workers 6`，也可在 GitHub Actions 页面随时手动触发。
- **状态持久化**：通过 GitHub Actions Cache 自动续接 `.state/standards.db`，跨运行保留首次发现时间、生命周期事件与连续失败计数。
- **异常告警与自愈**：任一启用信源异常或连续失败 ≥ 3 次时，自动打开/更新带有 `source-health-alert` 标签的 GitHub Issue；全部启用信源恢复正常后自动留言并关闭 Issue。
- **静态发布**：校验全部 6 份 `site/data/*.json` 后自动部署 `site/` 至 GitHub Pages；详细架构、反馈同步闭环与 Cloudflare Pages 镜像方案请参见 [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md)。

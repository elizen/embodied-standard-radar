# 具身智能与标准动态雷达（Embodied AI & Standard Radar）

面向人形机器人与具身智能领域的**标委会 · 标准 · 政策 · 前沿技术**全景监测系统。

- **零依赖内核**：后端采集、SQLite 持久化与 CLI 全部基于 Python 3 标准库，前端为纯静态 HTML/CSS/JS，无构建步骤、无本地后台守护进程、无 macOS 弹窗打扰。
- **全生命周期追踪**：按标准号/计划号归并同一标准项目，持续沉淀 `拟立项 → 征求意见 → 正在审批 → 即将实施 → 现行` 状态迁移时间线，不因单次上游波动覆盖历史记录。
- **云端自动值守**：通过 GitHub Actions 每日 4 次定时巡检、自动维护信源健康告警 Issue，并自动发布静态看板至 GitHub Pages（亦可一键镜像 Cloudflare Pages）。

---

## 监测四大赛道

| 赛道 | 标识 | 覆盖方向 |
| :--- | :--- | :--- |
| **标委会** | `committee` | 工信部 AI / 人形机器人标委会、全国信标委、全国机器人标委会及国际标委会动态 |
| **标准追踪** | `standard` | 国家标准计划/现行/即将实施、行业标准公示、国际标准全生命周期进展与附件线索 |
| **政策法规** | `policy` | 市场监管总局标准技术管理司、工信部及具身智能重点政策源 |
| **前沿技术** | `tech` | arXiv 人形机器人/具身智能/VLA/灵巧手论文与核心开源框架发布动态 |

> 所有已验证信源清单、适配方式及被淘汰信源记录见 [`docs/SOURCE_AUDIT.md`](docs/SOURCE_AUDIT.md) 与 [`config/sources.json`](config/sources.json)。

---

## 目录结构

```text
.
├── config/
│   └── sources.json             # 经过实测验证的四赛道信源与过滤规则配置
├── src/radar/                   # Python 3 标准库采集、存储、归并、导出与 CLI 模块
├── tracker.py                   # 统一命令行入口
├── site/                        # 纯静态 Web 看板（可直接托管至 GitHub/Cloudflare Pages）
│   ├── index.html
│   ├── assets/                  # app.css / app.js
│   └── data/                    # meta.json / radar.json / sources.json / changes.json
├── tests/                       # Python 后端单元测试 + Node.js 前端逻辑测试
├── docs/
│   ├── SOURCE_AUDIT.md          # 信源实测与审计记录
│   ├── DEPLOYMENT.md            # GitHub Actions 监控、Pages 与 Cloudflare 部署指南
│   └── CODEX_MIGRATION.md       # 原 Codex 归档迁移路径说明
└── .github/workflows/
    └── monitor.yml              # 每日 4 次云端巡检、状态缓存、异常 Issue 告警与自动发布
```

---

## 本地快速使用

环境要求：**Python 3.10+**（推荐 3.12，无需 `pip install`）。

默认本地 SQLite 数据库位于 **`~/.local/share/standard-tracker/standards.db`**（独立于 OneDrive 同步目录之外，避免同步锁冲突）。可通过 `--db <path>` 或环境变量 `STANDARD_TRACKER_DB` 自定义。

```bash
# 1. 抓取最新四赛道动态并刷新 site/data/*.json
python3 tracker.py update

# 可选：仅刷新单个信源 / 补抓国标详情页与附件 / 严格模式（任一信源失败返回非零）
python3 tracker.py update --source <source_id>
python3 tracker.py update --enrich-details
python3 tracker.py update --strict

# 2. 查看各信源健康状态、HTTP 状态码、耗时与连续失败次数
python3 tracker.py status

# 3. 终端浏览监测列表（支持按赛道、相关度、状态与条数筛选）
python3 tracker.py list
python3 tracker.py list --track standard --relevance core --limit 30

# 4. 查看最近一次巡检的新增动态与状态变更
python3 tracker.py new --limit 20

# 5. 全文检索（匹配标题、标准号、计划号、归口单位、摘要与标签）
python3 tracker.py search 人形机器人

# 6. 仅从本地数据库重新导出 site/data/*.json（不触发网络抓取）
python3 tracker.py export

# 7. 启动本地 Web 看板（支持页面内一键刷新，Ctrl+C 优雅退出）
python3 tracker.py serve --port 8765
```

打开浏览器访问 `http://127.0.0.1:8765` 即可使用完整交互看板。

---

## 运行测试

```bash
# 后端单元测试（Python 标准库 unittest）
python3 -m unittest discover -s tests -p "test_*.py" -v

# 前端纯逻辑单元测试（Node.js 内置 test runner）
node --test tests/test_ui.mjs
```

---

## 云端自动监控与部署

- **定时巡检**：`.github/workflows/monitor.yml` 每日北京时间 `08:15 / 14:15 / 20:15 / 02:15` 自动运行，也可在 GitHub Actions 页面随时手动触发。
- **状态持久化**：通过 GitHub Actions Cache 自动续接 `.state/standards.db`，跨运行保留首次发现时间、生命周期事件与连续失败计数。
- **异常告警**：任一信源异常或连续失败 ≥ 3 次时，自动打开/更新带有 `source-health-alert` 标签的 GitHub Issue；全部信源恢复后自动关闭。
- **静态发布**：自动部署 `site/` 至 GitHub Pages；若需镜像至 Cloudflare Pages，请参见 [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md)。

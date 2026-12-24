# 云端自动监控与部署指南

本项目采用 **纯 Python 3 标准库 + 纯静态前端** 架构，零第三方依赖、零本地后台弹窗与守护进程。通过 GitHub Actions 实现覆盖 **五大赛道、65 个启用信源** 的全自动定时巡检、SQLite 历史状态持久化、异常自动建 Issue 告警/自愈关闭与 GitHub Pages 自动发布，同时支持本地/云端双向偏好反馈同步、周/月报精编发布及一键镜像至 Cloudflare Pages。

---

## 一、GitHub Actions 长期自动巡检架构

工作流文件位于 [`.github/workflows/monitor.yml`](../.github/workflows/monitor.yml)，核心机制如下：

| 维度 | 配置与行为 |
| :--- | :--- |
| **运行环境** | `ubuntu-latest` + Python `3.12`（仅使用标准库，无 `pip install` 故障点） |
| **定时频率** | `cron: '15 0,6,12,18 * * *'`（UTC 每日 4 次，对应北京时间 **08:15 / 14:15 / 20:15 / 02:15**） |
| **采集参数** | `python3 tracker.py update --db .state/standards.db --output-dir site/data --max-workers 6`（内置按域名并发限流：`std.samr.gov.cn` 上限 2，其余上限 3，防止 65 源并发触发瞬时 502） |
| **其他触发** | 支持在 GitHub Actions 页面点击 **Run workflow** 手动触发（可选勾选 `enrich_details` 补抓国标详情页），以及 `push` 到 `main` 时自动触发 |
| **并发保护** | `concurrency: group: pages-and-monitor` 且 `cancel-in-progress: false`，防止两次巡检并发覆盖 SQLite 状态或打断 Pages 发布 |
| **状态持久化** | 运行前通过 `actions/cache/restore@v4` 按前缀 `standards-db-` 恢复上次的 `.state/standards.db`；运行后执行 SQLite `PRAGMA wal_checkpoint(TRUNCATE)`，再由 `actions/cache/save@v4` 以 `standards-db-<run_id>-<attempt>` 写回缓存，跨批次持续保留 `first_seen`、生命周期 `events`、状态变更与 `consecutive_failures` |
| **状态备份** | 每次巡检额外上传 `standards-db-backup` Artifact（保留 14 天），便于随时下载排查或恢复 |
| **巡检摘要** | 每次运行自动向 `$GITHUB_STEP_SUMMARY` 写入 Markdown 报表，涵盖五大赛道（`committee` / `standard` / `policy` / `industry` / `tech`）分布表、周/月研报期数（`digests_count`）、偏好反馈摘要（`feedback_summary`）、65 信源健康明细、状态变更与最新动态 |
| **页面发布门禁** | 仅当采集步骤成功且 `site/index.html` 与全部 6 份数据文件 `site/data/{meta,radar,sources,changes,feedback_profile,digests}.json` 均非空时，才上传 `site/` 并触发 `deploy` Job；若全部信源异常，线上页面保持上一次健康快照不被覆盖 |

### 自动化异常告警与自愈关闭（GitHub Issue）

不依赖任何 macOS 本地弹窗或常驻脚本。每次巡检结束后自动评估所有**启用信源（`enabled: true`）**的健康度：

- **触发告警**：当存在任意启用信源 `status == error`、任意启用信源 `consecutive_failures >= 3`、或采集脚本异常中止时，工作流自动创建（或原地更新）**唯一一条**带 `source-health-alert` 标签的 GitHub Issue，列出异常信源的 HTTP 状态码、连续失败次数、最近成功时间与诊断日志链接。
- **自动恢复关闭**：当上游恢复正常，或在 `config/sources.json` 中停用海外不可达故障源（如将 `guangdong-gdii-policy` 设为 `enabled: false` 并由全球可达信源替代）后，下一次绿灯巡检确认全部启用信源健康时，工作流自动在该 Issue 下留言记录恢复时间与健康比例，并将 Issue 标记为 `completed` 自动关闭。
- **通知接收**：在 GitHub 仓库右上角点击 **Watch → Participating and @mentions**（或 **All Activity**），即可通过 GitHub 邮件/移动端收到告警与恢复通知。

---

## 二、版权、隐私边界与内容发布机制

为兼顾**公开 GitHub Pages 展示**与**本地 OneDrive 深度资料留存**，仓库通过 [`.gitignore`](../.gitignore) 划定清晰边界：

| 类别 | 路径 | 是否入库 / 推送 GitHub | 说明 |
| :--- | :--- | :---: | :--- |
| **核心代码与配置** | `src/`、`config/sources.json`、`site/`、`tests/` | ✅ 跟踪 | 零依赖后端、65 源配置、纯静态前端及测试 |
| **6 份静态数据快照** | `site/data/{meta,radar,sources,changes,feedback_profile,digests}.json` | ✅ 跟踪 | 初始快照入库；云端每次巡检重新生成并部署至 Pages |
| **偏好反馈配置** | `config/feedback.json`、`config/feedback_profile.json` | ✅ 跟踪（按需提交） | 持久化 `👍`/`👎` 规则，供 CI 巡检时持续应用自适应降权 |
| **周/月报精编成果** | `library/*/*/REPORT.md`、`library/*/*/manifest.json` | ✅ 跟踪 | 原创精编分析报告与结构化索引；CI 自动读取并导出至 `site/data/digests.json` |
| **第三方原文全文与 PDF** | `library/*/*/sources/`、`/library/**/sources/`、`*.pdf` | 🚫 严格忽略 | Jina Reader / defuddle / HTML 抓取的第三方原文与下载 PDF 仅留存本地 OneDrive，避免版权风险 |
| **本地状态与个人交接** | `.state/`、`/data/`、`*.db*`、`/docs/codex-handoff/`、`/codex-archive/` | 🚫 严格忽略 | SQLite 运行库与个人归档永不上传公开仓库 |

### 1. 静态站与本地的 👍/👎 偏好同步闭环

- **本地模式（`python3 tracker.py serve`）**：前端仅在 `localhost` / `127.0.0.1` 探测 `./api/health` 与 `./api/feedback`（公网 GitHub Pages 零 404 请求）。每次点击 `👍`/`👎` 即时持久化至 `config/feedback.json` 并刷新 `site/data/*.json`。
- **线上静态模式（GitHub Pages / Cloudflare Pages）**：
  1. 在看板直接点击 `👍`/`👎` 与差评原因，浏览器自动将投票存入 `localStorage` 并与 `feedback_profile.json` 合并，即时生效客户端降权。
  2. 点击页眉 **「偏好规则」** 抽屉：
     - 点击 **「导出 `feedback.json`」** 下载标准格式文件，本地运行：
       ```bash
       python3 tracker.py feedback import ~/Downloads/feedback.json
       git add config/feedback.json site/data/feedback_profile.json site/data/radar.json site/data/meta.json
       git commit -m "chore: sync feedback weights" && git push
       ```
       推送后，云端 GitHub Actions 将在后续每次定时巡检中自动沿用该偏好规则。
     - 也可点击 **「一键提交 GitHub 偏好同步」** 生成预填 Issue，或点击 **「复制 JSON」** 快速存档。

### 2. 周报/月报构建与发布流程

1. 本地生成选篇清单并抓取原文全文至本地 `sources/`（依赖 Jina Reader → defuddle.md → 纯标准库 HTML/SAMR/arXiv 级联）：
   ```bash
   python3 tracker.py digest build --period weekly --archive
   # 或月报
   python3 tracker.py digest build --period monthly --archive
   ```
2. 基于本地 `library/<period>/<key>/sources/` 全文精编 `library/<period>/<key>/REPORT.md`（再次运行 `digest build` 默认不会覆盖已编辑的 `REPORT.md`，除非显式传入 `--force-report`）。
3. 执行 `python3 tracker.py export` 刷新 `site/data/digests.json` 与 `site/data/meta.json`，核对 `git status` 确认无 `sources/` 文件进入暂存区后提交并推送 `main`，GitHub Actions 即自动发布到线上「周/月报」频道。

---

## 三、首次启用 GitHub Pages

1. 将本地仓库推送至 GitHub（建议使用公开仓库以免费启用 GitHub Pages；若账号为 GitHub Pro/Team 也可使用私有仓库）。
2. 打开仓库 **Settings → Pages**：
   - **Build and deployment → Source** 选择 **GitHub Actions**。
3. 打开仓库 **Settings → Actions → General → Workflow permissions**：
   - 确认工作流拥有读写权限（工作流文件本身已显式声明 `contents: read`、`pages: write`、`id-token: write`、`issues: write`）。
4. 进入 **Actions → Monitor Standards & Deploy Pages → Run workflow** 手动触发首次巡检（或推送至 `main` 自动触发）。
5. 等待 `monitor` 与 `deploy` 两个 Job 变为绿色后，即可通过 `https://<username>.github.io/<repo>/` 访问线上看板。

---

## 四、一键镜像到 Cloudflare Pages（可选）

前端 `site/` 目录为纯静态资源且全部使用相对路径（`./assets/...`、`./data/...`），无需任何构建框架，可随时对接 Cloudflare Pages 以获得国内更快的 CDN 访问速度。

### 方式 A：零配置连接 GitHub（最快 1 分钟接入）

1. 登录 [Cloudflare Dashboard](https://dash.cloudflare.com/) → **Workers & Pages → Create → Pages → Connect to Git**。
2. 选择本项目的 GitHub 仓库与 `main` 分支。
3. 填写构建配置：
   - **Framework preset**：`None`
   - **Build command**：留空（直接发布仓库内最新 `site/data/*.json` 快照）；或填入 `python3 tracker.py update --output-dir site/data --max-workers 6` 让每次构建拉取最新动态
   - **Build output directory**：`site`
4. 点击 **Save and Deploy** 即可生成 `*.pages.dev` 域名，并可绑定自定义域名。

> **说明**：Cloudflare Pages 每次独立构建默认不保留上一次的 SQLite 数据库文件，因此「方式 A」若开启 Build command，能获取最新列表，但无法像 GitHub Actions 一样跨批次累积历史状态迁移与连续失败计数。如需与 GitHub Pages 共享完全一致的历史状态，推荐「方式 B」。

### 方式 B：从 GitHub Actions 同步部署同一份产物（含完整历史状态）

如需让 Cloudflare Pages 也享受每日 4 次定时更新与完整 SQLite 历史时间线：

1. 在 Cloudflare 创建具备 `Cloudflare Pages: Edit` 权限的 API Token，并记录 **Account ID** 与 Pages 项目名。
2. 在 GitHub 仓库 **Settings → Secrets and variables → Actions** 中添加：
   - `CLOUDFLARE_API_TOKEN`
   - `CLOUDFLARE_ACCOUNT_ID`
3. 在 `.github/workflows/monitor.yml` 的 `deploy` Job 中追加一步 `cloudflare/wrangler-action@v3`（`command: pages deploy site --project-name=<your-project>`），即可在每次 GitHub Pages 更新时同步推送同一份 `site/` 到 Cloudflare Pages。

---

## 五、日常维护与故障排查

| 场景 | 操作方式 |
| :--- | :--- |
| **手动立即巡检** | GitHub 仓库 → **Actions** → **Monitor Standards & Deploy Pages** → **Run workflow** |
| **查看某次巡检详情** | 点开对应 Action Run，直接阅读页面下方的 **Summary** 报表（含五大赛道表与 65 源健康表） |
| **单源本地复现** | `python3 tracker.py update --source <source_id>` 后执行 `python3 tracker.py status` |
| **调整信源配置** | 编辑 `config/sources.json`，本地跑通 `pytest -v`、`node --test tests/test_ui.mjs` 与 `update` 后推送 `main`，自动生效 |
| **导入/检查偏好反馈** | `python3 tracker.py feedback summary` 查看规则；`python3 tracker.py feedback import <file.json>` 合并静态站导出记录 |
| **生成周报/月报** | `python3 tracker.py digest build --period weekly\|monthly --archive`；查看已有期数执行 `python3 tracker.py digest list` |
| **核对无隐私/全文泄漏** | 提交前运行 `git status --untracked-files=all -s` 与 `git check-ignore -v library/weekly/*/sources/*` 确认第三方原文已忽略 |
| **下载云端 SQLite 备份** | 在任意成功运行的 Action Run 底部下载 `standards-db-backup` Artifact |

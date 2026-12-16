# 云端自动监控与部署指南

本项目采用 **纯 Python 3 标准库 + 纯静态前端** 架构，零第三方依赖、零本地后台弹窗与守护进程。通过 GitHub Actions 实现全自动定时巡检、SQLite 历史状态持久化、异常自动建 Issue 告警与 GitHub Pages 自动发布，同时支持一键镜像至 Cloudflare Pages。

---

## 一、GitHub Actions 长期自动巡检架构

工作流文件位于 [`.github/workflows/monitor.yml`](../.github/workflows/monitor.yml)，核心机制如下：

| 维度 | 配置与行为 |
| :--- | :--- |
| **运行环境** | `ubuntu-latest` + Python `3.12`（仅使用标准库，无 `pip install` 故障点） |
| **定时频率** | `cron: '15 0,6,12,18 * * *'`（UTC 每日 4 次，对应北京时间 **08:15 / 14:15 / 20:15 / 02:15**） |
| **其他触发** | 支持在 GitHub Actions 页面点击 **Run workflow** 手动触发（可选勾选 `enrich_details` 补抓国标详情页），以及 `push` 到 `main` 时自动触发 |
| **并发保护** | `concurrency: group: pages-and-monitor` 且 `cancel-in-progress: false`，防止两次巡检并发覆盖 SQLite 状态或打断 Pages 发布 |
| **状态持久化** | 运行前通过 `actions/cache/restore@v4` 按前缀 `standards-db-` 恢复上次的 `.state/standards.db`；运行后执行 SQLite `PRAGMA wal_checkpoint(TRUNCATE)`，再由 `actions/cache/save@v4` 以 `standards-db-<run_id>-<attempt>` 写回缓存，跨批次持续保留 `first_seen`、生命周期 `events`、状态变更与 `consecutive_failures` |
| **状态备份** | 每次巡检额外上传 `standards-db-backup` Artifact（保留 14 天），便于随时下载排查或恢复 |
| **巡检摘要** | 每次运行自动向 `$GITHUB_STEP_SUMMARY` 写入 Markdown 报表，展示各赛道总量、全部信源健康表、状态变更与最新动态 |
| **页面发布门禁** | 仅当采集步骤成功且 `site/data/{meta,radar,sources,changes}.json` 校验存在时，才上传 `site/` 并触发 `deploy` Job；若全部信源异常，线上页面保持上一次健康快照不被覆盖 |

### 自动化异常告警（GitHub Issue）

不依赖任何 macOS 本地弹窗或常驻脚本。每次巡检结束后自动评估信源健康度：

- **触发告警**：当存在任意 `status == error` 的信源、任意信源 `consecutive_failures >= 3`、或采集脚本异常中止时，工作流自动创建（或原地更新）**唯一一条**带 `source-health-alert` 标签的 GitHub Issue，列出异常信源的 HTTP 状态码、连续失败次数、最近成功时间与诊断日志链接。
- **自动恢复关闭**：当后续巡检确认全部信源恢复健康后，工作流自动在该 Issue 下留言记录恢复时间并关闭 Issue。
- **通知接收**：在 GitHub 仓库右上角点击 **Watch → Participating and @mentions**（或 **All Activity**），即可通过 GitHub 邮件/移动端收到告警与恢复通知。

---

## 二、首次启用 GitHub Pages

1. 将本地仓库推送至 GitHub（建议使用公开仓库以免费启用 GitHub Pages；若账号为 GitHub Pro/Team 也可使用私有仓库）。
2. 打开仓库 **Settings → Pages**：
   - **Build and deployment → Source** 选择 **GitHub Actions**。
3. 打开仓库 **Settings → Actions → General → Workflow permissions**：
   - 确认工作流拥有读写权限（工作流文件本身已显式声明 `contents: read`、`pages: write`、`id-token: write`、`issues: write`）。
4. 进入 **Actions → Monitor Standards & Deploy Pages → Run workflow** 手动触发首次巡检。
5. 等待 `monitor` 与 `deploy` 两个 Job 变为绿色后，即可通过 `https://<username>.github.io/<repo>/` 访问线上看板。

---

## 三、一键镜像到 Cloudflare Pages（可选）

前端 `site/` 目录为纯静态资源且全部使用相对路径（`./assets/...`、`./data/...`），无需任何构建框架，可随时对接 Cloudflare Pages 以获得国内更快的 CDN 访问速度。

### 方式 A：零配置连接 GitHub（最快 1 分钟接入）

1. 登录 [Cloudflare Dashboard](https://dash.cloudflare.com/) → **Workers & Pages → Create → Pages → Connect to Git**。
2. 选择本项目的 GitHub 仓库与 `main` 分支。
3. 填写构建配置：
   - **Framework preset**：`None`
   - **Build command**：留空（直接发布仓库内初始 `site/data/*.json` 快照）；或填入 `python3 tracker.py update --output-dir site/data` 让每次构建拉取最新动态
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

## 四、日常维护与故障排查

| 场景 | 操作方式 |
| :--- | :--- |
| **手动立即巡检** | GitHub 仓库 → **Actions** → **Monitor Standards & Deploy Pages** → **Run workflow** |
| **查看某次巡检详情** | 点开对应 Action Run，直接阅读页面下方的 **Summary** 报表 |
| **单源本地复现** | `python3 tracker.py update --source <source_id>` 后执行 `python3 tracker.py status` |
| **调整信源配置** | 编辑 `config/sources.json`，本地跑通测试与 `update` 后推送 `main`，自动生效 |
| **下载云端 SQLite 备份** | 在任意成功运行的 Action Run 底部下载 `standards-db-backup` Artifact |

# 云端自动监控、边缘计算与部署指南

本项目采用 **纯 Python 3 标准库采集后端 + 纯静态脱敏前端 + Cloudflare Worker 边缘计算与 KV 数据层** 架构，零第三方 Python/npm 运行时依赖、零本地后台弹窗。通过 GitHub Actions 实现多赛道信源自动巡检、SQLite 历史状态持久化、异常自动建 Issue 告警/自愈关闭，并通过公私分离双轨机制同时提供公网实时 API、AI 直读协议与自助订阅计费服务。

---

## 一、GitHub Actions 自动巡检与每小时边缘同步架构

项目包含两条协同工作流：

1. **每日全量巡检与静态站构建**（[`.github/workflows/monitor.yml`](../.github/workflows/monitor.yml)）：在代码、样式或精编研报变更及每日定时巡检时运行，导出脱敏静态产物并部署至 `gh-pages`（由 Cloudflare Pages 自动托管）。
2. **每小时免构建 KV 实时同步**（[`.github/workflows/sync-data.yml`](../.github/workflows/sync-data.yml)）：每小时运行 `update` → `export-public` → `publish-kv`，直接将最新脱敏数据与 Pro 快照写入 Cloudflare KV，无需重建静态网页即可实现全球边缘节点秒级更新。

| 维度 | 配置与行为 |
| :--- | :--- |
| **运行环境** | `ubuntu-latest` + Python `3.12`（仅使用标准库，无 `pip install` 故障点） |
| **定时频率** | `monitor.yml` 每天 UTC `00:15`（北京时间 **08:15**）；`sync-data.yml` 每小时第 15 分钟自动同步至 Cloudflare KV |
| **采集参数** | `python3 tracker.py update --db .state/standards.db --output-dir site/data --max-workers 6`（内置按域名并发限流：`std.samr.gov.cn` 上限 2，其余上限 3） |
| **并发保护** | 工作流均启用 `concurrency` 且 `cancel-in-progress: false`，防止并发覆盖 SQLite 状态 |
| **状态持久化** | 运行前通过 `actions/cache/restore@v4` 按前缀 `standards-db-` 恢复 `.state/standards.db`；运行后执行 SQLite `PRAGMA wal_checkpoint(TRUNCATE)` 并回写缓存，跨批次持续保留 `first_seen`、生命周期 `events`、状态变更与 `consecutive_failures` |
| **公私分离校验** | `sync-data.yml` 在推送前显式断言 `dist-public/data/` 中**不存在** `sources.json`、`feedback_profile.json`、`pro-standards.json`、`pro-digests.json`，随后调用 `publish-kv` 直写边缘 KV |

### 自动化异常告警与自愈关闭（GitHub Issue）

不依赖任何 macOS 本地弹窗。每次巡检结束后自动评估所有**启用信源（`enabled: true`）**的健康度：

- **触发告警**：当启用信源持续异常（`consecutive_failures >= 3`）或采集脚本异常中止时，工作流自动创建或更新**唯一一条**带 `source-health-alert` 标签的 GitHub Issue，列出异常信源的 HTTP 状态码、连续失败次数与诊断日志链接。
- **自动恢复关闭**：当上游恢复正常或停用海外不可达故障源后，下一次绿灯巡检自动在该 Issue 下留言记录恢复时间并将 Issue 标记为 `completed` 关闭。

---

## 二、版权、公私分离红线与内容发布机制

为兼顾**公网开放服务**、**Pro 订阅权益保护**与**本地深度资料留存**，仓库通过 [`.gitignore`](../.gitignore) 与 `export-public` 划定严格红线：

| 类别 | 路径 | 公网暴露策略 | 说明 |
| :--- | :--- | :---: | :--- |
| **核心代码与配置** | `src/`、`cloudflare/`、`site/`、`tests/` | 代码受控 | 零依赖后端、边缘 Worker、纯静态前端及单测 |
| **公网开放数据层** | `/data/{meta,bootstrap,videos,radar,changes,digests,wire,theses,taxonomy,framework,standards}.json` | ✅ 公开可读 | 全站动态、每小时增量摘要、行业判断、主机厂出货与融资台账及政策与标准全库（含完整起草单位与历次节点）均免费开放 |
| **AI 直读与订阅源** | `/llms.txt`、`/llms-full.txt`、`/feed.xml`、`/openapi.json` | ✅ 公开可读 | 面向大模型检索、MCP 客户端与 RSS/Atom 阅读器的公开接口文件 |
| **深度研报订阅全文快照** | `pro-digests.json`（及兼容保留的 `pro-standards.json`） | 🔐 鉴权读取 | 仅存于 `dist-pro/` 与 `RADAR_KV`，`/data/pro-*.json` 严格返回 HTTP `404`，须经 `/api/v1/pro/digests` 或 `/api/pro/digests.json` 验签访问 |
| **后厨内部配置与状态** | `sources.json`、`feedback_profile.json`、`config/feedback.json`、`*.db` | 🚫 严禁公开 | `/data/sources.json`、`/data/feedback*.json` 在边缘层与 `_redirects` 双重强制返回 HTTP `404` |
| **第三方原文与 PDF** | `library/*/*/sources/`、`*.pdf`、`docs/codex-handoff/` | 🚫 严格忽略 | 第三方抓取原文与标准 PDF 仅留存本地，严禁入库或上传公网 |

### 1. 静态站与本地的 👍/👎 偏好同步闭环

- **本地模式（`python3 tracker.py serve`）**：前端仅在 `localhost` / `127.0.0.1` 探测 `./api/health` 与 `./api/feedback`（公网零 404 请求），点击 `👍`/`👎` 即时写入 `config/feedback.json` 并刷新本地快照。
- **线上模式**：浏览器将投票存入 `localStorage`，可在页眉「偏好规则」抽屉导出 `feedback.json`，在本地执行 `python3 tracker.py feedback import <file.json>` 后提交推送。

### 2. 周报 / 月报 / 深度专题构建与发布流程

1. 本地生成选篇清单并归档参考原文至 `sources/`：
   ```bash
   python3 tracker.py digest build --period weekly --archive
   python3 tracker.py digest build --period monthly --archive
   ```
2. 精编 `library/<period>/<key>/REPORT.md` 与 `manifest.json`（核心辩题台账维护于 `library/dossiers/theses.json`）。
3. 执行 `python3 tracker.py export` 与 `python3 tracker.py export-public --site-dir site --out-dir dist-public --pro-dir dist-pro`，核对 `git status` 无 `sources/` 或 `.pdf` 文件后推送 `main`。

---

## 三、首次启用 GitHub Pages（备用静态镜像）

1. 打开仓库 **Settings → Pages**，将 **Build and deployment → Source** 设为 **GitHub Actions**。
2. 打开 **Settings → Actions → General → Workflow permissions**，确认工作流具备 `contents: read`、`pages: write`、`id-token: write`、`issues: write` 权限。
3. 在 **Actions → Monitor Standards & Deploy Pages → Run workflow** 手动触发首次巡检，完成后可通过 `https://<username>.github.io/<repo>/` 访问备用镜像。

---

## 四、Cloudflare Pages 生产静态托管（`https://robotics.elizen.me/`）

- **正式域名**：[https://robotics.elizen.me/](https://robotics.elizen.me/)
- **Cloudflare Pages 项目**：`embodied-standard-radar`（生产分支 `gh-pages`，关闭预览构建 `preview_deployment_setting: none`）
- **DNS 解析**：`elizen.me` 域下配置代理 `CNAME`：`robotics` → `embodied-standard-radar.pages.dev`（Proxied，开启边缘 HTTPS 与 Worker 路由拦截）

---

## 五、Cloudflare Worker 边缘计算、REST API v1 与自助订阅计费

边缘服务代码位于 [`cloudflare/worker.js`](../cloudflare/worker.js)，配置文件位于 [`cloudflare/wrangler.jsonc`](../cloudflare/wrangler.jsonc)，绑定 KV 命名空间 `RADAR_KV`。

### 1. 同步文件白名单（`SYNC_FILES`）与根路径 AI 协议路由

`PUT /data/_sync/<file>`（需携带 `Authorization: Bearer <INGEST_TOKEN>`）仅允许写入以下 17 份快照文件，并在写入成功后自动清理对应边缘 PoP 缓存：

- **公开数据快照（`PUBLIC_FILES`，对应 `GET/HEAD /data/<file>`）**：
  `meta.json`、`bootstrap.json`、`videos.json`、`radar.json`、`changes.json`、`digests.json`、`wire.json`、`theses.json`、`taxonomy.json`、`framework.json`、`standards.json`
- **Pro 专享快照（仅允许经鉴权 API 读取，`/data/*` 严格返回 `404`）**：
  `pro-standards.json`、`pro-digests.json`
- **根路径 AI 直读与聚合协议（对应 `GET/HEAD /<file>`，支持 KV 直出、PoP 缓存、ETag `304`、CORS `*` 及静态源站回退）**：
  - `/llms.txt`（`text/plain; charset=utf-8`）
  - `/llms-full.txt`（`text/plain; charset=utf-8`）
  - `/feed.xml`（`application/atom+xml; charset=utf-8`）
  - `/openapi.json`（`application/json; charset=utf-8`）

> 若在 Cloudflare 生产域让上述 4 个根路径文件直接走 KV 免部署实时读取，请确保 Cloudflare Zone Worker Routes 中已绑定 `robotics.elizen.me/llms.txt`、`robotics.elizen.me/llms-full.txt`、`robotics.elizen.me/feed.xml`、`robotics.elizen.me/openapi.json`（未绑定时亦由 Cloudflare Pages 直接提供 `dist-public/` 中的同名静态产物）。

### 2. Live REST API v1（`/api/v1/*`）

所有公开接口均支持 `OPTIONS` 预检与 `Access-Control-Allow-Origin: *`：

| 方法与路径 | 鉴权 | 查询参数 | 返回内容说明 |
| :--- | :---: | :--- | :--- |
| `GET /api/v1/pulse` | 公开 | 无 | 站点实时脉搏与每小时增量简报（`hourly_pulse`）：更新时间、五大赛道计数、标准阶段统计、封面专题、公示倒计时与最新核心信号 |
| `GET /api/v1/standards` | 公开 | `?stage=`、`?org=`、`?q=` | 公开免费标准全库：完整起草单位名单、历次进度节点、公示截止列表、参与单位前 20 排行及多维筛选 |
| `GET /api/v1/framework` | 公开 | `?diagnosis=`、`?chain=`、`?q=` | 行业判断四条主线（AI 与大模型 / 技术与量产 / 出货与融资 / 政策与标准）：返回主线说明、赛道进展对比表、案例拆解与标准背后的政策方向 |
| `GET /api/v1/market` | 公开 | `?section=shipments\|funding\|agi`、`?q=` | 出货与融资台账：全球与中国主要主机厂公开口径 vs 已核实交付台账、一二级投融资流向台账、大模型能力进展台账（同时兼容 `/api/v1/ledgers` 薄别名路由） |
| `GET /api/v1/deadlines` | 公开 | `?max_days=`（可选非负整数） | 正在公开征求意见或报批公示的标准列表，按 `days_left` 升序排列 |
| `GET /api/v1/theses` | 公开 | `?lens=`、`?category=`、`?q=` | 行业核心问题正反证据台账（支持按四条主线、类别与关键词筛选） |
| `GET /api/v1/taxonomy` | 公开 | `?pillar=A..F`（可选，支持逗号多选） | 工信部等九部门《指南（2026版）》6 大板块与 50 子门类覆盖度、空白区及代表标准 |
| `GET /api/v1/compliance` | 公开 | `?morphology=`、`?market=`、`?subsystems=` | 按本体构型、目标市场（`cn`/`eu`/`global`）与子系统评估合规规则，输出强制红线数、紧急截止窗口及中文对标底稿 `markdown` |
| `GET /api/v1/pro/digests` | 研报订阅鉴权 | 无 | 全部深度研报专栏（月度深度复盘、实战手册与往期周报）完整正文；未授权返回 `401` 与 `upgrade_url` |
| `GET /api/v1/pro/standards` | 研报订阅鉴权 | 无 | 兼容保留的鉴权标准图谱接口（公开端可直接调用免鉴权 `/api/v1/standards`） |

**Pro 接口鉴权方式**（二选一）：
- HTTP 请求头：`Authorization: Bearer rbt_live_<32位十六进制>`
- 浏览器会话 Cookie：`radar_pro_session`（通过 `/api/auth/activate` 或 `/api/billing/claim` 签发的 `HttpOnly; Secure; SameSite=Lax` HMAC 签名凭证）

### 3. 免费邮件周报登记、深度研报自助订阅与加密 Webhook 发码（`/api/leads/*`、`/api/billing/*` & `/api/webhooks/*`）

全站动态、行业判断、出货与融资台账、政策与标准全库均免费开放；付费订阅仅针对深度研报专栏归档（`free` 全站免费开放 `¥0`、`pro_annual` 深度研报个人订阅 `¥299/年 · $45/yr · 1 席位`、`team_enterprise` 机构研报与团队版 `¥2,999/年 · $429/yr · 10 席位 + MCP/API`）：

| 方法与路径 | 功能与安全机制 |
| :--- | :--- |
| `POST /api/leads/subscribe` | 免费每周重点汇总邮件登记：校验邮箱格式后按 SHA-256 幂等写入 `RADAR_KV`（`lead:<sha256>`），返回确认提示 |
| `GET /api/billing/plans` | 返回三档权益明细及当前边缘环境自动探测的结账模式 `checkout_mode`（`stripe` / `payment_link` / `concierge`） |
| `POST /api/billing/checkout` | 接收 `{ plan, email?, currency? }`：若配置 `STRIPE_SECRET_KEY` 则实时创建 Stripe Checkout Session 并跳转；若配置 `PAYMENT_LINK_*` 则跳转托管支付页；未配置外部支付密钥时零报错进入 `concierge` 模式，生成 `ord_<timestamp>_<rand>` 采购意向单写入 KV（保留 7 天） |
| `POST /api/webhooks/stripe` | 使用 Web Crypto HMAC-SHA256 + 常量时间比较校验 `Stripe-Signature`（含 **300 秒时间戳防重放窗口**）；监听 `checkout.session.completed`，基于 `webhook_done:stripe:<session.id>` 严格幂等生成 `rbt_live_<32hex>`（有效期 366 天），写入 `pro_key:<sha256>` 与单次认领记录 `billing_claim:<session.id>`（24 小时过期） |
| `POST /api/webhooks/lemonsqueezy` | 校验 `X-Signature` HMAC-SHA256 签名；在 `order_created` 事件下按 `webhook_done:lemonsqueezy:<order_id>` 幂等签发订阅码并写入 `billing_claim:ls_<order_id>` |
| `POST /api/billing/claim` | 接收支付回跳 `{ session_id }`（`cs_*` 或 `ls_*`）：仅当 `claimed === false` 时返回明文 `rbt_live_*` 订阅码，**立即从 KV 中彻底擦除明文 `raw_key`**（保证明文最多展示一次，重复请求返回 `409`），并同时下发 `radar_pro_session` Cookie 完成自动登录 |

### 4. Worker 环境变量与密钥配置（Secrets）

所有敏感凭据均通过 `npx wrangler secret put <NAME>` 注入，**严禁写入 `wrangler.jsonc` 或提交至 Git**：

| Secret 名称 | 是否必填 | 用途 |
| :--- | :---: | :--- |
| `INGEST_TOKEN` | **必填** | 验证 `PUT /data/_sync/*`、`/api/_admin/keys*`（与 GitHub Actions `RADAR_SYNC_TOKEN` 一致），并用于签名 `radar_pro_session` Cookie |
| `GH_DISPATCH_TOKEN` | 可选 | Worker 每小时 Cron 触发 GitHub Actions `sync-data.yml` 及预热首页边缘缓存 |
| `STRIPE_SECRET_KEY` | 可选 | 启用 Stripe Checkout Session 实时收银台创建 |
| `STRIPE_PRICE_PRO` / `STRIPE_PRICE_TEAM` | 可选 | 指定 Stripe 正式 Price ID；未设置时自动回退至内联年付价格（`¥299/$45` 与 `¥2,999/$429`） |
| `STRIPE_WEBHOOK_SECRET` | 可选 | 验证 `POST /api/webhooks/stripe` 的 `Stripe-Signature`（`whsec_...`） |
| `PAYMENT_LINK_PRO` / `PAYMENT_LINK_TEAM` | 可选 | 无后端 API 调用的托管收款链接跳转模式 |
| `LEMONSQUEEZY_WEBHOOK_SECRET` | 可选 | 验证 `POST /api/webhooks/lemonsqueezy` 的 `X-Signature` |

---

## 六、日常维护、测试与故障排查

| 场景 | 操作方式 |
| :--- | :--- |
| **验证边缘 Worker 契约与安全红线** | `node --test tests/test_worker.mjs`（覆盖 SSR、ETag 304、私密文件 404 红线、`/llms.txt`、`/api/v1/*`、Stripe/LemonSqueezy HMAC 验签与单次认领） |
| **验证前端安全与交互单测** | `node --test tests/test_ui.mjs` |
| **验证 Python 后端与导出单测** | `python3 -m pytest -q` |
| **手动部署 Cloudflare Worker** | `cd cloudflare && npx wrangler deploy` |
| **手动推送脱敏数据至边缘 KV** | `python3 tracker.py export-public --site-dir site --out-dir dist-public --pro-dir dist-pro && python3 tracker.py publish-kv --data-dir dist-public/data --pro-dir dist-pro` |
| **单源本地复现与健康审计** | `python3 tracker.py update --source <source_id>`；`python3 tracker.py audit` |
| **核对无隐私 / 原文泄漏** | 提交前运行 `git status --untracked-files=all -s` 确认无 `sources/`、`*.pdf`、`*.db` 进入暂存区 |

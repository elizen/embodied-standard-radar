# 具身智能与标准动态雷达 · 仓库工程与自进化约定

本仓库为「具身智能与标准动态雷达（Embodied AI & Standard Radar）」，本地后厨服务运行在 `http://127.0.0.1:8765/`，脱敏公网前端部署于 `https://robotics.elizen.me/`（静态网页由 GitHub `gh-pages` → Cloudflare Pages 托管，仅在代码/研报变更时重部署；实时数据层由 Cloudflare Worker `robotics-radar-data-api` + KV `robotics-radar-data` 拦截 `/data/*`，由 `.github/workflows/sync-data.yml` 每小时免部署直写更新）。

## 1. 自进化与持续优化原则
- **主动发现并修复问题**：不要等待用户逐项确认常规技术优化；遇到抓取盲区、解析漂移、日期缺失、重复归并、信源限流/封禁或噪声混入，直接诊断、修复、验证并同步更新文档与单测。
- **定期自检**：每次新增信源、升级适配器，或每周生成周报/月报前，先运行：
  ```bash
  python3 tracker.py audit
  ```
  核查以下 4 项并逐一闭环：
  1. **信源健康与静默衰减**：连续失败、降级、HTTP 200 但 `fetched=0`、海外 CI 403/不可达。
  2. **打包公告漏抓盲区**：凡官方栏目发布“《XX》等 N 项”打包公告，严禁只靠列表标题关键词过滤——必须优先接入上游结构化平台接口（如 `std.samr.gov.cn`、`std.miit.gov.cn`），无结构化接口时通过 `html_list` 的 `expand_batch_regex` 钻取正文附件展开到单条标准粒度。
  3. **检索词与归口覆盲**：定期抽查 `std.samr.gov.cn` 与 `std.miit.gov.cn` 的新兴高频术语与标委会（如人形机器人与具身智能标委会 HEIS、TC591/SC5、TC28/SC42/WG41、TC260、MIIT TC1），及时扩展检索词并用负向前瞻排除非关注垂直行业噪声。
  4. **用户反馈闭环**：检查 `config/feedback.json` 累计 👎 差评信源与负向模式，及时收紧 `min_relevance`、`exclude_title_patterns` 或替换低质源。

## 2. 架构与安全红线
- **纯 Python 3 标准库后端**（`src/radar/`），零第三方 Python 运行时依赖，保证 GitHub Actions `ubuntu-latest` 与 macOS 本地 LaunchAgent 开箱即用。
- **公私分离（方案一）**：公网发布必须经过 `python3 tracker.py export-public --site-dir site --out-dir dist-public`，严禁向公网 `gh-pages` 或仓库公开分支泄露 `sources.json`、`feedback_profile.json`、`config/feedback.json`、`library/*/*/sources/`、`*.pdf`、`docs/codex-handoff/` 或 SQLite 数据库文件。
- **前端安全**：`site/assets/app.js` 严禁使用 `innerHTML` / `outerHTML` / `insertAdjacentHTML` / `document.write`；每次改前端后必须跑 `node --test tests/test_ui.mjs`。
- **本地静默运行**：macOS LaunchAgent（`com.elizen.robotics-radar.sync` / `com.elizen.robotics-radar.web`）严禁使用 `osascript` 或桌面弹窗。

## 3. 变更验收清单
1. `python3 -m pytest -q` 全量通过。
2. `node --test tests/test_ui.mjs` 全量通过。
3. 涉及信源/适配器变更时，先单源实测确认 HTTP 200 与信噪比，再更新 `docs/SOURCE_AUDIT.md`，推送 `main` 后验证 GitHub Actions 海外 Runner 全绿且 `https://robotics.elizen.me/data/radar.json` 实际生效。

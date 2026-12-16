# Codex 历史归档迁移说明

本项目由原本地 Codex `standard-radar` 工作流重构升级而来。为保持 OneDrive 同步目录与 Git 仓库轻量整洁，已移除原工作区内重复拷贝的 `codex-archive/`（23 MB、523 个文件）以及旧版 `data/`、`output/` 目录，并将归档索引统一收敛至全局归档路径。

## 完整历史归档路径（686 条对话）

全量分类归档已于 `2026-12-15` 完整保存于本机 Antigravity 全局目录（位于 OneDrive 与 Git 仓库之外）：

- **归档根目录**：`~/.gemini/antigravity/codex-archive/`
- **总清单**：`~/.gemini/antigravity/codex-archive/MANIFEST.json`（共 686 条对话、16,674 条消息）
- **目标与记忆**：
  - `~/.gemini/antigravity/codex-archive/GOALS.md`
  - `~/.gemini/antigravity/codex-archive/automations/weekly-review-memory.md`（与原 `codex-archive/weekly_memory.md` 逐字节一致）
- **核心相关项目目录**：
  - `standard-radar`（21 条活跃对话）：`~/.gemini/antigravity/codex-archive/projects/standard-radar/`
  - `具身智能`（129 条对话，含 2 条置顶）：`~/.gemini/antigravity/codex-archive/projects/jushen-zhineng/`

## 项目内保留的精简接力文件（仅本地）

为便于在本项目工作区内快速查阅上下文，关键摘要文件已整理至 `docs/codex-handoff/`（已列入 `.gitignore`，仅保存在本地 OneDrive 工作区，不随公开 Git 仓库推送）：

| 文件 | 来源 | 用途 |
| :--- | :--- | :--- |
| `docs/codex-handoff/AGENTS.md` | `~/.codex/AGENTS.md` | 协作偏好与输出规范 |
| `docs/codex-handoff/HANDOFF.md` | `projects/standard-radar/HANDOFF.md` | 原 `standard-radar` 近期对话接力摘要 |
| `docs/codex-handoff/INDEX.md` | `projects/standard-radar/INDEX.md` | 原 `standard-radar` 21 条对话索引 |
| `docs/codex-handoff/jushen-zhineng-HANDOFF.md` | `projects/jushen-zhineng/HANDOFF.md` | 具身智能目录 129 条对话接力摘要 |
| `docs/codex-handoff/STANDARD_CHATS_SUMMARY.md` | 原 `codex-archive/STANDARD_CHATS_SUMMARY.md` | 标准与雷达相关历史对话总览 |

## 数据库位置迁移

旧版项目将 SQLite 数据库放在 OneDrive 目录内的 `data/standards.db`，容易因云盘同步锁产生冲突或损坏。新版默认将数据目录迁出 OneDrive：

- **默认本地路径**：`~/.local/share/standard-tracker/standards.db`
- **覆盖方式**：通过命令行 `--db <path>` 或环境变量 `STANDARD_TRACKER_DB` 指定
- **云端 CI 路径**：GitHub Actions 运行时使用 `.state/standards.db`，并通过 `actions/cache` 跨批次持久化

"""Self-evolution health, coverage, deduplication, and drift auditor for the radar."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .feedback import DEFAULT_FEEDBACK_PATH, FeedbackEngine
from .pipeline import DEFAULT_CONFIG_PATH, load_config
from .storage import RadarStorage

_PACKAGED_NOTICE_RE = re.compile(r"等\s*\d+\s*项|第[一二三四五六七八九十\d]+批")
_STRUCTURED_COMPANION_HOSTS = {
    "www.miit.gov.cn": "std.miit.gov.cn",
    "www.sac.gov.cn": "std.samr.gov.cn",
    "www.samr.gov.cn": "std.samr.gov.cn",
    "www.nits.org.cn": "std.samr.gov.cn",
}


@dataclass
class AuditFinding:
    severity: str  # high | medium | low | info
    category: str  # health | coverage | quality | feedback
    subject: str
    message: str
    recommendation: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "severity": self.severity,
            "category": self.category,
            "subject": self.subject,
            "message": self.message,
            "recommendation": self.recommendation,
        }


@dataclass
class AuditReport:
    generated_at: str
    enabled_sources: int
    total_projects: int
    core_projects: int
    findings: list[AuditFinding] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)

    def count_by_severity(self, sev: str) -> int:
        return sum(1 for f in self.findings if f.severity == sev)

    def to_dict(self) -> dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "enabled_sources": self.enabled_sources,
            "total_projects": self.total_projects,
            "core_projects": self.core_projects,
            "summary": {
                "high": self.count_by_severity("high"),
                "medium": self.count_by_severity("medium"),
                "low": self.count_by_severity("low"),
                "info": self.count_by_severity("info"),
            },
            "metrics": self.metrics,
            "findings": [f.to_dict() for f in self.findings],
        }


def run_self_audit(
    *,
    config_path: str | Path | None = None,
    db_path: str | Path | None = None,
    feedback_path: str | Path | None = None,
) -> AuditReport:
    """Audit source health, packaged-notice coverage, metadata quality, and feedback drift."""
    cfg = load_config(config_path or DEFAULT_CONFIG_PATH)
    enabled_sources = [s for s in cfg.sources if s.enabled]
    src_by_id = {s.id: s for s in enabled_sources}
    structured_hosts = {
        (s.url.split("/")[2].lower() if "://" in s.url else "")
        for s in enabled_sources
        if s.adapter in ("samr_gb_api", "std_miit_api", "json_api")
    }

    now = datetime.now(timezone.utc)
    stale_cutoff = now - timedelta(hours=72)
    findings: list[AuditFinding] = []

    with RadarStorage(db_path) as storage:
        stats = storage.get_stats()
        db_sources = {s["id"]: s for s in storage.list_sources(enabled_only=True)}

        # 1. Source health & silent decay checks
        unhealthy = 0
        zero_fetched = 0
        stale_sources = 0
        for src in enabled_sources:
            row = db_sources.get(src.id)
            if not row or not row.get("last_checked"):
                findings.append(
                    AuditFinding(
                        severity="medium",
                        category="health",
                        subject=src.id,
                        message=f"新启用信源尚未执行抓取：{src.name}",
                        recommendation=f"执行 python3 tracker.py update --source {src.id}",
                    )
                )
                continue

            status = str(row.get("status") or "")
            fails = int(row.get("consecutive_failures") or 0)
            fetched = int(row.get("fetched_count") or 0)
            kept = int(row.get("kept_count") or 0)

            if status == "error" or fails >= 3:
                unhealthy += 1
                findings.append(
                    AuditFinding(
                        severity="high",
                        category="health",
                        subject=src.id,
                        message=f"信源异常（状态={status}，连败={fails}，HTTP={row.get('http_status')}）：{row.get('error') or '未知错误'}",
                        recommendation="排查目标改版、TLS 或海外网络可达性，修复或替换信源。",
                    )
                )
            elif status == "degraded" or fails > 0:
                unhealthy += 1
                findings.append(
                    AuditFinding(
                        severity="medium",
                        category="health",
                        subject=src.id,
                        message=f"信源降级（状态={status}，连败={fails}，抓取={fetched}）：{row.get('error') or '抓取为空'}",
                        recommendation="检查页面 DOM 或接口参数是否漂移。",
                    )
                )
            elif fetched == 0:
                zero_fetched += 1
                findings.append(
                    AuditFinding(
                        severity="medium",
                        category="health",
                        subject=src.id,
                        message=f"信源返回 HTTP {row.get('http_status')} 但抓取 0 条（静默衰减风险）",
                        recommendation="核查 item_regex / items_path / DOM 选择器是否失效。",
                    )
                )
            elif kept == 0 and src.track == "standard" and not src.require_domain_match:
                findings.append(
                    AuditFinding(
                        severity="low",
                        category="coverage",
                        subject=src.id,
                        message=f"专用标准源抓取 {fetched} 条但留存 0 条",
                        recommendation="核查 exclude_title_patterns 是否过严。",
                    )
                )

            last_ok = row.get("last_success")
            if last_ok:
                try:
                    dt = datetime.fromisoformat(str(last_ok).replace("Z", "+00:00"))
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    if dt < stale_cutoff:
                        stale_sources += 1
                        findings.append(
                            AuditFinding(
                                severity="low",
                                category="health",
                                subject=src.id,
                                message=f"信源超过 72 小时未刷新成功（最近成功：{str(last_ok)[:16]}）",
                                recommendation="检查定时任务或单源连通性。",
                            )
                        )
                except ValueError:
                    pass

        # 2. Packaged-notice blind-spot audit on HTML official sources
        packaged_risks = 0
        rows_pkg = storage.conn.execute(
            """
            SELECT primary_source_id, COUNT(*) AS cnt
            FROM projects
            WHERE title GLOB '*等[0-9]*项*'
            GROUP BY primary_source_id
            """
        ).fetchall()
        for r in rows_pkg:
            sid = str(r["primary_source_id"])
            src = src_by_id.get(sid)
            if not src or src.adapter != "html_list":
                continue
            has_drill = bool(src.params.get("expand_batch_regex"))
            host = src.url.split("/")[2].lower() if "://" in src.url else ""
            companion = _STRUCTURED_COMPANION_HOSTS.get(host)
            has_companion = bool(companion and companion in structured_hosts)
            if not has_drill and not has_companion:
                packaged_risks += 1
                findings.append(
                    AuditFinding(
                        severity="medium",
                        category="coverage",
                        subject=sid,
                        message=f"HTML 栏目存在 {r['cnt']} 条“等N项”打包公告，且未配置附件钻取或上游结构化 API",
                        recommendation="检查详情页是否有附件清单，为该源启用 expand_batch_regex 或接入上游官方 API。",
                    )
                )

        # 3. Metadata quality & duplicate candidate detection
        core_total = int(
            storage.conn.execute("SELECT COUNT(*) FROM projects WHERE relevance = 'core'").fetchone()[0]
        )
        core_no_date = int(
            storage.conn.execute(
                "SELECT COUNT(*) FROM projects WHERE relevance = 'core' AND (published_at IS NULL OR published_at = '')"
            ).fetchone()[0]
        )
        std_total = int(
            storage.conn.execute("SELECT COUNT(*) FROM projects WHERE track = 'standard'").fetchone()[0]
        )
        std_with_code = int(
            storage.conn.execute(
                "SELECT COUNT(*) FROM projects WHERE track = 'standard' AND (std_code != '' OR plan_code != '')"
            ).fetchone()[0]
        )

        dup_rows = storage.conn.execute(
            """
            SELECT title_norm, COUNT(*) AS cnt, GROUP_CONCAT(project_key, ' | ') AS keys
            FROM projects
            WHERE LENGTH(title_norm) >= 10
            GROUP BY title_norm
            HAVING COUNT(*) > 1
            LIMIT 10
            """
        ).fetchall()
        for dr in dup_rows:
            findings.append(
                AuditFinding(
                    severity="low",
                    category="quality",
                    subject=str(dr["title_norm"])[:28],
                    message=f"发现 {dr['cnt']} 条同标题未归并项目：{dr['keys']}",
                    recommendation="核对两项的 std_code / plan_code 是否为同一标准不同阶段，必要时优化归并规则。",
                )
            )

        if core_total > 0 and (core_no_date / core_total) > 0.15:
            findings.append(
                AuditFinding(
                    severity="low",
                    category="quality",
                    subject="published_at",
                    message=f"核心项目缺发布日期占比偏高：{core_no_date}/{core_total} ({core_no_date * 100 // core_total}%)",
                    recommendation="检查无日期信源的 date_regex 或 parse_date 适配。",
                )
            )

        # 4. Feedback-driven noise/drift hints
        fb_engine = FeedbackEngine(feedback_path or DEFAULT_FEEDBACK_PATH)
        fb_profile = fb_engine.compute_profile()
        dw_sources = fb_profile.get("downweighted_sources") or {}
        if isinstance(dw_sources, dict):
            for sid, info in dw_sources.items():
                down_cnt = int(info.get("down", 0)) if isinstance(info, dict) else 0
                if down_cnt >= 2:
                    findings.append(
                        AuditFinding(
                            severity="medium",
                            category="feedback",
                            subject=sid,
                            message=f"信源 {sid} 已累计收到 {down_cnt} 次 👎 差评降权",
                            recommendation="考虑收紧该源的 min_relevance=core、补充 exclude_title_patterns 或停用。",
                        )
                    )

        metrics = {
            "enabled_sources": len(enabled_sources),
            "unhealthy_sources": unhealthy,
            "zero_fetched_sources": zero_fetched,
            "stale_sources": stale_sources,
            "packaged_blind_spots": packaged_risks,
            "total_projects": stats["total_projects"],
            "core_projects": core_total,
            "core_missing_date": core_no_date,
            "standard_projects": std_total,
            "standard_with_code": std_with_code,
            "duplicate_title_groups": len(dup_rows),
            "downweighted_sources_count": len(dw_sources) if isinstance(dw_sources, dict) else 0,
        }

    # Sort findings: high -> medium -> low -> info
    sev_order = {"high": 0, "medium": 1, "low": 2, "info": 3}
    findings.sort(key=lambda f: (sev_order.get(f.severity, 9), f.category, f.subject))

    return AuditReport(
        generated_at=now.astimezone().isoformat(timespec="seconds"),
        enabled_sources=len(enabled_sources),
        total_projects=metrics["total_projects"],
        core_projects=core_total,
        findings=findings,
        metrics=metrics,
    )


def format_audit_markdown(report: AuditReport) -> str:
    m = report.metrics
    lines = [
        f"## 雷达自检审计报告（{report.generated_at}）",
        "",
        f"- **启用信源**：{m['enabled_sources']} 个（异常/降级 `{m['unhealthy_sources']}` · 零抓取 `{m['zero_fetched_sources']}` · 超 72h 未成功 `{m['stale_sources']}`）",
        f"- **收录规模**：{m['total_projects']} 项（核心 `{m['core_projects']}` · 标准赛道 `{m['standard_projects']}`，含编号 `{m['standard_with_code']}`）",
        f"- **覆盖与质量**：无保护打包盲区 `{m['packaged_blind_spots']}` · 同名未归并组 `{m['duplicate_title_groups']}` · 核心缺日期 `{m['core_missing_date']}` · 差评降权信源 `{m['downweighted_sources_count']}`",
        "",
    ]
    if not report.findings:
        lines.append("所有自检维度均通过，暂未发现高/中/低危问题。")
        return "\n".join(lines)

    lines.append("| 级别 | 维度 | 对象 | 发现 | 建议动作 |")
    lines.append("|---|---|---|---|---|")
    for f in report.findings:
        lines.append(
            f"| {f.severity.upper()} | {f.category} | `{f.subject}` | {f.message} | {f.recommendation} |"
        )
    return "\n".join(lines)

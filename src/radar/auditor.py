"""Self-evolution health, coverage, deduplication, and drift auditor for the radar."""
from __future__ import annotations
import contextlib
from dataclasses import asdict, field, make_dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from .pipeline import DEFAULT_CONFIG_PATH, load_config
from .storage import RadarStorage

_COMP = {"www.miit.gov.cn": "std.miit.gov.cn", "www.sac.gov.cn": "std.samr.gov.cn",
         "www.samr.gov.cn": "std.samr.gov.cn", "www.nits.org.cn": "std.samr.gov.cn"}
_SEV = {"high": 0, "medium": 1, "low": 2, "info": 3}; AuditFinding = make_dataclass("AuditFinding", ["severity", "category", "subject", "message", ("recommendation", str, "")],
                              namespace={"to_dict": asdict}, module=__name__)
AuditReport = make_dataclass(
    "AuditReport", ["generated_at", "enabled_sources", "total_projects", "core_projects",
                    ("findings", list[Any], field(default_factory=list)), ("metrics", dict[str, Any], field(default_factory=dict))],
    namespace={"count_by_severity": lambda s, sv: sum(1 for f in s.findings if f.severity == sv),
               "to_dict": lambda s: {**{k: getattr(s, k) for k in ("generated_at", "enabled_sources", "total_projects", "core_projects", "metrics")},
                                     "summary": {k: s.count_by_severity(k) for k in _SEV}, "findings": [f.to_dict() for f in s.findings]}},
    module=__name__,
)
def run_self_audit(*, config_path: str | Path | None = None, db_path: str | Path | None = None,
                   feedback_path: str | Path | None = None) -> Any:
    from .feedback import DEFAULT_FEEDBACK_PATH, FeedbackEngine
    enabled = [s for s in load_config(config_path or DEFAULT_CONFIG_PATH).sources if s.enabled]
    by_id, host_of = {s.id: s for s in enabled}, lambda u: u.split("/")[2].lower() if "://" in u else ""
    struct = {host_of(s.url) for s in enabled if s.adapter in ("samr_gb_api", "std_miit_api", "json_api")}
    now, findings, unh, zf, stale, pkg = datetime.now(timezone.utc), [], 0, 0, 0, 0; add = lambda sv, cat, sb, m, r="": findings.append(AuditFinding(sv, cat, sb, m, r))
    with RadarStorage(db_path) as st:
        stats, dbs = st.get_stats(), {s["id"]: s for s in st.list_sources(enabled_only=True)}
        for s in enabled:
            if not (r := dbs.get(s.id)) or not r.get("last_checked"):
                add("medium", "health", s.id, f"新启用信源尚未抓取：{s.name}", f"执行 tracker.py update --source {s.id}")
                continue
            st_s, fl, fc, kc, err = str(r.get("status") or ""), int(r["consecutive_failures"]), int(r["fetched_count"]), int(r["kept_count"]), r.get("error") or "未知"
            if st_s == "error" or fl >= 3:
                unh, _ = unh + 1, add("high", "health", s.id, f"信源异常（{st_s}，连败={fl}）：{err}", "排查改版或连通性。")
            elif st_s == "degraded" or fl > 0:
                unh, _ = unh + 1, add("medium", "health", s.id, f"信源降级（{st_s}，抓取={fc}）：{err}", "检查参数漂移。")
            elif fc == 0:
                zf, _ = zf + 1, add("medium", "health", s.id, f"HTTP {r.get('http_status')} 但抓取 0 条", "核查选择器。")
            elif kc == 0 and s.track == "standard" and not s.require_domain_match:
                add("low", "coverage", s.id, f"专用标准源抓取 {fc} 条但留存 0 条", "核查过滤规则。")
            if lok := r.get("last_success"):
                with contextlib.suppress(ValueError):
                    dt = datetime.fromisoformat(str(lok).replace("Z", "+00:00"))
                    if (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)) < now - timedelta(hours=72):
                        stale, _ = stale + 1, add("low", "health", s.id, f"超 72h 未刷新成功（{str(lok)[:16]}）", "检查定时任务。")
        for sid_r, cnt_r in st.conn.execute("SELECT primary_source_id, COUNT(*) FROM projects WHERE title GLOB '*等[0-9]*项*' GROUP BY primary_source_id"):
            if (s := by_id.get(str(sid_r))) and s.adapter == "html_list" and not s.params.get("expand_batch_regex") and _COMP.get(host_of(s.url)) not in struct:
                pkg, _ = pkg + 1, add("medium", "coverage", s.id, f"存在 {cnt_r} 条打包公告未配置钻取或上游 API", "启用 expand_batch_regex。")
        agg = st.conn.execute("SELECT COALESCE(SUM(relevance='core'),0), COALESCE(SUM(relevance='core' AND COALESCE(published_at,'')=''),0), "
                              "COALESCE(SUM(track='standard'),0), COALESCE(SUM(track='standard' AND (std_code!='' OR plan_code!='')),0) FROM projects").fetchone()
        ct, cnd, sdt, sdc = (int(agg[i]) for i in range(4)); dups = st.conn.execute("SELECT title_norm, COUNT(*) AS c, GROUP_CONCAT(project_key,' | ') FROM projects "
                               "WHERE LENGTH(title_norm)>=10 GROUP BY title_norm HAVING c>1 LIMIT 10").fetchall()
        for dr in dups:
            add("low", "quality", str(dr[0])[:28], f"发现 {dr[1]} 条同标题未归并：{dr[2]}", "核对编号归并。")
        if ct > 0 and cnd / ct > 0.15:
            add("low", "quality", "published_at", f"核心项目缺日期偏高：{cnd}/{ct}", "检查 date_regex。")
    dw = FeedbackEngine(feedback_path or DEFAULT_FEEDBACK_PATH).compute_profile().get("downweighted_sources") or {}
    for sid, inf in (dw.items() if isinstance(dw, dict) else ()):
        if isinstance(inf, dict) and int(inf.get("down", 0)) >= 2:
            add("medium", "feedback", sid, f"信源 {sid} 已累计 {int(inf['down'])} 次差评降权", "收紧过滤。")
    metrics = {"enabled_sources": len(enabled), "unhealthy_sources": unh, "zero_fetched_sources": zf, "stale_sources": stale,
               "packaged_blind_spots": pkg, "total_projects": stats["total_projects"], "core_projects": ct, "core_missing_date": cnd,
               "standard_projects": sdt, "standard_with_code": sdc, "duplicate_title_groups": len(dups),
               "downweighted_sources_count": len(dw) if isinstance(dw, dict) else 0}
    findings.sort(key=lambda f: (_SEV.get(f.severity, 9), f.category, f.subject))
    return AuditReport(now.astimezone().isoformat(timespec="seconds"), len(enabled), stats["total_projects"], ct, findings, metrics)

def format_audit_markdown(report: Any) -> str:
    m = report.metrics; hd = [f"## 雷达自检审计报告（{report.generated_at}）", "",
          f"- **启用信源**：{m['enabled_sources']} 个（异常 `{m['unhealthy_sources']}` · 零抓 `{m['zero_fetched_sources']}` · 过期 `{m['stale_sources']}`）",
          f"- **收录规模**：{m['total_projects']} 项（核心 `{m['core_projects']}` · 标准 `{m['standard_projects']}`，有号 `{m['standard_with_code']}`）",
          f"- **覆盖质量**：盲区 `{m['packaged_blind_spots']}` · 同名 `{m['duplicate_title_groups']}` · "
          f"缺日期 `{m['core_missing_date']}` · 降权 `{m['downweighted_sources_count']}`", ""]
    if not report.findings:
        return "\n".join([*hd, "所有自检维度均通过，暂未发现高/中/低危问题。"])
    rows = [f"| {f.severity.upper()} | {f.category} | `{f.subject}` | {f.message} | {f.recommendation} |" for f in report.findings]
    return "\n".join([*hd, "| 级别 | 维度 | 对象 | 发现 | 建议动作 |", "|---|---|---|---|---|", *rows])

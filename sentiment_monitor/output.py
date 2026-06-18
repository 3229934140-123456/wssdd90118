import sys
from datetime import datetime
from typing import List

from tabulate import tabulate

from .models import AnalysisResult, NewsArticle, ProjectConfig, RiskLevel, SpreadLevel


TABLE_STYLE = "grid"


def print_progress(current: int, total: int, idx: int, url: str, status: str) -> None:
    bar_width = 20
    filled = int(bar_width * current / total)
    bar = "█" * filled + "░" * (bar_width - filled)
    pct = current / total * 100
    domain = url.split("/")[2] if len(url.split("/")) >= 3 else url
    domain = domain[:30].ljust(30)
    line = f"\r[{bar}] {pct:5.1f}% | {current}/{total} | #{idx:>3} {domain} | {status}"
    sys.stdout.write(line)
    sys.stdout.flush()
    if current == total:
        sys.stdout.write("\n")


def _fmt_time(dt: datetime) -> str:
    if not dt:
        return "—"
    return dt.strftime("%Y-%m-%d %H:%M")


def _fmt_risk(level: RiskLevel) -> str:
    mapping = {
        RiskLevel.HIGH: "🔴 高",
        RiskLevel.MEDIUM: "🟡 中",
        RiskLevel.LOW: "🟢 低",
    }
    return mapping.get(level, level.value)


def _fmt_spread(level: SpreadLevel) -> str:
    mapping = {
        SpreadLevel.SOURCE: "⭐首发",
        SpreadLevel.TIER1: "📌一级",
        SpreadLevel.TIER2: "📢二级",
        SpreadLevel.TIER3: "🌐三级+",
    }
    return mapping.get(level, level.value)


def _fmt_accessible(ok: bool, err: str) -> str:
    if ok:
        return "✓"
    return f"✗ {err}"


def _truncate(text: str, max_len: int) -> str:
    if not text:
        return ""
    text = text.strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1] + "…"


def print_summary_table(results: List[AnalysisResult]) -> str:
    if not results:
        return "⚠ 无符合条件的分析结果。\n"
    headers = [
        "#", "站点", "标题", "发布时间", "疑似首发",
        "转载数", "传播层", "风险", "备注"
    ]
    rows = []
    for r in results:
        a = r.article
        rows.append([
            a.index,
            _truncate(a.site_name, 10),
            _truncate(a.title, 28),
            _fmt_time(a.publish_time),
            _truncate(r.suspected_source, 10),
            r.repost_count,
            _fmt_spread(r.spread_level),
            _fmt_risk(r.risk_level),
            _truncate(r.summary, 20),
        ])
    output = tabulate(rows, headers=headers, tablefmt=TABLE_STYLE, showindex=False)
    return output


def print_high_risk_table(results: List[AnalysisResult]) -> str:
    if not results:
        return "✅ 本期未检出中高风险传播节点。\n"
    headers = [
        "#", "风险", "站点", "标题", "发布时间",
        "首发源", "转载数", "传播层级", "最早扩散", "状态"
    ]
    rows = []
    for r in results:
        a = r.article
        status_parts = []
        if not a.is_accessible:
            status_parts.append(f"无法访问: {a.error_message}")
        if a.title_changed:
            status_parts.append(f"标题偏差 {a.title_similarity:.0%}")
        status_text = "；".join(status_parts) if status_parts else "正常"
        rows.append([
            a.index,
            _fmt_risk(r.risk_level),
            _truncate(a.site_name, 12),
            _truncate(a.title, 30),
            _fmt_time(a.publish_time),
            _truncate(r.suspected_source, 12),
            r.repost_count,
            _fmt_spread(r.spread_level),
            _fmt_time(r.earliest_spread_time),
            _truncate(status_text, 18),
        ])
    output = tabulate(rows, headers=headers, tablefmt=TABLE_STYLE, showindex=False)
    return output


def print_report(
    results: List[AnalysisResult],
    config: ProjectConfig,
    raw_articles: List[NewsArticle],
) -> str:
    lines = []
    sep = "=" * 78
    lines.append(sep)
    lines.append(f"  舆情传播链路监测报告")
    lines.append(f"  项目名称: {config.project_name}")
    if config.start_time or config.end_time:
        rng = f"{config.start_time.strftime('%Y-%m-%d') if config.start_time else '不限'} ~ {config.end_time.strftime('%Y-%m-%d') if config.end_time else '不限'}"
        lines.append(f"  监测范围: {rng}")
    lines.append(f"  生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(sep)
    lines.append("")
    total = len(raw_articles)
    accessible = sum(1 for a in raw_articles if a.is_accessible)
    inaccessible = total - accessible
    title_changed = sum(1 for a in raw_articles if a.title_changed)
    high = sum(1 for r in results if r.risk_level == RiskLevel.HIGH)
    medium = sum(1 for r in results if r.risk_level == RiskLevel.MEDIUM)
    low = sum(1 for r in results if r.risk_level == RiskLevel.LOW)
    total_reposts = sum(r.repost_count for r in results) // max(1, len({r.article.index: r for r in results}))
    lines.append("📊  数据概览")
    lines.append(f"    提交链接: {total} 篇")
    lines.append(f"    成功访问: {accessible} 篇 ({accessible/total*100:.1f}%)")
    lines.append(f"    访问失败: {inaccessible} 篇")
    lines.append(f"    标题异常: {title_changed} 篇")
    lines.append(f"    话题聚类: {len({r.suspected_source + (r.earliest_spread_time.strftime('%Y%m%d') if r.earliest_spread_time else '') for r in results})} 组")
    lines.append("")
    lines.append("🎯  风险分布")
    lines.append(f"    🔴 高风险: {high} 篇")
    lines.append(f"    🟡 中风险: {medium} 篇")
    lines.append(f"    🟢 低风险: {low} 篇")
    lines.append(f"    平均转载: ~{total_reposts} 篇/话题")
    lines.append("")
    lines.append(sep)
    lines.append("📋  传播链路摘要（按风险排序）")
    lines.append(sep)
    lines.append("")
    lines.append(print_summary_table(results))
    lines.append("")
    high_risk_items = [r for r in results if r.risk_level in (RiskLevel.HIGH, RiskLevel.MEDIUM)]
    if high_risk_items:
        lines.append(sep)
        lines.append("⚠️  中高风险条目详解")
        lines.append(sep)
        lines.append("")
        for i, r in enumerate(high_risk_items, 1):
            a = r.article
            lines.append(f"【{i}】风险: {_fmt_risk(r.risk_level)} | 层级: {_fmt_spread(r.spread_level)}")
            lines.append(f"     站点: {a.site_name} ({a.site_domain})")
            lines.append(f"     标题: {a.title}")
            if a.original_title and a.original_title != a.title:
                lines.append(f"     原标: {a.original_title}")
            lines.append(f"     时间: {_fmt_time(a.publish_time)}")
            lines.append(f"     首发: {r.suspected_source} | 转载数: {r.repost_count}")
            lines.append(f"     链接: {a.url}")
            if not a.is_accessible:
                lines.append(f"     状态: ⚠ 无法访问 ({a.error_message})")
            elif a.title_changed:
                lines.append(f"     状态: ⚠ 标题相似度 {a.title_similarity:.0%}")
            else:
                lines.append(f"     状态: ✓ 正常")
            lines.append("")
    if inaccessible > 0:
        lines.append(sep)
        lines.append("❌  访问失败链接清单")
        lines.append(sep)
        lines.append("")
        failed_rows = []
        for a in raw_articles:
            if not a.is_accessible:
                failed_rows.append([
                    a.index,
                    _truncate(a.site_domain, 25),
                    _truncate(a.original_title or a.title, 30),
                    a.error_message,
                    a.url,
                ])
        if failed_rows:
            lines.append(tabulate(
                failed_rows,
                headers=["#", "域名", "原标题", "错误", "URL"],
                tablefmt=TABLE_STYLE,
                showindex=False,
            ))
        lines.append("")
    if title_changed > 0:
        lines.append(sep)
        lines.append("🔄  标题变化较大条目")
        lines.append(sep)
        lines.append("")
        changed_rows = []
        for a in raw_articles:
            if a.title_changed:
                changed_rows.append([
                    a.index,
                    _truncate(a.site_name, 10),
                    f"{a.title_similarity:.0%}",
                    _truncate(a.original_title, 25),
                    _truncate(a.title, 25),
                ])
        if changed_rows:
            lines.append(tabulate(
                changed_rows,
                headers=["#", "站点", "相似度", "原标题", "当前标题"],
                tablefmt=TABLE_STYLE,
                showindex=False,
            ))
        lines.append("")
    lines.append(sep)
    lines.append(f"  — 报告结束 · {config.project_name} —")
    lines.append(sep)
    return "\n".join(lines)


def save_report(report_text: str, output_path: str) -> None:
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(report_text)

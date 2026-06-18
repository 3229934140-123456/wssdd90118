import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import click
from dateutil import parser as date_parser

from .analyzer import analyze_all, get_high_risk
from .fetcher import fetch_articles_with_progress, load_links
from .models import MediaType, ProjectConfig
from .output import (
    print_high_risk_table,
    print_progress,
    print_report,
    print_summary_table,
    save_report,
)


def _parse_date(ctx, param, value) -> Optional[datetime]:
    if not value:
        return None
    try:
        return date_parser.parse(value)
    except (ValueError, TypeError) as e:
        raise click.BadParameter(f"日期格式错误: {value}，请使用如 2024-01-01 或 2024-01-01 09:00 的格式")


def _validate_media_filter(value: str) -> MediaType:
    mapping = {
        "all": MediaType.ALL,
        "finance": MediaType.FINANCE,
        "local": MediaType.LOCAL,
        "self": MediaType.SELF_MEDIA,
        "self-media": MediaType.SELF_MEDIA,
        "自媒体": MediaType.SELF_MEDIA,
        "财经": MediaType.FINANCE,
        "地方": MediaType.LOCAL,
        "全部": MediaType.ALL,
    }
    return mapping.get(value.lower(), MediaType.ALL)


def _build_config(
    project: str,
    links_file: str,
    start: Optional[datetime],
    end: Optional[datetime],
    media: str,
) -> ProjectConfig:
    if not Path(links_file).exists():
        click.echo(f"[错误] 链接文件不存在: {links_file}", err=True)
        sys.exit(1)
    return ProjectConfig(
        project_name=project,
        links_file=links_file,
        start_time=start,
        end_time=end,
        media_filter=_validate_media_filter(media),
    )


def _run_pipeline(config: ProjectConfig):
    click.echo()
    click.echo(f"▶ 项目: {config.project_name}")
    click.echo(f"▶ 链接清单: {config.links_file}")
    if config.media_filter != MediaType.ALL:
        media_labels = {
            MediaType.FINANCE: "财经媒体",
            MediaType.LOCAL: "地方媒体",
            MediaType.SELF_MEDIA: "自媒体",
        }
        click.echo(f"▶ 媒体筛选: {media_labels.get(config.media_filter, '全部')}")
    if config.start_time or config.end_time:
        s = config.start_time.strftime("%Y-%m-%d %H:%M") if config.start_time else "不限"
        e = config.end_time.strftime("%Y-%m-%d %H:%M") if config.end_time else "不限"
        click.echo(f"▶ 时间范围: {s}  ~  {e}")
    click.echo()
    click.echo("【1/3】加载链接清单...")
    links = load_links(config.links_file)
    if not links:
        click.echo("[错误] 链接文件为空或格式错误", err=True)
        sys.exit(1)
    click.echo(f"    共加载 {len(links)} 条链接")
    click.echo()
    click.echo("【2/3】抓取并解析新闻页面...")
    articles = fetch_articles_with_progress(links, callback=print_progress)
    click.echo()
    ok_cnt = sum(1 for a in articles if a.is_accessible)
    fail_cnt = len(articles) - ok_cnt
    chg_cnt = sum(1 for a in articles if a.title_changed)
    click.echo(f"    完成: ✓{ok_cnt}  ✗{fail_cnt}  标题变化⚠{chg_cnt}")
    click.echo()
    click.echo("【3/3】执行舆情传播分析...")
    results = analyze_all(articles, config)
    click.echo(f"    分析完成: {len(results)} 条记录")
    click.echo()
    return articles, results


@click.group(
    help="""舆情传播链路监测 CLI 工具

面向舆情监测分析师，批量处理新闻链接清单，生成首发识别、转载计数、
传播层级与风险评估结果，输出可直接嵌入日报的文本表格。

示例:
  sentimon summary -p "项目A" -f links.txt
  sentimon highrisk -p "项目B" -f links.xls --start 2024-06-01 --media finance
  sentimon report -p "客户C" -f urls.txt -o report_20240615.txt
""",
    context_settings={"help_option_names": ["-h", "--help"]},
)
@click.version_option(version="1.0.0", prog_name="sentimon")
def cli():
    pass


@cli.command("summary", help="生成链路摘要表（按风险排序）")
@click.option("-p", "--project", required=True, help="项目名称（用于标注输出）")
@click.option("-f", "--file", "links_file", required=True, type=click.Path(), help="链接清单文件（每行一个URL，支持 TAB 分隔后附标题）")
@click.option("--start", callback=_parse_date, default=None, help="监测起始时间，如 2024-06-01 或 2024-06-01 09:00")
@click.option("--end", callback=_parse_date, default=None, help="监测结束时间")
@click.option("--media", type=click.Choice(["all", "finance", "local", "self", "财经", "地方", "自媒体", "全部"], case_sensitive=False),
              default="all", help="媒体类型过滤")
def cmd_summary(project, links_file, start, end, media):
    """生成链路摘要表格"""
    config = _build_config(project, links_file, start, end, media)
    _, results = _run_pipeline(config)
    click.echo("═══════════════════════════════  链路摘要  ═══════════════════════════════")
    click.echo()
    click.echo(print_summary_table(results))
    click.echo()


@cli.command("highrisk", help="筛选并输出中高风险转载条目")
@click.option("-p", "--project", required=True, help="项目名称")
@click.option("-f", "--file", "links_file", required=True, type=click.Path(), help="链接清单文件")
@click.option("--start", callback=_parse_date, default=None, help="监测起始时间")
@click.option("--end", callback=_parse_date, default=None, help="监测结束时间")
@click.option("--media", type=click.Choice(["all", "finance", "local", "self", "财经", "地方", "自媒体", "全部"], case_sensitive=False),
              default="all", help="媒体类型过滤")
@click.option("-l", "--level", type=click.Choice(["high", "medium", "all"]), default="all",
              help="仅显示指定风险等级 (high=仅高, medium=中+高, all=全部中高)")
def cmd_highrisk(project, links_file, start, end, media, level):
    """筛选高风险条目"""
    config = _build_config(project, links_file, start, end, media)
    _, results = _run_pipeline(config)
    high_risk = get_high_risk(results)
    if level == "high":
        from .models import RiskLevel
        high_risk = [r for r in high_risk if r.risk_level == RiskLevel.HIGH]
    elif level == "medium":
        from .models import RiskLevel
        high_risk = [r for r in high_risk if r.risk_level in (RiskLevel.HIGH, RiskLevel.MEDIUM)]
    click.echo("═══════════════════════════  中高风险传播节点  ═══════════════════════════")
    click.echo()
    click.echo(print_high_risk_table(high_risk))
    click.echo()


@cli.command("report", help="导出完整客户报告（含概览/摘要/风险详解/异常清单）")
@click.option("-p", "--project", required=True, help="项目名称")
@click.option("-f", "--file", "links_file", required=True, type=click.Path(), help="链接清单文件")
@click.option("-o", "--output", default=None, type=click.Path(), help="输出文件路径（默认: 项目名_report_YYYYMMDD.txt）")
@click.option("--start", callback=_parse_date, default=None, help="监测起始时间")
@click.option("--end", callback=_parse_date, default=None, help="监测结束时间")
@click.option("--media", type=click.Choice(["all", "finance", "local", "self", "财经", "地方", "自媒体", "全部"], case_sensitive=False),
              default="all", help="媒体类型过滤")
@click.option("--stdout/--no-stdout", default=True, help="是否同时打印到终端")
def cmd_report(project, links_file, output, start, end, media, stdout):
    """导出完整报告"""
    config = _build_config(project, links_file, start, end, media)
    articles, results = _run_pipeline(config)
    report_text = print_report(results, config, articles)
    if output is None:
        ts = datetime.now().strftime("%Y%m%d")
        safe_name = "".join(c for c in project if c.isalnum() or c in ("_", "-")) or "project"
        output = f"{safe_name}_report_{ts}.txt"
    try:
        save_report(report_text, output)
        click.echo(f"✅ 报告已写入: {Path(output).resolve()}")
    except OSError as e:
        click.echo(f"[错误] 写入报告失败: {e}", err=True)
        sys.exit(1)
    click.echo()
    if stdout:
        click.echo(report_text)


def main():
    try:
        cli()
    except KeyboardInterrupt:
        click.echo("\n\n⚠ 用户中断，程序退出。", err=True)
        sys.exit(130)


if __name__ == "__main__":
    main()

"""
快速离线测试脚本 - 验证核心模块的导入和基本逻辑（不触发网络请求）
"""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def test_imports():
    print("=" * 60)
    print("[1/5] 测试模块导入...")
    from sentiment_monitor import (
        NewsArticle, AnalysisResult, ProjectConfig,
        MediaType, RiskLevel, SpreadLevel,
        classify_media, get_site_name,
    )
    from sentiment_monitor import models, config, fetcher, analyzer, output, cli
    print("  ✓ 所有模块导入成功")
    return True


def test_media_classification():
    print()
    print("[2/5] 测试媒体分类...")
    from sentiment_monitor import classify_media, get_site_name, MediaType

    test_cases = [
        ("https://finance.sina.com.cn/article/123", MediaType.FINANCE, "新浪财经"),
        ("https://www.eastmoney.com/a/001", MediaType.FINANCE, "东方财富网"),
        ("https://www.thepaper.cn/newsDetail_1", MediaType.LOCAL, "澎湃新闻"),
        ("https://www.bjd.com.cn/a/test", MediaType.LOCAL, "北京日报"),
        ("https://mp.weixin.qq.com/s/abc", MediaType.SELF_MEDIA, "微信公众号"),
        ("https://www.weibo.com/123", MediaType.SELF_MEDIA, "新浪微博"),
        ("https://36kr.com/p/1234", MediaType.FINANCE, "36氪"),
        ("https://toutiao.com/group/123", MediaType.SELF_MEDIA, "今日头条"),
        ("https://www.xinhuanet.com/xyz", MediaType.LOCAL, "新华网"),
    ]
    from sentiment_monitor import MediaType as MT
    all_ok = True
    for url, expected_type, expected_name in test_cases:
        mtype = classify_media(url)
        sname = get_site_name(url)
        type_ok = mtype == expected_type
        name_ok = expected_name in sname or sname != "未知站点"
        status = "✓" if (type_ok and name_ok) else "✗"
        if not (type_ok and name_ok):
            all_ok = False
        print(f"  {status} {url[:45]:<45} -> {mtype.value:<10} {sname}")
    return all_ok


def test_data_models():
    print()
    print("[3/5] 测试数据模型...")
    from sentiment_monitor import (
        NewsArticle, AnalysisResult, ProjectConfig,
        MediaType, RiskLevel, SpreadLevel,
    )
    a1 = NewsArticle(index=1, url="https://example.com/1", title="测试新闻标题A",
                     site_name="测试站点", site_domain="example.com",
                     media_type=MediaType.FINANCE,
                     publish_time=datetime(2024, 6, 15, 9, 30),
                     is_accessible=True)
    a2 = NewsArticle(index=2, url="https://example.com/2", title="测试新闻标题A转载",
                     site_name="转载站", site_domain="republish.com",
                     media_type=MediaType.SELF_MEDIA,
                     publish_time=datetime(2024, 6, 15, 11, 0),
                     is_accessible=True)
    a3 = NewsArticle(index=3, url="https://invalid.test/broken", title="",
                     site_domain="invalid.test",
                     is_accessible=False, error_message="连接失败")
    r = AnalysisResult(article=a1, suspected_source="测试站点", repost_count=2,
                       spread_level=SpreadLevel.SOURCE, risk_level=RiskLevel.HIGH,
                       summary="疑似首发；同话题3篇")
    cfg = ProjectConfig(project_name="测试项目", links_file="test.txt",
                        start_time=datetime(2024, 6, 1),
                        end_time=datetime(2024, 6, 30),
                        media_filter=MediaType.ALL)
    print(f"  ✓ 文章模型: #{a1.index} {a1.title[:15]}... ({a1.site_name})")
    print(f"  ✓ 分析结果: 风险={r.risk_level.value}, 层级={r.spread_level.value}, 转载={r.repost_count}")
    print(f"  ✓ 项目配置: {cfg.project_name}, {cfg.media_filter.value}")
    return True


def test_clustering_and_analysis():
    print()
    print("[4/5] 测试标题聚类和分析逻辑...")
    from sentiment_monitor.analyzer import (
        cluster_articles, analyze_cluster, filter_by_media,
    )
    from sentiment_monitor import NewsArticle, MediaType

    base_title = "央行宣布下调存款准备金率0.5个百分点释放万亿流动性"
    articles = [
        NewsArticle(index=1, url="https://finance.sina.com.cn/1", title=base_title,
                    site_name="新浪财经", site_domain="finance.sina.com.cn",
                    media_type=MediaType.FINANCE,
                    publish_time=datetime(2024, 6, 15, 9, 0), is_accessible=True),
        NewsArticle(index=2, url="https://www.eastmoney.com/2", title="央行降准0.5% 释放长期资金约1万亿元",
                    site_name="东方财富网", site_domain="www.eastmoney.com",
                    media_type=MediaType.FINANCE,
                    publish_time=datetime(2024, 6, 15, 9, 15), is_accessible=True),
        NewsArticle(index=3, url="https://mp.weixin.qq.com/3", title="深度解读：本次降准的背景和对市场影响",
                    site_name="微信公众号", site_domain="mp.weixin.qq.com",
                    media_type=MediaType.SELF_MEDIA,
                    publish_time=datetime(2024, 6, 15, 10, 30), is_accessible=True),
        NewsArticle(index=4, url="https://www.thepaper.cn/4", title="降准落地 楼市股市债市如何走？",
                    site_name="澎湃新闻", site_domain="www.thepaper.cn",
                    media_type=MediaType.LOCAL,
                    publish_time=datetime(2024, 6, 15, 11, 0), is_accessible=True),
        NewsArticle(index=5, url="https://www.weibo.com/5", title="#央行降准#重磅！官方最新消息来了",
                    site_name="新浪微博", site_domain="www.weibo.com",
                    media_type=MediaType.SELF_MEDIA,
                    publish_time=datetime(2024, 6, 15, 12, 0), is_accessible=True),
        NewsArticle(index=10, url="https://example.com/10", title="另一则无关新闻科技新品发布会",
                    site_name="独立站", site_domain="example.com",
                    publish_time=datetime(2024, 6, 15, 14, 0), is_accessible=True),
        NewsArticle(index=99, url="https://broken.test/x", title="",
                    site_domain="broken.test", is_accessible=False,
                    error_message="请求超时"),
    ]
    clusters = cluster_articles(articles)
    print(f"  ✓ 聚类结果: {len(clusters)} 个话题簇")
    for i, c in enumerate(clusters, 1):
        titles = " | ".join(a.title[:20] for a in c if a.title)
        print(f"    簇{i}: {len(c)} 篇 -> {titles[:60]}")
    all_results = []
    for cluster in clusters:
        all_results.extend(analyze_cluster(cluster))
    from sentiment_monitor.analyzer import get_high_risk
    from sentiment_monitor import RiskLevel
    high = get_high_risk(all_results)
    print(f"  ✓ 分析条目: {len(all_results)}，中高风险: {len(high)}")
    finance_only = filter_by_media(all_results, MediaType.FINANCE)
    self_only = filter_by_media(all_results, MediaType.SELF_MEDIA)
    print(f"  ✓ 媒体筛选: 财经{len(finance_only)}条, 自媒体{len(self_only)}条")
    return len(clusters) >= 2


def test_output_formatting():
    print()
    print("[5/5] 测试输出表格格式化...")
    from sentiment_monitor.output import (
        print_summary_table, print_high_risk_table, print_report,
    )
    from sentiment_monitor import (
        NewsArticle, AnalysisResult, ProjectConfig, SpreadLevel, RiskLevel, MediaType,
    )
    results = [
        AnalysisResult(
            article=NewsArticle(index=1, url="https://finance.sina.com.cn/1",
                                title="央行宣布下调存款准备金率0.5个百分点",
                                site_name="新浪财经", site_domain="finance.sina.com.cn",
                                media_type=MediaType.FINANCE,
                                publish_time=datetime(2024, 6, 15, 9, 0),
                                is_accessible=True),
            suspected_source="新浪财经", repost_count=5,
            spread_level=SpreadLevel.SOURCE, risk_level=RiskLevel.HIGH,
            summary="疑似首发；同话题6篇",
        ),
        AnalysisResult(
            article=NewsArticle(index=2, url="https://mp.weixin.qq.com/2",
                                title="深度解读本次降准影响",
                                site_name="微信公众号", site_domain="mp.weixin.qq.com",
                                media_type=MediaType.SELF_MEDIA,
                                publish_time=datetime(2024, 6, 15, 11, 0),
                                title_changed=True, title_similarity=0.52,
                                is_accessible=True),
            suspected_source="新浪财经", repost_count=5,
            spread_level=SpreadLevel.TIER2, risk_level=RiskLevel.MEDIUM,
            summary="二级传播；同话题6篇；标题偏差52%",
        ),
        AnalysisResult(
            article=NewsArticle(index=3, url="https://broken.test/x",
                                title="", original_title="失败的链接",
                                site_domain="broken.test", is_accessible=False,
                                error_message="连接失败"),
            suspected_source="(无法访问)", repost_count=0,
            spread_level=SpreadLevel.TIER1, risk_level=RiskLevel.LOW,
            summary="访问失败:连接失败",
        ),
    ]
    summary = print_summary_table(results)
    high = print_high_risk_table([r for r in results if r.risk_level != RiskLevel.LOW])
    print("  ✓ 摘要表格生成成功:")
    for line in summary.split("\n")[:8]:
        print(f"    {line}")
    if len(summary.split("\n")) > 8:
        print(f"    ... (共 {len(summary.split(chr(10)))} 行)")
    print(f"  ✓ 高风险表格生成: {len(high)} 字符")
    cfg = ProjectConfig(project_name="测试项目-验证报告", links_file="test.txt",
                        start_time=datetime(2024, 6, 1), end_time=datetime(2024, 6, 30))
    report = print_report(results, cfg, [r.article for r in results])
    report_lines = report.count("\n")
    print(f"  ✓ 完整报告生成: {report_lines} 行, {len(report)} 字符")
    return True


def main():
    print()
    print("╔══════════════════════════════════════════════════════════════╗")
    print("║          sentimon 舆情监测工具 - 离线基础测试                ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    print()
    tests = [
        test_imports,
        test_media_classification,
        test_data_models,
        test_clustering_and_analysis,
        test_output_formatting,
    ]
    passed = 0
    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"  ✗ 异常: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
    print()
    print("=" * 60)
    total = len(tests)
    if passed == total:
        print(f"✅ 全部 {total}/{total} 项测试通过！核心逻辑正常。")
        print()
        print("下一步：")
        print("  1. pip install -r requirements.txt  安装依赖")
        print("  2. pip install -e .                以开发模式安装")
        print("  3. sentimon --help                 查看帮助")
        print("  4. sentimon summary -p 演示项目 -f examples/sample_links.txt  试运行")
    else:
        print(f"❌ {total - passed}/{total} 项测试失败，请检查上方错误。")
        sys.exit(1)


if __name__ == "__main__":
    main()

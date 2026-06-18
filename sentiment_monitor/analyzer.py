import re
from collections import defaultdict
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

from .config import FINANCE_SITES, LOCAL_SITES, SELF_MEDIA_SITES
from .models import (
    AnalysisResult,
    MediaType,
    NewsArticle,
    ProjectConfig,
    RiskLevel,
    SpreadLevel,
)


TITLE_CLUSTER_THRESHOLD = 0.38


def _normalize_title(title: str) -> str:
    if not title:
        return ""
    t = re.sub(r"[\s\-_—–|【】\[\]《》「」『』""''""''，。！？、；：,.;:!?/\\()（）<>〈〉…·#@$%^&*+=~`]", "", title)
    t = re.sub(r"[a-zA-Z0-9]", "", t)
    return t.strip()


def _extract_keywords(text: str, top_n: int = 8) -> set:
    t = _normalize_title(text)
    if not t:
        return set()
    stop = {
        "的", "了", "和", "是", "在", "有", "我", "他", "她", "它", "们", "就", "都", "也",
        "要", "会", "能", "可以", "这", "那", "被", "把", "让", "给", "对", "从", "到", "于",
        "与", "及", "或", "但", "而", "却", "并", "还", "又", "只", "更", "最", "已", "将",
        "正", "新", "大", "小", "多", "少", "来", "去", "上", "下", "中", "为", "着", "过",
        "吗", "呢", "吧", "啊", "呀", "哦", "哈", "嗯", "怎", "什么", "怎么", "如何", "为什么",
        "哪些", "哪个", "这个", "那个", "这些", "那些", "一个", "一些", "一样", "一定",
        "宣布", "发布", "表示", "称", "说", "报道", "消息", "最新", "深度", "一文", "专家",
        "机构", "解读", "分析", "来袭", "来了", "重磅", "快讯", "速读", "聚焦", "关注",
        "回应", "召开", "举行", "启动", "开展", "推进", "落实", "印发", "出台", "落地",
        "影响", "反应", "表现", "走势", "情况", "进展", "动态", "信号", "方向", "趋势",
        "如何", "怎样", "终于", "刚刚", "今日", "昨天", "明天", "本周", "本月", "今年",
        "市场", "板块", "个股", "股价", "指数", "资金", "成交", "投资", "股民",
    }
    words = []
    for n in (3, 2):
        for i in range(len(t) - n + 1):
            w = t[i:i + n]
            if w not in stop and len(w) >= 2:
                words.append(w)
    freq = {}
    for w in words:
        freq[w] = freq.get(w, 0) + 1
    sorted_words = sorted(freq.items(), key=lambda x: (-x[1], -len(x[0])))
    result = set()
    for w, _ in sorted_words:
        skip = False
        for existing in result:
            if w in existing or existing in w:
                skip = True
                break
        if not skip:
            result.add(w)
        if len(result) >= top_n:
            break
    if not result:
        result = set(t[i:i + 2] for i in range(0, len(t) - 1, 2))
    return result


def _title_similarity(t1: str, t2: str) -> float:
    n1, n2 = _normalize_title(t1), _normalize_title(t2)
    if not n1 or not n2:
        return 0.0
    if len(n1) < 3 or len(n2) < 3:
        return 0.0
    if n1 == n2:
        return 1.0
    sm = SequenceMatcher(None, n1, n2)
    ratio = sm.ratio()
    if n1 in n2 or n2 in n1:
        overlap = min(len(n1), len(n2)) / max(len(n1), len(n2))
        ratio = max(ratio, overlap * 0.95)
    kw1 = _extract_keywords(t1, top_n=10)
    kw2 = _extract_keywords(t2, top_n=10)
    if kw1 and kw2:
        common = kw1 & kw2
        union = kw1 | kw2
        kw_ratio = len(common) / max(len(union), 1)
        if common:
            kw_boost = min(len(common), 5) * 0.08
            ratio = max(ratio, kw_ratio + kw_boost)
            min_len = min(len(kw1), len(kw2))
            if min_len >= 2 and len(common) >= 2:
                ratio = max(ratio, 0.55)
            if min_len >= 3 and len(common) >= 3:
                ratio = max(ratio, 0.70)
            if min_len >= 2 and len(common) >= min_len * 0.6:
                ratio = max(ratio, 0.65)
    common_chars = set(n1) & set(n2)
    char_ratio = len(common_chars) / max(len(set(n1) | set(n2)), 1)
    if len(n1) >= 8 and len(n2) >= 8 and char_ratio >= 0.5:
        ratio = max(ratio, char_ratio * 0.75)
    return min(ratio, 1.0)


def cluster_articles(articles: List[NewsArticle]) -> List[List[NewsArticle]]:
    if not articles:
        return []
    accessible = [a for a in articles if a.is_accessible]
    if not accessible:
        return [[a] for a in articles]
    clusters: List[List[NewsArticle]] = []
    used = set()
    for i, art in enumerate(accessible):
        if art.index in used:
            continue
        cluster = [art]
        used.add(art.index)
        for j in range(i + 1, len(accessible)):
            other = accessible[j]
            if other.index in used:
                continue
            sim = _title_similarity(art.title, other.title)
            if sim >= TITLE_CLUSTER_THRESHOLD:
                cluster.append(other)
                used.add(other.index)
        if len(cluster) == 1:
            sim_with_existing = False
            for c in clusters:
                for ca in c:
                    if _title_similarity(art.title, ca.title) >= TITLE_CLUSTER_THRESHOLD:
                        c.append(art)
                        sim_with_existing = True
                        break
                if sim_with_existing:
                    break
            if not sim_with_existing:
                clusters.append(cluster)
        else:
            clusters.append(cluster)
    for a in articles:
        if not a.is_accessible and a.index not in used:
            clusters.append([a])
            used.add(a.index)
    return clusters


def _is_authoritative_source(domain: str) -> bool:
    d = domain.lower()
    if d.startswith("www."):
        d = d[4:]
    auth_sites = {
        "xinhuanet.com", "news.cn", "people.com.cn", "cctv.com",
        "chinadaily.com.cn", "gmw.cn", "cri.cn", "chinanews.com",
        "youth.cn", "ce.cn", "china.com.cn", "takungpao.com",
        "wenweipo.com", "cnr.cn",
        "yicai.com", "21jingji.com", "caixin.com", "nbd.com.cn",
        "cls.cn", "stcn.com", "cnstock.com", "cs.com.cn", "zqrb.cn",
        "thepaper.cn", "bjd.com.cn", "bjnews.com.cn",
        "shobserver.com", "jfdaily.com", "nfdaily.cn",
    }
    if d in auth_sites:
        return True
    for s in auth_sites:
        if d.endswith("." + s):
            return True
    return False


def _source_priority(article: NewsArticle) -> Tuple[int, int]:
    domain = article.site_domain
    p_time = 0
    if article.publish_time:
        p_time = int(article.publish_time.timestamp())
    else:
        p_time = 9999999999
    auth = 100
    if _is_authoritative_source(domain):
        auth = 0
    elif _is_finance_media(domain):
        auth = 30
    elif _is_local_media(domain):
        auth = 50
    elif _is_self_media(domain):
        auth = 80
    return (auth, p_time)


def _is_finance_media(domain: str) -> bool:
    d = domain.lower()
    if d.startswith("www."):
        d = d[4:]
    for s in FINANCE_SITES:
        if d == s or d.endswith("." + s):
            return True
    return False


def _is_local_media(domain: str) -> bool:
    d = domain.lower()
    if d.startswith("www."):
        d = d[4:]
    for s in LOCAL_SITES:
        if d == s or d.endswith("." + s):
            return True
    return False


def _is_self_media(domain: str) -> bool:
    d = domain.lower()
    if d.startswith("www."):
        d = d[4:]
    for s in SELF_MEDIA_SITES:
        if d == s or d.endswith("." + s):
            return True
    return False


def _determine_spread_level(
    article: NewsArticle,
    source_article: NewsArticle,
    all_cluster: List[NewsArticle],
) -> SpreadLevel:
    if article.index == source_article.index:
        return SpreadLevel.SOURCE
    source_domain = urlparse(source_article.url).netloc
    art_domain = urlparse(article.url).netloc
    if _is_self_media(art_domain) and _is_authoritative_source(source_domain):
        return SpreadLevel.TIER2
    if _is_self_media(art_domain) and (
        _is_finance_media(source_domain) or _is_local_media(source_domain)
    ):
        return SpreadLevel.TIER2
    auth_count = sum(1 for a in all_cluster if _is_authoritative_source(a.site_domain) and a.index != source_article.index)
    art_auth = _is_authoritative_source(art_domain)
    if art_auth and auth_count > 0:
        earlier_auth = [a for a in all_cluster if _is_authoritative_source(a.site_domain) and a.index != source_article.index and a.index != article.index]
        if article.publish_time:
            earlier_count = sum(1 for a in earlier_auth if a.publish_time and a.publish_time < article.publish_time)
            if earlier_count >= 2:
                return SpreadLevel.TIER3
    if _is_self_media(art_domain):
        earlier_reposts = [
            a for a in all_cluster
            if a.index != article.index and a.index != source_article.index
            and a.publish_time and article.publish_time and a.publish_time < article.publish_time
        ]
        if len(earlier_reposts) >= 3:
            return SpreadLevel.TIER3
        return SpreadLevel.TIER2
    return SpreadLevel.TIER1


def _assess_risk(
    article: NewsArticle,
    repost_count: int,
    spread_level: SpreadLevel,
    cluster_size: int,
) -> RiskLevel:
    score = 0
    if repost_count >= 20:
        score += 3
    elif repost_count >= 10:
        score += 2
    elif repost_count >= 5:
        score += 1
    if spread_level == SpreadLevel.SOURCE:
        score += 2
    elif spread_level == SpreadLevel.TIER1:
        score += 1
    auth = _is_authoritative_source(article.site_domain)
    finance = _is_finance_media(article.site_domain)
    self_m = _is_self_media(article.site_domain)
    if auth:
        score += 3
    elif finance:
        score += 2
    elif self_m:
        score += 1
    if article.title_changed:
        score += 1
    if cluster_size >= 30:
        score += 2
    elif cluster_size >= 15:
        score += 1
    if score >= 7:
        return RiskLevel.HIGH
    elif score >= 4:
        return RiskLevel.MEDIUM
    return RiskLevel.LOW


def analyze_cluster(cluster: List[NewsArticle]) -> List[AnalysisResult]:
    if not cluster:
        return []
    accessible = [a for a in cluster if a.is_accessible]
    if not accessible:
        results = []
        for a in cluster:
            results.append(AnalysisResult(
                article=a,
                suspected_source="(无法访问)",
                repost_count=0,
                spread_level=SpreadLevel.TIER1,
                risk_level=RiskLevel.LOW,
                summary="链接无法访问，未进行关联分析",
            ))
        return results
    accessible_sorted = sorted(accessible, key=_source_priority)
    source_article = accessible_sorted[0]
    all_times = [a.publish_time for a in accessible if a.publish_time]
    earliest_time = min(all_times) if all_times else None
    if source_article.publish_time and earliest_time:
        time_diff = (earliest_time - source_article.publish_time).total_seconds()
        if time_diff < -3600:
            for a in accessible_sorted:
                if a.publish_time == earliest_time:
                    source_article = a
                    break
    total = len(cluster)
    repost_total = max(total - 1, 0)
    results = []
    for article in cluster:
        spread_lvl = _determine_spread_level(article, source_article, cluster) if article.is_accessible else SpreadLevel.TIER1
        repost_count_for_art = repost_total
        risk = _assess_risk(article, repost_count_for_art, spread_lvl, total) if article.is_accessible else RiskLevel.LOW
        summary_parts = []
        if spread_lvl == SpreadLevel.SOURCE:
            summary_parts.append("疑似首发站点")
        elif spread_lvl == SpreadLevel.TIER1:
            summary_parts.append("一级转载")
        elif spread_lvl == SpreadLevel.TIER2:
            summary_parts.append("二级传播")
        else:
            summary_parts.append("多级传播")
        if total > 1:
            summary_parts.append(f"同话题{total}篇")
        if article.title_changed:
            summary_parts.append(f"标题偏差{article.title_similarity:.0%}")
        if not article.is_accessible:
            summary_parts.append(f"访问失败:{article.error_message}")
        results.append(AnalysisResult(
            article=article,
            suspected_source=source_article.site_name or source_article.site_domain,
            source_domain=source_article.site_domain,
            repost_count=repost_count_for_art,
            earliest_spread_time=earliest_time,
            spread_level=spread_lvl,
            risk_level=risk,
            related_articles=[a for a in cluster if a.index != article.index],
            summary="；".join(summary_parts),
        ))
    return results


def filter_by_media(results: List[AnalysisResult], media_type: MediaType) -> List[AnalysisResult]:
    if media_type == MediaType.ALL:
        return results
    filtered = []
    for r in results:
        if r.article.media_type == media_type:
            filtered.append(r)
            continue
        if media_type == MediaType.FINANCE and _is_finance_media(r.article.site_domain):
            filtered.append(r)
        elif media_type == MediaType.LOCAL and _is_local_media(r.article.site_domain):
            filtered.append(r)
        elif media_type == MediaType.SELF_MEDIA and _is_self_media(r.article.site_domain):
            filtered.append(r)
    return filtered


def filter_by_time_range(
    results: List[AnalysisResult],
    config: ProjectConfig,
) -> List[AnalysisResult]:
    if not config.start_time and not config.end_time:
        return results
    filtered = []
    for r in results:
        t = r.article.publish_time
        if not t:
            filtered.append(r)
            continue
        if config.start_time and t < config.start_time:
            continue
        if config.end_time and t > config.end_time:
            continue
        filtered.append(r)
    return filtered


def analyze_all(articles: List[NewsArticle], config: ProjectConfig) -> List[AnalysisResult]:
    clusters = cluster_articles(articles)
    all_results: List[AnalysisResult] = []
    for cluster in clusters:
        all_results.extend(analyze_cluster(cluster))
    all_results = filter_by_media(all_results, config.media_filter)
    all_results = filter_by_time_range(all_results, config)
    all_results.sort(key=lambda r: (
        -1 if r.risk_level == RiskLevel.HIGH else (0 if r.risk_level == RiskLevel.MEDIUM else 1),
        -r.repost_count,
        r.article.index,
    ))
    return all_results


def get_high_risk(results: List[AnalysisResult]) -> List[AnalysisResult]:
    return [r for r in results if r.risk_level in (RiskLevel.HIGH, RiskLevel.MEDIUM)]

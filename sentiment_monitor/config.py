from typing import Dict, List, Optional
from urllib.parse import urlparse

from .models import MediaType


FINANCE_SITES = {
    "finance.sina.com.cn", "stock.sina.com.cn", "finance.qq.com",
    "finance.163.com", "money.163.com", "finance.people.com.cn",
    "stock.people.com.cn", "finance.eastmoney.com", "www.eastmoney.com",
    "www.21jingji.com", "www.yicai.com", "www.yicai.com",
    "www.caixin.com", "www.ftchinese.com", "www.ce.cn",
    "www.cnstock.com", "www.stcn.com", "www.zqcn.com.cn",
    "www.zqrb.cn", "www.nbd.com.cn", "www.dzwww.com",
    "www.cs.com.cn", "finance.china.com.cn", "money.china.com",
    "finance.jrj.com.cn", "finance.ifeng.com", "finance.toutiao.com",
    "wallstreetcn.com", "www.wallstreetcn.com", "36kr.com", "www.36kr.com",
    "huxiu.com", "www.huxiu.com", "iyiou.com", "www.iyiou.com",
    "cls.cn", "www.cls.cn", "www.chinadaily.com.cn",
}

LOCAL_SITES = {
    "www.bjd.com.cn", "bjnews.com.cn", "www.thepaper.cn",
    "www.shobserver.com", "www.jfdaily.com", "www.nfdaily.cn",
    "www.southcn.com", "www.gd.gov.cn", "www.zjol.com.cn",
    "www.zjnews.com.cn", "www.jxnews.com.cn", "www.jschina.com.cn",
    "www.longhoo.net", "www.xinhuanet.com", "www.news.cn",
    "www.people.com.cn", "www.china.com.cn", "www.cctv.com",
    "news.cctv.com", "www.cnhubei.com", "www.hbnews.com.cn",
    "www.hunantoday.cn", "www.voc.com.cn", "www.hinews.cn",
    "www.gxnews.com.cn", "www.yunnan.cn", "www.gog.com.cn",
    "www.scol.com.cn", "www.newssc.org", "www.chongqingnews.com",
    "www.cqcb.com", "www.cqn.com.cn", "www.sxgov.cn",
    "www.sxnews.cn", "www.gansudaily.com.cn", "www.qhnews.com",
    "www.nxnews.net", "www.tianshannet.com", "www.xjdaily.com",
    "www.nmgnews.com.cn", "www.northnews.cn", "www.dbw.cn",
    "www.jl.gov.cn", "www.chinajilin.com.cn", "www.lnnews.com.cn",
    "www.lnd.com.cn", "www.syd.com.cn", "www.hebnews.cn",
    "www.hebtv.com", "www.shanxi.gov.cn", "www.sxrb.com",
    "www.henandaily.cn", "www.dahe.cn", "www.dahebao.cn",
    "www.sdnews.com.cn", "www.dzwww.com", "www.qdxin.cn",
    "www.ahnews.com.cn", "www.anhuinews.com", "www.yznews.com.cn",
    "www.news.fujian.gov.cn", "www.fjtv.net", "www.jxcn.cn",
}

SELF_MEDIA_SITES = {
    "weixin.qq.com", "mp.weixin.qq.com", "mp.weixin.qq.com",
    "weibo.com", "www.weibo.com", "m.weibo.cn",
    "toutiao.com", "www.toutiao.com", "m.toutiao.com",
    "36kr.com", "www.36kr.com", "huxiu.com", "www.huxiu.com",
    "zhihu.com", "www.zhihu.com", "zhuanlan.zhihu.com",
    "bilibili.com", "www.bilibili.com", "tieba.baidu.com",
    "post.mp.qq.com", "xiaohongshu.com", "www.xiaohongshu.com",
    "douyin.com", "www.douyin.com", "kuaishou.com", "www.kuaishou.com",
    "163.com", "www.163.com", "dy.163.com",
    "sohu.com", "www.sohu.com", "mp.sohu.com",
    "sina.com.cn", "www.sina.com.cn", "blog.sina.com.cn",
    "ifeng.com", "www.ifeng.com", "k.sina.com.cn",
    "baijiahao.baidu.com", "hao.360.cn", "uc.cn",
    "kuaibao.qq.com", "yidianzixun.com", "www.yidianzixun.com",
}


def _get_domain(url: str) -> str:
    try:
        parsed = urlparse(url)
        domain = parsed.netloc
        if domain.startswith("www."):
            domain = domain[4:]
        return domain
    except Exception:
        return ""


def classify_media(url: str) -> MediaType:
    domain = _get_domain(url)
    full_domain = urlparse(url).netloc if url else ""

    for site in FINANCE_SITES:
        if domain == site or full_domain == site or full_domain.endswith("." + site):
            return MediaType.FINANCE

    for site in LOCAL_SITES:
        if domain == site or full_domain == site or full_domain.endswith("." + site):
            return MediaType.LOCAL

    for site in SELF_MEDIA_SITES:
        if domain == site or full_domain == site or full_domain.endswith("." + site):
            return MediaType.SELF_MEDIA

    return MediaType.ALL


def get_site_name(url: str) -> str:
    domain = _get_domain(url)
    site_names = {
        "sina.com.cn": "新浪网", "finance.sina.com.cn": "新浪财经",
        "qq.com": "腾讯网", "finance.qq.com": "腾讯财经",
        "163.com": "网易", "finance.163.com": "网易财经",
        "people.com.cn": "人民网", "finance.people.com.cn": "人民财经",
        "eastmoney.com": "东方财富网", "21jingji.com": "21世纪经济报道",
        "yicai.com": "第一财经", "caixin.com": "财新网",
        "ftchinese.com": "FT中文网", "ce.cn": "中国经济网",
        "cnstock.com": "上海证券报", "stcn.com": "证券时报",
        "zqrb.cn": "证券日报", "nbd.com.cn": "每日经济新闻",
        "cs.com.cn": "中国证券报", "china.com.cn": "中国网",
        "jrj.com.cn": "金融界", "ifeng.com": "凤凰网",
        "wallstreetcn.com": "华尔街见闻", "36kr.com": "36氪",
        "huxiu.com": "虎嗅网", "iyiou.com": "亿欧",
        "cls.cn": "财联社", "chinadaily.com.cn": "中国日报",
        "bjd.com.cn": "北京日报", "bjnews.com.cn": "新京报",
        "thepaper.cn": "澎湃新闻", "shobserver.com": "上观新闻",
        "jfdaily.com": "解放日报", "nfdaily.cn": "南方日报",
        "southcn.com": "南方网", "zjol.com.cn": "浙江在线",
        "jxnews.com.cn": "江西新闻网", "jschina.com.cn": "中国江苏网",
        "longhoo.net": "龙虎网", "xinhuanet.com": "新华网",
        "news.cn": "新华网", "cctv.com": "央视网",
        "cnhubei.com": "荆楚网", "hunantoday.cn": "湖南日报",
        "voc.com.cn": "华声在线", "hinews.cn": "南海网",
        "gxnews.com.cn": "广西新闻网", "yunnan.cn": "云南网",
        "gog.com.cn": "金黔在线", "scol.com.cn": "四川在线",
        "cqcb.com": "重庆晨报", "sxrb.com": "山西日报",
        "dahe.cn": "大河网", "dzwww.com": "大众网",
        "weixin.qq.com": "微信公众号", "mp.weixin.qq.com": "微信公众号",
        "weibo.com": "新浪微博", "toutiao.com": "今日头条",
        "zhihu.com": "知乎", "bilibili.com": "哔哩哔哩",
        "xiaohongshu.com": "小红书", "douyin.com": "抖音",
        "baijiahao.baidu.com": "百家号", "kuaishou.com": "快手",
        "sohu.com": "搜狐", "yidianzixun.com": "一点资讯",
    }
    full_domain = urlparse(url).netloc if url else ""
    return site_names.get(full_domain, site_names.get(domain, domain or "未知站点"))

import re
import sys
from datetime import datetime
from difflib import SequenceMatcher
from typing import List, Optional, Tuple
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from dateutil import parser as date_parser

from .config import classify_media, get_site_name
from .models import NewsArticle


USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
]

TIMEOUT = 15
TITLE_CHANGE_THRESHOLD = 0.6


def load_links(file_path: str) -> List[Tuple[int, str, str]]:
    links = []
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            idx = 0
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                idx += 1
                parts = line.split("\t", 1)
                if len(parts) == 2:
                    url, title = parts[0].strip(), parts[1].strip()
                else:
                    url, title = parts[0].strip(), ""
                if url.startswith("http"):
                    links.append((idx, url, title))
    except FileNotFoundError:
        print(f"[错误] 链接文件不存在: {file_path}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"[错误] 读取链接文件失败: {e}", file=sys.stderr)
        sys.exit(1)
    return links


def _fetch_html(url: str) -> Tuple[Optional[str], Optional[str]]:
    headers = {
        "User-Agent": USER_AGENTS[0],
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip, deflate",
        "Connection": "keep-alive",
    }
    try:
        response = requests.get(url, headers=headers, timeout=TIMEOUT, allow_redirects=True)
        response.encoding = response.apparent_encoding or "utf-8"
        if 200 <= response.status_code < 400:
            return response.text, None
        return None, f"HTTP {response.status_code}"
    except requests.exceptions.Timeout:
        return None, "请求超时"
    except requests.exceptions.ConnectionError:
        return None, "连接失败"
    except requests.exceptions.TooManyRedirects:
        return None, "重定向过多"
    except Exception as e:
        return None, str(e)[:50]


def _extract_title(soup: BeautifulSoup, html: str) -> str:
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
        title = re.sub(r"[_\-|—–].*$", "", title).strip()
        if title:
            return title
    og_title = soup.find("meta", property="og:title")
    if og_title and og_title.get("content"):
        return og_title["content"].strip()
    h1 = soup.find("h1")
    if h1 and h1.get_text(strip=True):
        return h1.get_text(strip=True)
    for cls in ["article-title", "news_title", "title", "headline", "arti-title"]:
        el = soup.find(class_=cls)
        if el and el.get_text(strip=True):
            return el.get_text(strip=True)
    return ""


def _extract_time(soup: BeautifulSoup, html: str, url: str) -> Optional[datetime]:
    time_selectors = [
        ("meta", {"property": "article:published_time"}, "content"),
        ("meta", {"name": "publishdate"}, "content"),
        ("meta", {"name": "pubdate"}, "content"),
        ("meta", {"itemprop": "datePublished"}, "content"),
        ("time", {"itemprop": "datePublished"}, "datetime"),
        ("time", {}, "datetime"),
        ("span", {"class": "time"}, None),
        ("span", {"class": "date"}, None),
        ("span", {"class": "publish-time"}, None),
        ("span", {"class": "pubtime"}, None),
        ("div", {"class": "time"}, None),
        ("div", {"class": "article-info"}, None),
        ("p", {"class": "time"}, None),
        ("em", {"id": "pubtime"}, None),
    ]
    for tag, attrs, attr in time_selectors:
        els = soup.find_all(tag, attrs=attrs) if attrs else soup.find_all(tag)
        for el in els:
            text = ""
            if attr and el.get(attr):
                text = el[attr]
            else:
                text = el.get_text(strip=True)
            if text:
                dt = _parse_time_text(text)
                if dt:
                    return dt
    patterns = [
        r"(\d{4})[-/年\.](\d{1,2})[-/月\.](\d{1,2})[日\s]*(\d{1,2})[:时](\d{1,2})(?:[:分](\d{1,2}))?",
        r"(\d{4})(\d{2})(\d{2})",
        r"发布时间[：:\s]*([^\s<]+)",
        r"发表于[：:\s]*([^\s<]+)",
        r"更新时间[：:\s]*([^\s<]+)",
    ]
    for pat in patterns:
        matches = re.findall(pat, html)
        for m in matches:
            if isinstance(m, tuple):
                text = "".join(m) if len(m) == 3 else "-".join(filter(None, m))
            else:
                text = m
            dt = _parse_time_text(text)
            if dt:
                return dt
    return None


def _parse_time_text(text: str) -> Optional[datetime]:
    text = text.strip()
    if not text or len(text) < 6:
        return None
    text = re.sub(r"[年月]", "-", text)
    text = re.sub(r"[日时分]", ":", text)
    text = re.sub(r"秒$", "", text)
    text = text.rstrip(":-： ")
    try:
        dt = date_parser.parse(text, fuzzy=True)
        if dt.year < 2000 or dt.year > 2100:
            return None
        return dt
    except (ValueError, OverflowError, TypeError):
        pass
    try:
        m = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
        if m:
            return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        pass
    return None


def _extract_content(soup: BeautifulSoup) -> str:
    for cls in ["article-content", "article", "news-content", "content",
                "post-content", "arti-content", "detail-content",
                "news_detail", "text", "detail"]:
        el = soup.find(class_=cls)
        if el:
            paragraphs = el.find_all(["p", "h2", "h3"])
            if paragraphs:
                texts = [p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True)]
                return "\n".join(texts[:20])
    paragraphs = soup.find_all("p")
    if paragraphs:
        texts = [p.get_text(strip=True) for p in paragraphs if len(p.get_text(strip=True)) > 20]
        return "\n".join(texts[:30])
    return ""


def _title_similarity(t1: str, t2: str) -> float:
    t1_clean = re.sub(r"[\s\-_—–|【】\[\]《》「」『』""''，。！？、；：]", "", t1)
    t2_clean = re.sub(r"[\s\-_—–|【】\[\]《》「」『』""''，。！？、；：]", "", t2)
    if not t1_clean or not t2_clean:
        return 0.0
    return SequenceMatcher(None, t1_clean, t2_clean).ratio()


def fetch_article(idx: int, url: str, original_title: str = "") -> NewsArticle:
    article = NewsArticle(
        index=idx,
        url=url,
        original_title=original_title,
        site_domain=urlparse(url).netloc,
        fetch_time=datetime.now(),
        media_type=classify_media(url),
        site_name=get_site_name(url),
    )
    html, error = _fetch_html(url)
    if error:
        article.is_accessible = False
        article.error_message = error
        article.title = original_title or "(无法访问)"
        return article
    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        soup = BeautifulSoup(html, "html.parser")
    article.title = _extract_title(soup, html)
    article.publish_time = _extract_time(soup, html, url)
    article.content = _extract_content(soup)
    if original_title and article.title:
        sim = _title_similarity(original_title, article.title)
        article.title_similarity = sim
        article.title_changed = sim < TITLE_CHANGE_THRESHOLD
    elif not article.title:
        article.title = original_title or "(未提取到标题)"
    return article


def fetch_articles_with_progress(
    links: List[Tuple[int, str, str]],
    callback=None,
) -> List[NewsArticle]:
    total = len(links)
    articles = []
    for i, (idx, url, orig_title) in enumerate(links, 1):
        if callback:
            callback(i, total, idx, url, "开始")
        article = fetch_article(idx, url, orig_title)
        status = "✓"
        if not article.is_accessible:
            status = f"✗ 无法访问({article.error_message})"
        elif article.title_changed:
            status = f"⚠ 标题变化({article.title_similarity:.0%})"
        if callback:
            callback(i, total, idx, url, status)
        articles.append(article)
    return articles

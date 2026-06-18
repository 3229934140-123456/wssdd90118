from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional


class MediaType(Enum):
    ALL = "all"
    FINANCE = "finance"
    LOCAL = "local"
    SELF_MEDIA = "self_media"


class RiskLevel(Enum):
    LOW = "低"
    MEDIUM = "中"
    HIGH = "高"


class SpreadLevel(Enum):
    SOURCE = "首发源"
    TIER1 = "一级传播"
    TIER2 = "二级传播"
    TIER3 = "三级及以下"


@dataclass
class NewsArticle:
    index: int
    url: str
    title: str = ""
    original_title: str = ""
    site_name: str = ""
    site_domain: str = ""
    media_type: MediaType = MediaType.ALL
    publish_time: Optional[datetime] = None
    fetch_time: Optional[datetime] = None
    is_accessible: bool = True
    title_changed: bool = False
    title_similarity: float = 1.0
    error_message: str = ""
    content: str = ""


@dataclass
class AnalysisResult:
    article: NewsArticle
    suspected_source: str = ""
    source_domain: str = ""
    repost_count: int = 0
    earliest_spread_time: Optional[datetime] = None
    spread_level: SpreadLevel = SpreadLevel.TIER1
    risk_level: RiskLevel = RiskLevel.LOW
    related_articles: List[NewsArticle] = field(default_factory=list)
    summary: str = ""


@dataclass
class ProjectConfig:
    project_name: str
    links_file: str
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    media_filter: MediaType = MediaType.ALL

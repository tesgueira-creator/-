"""
XENODATA Analysis - Text Analysis & Intelligence
=================================================
AI-free text analysis, trends, and content intelligence.
"""

# Text Analyzer
try:
    from .text_analyzer import TextAnalyzer, get_text_analyzer

    TEXT_ANALYZER_AVAILABLE = True
except ImportError:
    TEXT_ANALYZER_AVAILABLE = False

# Trend Analysis
try:
    from .trend_analysis import TrendAnalyzer, get_trend_analyzer

    TREND_ANALYSIS_AVAILABLE = True
except ImportError:
    TREND_ANALYSIS_AVAILABLE = False

# Related Articles
try:
    from .related_articles import RelatedArticlesFinder, get_related_finder

    RELATED_ARTICLES_AVAILABLE = True
except ImportError:
    RELATED_ARTICLES_AVAILABLE = False

# Collections Manager
try:
    from .collections_manager import CollectionManager, get_collection_manager

    COLLECTIONS_AVAILABLE = True
except ImportError:
    COLLECTIONS_AVAILABLE = False

# Advanced Filters
try:
    from .advanced_filters import ArticleFilter, get_article_filter

    FILTERS_AVAILABLE = True
except ImportError:
    FILTERS_AVAILABLE = False

# Search Engine
try:
    from .search_engine import SearchEngine, get_search_engine

    SEARCH_AVAILABLE = True
except ImportError:
    SEARCH_AVAILABLE = False

# Analytics Engine
try:
    from .analytics_engine import AnalyticsEngine, get_analytics_engine

    ANALYTICS_AVAILABLE = True
except ImportError:
    ANALYTICS_AVAILABLE = False

# Quality Module
try:
    from .quality import QualityScorer, get_quality_scorer

    QUALITY_AVAILABLE = True
except ImportError:
    QUALITY_AVAILABLE = False

__all__ = [
    "TextAnalyzer",
    "get_text_analyzer",
    "TEXT_ANALYZER_AVAILABLE",
    "TrendAnalyzer",
    "get_trend_analyzer",
    "TREND_ANALYSIS_AVAILABLE",
    "RelatedArticlesFinder",
    "get_related_finder",
    "RELATED_ARTICLES_AVAILABLE",
    "CollectionManager",
    "get_collection_manager",
    "COLLECTIONS_AVAILABLE",
    "ArticleFilter",
    "get_article_filter",
    "FILTERS_AVAILABLE",
    "SearchEngine",
    "get_search_engine",
    "SEARCH_AVAILABLE",
    "AnalyticsEngine",
    "get_analytics_engine",
    "ANALYTICS_AVAILABLE",
    "QualityScorer",
    "get_quality_scorer",
    "QUALITY_AVAILABLE",
]

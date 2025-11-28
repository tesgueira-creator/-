"""
XENODATA Core - Scraping Engine
================================
Core scraping functionality and crawlers.
"""

from .core import scrape_url, fetch_html, clean_text, extract_domain
from .crawler import scrape_standard_sources, load_sources, scrape_source
from .engine import (
    RateLimiter,
    CircuitBreakerManager,
    UserAgentRotator,
    RobotsManager,
)

__all__ = [
    # core.py
    "scrape_url",
    "fetch_html",
    "clean_text",
    "extract_domain",
    # crawler.py
    "scrape_standard_sources",
    "load_sources",
    "scrape_source",
    # engine.py
    "RateLimiter",
    "CircuitBreakerManager",
    "UserAgentRotator",
    "RobotsManager",
]

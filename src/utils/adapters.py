"""
XENODATA SCRAPER - Source Adapters
==================================
Specialized adapters for different website types and UFO report sources.
"""

import re
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup

# Add project root to path
_project_root = Path(__file__).parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

import config
from src.core.engine import (
    fetch_html,
    soup_from_html,
    generate_id,
    extract_domain,
    clean_text,
)
from models import UFOReport, SourceType

logger = logging.getLogger(__name__)


# =============================================================================
# Base Adapter
# =============================================================================


class BaseAdapter:
    """Base class for source adapters."""

    name: str = "Base"
    source_type: SourceType = SourceType.NEWS_SITE

    def __init__(self, source_config: Dict[str, Any] = None):
        self.config = source_config or {}

    def can_handle(self, url: str) -> bool:
        """Check if adapter can handle this URL."""
        return False

    def extract_article_links(self, html: str, base_url: str) -> List[str]:
        """Extract article links from listing page."""
        raise NotImplementedError

    def parse_article(self, html: str, url: str) -> Dict[str, Any]:
        """Parse article from HTML."""
        raise NotImplementedError


# =============================================================================
# MUFON Adapter
# =============================================================================


class MUFONAdapter(BaseAdapter):
    """Adapter for MUFON Case Management System."""

    name = "MUFON"
    source_type = SourceType.UFO_REPORT

    def can_handle(self, url: str) -> bool:
        return "mufoncms.com" in url.lower()

    def parse_reports(self, html: str) -> List[UFOReport]:
        """Parse UFO reports from MUFON last 20 page."""
        reports = []
        soup = soup_from_html(html)

        # Find the table with reports
        tables = soup.find_all("table")

        for table in tables:
            rows = table.find_all("tr")

            for row in rows[1:]:  # Skip header row
                cells = row.find_all("td")

                if len(cells) >= 7:
                    try:
                        case_number = clean_text(cells[0].get_text())
                        date_submitted = clean_text(cells[1].get_text())
                        date_of_event = clean_text(cells[2].get_text())
                        description = clean_text(cells[3].get_text())
                        city = clean_text(cells[4].get_text())
                        state_country = clean_text(cells[5].get_text())
                        attachments_cell = cells[6] if len(cells) > 6 else None

                        # Parse state/country
                        state = ""
                        country = "US"
                        if state_country:
                            parts = state_country.split(",")
                            if len(parts) >= 1:
                                state = parts[0].strip()
                            if len(parts) >= 2:
                                country = parts[1].strip()

                        # Parse attachments
                        attachments = []
                        if attachments_cell:
                            for link in attachments_cell.find_all("a"):
                                href = link.get("href")
                                if href:
                                    attachments.append(href)
                            # Also get text attachments
                            att_text = clean_text(attachments_cell.get_text())
                            if att_text:
                                att_parts = att_text.split()
                                attachments.extend(
                                    [a for a in att_parts if "." in a and len(a) > 4]
                                )

                        if case_number and case_number.isdigit():
                            report = UFOReport(
                                id=f"mufon_{case_number}",
                                source="MUFON",
                                case_number=case_number,
                                date_submitted=date_submitted,
                                date_of_event=date_of_event,
                                location_city=city,
                                location_state=state,
                                location_country=country,
                                short_description=description,
                                description=description,
                                attachments=attachments,
                                scraped_at=datetime.utcnow().isoformat(),
                            )
                            reports.append(report)

                    except Exception as e:
                        logger.debug(f"Error parsing MUFON row: {e}")
                        continue

        logger.info(f"Parsed {len(reports)} MUFON reports")
        return reports

    def scrape(self) -> List[UFOReport]:
        """Scrape MUFON reports."""
        try:
            html = fetch_html(config.MUFON_URL)
            return self.parse_reports(html)
        except Exception as e:
            logger.error(f"Error scraping MUFON: {e}")
            return []


# =============================================================================
# NUFORC Adapter
# =============================================================================


class NUFORCAdapter(BaseAdapter):
    """Adapter for National UFO Reporting Center."""

    name = "NUFORC"
    source_type = SourceType.UFO_REPORT

    def can_handle(self, url: str) -> bool:
        return "nuforc.org" in url.lower()

    def parse_highlights(self, html: str) -> List[UFOReport]:
        """Parse highlighted reports from NUFORC."""
        reports = []
        soup = soup_from_html(html)

        # NUFORC uses tables for listings
        tables = soup.find_all("table")

        for table in tables:
            rows = table.find_all("tr")

            for row in rows:
                cells = row.find_all("td")

                if len(cells) >= 2:
                    try:
                        # First cell usually has date/time
                        date_cell = clean_text(cells[0].get_text())

                        # Second cell has description/summary
                        desc_cell = cells[1]
                        description = clean_text(desc_cell.get_text())

                        # Look for link to full report
                        link = desc_cell.find("a")
                        _report_url = None
                        if link and link.get("href"):
                            _report_url = urljoin(config.NUFORC_URL, link.get("href"))

                        # Parse location from description
                        location_match = re.search(r"\(([^)]+)\)", description)
                        location = ""
                        if location_match:
                            location = location_match.group(1)

                        if description:
                            report_id = generate_id(
                                f"nuforc_{date_cell}_{description[:50]}"
                            )

                            report = UFOReport(
                                id=report_id,
                                source="NUFORC",
                                date_submitted=date_cell,
                                date_of_event=date_cell,
                                description=description,
                                short_description=description[:200],
                                location_city=location,
                                scraped_at=datetime.utcnow().isoformat(),
                                raw_data=str(row),
                            )
                            reports.append(report)

                    except Exception as e:
                        logger.debug(f"Error parsing NUFORC row: {e}")
                        continue

        logger.info(f"Parsed {len(reports)} NUFORC reports")
        return reports

    def scrape_webreports(self) -> List[UFOReport]:
        """Scrape from NUFORC web reports section."""
        reports = []

        try:
            html = fetch_html(config.NUFORC_WEBREPORTS_URL)
            soup = soup_from_html(html)

            # Find links to date-based report pages
            links = soup.find_all("a")
            date_links = []

            for link in links:
                href = link.get("href", "")
                if "ndxe" in href or "ndxs" in href:
                    full_url = urljoin(config.NUFORC_WEBREPORTS_URL, href)
                    date_links.append(full_url)

            # Scrape first few pages
            for url in date_links[:5]:
                try:
                    page_html = fetch_html(url)
                    page_reports = self.parse_report_page(page_html, url)
                    reports.extend(page_reports)
                except Exception as e:
                    logger.error(f"Error scraping NUFORC page {url}: {e}")
                    continue

        except Exception as e:
            logger.error(f"Error scraping NUFORC web reports: {e}")

        return reports

    def parse_report_page(self, html: str, base_url: str) -> List[UFOReport]:
        """Parse individual report listing page."""
        reports = []
        soup = soup_from_html(html)

        # Find report links
        links = soup.find_all("a")

        for link in links:
            href = link.get("href", "")
            if "webreports" in href and href.endswith(".html"):
                try:
                    text = clean_text(link.get_text())

                    if text and len(text) > 10:
                        report_id = generate_id(f"nuforc_{href}")

                        report = UFOReport(
                            id=report_id,
                            source="NUFORC",
                            short_description=text[:200],
                            description=text,
                            scraped_at=datetime.utcnow().isoformat(),
                        )
                        reports.append(report)

                except Exception as e:
                    logger.debug(f"Error parsing NUFORC link: {e}")
                    continue

        return reports

    def scrape(self) -> List[UFOReport]:
        """Scrape NUFORC reports."""
        try:
            html = fetch_html(config.NUFORC_URL)
            return self.parse_highlights(html)
        except Exception as e:
            logger.error(f"Error scraping NUFORC: {e}")
            return []


# =============================================================================
# WordPress Adapter
# =============================================================================


class WordPressAdapter(BaseAdapter):
    """Adapter for WordPress-based sites."""

    name = "WordPress"
    source_type = SourceType.NEWS_SITE

    def can_handle(self, url: str) -> bool:
        # Check common WordPress indicators
        try:
            html = fetch_html(url)
            indicators = [
                "wp-content",
                "wordpress",
                "wp-json",
                "entry-content",
                "wp-block",
            ]
            html_lower = html.lower()
            return any(ind in html_lower for ind in indicators)
        except Exception:
            return False

    def extract_article_links(self, html: str, base_url: str) -> List[str]:
        """Extract article links from WordPress listing."""
        soup = soup_from_html(html)
        urls = []

        # WordPress common selectors
        selectors = [
            "article h2 a",
            ".entry-title a",
            ".post-title a",
            "h2.title a",
            '.hentry a[rel="bookmark"]',
            ".post a.more-link",
        ]

        for selector in selectors:
            for link in soup.select(selector):
                href = link.get("href")
                if href:
                    full_url = urljoin(base_url, href)
                    if full_url not in urls:
                        urls.append(full_url)

        return urls

    def get_next_page_url(self, html: str, base_url: str) -> Optional[str]:
        """Get next page URL for pagination."""
        soup = soup_from_html(html)

        selectors = [
            ".nav-links .next",
            ".pagination .next",
            "a.next",
            'a[rel="next"]',
            ".older-posts a",
        ]

        for selector in selectors:
            link = soup.select_one(selector)
            if link and link.get("href"):
                return urljoin(base_url, link.get("href"))

        return None


# =============================================================================
# Blogger Adapter
# =============================================================================


class BloggerAdapter(BaseAdapter):
    """Adapter for Blogger/Blogspot sites."""

    name = "Blogger"
    source_type = SourceType.NEWS_SITE

    def can_handle(self, url: str) -> bool:
        return "blogspot" in url.lower() or "blogger" in url.lower()

    def extract_article_links(self, html: str, base_url: str) -> List[str]:
        """Extract article links from Blogger listing."""
        soup = soup_from_html(html)
        urls = []

        selectors = [
            ".post-title a",
            "h3.post-title a",
            ".entry-title a",
            ".blog-posts h2 a",
        ]

        for selector in selectors:
            for link in soup.select(selector):
                href = link.get("href")
                if href:
                    full_url = urljoin(base_url, href)
                    if full_url not in urls:
                        urls.append(full_url)

        return urls

    def get_next_page_url(self, html: str, base_url: str) -> Optional[str]:
        """Get next page URL for Blogger pagination."""
        soup = soup_from_html(html)

        link = soup.select_one(".blog-pager-older-link")
        if link and link.get("href"):
            return link.get("href")

        return None


# =============================================================================
# Generic News Adapter
# =============================================================================


class GenericNewsAdapter(BaseAdapter):
    """Generic adapter for news sites."""

    name = "Generic"
    source_type = SourceType.NEWS_SITE

    def can_handle(self, url: str) -> bool:
        return True  # Fallback adapter

    def extract_article_links(
        self, html: str, base_url: str, selector: str = None
    ) -> List[str]:
        """Extract article links using provided or auto-detected selectors."""
        soup = soup_from_html(html)
        urls = []

        if selector:
            for link in soup.select(selector):
                href = link.get("href")
                if href:
                    full_url = urljoin(base_url, href)
                    if self._is_article_url(full_url, base_url):
                        urls.append(full_url)
        else:
            # Auto-detect article links
            selectors = [
                "article a",
                ".news-item a",
                ".article-card a",
                ".post a",
                "h2 a",
                "h3 a",
                ".headline a",
            ]

            for sel in selectors:
                for link in soup.select(sel):
                    href = link.get("href")
                    if href:
                        full_url = urljoin(base_url, href)
                        if (
                            self._is_article_url(full_url, base_url)
                            and full_url not in urls
                        ):
                            urls.append(full_url)

        return urls

    def _is_article_url(self, url: str, base_url: str) -> bool:
        """Check if URL appears to be an article."""
        url_lower = url.lower()

        # Skip non-article patterns
        skip_patterns = [
            "/tag/",
            "/tags/",
            "/category/",
            "/categories/",
            "/author/",
            "/page/",
            "/search",
            "/contact",
            "/about",
            "/privacy",
            "/terms",
            "#",
            "javascript:",
            ".jpg",
            ".png",
            ".gif",
            ".pdf",
            "facebook.com",
            "twitter.com",
            "instagram.com",
        ]

        for pattern in skip_patterns:
            if pattern in url_lower:
                return False

        # Check domain matches
        base_domain = extract_domain(base_url)
        url_domain = extract_domain(url)

        return base_domain in url_domain or url_domain in base_domain


# =============================================================================
# RSS Feed Adapter
# =============================================================================


class RSSFeedAdapter(BaseAdapter):
    """Adapter for RSS feeds."""

    name = "RSS"
    source_type = SourceType.RSS_FEED

    def can_handle(self, url: str) -> bool:
        return "feed" in url.lower() or "rss" in url.lower()

    def parse_feed(self, xml: str) -> List[Dict[str, Any]]:
        """Parse RSS feed."""
        try:
            import feedparser

            feed = feedparser.parse(xml)

            articles = []
            for entry in feed.entries:
                article = {
                    "id": generate_id(entry.get("link", "")),
                    "url": entry.get("link", ""),
                    "title": entry.get("title", ""),
                    "content": entry.get("summary", ""),
                    "published_date": entry.get("published", ""),
                    "author": entry.get("author", ""),
                    "tags": [t.term for t in entry.get("tags", [])],
                }
                articles.append(article)

            return articles

        except ImportError:
            logger.warning(
                "feedparser not installed. " "Install with: pip install feedparser"
            )
            return []
        except Exception as e:
            logger.error(f"Error parsing RSS feed: {e}")
            return []


# =============================================================================
# Adapter Registry
# =============================================================================


class AdapterRegistry:
    """Registry for managing source adapters."""

    def __init__(self):
        self.adapters: List[BaseAdapter] = [
            MUFONAdapter(),
            NUFORCAdapter(),
            WordPressAdapter(),
            BloggerAdapter(),
            RSSFeedAdapter(),
            GenericNewsAdapter(),  # Fallback
        ]

    def get_adapter(self, url: str) -> BaseAdapter:
        """Get appropriate adapter for URL."""
        for adapter in self.adapters:
            if adapter.can_handle(url):
                return adapter
        return self.adapters[-1]  # Return generic adapter

    def get_ufo_adapters(self) -> List[BaseAdapter]:
        """Get all UFO report adapters."""
        return [a for a in self.adapters if a.source_type == SourceType.UFO_REPORT]

    def register(self, adapter: BaseAdapter):
        """Register a new adapter."""
        # Insert before generic adapter
        self.adapters.insert(-1, adapter)


# Global registry instance
adapter_registry = AdapterRegistry()


# =============================================================================
# Convenience Functions
# =============================================================================


def scrape_ufo_reports() -> Dict[str, List[UFOReport]]:
    """Scrape UFO reports from all sources."""
    results = {}

    # MUFON
    try:
        mufon = MUFONAdapter()
        results["mufon"] = mufon.scrape()
        logger.info(f"MUFON: {len(results['mufon'])} reports")
    except Exception as e:
        logger.error(f"MUFON scraping failed: {e}")
        results["mufon"] = []

    # NUFORC
    try:
        nuforc = NUFORCAdapter()
        results["nuforc"] = nuforc.scrape()
        logger.info(f"NUFORC: {len(results['nuforc'])} reports")
    except Exception as e:
        logger.error(f"NUFORC scraping failed: {e}")
        results["nuforc"] = []

    return results


def get_adapter_for_source(source: Dict[str, Any]) -> BaseAdapter:
    """Get adapter for a source configuration."""
    url = source.get("list_url", "")
    source_type = source.get("source_type", "news_site")

    if source_type == "ufo_report":
        if "mufon" in url.lower():
            return MUFONAdapter(source)
        elif "nuforc" in url.lower():
            return NUFORCAdapter(source)

    return adapter_registry.get_adapter(url)

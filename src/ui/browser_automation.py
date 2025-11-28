"""
XENODATA SCRAPER - Browser Automation Module
=============================================
Playwright integration for JavaScript-rendered sites.
"""

import asyncio
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from urllib.parse import urlparse

from config import DATA_DIR, USER_AGENTS

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    """Return current UTC timestamp in ISO format."""
    return datetime.utcnow().isoformat()


# =============================================================================
# Configuration
# =============================================================================

SCRAPED_DATA_DIR = DATA_DIR  # Backwards compatibility alias

BROWSER_CONFIG = {
    "headless": os.environ.get("BROWSER_HEADLESS", "true").lower() == "true",
    "timeout": int(os.environ.get("BROWSER_TIMEOUT", "30000")),  # ms
    "viewport": {
        "width": int(os.environ.get("BROWSER_WIDTH", "1920")),
        "height": int(os.environ.get("BROWSER_HEIGHT", "1080")),
    },
    "slow_mo": int(os.environ.get("BROWSER_SLOWMO", "0")),  # ms
    "proxy": os.environ.get("BROWSER_PROXY", None),
}


class BrowserType(Enum):
    """Browser types."""

    CHROMIUM = "chromium"
    FIREFOX = "firefox"
    WEBKIT = "webkit"


class WaitStrategy(Enum):
    """Page wait strategies."""

    LOAD = "load"  # Wait for load event
    DOMCONTENTLOADED = "domcontentloaded"  # Wait for DOM ready
    NETWORKIDLE = "networkidle"  # Wait for network idle
    COMMIT = "commit"  # Wait for first byte


@dataclass
class PageContent:
    """Extracted page content."""

    url: str
    title: str
    html: str
    text: str

    # Metadata
    status_code: int = 200
    final_url: str = ""
    load_time_ms: float = 0
    timestamp: str = field(default_factory=_now_iso)

    # Extracted data
    links: List[str] = field(default_factory=list)
    images: List[Dict[str, str]] = field(default_factory=list)
    scripts: List[str] = field(default_factory=list)

    # Screenshots
    screenshot: Optional[bytes] = None
    full_page_screenshot: Optional[bytes] = None

    # JavaScript results
    js_results: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:  # noqa: E501
        return {
            "url": self.url,
            "title": self.title,
            "final_url": self.final_url,
            "status_code": self.status_code,
            "load_time_ms": self.load_time_ms,
            "timestamp": self.timestamp,
            "text_length": len(self.text),
            "html_length": len(self.html),
            "link_count": len(self.links),
            "image_count": len(self.images),
        }


@dataclass
class ScrapeTask:
    """Browser scraping task."""

    url: str

    # Options
    wait_strategy: WaitStrategy = WaitStrategy.NETWORKIDLE
    wait_selector: Optional[str] = None  # Wait for specific element
    wait_timeout: int = 30000  # ms

    # Actions before extraction
    scroll_to_bottom: bool = False
    click_selectors: List[str] = field(default_factory=list)
    fill_inputs: Dict[str, str] = field(default_factory=dict)

    # What to extract
    extract_text: bool = True
    extract_links: bool = True
    extract_images: bool = True
    take_screenshot: bool = False
    take_full_screenshot: bool = False

    # JavaScript to run
    js_scripts: Dict[str, str] = field(default_factory=dict)

    # Custom selectors
    content_selector: Optional[str] = None
    title_selector: Optional[str] = None

    # Headers and cookies
    headers: Dict[str, str] = field(default_factory=dict)
    cookies: List[Dict[str, Any]] = field(default_factory=list)

    # Authentication
    username: Optional[str] = None
    password: Optional[str] = None
    auth_url: Optional[str] = None


@dataclass
class BrowserSession:
    """Browser session state."""

    id: str
    browser_type: BrowserType
    created_at: str = field(default_factory=_now_iso)
    pages_visited: int = 0
    total_time_ms: float = 0
    errors: List[str] = field(default_factory=list)


# =============================================================================
# Browser Automation Engine
# =============================================================================


class BrowserAutomation:
    """
    Browser automation using Playwright.
    Handles JavaScript-rendered pages that can't be scraped with requests.
    """

    def __init__(
        self,
        browser_type: BrowserType = BrowserType.CHROMIUM,
        headless: bool = True,
        **kwargs,
    ):
        self.browser_type = browser_type
        if headless is not None:
            self.headless = headless
        else:
            self.headless = BROWSER_CONFIG["headless"]
        self.config = {**BROWSER_CONFIG, **kwargs}

        self._playwright = None
        self._browser = None
        self._context = None

        self._session: Optional[BrowserSession] = None
        self._user_agent_index = 0

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.stop()

    async def start(self):
        """Start browser."""
        try:
            # Playwright may not provide type stubs in all environments
            from playwright.async_api import async_playwright  # type: ignore
        except ImportError:
            msg = (
                "Playwright not installed. "
                "Run: pip install playwright && playwright install"
            )
            logger.error(msg)
            raise ImportError(msg)

        self._playwright = await async_playwright().start()

        # Get browser launcher
        if self.browser_type == BrowserType.CHROMIUM:
            launcher = self._playwright.chromium
        elif self.browser_type == BrowserType.FIREFOX:
            launcher = self._playwright.firefox
        else:
            launcher = self._playwright.webkit

        # Launch browser
        launch_options = {
            "headless": self.headless,
            "slow_mo": self.config.get("slow_mo", 0),
        }

        if self.config.get("proxy"):
            launch_options["proxy"] = {"server": self.config["proxy"]}

        self._browser = await launcher.launch(**launch_options)

        # Create context
        default_viewport = {"width": 1920, "height": 1080}
        context_options = {
            "viewport": self.config.get("viewport", default_viewport),
            "user_agent": self._get_user_agent(),
        }

        self._context = await self._browser.new_context(**context_options)

        # Create session
        import secrets

        self._session = BrowserSession(
            id=secrets.token_urlsafe(8), browser_type=self.browser_type
        )

        logger.info(f"Browser started: {self.browser_type.value}")

    async def stop(self):
        """Stop browser."""
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

        logger.info("Browser stopped")

    def _get_user_agent(self) -> str:
        """Get rotating user agent."""
        if USER_AGENTS:
            ua = USER_AGENTS[self._user_agent_index % len(USER_AGENTS)]
            self._user_agent_index += 1
            return ua
        return "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0"

    async def scrape(self, task: ScrapeTask) -> PageContent:
        """
        Scrape a page with full browser rendering.

        Args:
            task: Scrape task configuration

        Returns:
            PageContent with extracted data
        """
        if not self._browser:
            await self.start()

        start_time = datetime.utcnow()
        if self._context is None:
            raise RuntimeError("Browser context not initialized")
        page = await self._context.new_page()  # type: ignore[union-attr]

        try:
            # Set headers
            if task.headers:
                await page.set_extra_http_headers(task.headers)

            # Set cookies
            if task.cookies:
                await self._context.add_cookies(task.cookies)  # type: ignore

            # Navigate
            response = await page.goto(
                task.url,
                wait_until=task.wait_strategy.value,
                timeout=task.wait_timeout,
            )

            # Wait for specific selector if provided
            if task.wait_selector:
                await page.wait_for_selector(
                    task.wait_selector, timeout=task.wait_timeout
                )

            # Perform actions
            await self._perform_actions(page, task)

            # Extract content
            content = await self._extract_content(page, task)

            # Calculate load time
            end_time = datetime.utcnow()
            elapsed = (end_time - start_time).total_seconds()
            content.load_time_ms = elapsed * 1000
            content.status_code = response.status if response else 200
            content.final_url = page.url

            # Update session
            if self._session:
                self._session.pages_visited += 1
                self._session.total_time_ms += content.load_time_ms

            return content

        except Exception as e:
            logger.error(f"Scrape failed for {task.url}: {e}")
            if self._session:
                self._session.errors.append(str(e))

            return PageContent(
                url=task.url,
                title="Error",
                html="",
                text="",
                status_code=500,
            )

        finally:
            await page.close()

    async def _perform_actions(self, page, task: ScrapeTask):
        """Perform pre-extraction actions."""
        # Scroll to bottom (for infinite scroll)
        if task.scroll_to_bottom:
            await self._scroll_to_bottom(page)

        # Click elements
        for selector in task.click_selectors:
            try:
                await page.click(selector, timeout=5000)
                await page.wait_for_timeout(500)  # Wait for any animations
            except Exception as e:
                logger.warning(f"Click failed for {selector}: {e}")

        # Fill inputs
        for selector, value in task.fill_inputs.items():
            try:
                await page.fill(selector, value)
            except Exception as e:
                logger.warning(f"Fill failed for {selector}: {e}")

    async def _scroll_to_bottom(self, page, max_scrolls: int = 10):
        """Scroll to bottom of page for infinite scroll."""
        scroll_js = "window.scrollTo(0, document.body.scrollHeight)"
        height_js = "document.body.scrollHeight"
        for _ in range(max_scrolls):
            previous_height = await page.evaluate(height_js)

            await page.evaluate(scroll_js)
            await page.wait_for_timeout(1000)

            current_height = await page.evaluate(height_js)

            if current_height == previous_height:
                break

    async def _extract_content(self, page, task: ScrapeTask) -> PageContent:
        """Extract content from page."""
        # Get basic content
        title = await page.title()
        html = await page.content()

        # Get text
        text = ""
        if task.extract_text:
            if task.content_selector:
                try:
                    element = await page.query_selector(task.content_selector)
                    if element:
                        text = await element.inner_text()
                except Exception:
                    pass

            if not text:
                text = await page.inner_text("body")

        # Get custom title
        if task.title_selector:
            try:
                element = await page.query_selector(task.title_selector)
                if element:
                    title = await element.inner_text()
            except Exception:
                pass

        # Extract links
        links = []
        if task.extract_links:
            links = await page.evaluate(
                """
                () => Array.from(document.querySelectorAll('a[href]'))
                    .map(a => a.href)
                    .filter(href => href.startsWith('http'))
            """
            )

        # Extract images
        images = []
        if task.extract_images:
            images = await page.evaluate(
                """
                () => Array.from(document.querySelectorAll('img'))
                    .map(img => ({
                        src: img.src,
                        alt: img.alt || '',
                        width: img.naturalWidth,
                        height: img.naturalHeight
                    }))
                    .filter(img => img.src)
            """
            )

        # Run custom JavaScript
        js_results = {}
        for name, script in task.js_scripts.items():
            try:
                result = await page.evaluate(script)
                js_results[name] = result
            except Exception as e:
                js_results[name] = {"error": str(e)}

        # Screenshots
        screenshot = None
        full_screenshot = None

        if task.take_screenshot:
            screenshot = await page.screenshot()

        if task.take_full_screenshot:
            full_screenshot = await page.screenshot(full_page=True)

        return PageContent(
            url=task.url,
            title=title,
            html=html,
            text=text,
            links=links,
            images=images,
            js_results=js_results,
            screenshot=screenshot,
            full_page_screenshot=full_screenshot,
        )

    async def scrape_multiple(
        self, tasks: List[ScrapeTask], concurrency: int = 3
    ) -> List[PageContent]:
        """Scrape multiple pages with concurrency control."""
        results = []
        semaphore = asyncio.Semaphore(concurrency)

        async def limited_scrape(task):
            async with semaphore:
                return await self.scrape(task)

        results = await asyncio.gather(
            *[limited_scrape(task) for task in tasks], return_exceptions=True
        )

        # Convert exceptions to error content
        processed = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                processed.append(
                    PageContent(
                        url=tasks[i].url,
                        title="Error",
                        html="",
                        text="",
                        status_code=500,
                    )
                )
            else:
                processed.append(result)  # type: ignore[arg-type]

        return processed


# =============================================================================
# Site-Specific Scrapers
# =============================================================================


class UFOStalkerScraper:
    """
    Scraper for UFO Stalker (JavaScript-heavy site).

    UFO Stalker uses React and loads sightings dynamically.
    """

    def __init__(self, browser: Optional[BrowserAutomation] = None):
        self.browser = browser
        self._own_browser = browser is None

    async def __aenter__(self):
        if self._own_browser:
            self.browser = BrowserAutomation()
            await self.browser.start()
        return self

    async def __aexit__(self, *args):
        if self._own_browser and self.browser:
            await self.browser.stop()

    async def get_sightings(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get UFO sightings from UFO Stalker."""
        js_code = """
            () => {
                const cards = document.querySelectorAll('.sighting-card');
                return Array.from(cards).map(card => {
                    const qs = (sel) => card.querySelector(sel);
                    return {
                        title: qs('.sighting-title')?.textContent || '',
                        date: qs('.sighting-date')?.textContent || '',
                        location: qs('.sighting-location')?.textContent || '',
                        description: qs('.sighting-desc')?.textContent || '',
                        link: qs('a')?.href || ''
                    };
                });
            }
        """
        task = ScrapeTask(
            url="https://ufostalker.com/",
            wait_strategy=WaitStrategy.NETWORKIDLE,
            wait_selector=".sighting-card",
            scroll_to_bottom=True,
            js_scripts={"sightings": js_code},
        )

        if self.browser is None:
            return []
        content = await self.browser.scrape(task)
        sightings = content.js_results.get("sightings", [])

        return sightings[:limit]


class PhantomsMonstersScraper:
    """
    Scraper for Phantoms and Monsters blog.

    Uses JavaScript for some dynamic content.
    """

    def __init__(self, browser: Optional[BrowserAutomation] = None):
        self.browser = browser
        self._own_browser = browser is None

    async def __aenter__(self):
        if self._own_browser:
            self.browser = BrowserAutomation()
            await self.browser.start()
        return self

    async def __aexit__(self, *args):
        if self._own_browser and self.browser:
            await self.browser.stop()

    async def get_articles(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Get articles from Phantoms and Monsters."""
        js_code = """
            () => {
                const posts = document.querySelectorAll('article.post');
                return Array.from(posts).map(post => {
                    const qs = (sel) => post.querySelector(sel);
                    const txt = (sel) => qs(sel)?.textContent?.trim() || '';
                    return {
                        title: txt('.post-title a'),
                        url: qs('.post-title a')?.href || '',
                        date: txt('.post-date'),
                        excerpt: txt('.post-body').slice(0, 500),
                        image: qs('img')?.src || ''
                    };
                });
            }
        """
        task = ScrapeTask(
            url="https://www.phantomsandmonsters.com/",
            wait_strategy=WaitStrategy.NETWORKIDLE,
            wait_selector="article",
            js_scripts={"articles": js_code},
        )

        if self.browser is None:
            return []
        content = await self.browser.scrape(task)
        articles = content.js_results.get("articles", [])

        return articles[:limit]


class DynamicNewsScraper:
    """
    Generic scraper for JavaScript-rendered news sites.
    """

    def __init__(
        self,
        browser: Optional[BrowserAutomation] = None,
        article_selector: str = "article",
        title_selector: str = "h1, h2, .title",
        link_selector: str = "a",
        date_selector: str = ".date, time, .timestamp",
        content_selector: str = ".content, .body, p",
    ):
        self.browser = browser
        self._own_browser = browser is None

        self.article_selector = article_selector
        self.title_selector = title_selector
        self.link_selector = link_selector
        self.date_selector = date_selector
        self.content_selector = content_selector

    async def __aenter__(self):
        if self._own_browser:
            self.browser = BrowserAutomation()
            await self.browser.start()
        return self

    async def __aexit__(self, *args):
        if self._own_browser and self.browser:
            await self.browser.stop()

    async def scrape_listing(
        self,
        url: str,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """Scrape article listings from a page."""
        art_sel = self.article_selector
        title_sel = self.title_selector
        link_sel = self.link_selector
        date_sel = self.date_selector
        content_sel = self.content_selector
        js_script = f"""
            () => {{
                const articles = document.querySelectorAll('{art_sel}');
                return Array.from(articles).slice(0, {limit}).map(article => {{
                    const title = article.querySelector('{title_sel}');
                    const link = article.querySelector('{link_sel}');
                    const date = article.querySelector('{date_sel}');
                    const content = article.querySelector('{content_sel}');
                    const dtext = date?.textContent?.trim();
                    const dattr = date?.getAttribute('datetime');
                    return {{
                        title: title?.textContent?.trim() || '',
                        url: link?.href || '',
                        date: dtext || dattr || '',
                        excerpt: content?.textContent?.trim()
                            .slice(0, 500) || ''
                    }};
                }});
            }}
        """

        task = ScrapeTask(
            url=url,
            wait_strategy=WaitStrategy.NETWORKIDLE,
            wait_selector=self.article_selector,
            js_scripts={"articles": js_script},
        )

        if self.browser is None:
            return []
        content = await self.browser.scrape(task)
        return content.js_results.get("articles", [])

    async def scrape_article(self, url: str) -> Dict[str, Any]:
        """Scrape a single article page."""
        date_sel = self.date_selector
        js_script = f"""
            () => {{
                const date = document.querySelector('{date_sel}');
                const author = document.querySelector('.author, .byline');
                const tags = document.querySelectorAll('.tag, .category');
                const dtext = date?.textContent?.trim();
                const dattr = date?.getAttribute('datetime');
                return {{
                    date: dtext || dattr || '',
                    author: author?.textContent?.trim() || '',
                    tags: Array.from(tags).map(t => t.textContent?.trim())
                }};
            }}
        """
        task = ScrapeTask(
            url=url,
            wait_strategy=WaitStrategy.NETWORKIDLE,
            extract_text=True,
            extract_images=True,
            content_selector=self.content_selector,
            title_selector=self.title_selector,
            js_scripts={"metadata": js_script},
        )

        if self.browser is None:
            return {}
        content = await self.browser.scrape(task)
        metadata = content.js_results.get("metadata", {})

        return {
            "url": content.final_url or url,
            "title": content.title,
            "content": content.text,
            "html": content.html,
            "date": metadata.get("date", ""),
            "author": metadata.get("author", ""),
            "tags": metadata.get("tags", []),
            "images": content.images,
            "load_time_ms": content.load_time_ms,
        }


# =============================================================================
# Integration Helper
# =============================================================================


class BrowserScraperIntegration:
    """
    Integrates browser automation with the main scraper engine.
    """

    # Sources that require browser automation
    JS_RENDERED_SOURCES = [
        "ufostalker.com",
        "phantomsandmonsters.com",
        "openminds.tv",
        "theblackvault.com",
    ]

    def __init__(self):
        self._browser: Optional[BrowserAutomation] = None
        self._scrapers: Dict[str, Any] = {}

    async def start(self):
        """Start browser for JS-rendered sources."""
        self._browser = BrowserAutomation(headless=True)
        await self._browser.start()

        # Initialize site-specific scrapers
        self._scrapers = {
            "ufostalker.com": UFOStalkerScraper(self._browser),
            "phantomsandmonsters.com": PhantomsMonstersScraper(self._browser),
        }

    async def stop(self):
        """Stop browser."""
        if self._browser:
            await self._browser.stop()

    def needs_browser(self, url: str) -> bool:
        """Check if URL needs browser rendering."""
        domain = urlparse(url).netloc.lower()
        domain = domain.replace("www.", "")
        return domain in self.JS_RENDERED_SOURCES

    async def scrape(self, url: str, **kwargs) -> PageContent:
        """Scrape URL with browser if needed."""
        if not self._browser:
            await self.start()

        domain = urlparse(url).netloc.lower().replace("www.", "")

        # Site-specific scrapers available but not yet used
        # Future: if domain in self._scrapers: use custom logic
        _ = self._scrapers.get(domain)  # Reserved for future use

        # Default browser scrape
        task = ScrapeTask(url=url, **kwargs)
        if self._browser is None:
            raise RuntimeError("Browser not started")
        return await self._browser.scrape(task)

    def get_site_scraper(self, domain: str):
        """Get site-specific scraper."""
        domain = domain.lower().replace("www.", "")
        return self._scrapers.get(domain)


# =============================================================================
# Convenience Functions
# =============================================================================


async def scrape_with_browser(
    url: str,
    wait_for: Optional[str] = None,
    scroll: bool = False,
    take_screenshot: bool = False,
) -> PageContent:
    """
    Convenience function to scrape a single URL with browser.

    Args:
        url: URL to scrape
        wait_for: CSS selector to wait for
        scroll: Whether to scroll to bottom
        take_screenshot: Whether to take screenshot

    Returns:
        PageContent
    """
    async with BrowserAutomation() as browser:
        task = ScrapeTask(
            url=url,
            wait_selector=wait_for,
            scroll_to_bottom=scroll,
            take_screenshot=take_screenshot,
        )
        return await browser.scrape(task)


async def get_page_text(url: str) -> str:
    """Get text content from a JavaScript-rendered page."""
    content = await scrape_with_browser(url)
    return content.text


async def get_page_links(url: str) -> List[str]:
    """Get all links from a JavaScript-rendered page."""
    content = await scrape_with_browser(url)
    return content.links

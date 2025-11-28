"""
Unified Intelligent Scraping System
====================================

Combines all intelligent scraping modules into one easy-to-use interface.
Automatically handles:
- Strategy selection and alternation
- Proxy rotation
- Rate limiting
- Bot detection bypass
- Site profiling and learning
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

# Import our modules
try:
    from intelligent_scraper import IntelligentScraperFlow

    HAS_INTELLIGENT_SCRAPER = True
except ImportError:
    HAS_INTELLIGENT_SCRAPER = False

try:
    from flow_controller import FlowController, AlternatingFlow, UserAgentRotator

    HAS_FLOW_CONTROLLER = True
except ImportError:
    HAS_FLOW_CONTROLLER = False
    UserAgentRotator = None  # type: ignore

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@dataclass
class UnifiedResult:
    """Unified result from scraping operation."""

    success: bool
    url: str
    content: Optional[str] = None
    data: Optional[Dict[str, Any]] = None
    strategy_used: Optional[str] = None
    attempts: int = 0
    time_elapsed: float = 0.0
    error: Optional[str] = None
    protection_detected: Optional[str] = None
    site_category: Optional[str] = None


class UnifiedScraper:
    """
    Unified scraper that combines intelligent_scraper and flow_controller.

    Usage:
        scraper = UnifiedScraper()
        result = await scraper.scrape("https://hard-site.com")

        # Or sync version
        result = scraper.scrape_sync("https://hard-site.com")
    """

    def __init__(
        self,
        proxies: Optional[List[str]] = None,
        enable_learning: bool = True,
        aggressive_mode: bool = False,
    ):
        """
        Initialize unified scraper.

        Args:
            proxies: List of proxy strings (host:port or host:port:user:pass)
            enable_learning: Whether to learn from scraping results
            aggressive_mode: Try all strategies more aggressively
        """
        self.proxies = proxies or []
        self.enable_learning = enable_learning
        self.aggressive_mode = aggressive_mode

        # Initialize components
        if HAS_FLOW_CONTROLLER:
            self.flow_controller = FlowController(enable_learning=enable_learning)
            if proxies:
                self.flow_controller.proxy_manager.add_proxies_from_list(proxies)
            self.alternating_flow = AlternatingFlow(self.flow_controller)
        else:
            self.flow_controller = None
            self.alternating_flow = None

        if HAS_INTELLIGENT_SCRAPER:
            self.intelligent_scraper = IntelligentScraperFlow()
        else:
            self.intelligent_scraper = None

        # Statistics
        self.stats: Dict[str, Any] = {
            "total_requests": 0,
            "successful": 0,
            "failed": 0,
            "strategies_used": {},
            "sites_scraped": set(),
        }

    async def scrape(
        self,
        url: str,
        extract_data: bool = False,
        selectors: Optional[Dict[str, str]] = None,
        max_attempts: int = 5,
    ) -> UnifiedResult:
        """
        Scrape a URL using intelligent strategy selection.

        Args:
            url: URL to scrape
            extract_data: Whether to extract structured data
            selectors: CSS selectors for data extraction
            max_attempts: Maximum number of strategy attempts

        Returns:
            UnifiedResult with scraping outcome
        """
        start_time = datetime.now()
        self.stats["total_requests"] += 1
        domain = urlparse(url).netloc
        self.stats["sites_scraped"].add(domain)

        result = UnifiedResult(success=False, url=url, attempts=0)

        # Get site profile if available
        if self.flow_controller:
            profile = self.flow_controller.get_profile(url)
            result.site_category = profile.category.name

        # Strategy 1: Use intelligent scraper if available
        if self.intelligent_scraper:
            try:
                scrape_result = await self.intelligent_scraper.scrape(
                    url, max_attempts=max_attempts
                )
                result.attempts = scrape_result.attempts

                if scrape_result.success:
                    result.success = True
                    result.content = scrape_result.content
                    result.strategy_used = scrape_result.strategy_used
                    self._record_success(
                        url, scrape_result.strategy_used, datetime.now() - start_time
                    )
                    return self._finalize_result(result, start_time)
                else:
                    result.error = scrape_result.error
            except Exception as e:
                logger.warning(f"Intelligent scraper failed: {e}")
                result.error = str(e)

        # Strategy 2: Use flow controller with alternating strategies
        if self.flow_controller and self.alternating_flow:
            for _ in range(max_attempts - result.attempts):
                result.attempts += 1
                strategy = self.alternating_flow.get_next_strategy(url)

                try:
                    success, content = await self._execute_strategy(url, strategy)
                    if success and content:
                        result.success = True
                        result.content = content
                        result.strategy_used = strategy
                        self.alternating_flow.on_success(url, strategy)
                        self._record_success(url, strategy, datetime.now() - start_time)
                        return self._finalize_result(result, start_time)
                    else:
                        self.alternating_flow.on_failure(url)
                except Exception as e:
                    logger.warning(f"Strategy {strategy} failed: {e}")
                    self.alternating_flow.on_failure(url)

        # Record failure
        self._record_failure(url)
        return self._finalize_result(result, start_time)

    async def _execute_strategy(self, url: str, strategy: str) -> tuple:
        """Execute a specific scraping strategy."""
        logger.info(f"Trying strategy {strategy} for {url}")

        if strategy == "BASIC_HTTP":
            return await self._basic_http_request(url)
        elif strategy == "STEALTH_HTTP":
            return await self._stealth_http_request(url)
        elif strategy == "BROWSER_HEADLESS":
            return await self._browser_headless_request(url)
        elif strategy == "BROWSER_REAL":
            return await self._browser_real_request(url)
        elif strategy == "API_EXTRACTION":
            return await self._api_extraction(url)
        else:
            return False, None

    async def _basic_http_request(self, url: str) -> tuple:
        """Basic HTTP request using aiohttp."""
        try:
            import aiohttp

            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=30) as response:
                    if response.status == 200:
                        content = await response.text()
                        return True, content
                    return False, None
        except ImportError:
            # Fallback to requests
            import requests

            try:
                response = requests.get(url, timeout=30)
                if response.status_code == 200:
                    return True, response.text
            except Exception:
                pass
            return False, None
        except Exception:
            return False, None

    async def _stealth_http_request(self, url: str) -> tuple:
        """Stealth HTTP request with headers and delays."""
        try:
            import aiohttp
            from flow_controller import UserAgentRotator

            ua = UserAgentRotator()
            headers = {
                "User-Agent": ua.get_random(),
                "Accept": (
                    "text/html,application/xhtml+xml," "application/xml;q=0.9,*/*;q=0.8"
                ),
                "Accept-Language": "en-US,en;q=0.9",
                "Accept-Encoding": "gzip, deflate, br",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1",
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "none",
            }

            # Add delay for stealth
            await asyncio.sleep(1.5)

            async with aiohttp.ClientSession(headers=headers) as session:
                async with session.get(url, timeout=30) as response:
                    if response.status == 200:
                        content = await response.text()
                        return True, content
                    return False, None
        except Exception:
            return False, None

    async def _browser_headless_request(self, url: str) -> tuple:
        """Use headless browser for JS-heavy sites."""
        try:
            from playwright.async_api import async_playwright

            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                page = await browser.new_page()
                await page.goto(url, wait_until="networkidle")
                content = await page.content()
                await browser.close()
                return True, content
        except ImportError:
            logger.warning("Playwright not available for browser strategy")
            return False, None
        except Exception as e:
            logger.warning(f"Browser headless failed: {e}")
            return False, None

    async def _browser_real_request(self, url: str) -> tuple:
        """Use visible browser with stealth for difficult sites."""
        try:
            from playwright.async_api import async_playwright

            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=False,
                    args=["--disable-blink-features=AutomationControlled"],
                )
                context = await browser.new_context(
                    viewport={"width": 1920, "height": 1080},
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"
                    ),
                )
                page = await context.new_page()

                # Add stealth scripts
                await page.add_init_script(
                    """
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined
                    });
                """
                )

                await page.goto(url, wait_until="networkidle")
                await asyncio.sleep(3)  # Wait for any JS challenges
                content = await page.content()
                await browser.close()
                return True, content
        except ImportError:
            logger.warning("Playwright not available")
            return False, None
        except Exception as e:
            logger.warning(f"Browser real failed: {e}")
            return False, None

    async def _api_extraction(self, url: str) -> tuple:
        """Try to find and use the site's API."""
        # This would need to be implemented with specific logic
        # for detecting and using hidden APIs
        return False, None

    def _record_success(self, url: str, strategy: str, elapsed: Any) -> None:
        """Record successful scrape."""
        self.stats["successful"] += 1
        self.stats["strategies_used"][strategy] = (
            self.stats["strategies_used"].get(strategy, 0) + 1
        )

        if self.flow_controller:
            self.flow_controller.update_profile_success(
                url, strategy, elapsed.total_seconds()
            )

    def _record_failure(self, url: str) -> None:
        """Record failed scrape."""
        self.stats["failed"] += 1

        if self.flow_controller:
            self.flow_controller.update_profile_failure(url)

    def _finalize_result(
        self, result: UnifiedResult, start_time: datetime
    ) -> UnifiedResult:
        """Finalize result with timing info."""
        result.time_elapsed = (datetime.now() - start_time).total_seconds()
        return result

    def scrape_sync(
        self,
        url: str,
        extract_data: bool = False,
        selectors: Optional[Dict[str, str]] = None,
        max_attempts: int = 5,
    ) -> UnifiedResult:
        """Synchronous version of scrape."""
        return asyncio.run(self.scrape(url, extract_data, selectors, max_attempts))

    async def scrape_multiple(
        self, urls: List[str], concurrent: int = 3, delay_between: float = 2.0
    ) -> List[UnifiedResult]:
        """
        Scrape multiple URLs with controlled concurrency.

        Args:
            urls: List of URLs to scrape
            concurrent: Max concurrent requests
            delay_between: Delay between batches

        Returns:
            List of UnifiedResult objects
        """
        results = []
        semaphore = asyncio.Semaphore(concurrent)

        async def scrape_with_limit(url: str) -> UnifiedResult:
            async with semaphore:
                result = await self.scrape(url)
                await asyncio.sleep(delay_between)
                return result

        tasks = [scrape_with_limit(url) for url in urls]
        results = await asyncio.gather(*tasks)

        return list(results)

    def get_stats(self) -> Dict[str, Any]:
        """Get scraping statistics."""
        return {
            "total_requests": self.stats["total_requests"],
            "successful": self.stats["successful"],
            "failed": self.stats["failed"],
            "success_rate": (
                self.stats["successful"] / self.stats["total_requests"]
                if self.stats["total_requests"] > 0
                else 0
            ),
            "strategies_used": dict(self.stats["strategies_used"]),
            "unique_sites": len(self.stats["sites_scraped"]),
        }

    def get_site_profiles(self) -> Dict[str, Dict]:
        """Get all learned site profiles."""
        if self.flow_controller:
            return {
                domain: profile.to_dict()
                for domain, profile in self.flow_controller.profiles.items()
            }
        return {}


# Convenience functions
async def smart_scrape(url: str, proxies: Optional[List[str]] = None) -> UnifiedResult:
    """
    Quick intelligent scrape of a single URL.

    Usage:
        result = await smart_scrape("https://example.com")
        if result.success:
            print(result.content)
    """
    scraper = UnifiedScraper(proxies=proxies)
    return await scraper.scrape(url)


def smart_scrape_sync(url: str, proxies: Optional[List[str]] = None) -> UnifiedResult:
    """Synchronous version of smart_scrape."""
    return asyncio.run(smart_scrape(url, proxies))


async def bulk_scrape(
    urls: List[str], concurrent: int = 3, proxies: Optional[List[str]] = None
) -> List[UnifiedResult]:
    """
    Scrape multiple URLs intelligently.

    Usage:
        urls = ["https://site1.com", "https://site2.com"]
        results = await bulk_scrape(urls)
    """
    scraper = UnifiedScraper(proxies=proxies)
    return await scraper.scrape_multiple(urls, concurrent=concurrent)


# CLI interface
if __name__ == "__main__":
    import sys

    print("=" * 60)
    print("UNIFIED INTELLIGENT SCRAPING SYSTEM")
    print("=" * 60)
    print("\nModules loaded:")
    check_is = "✅" if HAS_INTELLIGENT_SCRAPER else "❌"
    check_fc = "✅" if HAS_FLOW_CONTROLLER else "❌"
    print(f"  - intelligent_scraper: {check_is}")
    print(f"  - flow_controller: {check_fc}")

    if len(sys.argv) > 1:
        url = sys.argv[1]
        print(f"\nScraping: {url}")
        print("-" * 40)

        result = smart_scrape_sync(url)

        print("\nResult:")
        print(f"  Success: {'✅' if result.success else '❌'}")
        print(f"  Strategy: {result.strategy_used or 'N/A'}")
        print(f"  Attempts: {result.attempts}")
        print(f"  Time: {result.time_elapsed:.2f}s")
        if result.error:
            print(f"  Error: {result.error}")
        if result.content:
            print(f"  Content length: {len(result.content)} chars")
    else:
        print("\nUsage: python unified_scraper.py <url>")
        print("\nExample:")
        print("  python unified_scraper.py https://example.com")
        print("\nProgrammatic usage:")
        print("  from unified_scraper import smart_scrape_sync")
        print("  result = smart_scrape_sync('https://example.com')")

    print("=" * 60)

"""
XENODATA SCRAPER - Advanced Core Engine
=======================================
Async scraping engine with circuit breaker, rate limiting, retry logic,
user-agent rotation, and intelligent timeout handling.
"""

import asyncio
import hashlib
import logging
import random
import re
import time
import warnings
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any, Callable, Tuple
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import aiohttp
import requests
from bs4 import BeautifulSoup
from requests.exceptions import SSLError

import config
from models import (
    Article,
    CircuitBreaker,
    CircuitState,
    ErrorType,
    ScrapeStatus,
    ScrapeStats,
)

logger = logging.getLogger(__name__)


# =============================================================================
# Rate Limiter
# =============================================================================


class RateLimiter:
    """Token bucket rate limiter per domain."""

    def __init__(self, requests_per_minute: int = 30, burst: int = 5):
        self.requests_per_minute = requests_per_minute
        self.burst = burst
        self.tokens: Dict[str, float] = defaultdict(lambda: burst)
        self.last_update: Dict[str, float] = defaultdict(time.time)
        self._lock = asyncio.Lock()

    async def acquire(self, domain: str) -> bool:
        """Acquire a token for the domain. Returns True if allowed."""
        async with self._lock:
            now = time.time()
            time_passed = now - self.last_update[domain]
            self.last_update[domain] = now

            # Add tokens based on time passed
            tokens_to_add = time_passed * (self.requests_per_minute / 60)
            self.tokens[domain] = min(self.burst, self.tokens[domain] + tokens_to_add)

            if self.tokens[domain] >= 1:
                self.tokens[domain] -= 1
                return True
            return False

    async def wait_for_token(self, domain: str):
        """Wait until a token is available."""
        while not await self.acquire(domain):
            await asyncio.sleep(0.1)


# =============================================================================
# Circuit Breaker Manager
# =============================================================================


class CircuitBreakerManager:
    """Manages circuit breakers for all domains."""

    def __init__(self, threshold: int = 5, timeout: int = 300, half_open_max: int = 3):
        self.threshold = threshold
        self.timeout = timeout
        self.half_open_max = half_open_max
        self.breakers: Dict[str, CircuitBreaker] = {}
        self._lock = asyncio.Lock()

    async def get_breaker(self, domain: str) -> CircuitBreaker:
        """Get or create circuit breaker for domain."""
        async with self._lock:
            if domain not in self.breakers:
                self.breakers[domain] = CircuitBreaker(domain=domain)
            return self.breakers[domain]

    async def can_execute(self, domain: str) -> bool:
        """Check if request can be executed."""
        breaker = await self.get_breaker(domain)

        if breaker.state == CircuitState.CLOSED:
            return True

        if breaker.state == CircuitState.OPEN:
            # Check if timeout has passed
            if breaker.opened_at:
                opened = datetime.fromisoformat(breaker.opened_at)
                if datetime.utcnow() - opened > timedelta(seconds=self.timeout):
                    breaker.state = CircuitState.HALF_OPEN
                    breaker.half_open_requests = 0
                    return True
            return False

        if breaker.state == CircuitState.HALF_OPEN:
            return breaker.half_open_requests < self.half_open_max

        return False

    async def record_success(self, domain: str):
        """Record successful request."""
        breaker = await self.get_breaker(domain)
        breaker.success_count += 1
        breaker.last_success_time = datetime.utcnow().isoformat()

        if breaker.state == CircuitState.HALF_OPEN:
            breaker.half_open_requests += 1
            if breaker.half_open_requests >= self.half_open_max:
                breaker.state = CircuitState.CLOSED
                breaker.failure_count = 0

    async def record_failure(self, domain: str):
        """Record failed request."""
        breaker = await self.get_breaker(domain)
        breaker.failure_count += 1
        breaker.last_failure_time = datetime.utcnow().isoformat()

        if breaker.state == CircuitState.HALF_OPEN:
            breaker.state = CircuitState.OPEN
            breaker.opened_at = datetime.utcnow().isoformat()
        elif breaker.failure_count >= self.threshold:
            breaker.state = CircuitState.OPEN
            breaker.opened_at = datetime.utcnow().isoformat()
            logger.warning(
                f"Circuit breaker OPENED for {domain} after "
                f"{breaker.failure_count} failures"
            )


# =============================================================================
# User Agent Rotator
# =============================================================================


class UserAgentRotator:
    """Rotates user agents for requests."""

    def __init__(self, agents: Optional[List[str]] = None):
        self.agents = agents or config.USER_AGENTS
        self._index = 0

    def get_random(self) -> str:
        """Get a random user agent."""
        return random.choice(self.agents)

    def get_next(self) -> str:
        """Get next user agent in rotation."""
        agent = self.agents[self._index]
        self._index = (self._index + 1) % len(self.agents)
        return agent


# =============================================================================
# Robots.txt Parser
# =============================================================================


class RobotsManager:
    """Manages robots.txt parsing and compliance."""

    def __init__(self):
        self.parsers: Dict[str, RobotFileParser] = {}
        self.fetch_times: Dict[str, datetime] = {}
        self.cache_duration = timedelta(hours=24)

    async def can_fetch(self, url: str, user_agent: str = "*") -> bool:
        """Check if URL can be fetched according to robots.txt."""
        if not config.FEATURES.get("robots_txt_compliance", True):
            return True

        domain = extract_domain(url)
        parsed = urlparse(url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"

        # Check cache
        if domain in self.parsers:
            fetch_time = self.fetch_times.get(domain)
            if fetch_time and datetime.utcnow() - fetch_time < self.cache_duration:
                return self.parsers[domain].can_fetch(user_agent, url)

        # Fetch robots.txt
        try:
            parser = RobotFileParser()
            parser.set_url(robots_url)

            # Use async fetch
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    robots_url, timeout=aiohttp.ClientTimeout(total=10)
                ) as response:
                    if response.status == 200:
                        content = await response.text()
                        parser.parse(content.splitlines())
                    else:
                        # No robots.txt, allow all
                        return True

            self.parsers[domain] = parser
            self.fetch_times[domain] = datetime.utcnow()
            return parser.can_fetch(user_agent, url)

        except Exception as e:
            logger.debug(f"Could not fetch robots.txt for {domain}: {e}")
            return True  # Allow if can't fetch robots.txt


# =============================================================================
# Global Instances
# =============================================================================

rate_limiter = RateLimiter(
    requests_per_minute=config.RATE_LIMIT_REQUESTS_PER_MINUTE,
    burst=config.RATE_LIMIT_BURST,
)

circuit_breaker_manager = CircuitBreakerManager(
    threshold=config.CIRCUIT_BREAKER_THRESHOLD,
    timeout=config.CIRCUIT_BREAKER_TIMEOUT,
    half_open_max=config.CIRCUIT_BREAKER_HALF_OPEN_MAX,
)

user_agent_rotator = UserAgentRotator()
robots_manager = RobotsManager()


# =============================================================================
# Utility Functions
# =============================================================================


def generate_id(url: str) -> str:
    """Generate unique ID from URL."""
    return hashlib.md5(url.encode()).hexdigest()[:12]


def generate_content_hash(content: str) -> str:
    """Generate hash of content for deduplication."""
    normalized = re.sub(r"\s+", " ", content.lower().strip())
    return hashlib.sha256(normalized.encode()).hexdigest()


def extract_domain(url: str) -> str:
    """Extract domain from URL."""
    parsed = urlparse(url)
    return parsed.netloc.replace("www.", "")


def clean_text(text: Optional[str]) -> str:
    """Clean and normalize text."""
    if not text:
        return ""
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def classify_error(exception: Exception) -> ErrorType:
    """Classify exception into error type."""
    error_str = str(exception).lower()
    exc_type = type(exception).__name__.lower()

    if "timeout" in error_str or "timeout" in exc_type:
        return ErrorType.TIMEOUT
    elif "ssl" in error_str or "ssl" in exc_type:
        return ErrorType.SSL
    elif "connection" in error_str or "connect" in exc_type:
        return ErrorType.CONNECTION
    elif "404" in error_str or "not found" in error_str:
        return ErrorType.NOT_FOUND
    elif "403" in error_str or "forbidden" in error_str:
        return ErrorType.FORBIDDEN
    elif "429" in error_str or "rate" in error_str:
        return ErrorType.RATE_LIMIT
    elif "5" in error_str[:1]:
        return ErrorType.SERVER_ERROR
    else:
        return ErrorType.UNKNOWN


# =============================================================================
# Async HTTP Client
# =============================================================================


async def async_fetch_html(
    url: str,
    timeout: Optional[int] = None,
    retries: int = None,
    verify_ssl: bool = None,
    headers: Optional[Dict[str, str]] = None,
    session: Optional[aiohttp.ClientSession] = None,
) -> Tuple[str, int]:
    """
    Async fetch HTML with circuit breaker, rate limiting, and retries.

    Returns:
        Tuple of (html_content, status_code)
    """
    timeout = timeout or config.REQUEST_TIMEOUT
    retries = retries if retries is not None else config.MAX_RETRIES
    verify_ssl = verify_ssl if verify_ssl is not None else config.VERIFY_SSL

    domain = extract_domain(url)

    # Check circuit breaker
    if config.CIRCUIT_BREAKER_ENABLED:
        if not await circuit_breaker_manager.can_execute(domain):
            raise Exception(
                f"Circuit breaker OPEN for {domain}. " "Requests temporarily blocked."
            )

    # Rate limiting
    if config.RATE_LIMIT_ENABLED:
        await rate_limiter.wait_for_token(domain)

    # Check robots.txt
    user_agent = user_agent_rotator.get_random()
    if not await robots_manager.can_fetch(url, user_agent):
        logger.warning(f"URL blocked by robots.txt: {url}")
        raise Exception(f"URL blocked by robots.txt: {url}")

    # Prepare headers
    request_headers = {
        "User-Agent": user_agent,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Accept-Encoding": "gzip, deflate",
        "Connection": "keep-alive",
    }
    if headers:
        request_headers.update(headers)

    # Create SSL context
    ssl_context = None if verify_ssl else False

    last_error = None

    # Determine if we should create our own session
    close_session = session is None
    if close_session:
        connector = aiohttp.TCPConnector(ssl=ssl_context)
        session = aiohttp.ClientSession(connector=connector)

    try:
        for attempt in range(retries):
            try:
                async with session.get(
                    url,
                    headers=request_headers,
                    timeout=aiohttp.ClientTimeout(total=timeout),
                    allow_redirects=True,
                ) as response:
                    html = await response.text()

                    if response.status == 200:
                        if config.CIRCUIT_BREAKER_ENABLED:
                            await circuit_breaker_manager.record_success(domain)
                        return html, response.status

                    elif response.status == 429:
                        # Rate limited, wait longer
                        wait_time = 2 ** (attempt + 2)
                        logger.warning(f"Rate limited on {url}, waiting {wait_time}s")
                        await asyncio.sleep(wait_time)
                        continue

                    elif response.status >= 500:
                        # Server error, retry
                        raise Exception(f"Server error: {response.status}")

                    else:
                        # Client error, don't retry
                        if config.CIRCUIT_BREAKER_ENABLED:
                            await circuit_breaker_manager.record_success(domain)
                        return html, response.status

            except asyncio.TimeoutError:
                last_error = Exception(f"Timeout fetching {url}")
                logger.warning(f"Timeout on {url} (attempt {attempt + 1}/{retries})")
            except aiohttp.ClientSSLError as e:
                if config.ALLOW_INSECURE_FALLBACK and verify_ssl:
                    # Retry without SSL verification
                    return await async_fetch_html(
                        url,
                        timeout,
                        retries,
                        verify_ssl=False,
                        headers=headers,
                        session=None,
                    )
                last_error = e
            except Exception as e:
                last_error = e
                logger.warning(
                    f"Error fetching {url} (attempt {attempt + 1}/{retries}): {e}"
                )

            # Exponential backoff
            if attempt < retries - 1:
                wait_time = min(config.MAX_DELAY, config.BASE_DELAY * (2**attempt))
                await asyncio.sleep(wait_time)

        # All retries failed
        if config.CIRCUIT_BREAKER_ENABLED:
            await circuit_breaker_manager.record_failure(domain)

        raise last_error or Exception(f"Failed to fetch {url}")

    finally:
        if close_session:
            await session.close()


# =============================================================================
# Sync HTTP Client (for backward compatibility)
# =============================================================================


def fetch_html(url: str, retries: int = None, verify: Optional[bool] = None) -> str:
    """
    Synchronous HTML fetch with retry and rate limiting.
    Maintained for backward compatibility.
    """
    retries = retries if retries is not None else config.MAX_RETRIES
    verify = verify if verify is not None else config.VERIFY_SSL

    headers = {"User-Agent": user_agent_rotator.get_random()}

    last_error = None

    for attempt in range(retries):
        try:
            time.sleep(config.REQUEST_DELAY)

            if not verify:
                from urllib3.exceptions import InsecureRequestWarning

                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", InsecureRequestWarning)
                    response = requests.get(
                        url,
                        headers=headers,
                        timeout=config.REQUEST_TIMEOUT,
                        verify=verify,
                    )
            else:
                response = requests.get(
                    url, headers=headers, timeout=config.REQUEST_TIMEOUT, verify=verify
                )

            response.raise_for_status()
            return response.text

        except SSLError as e:
            if verify and config.ALLOW_INSECURE_FALLBACK:
                try:
                    time.sleep(1)
                    from urllib3.exceptions import InsecureRequestWarning

                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", InsecureRequestWarning)
                        response = requests.get(
                            url,
                            headers=headers,
                            timeout=config.REQUEST_TIMEOUT,
                            verify=False,
                        )
                    response.raise_for_status()
                    return response.text
                except Exception:
                    last_error = e
            else:
                last_error = e
        except requests.RequestException as e:
            last_error = e

        if attempt < retries - 1:
            wait_time = min(config.MAX_DELAY, 2**attempt)
            time.sleep(wait_time)

    raise Exception(f"Failed to fetch {url}: {last_error}")


# =============================================================================
# HTML Parsing
# =============================================================================


def soup_from_html(html: str) -> BeautifulSoup:
    """Create BeautifulSoup from HTML."""
    return BeautifulSoup(html, "html.parser")


def extract_title(soup: BeautifulSoup) -> str:
    """Extract article title."""
    selectors = [
        "h1.entry-title",
        "h1.post-title",
        "h1.article-title",
        "article h1",
        ".post h1",
        "h1",
        'meta[property="og:title"]',
        "title",
    ]

    for sel in selectors:
        if sel.startswith("meta"):
            elem = soup.select_one(sel)
            if elem and elem.get("content"):
                return clean_text(elem.get("content"))
        else:
            elem = soup.select_one(sel)
            if elem and elem.get_text(strip=True):
                return clean_text(elem.get_text())

    return "Untitled"


def extract_content(soup: BeautifulSoup) -> str:
    """Extract article content."""
    # Remove unwanted elements
    for tag in soup.select(
        "script, style, nav, footer, header, aside, "
        ".sidebar, .comments, .advertisement, .ad, "
        ".social-share, .related-posts, .newsletter"
    ):
        tag.decompose()

    # Content selectors in priority order
    selectors = [
        "article .entry-content",
        "article .post-content",
        ".article-body",
        ".post-body",
        ".entry-content",
        ".content",
        "article",
        "main",
        ".post",
    ]

    for sel in selectors:
        elem = soup.select_one(sel)
        if elem:
            paragraphs = elem.find_all("p")
            if paragraphs:
                text = "\n\n".join(
                    clean_text(p.get_text())
                    for p in paragraphs
                    if p.get_text(strip=True)
                )
                if len(text) > config.MIN_CONTENT_LENGTH:
                    return text
            else:
                text = clean_text(elem.get_text(separator="\n\n"))
                if len(text) > config.MIN_CONTENT_LENGTH:
                    return text

    # Fallback: find container with most paragraphs
    candidates = []
    for tag in soup.find_all(True):
        ps = tag.find_all("p")
        if len(ps) >= 2:
            txt = "\n\n".join(
                clean_text(p.get_text()) for p in ps if len(p.get_text(strip=True)) > 20
            )
            if txt:
                candidates.append((len(txt), txt))

    if candidates:
        candidates.sort(reverse=True)
        return candidates[0][1]

    return ""


def extract_date(soup: BeautifulSoup) -> Optional[str]:
    """Extract publication date."""
    meta_selectors = [
        ('meta[property="article:published_time"]', "content"),
        ('meta[name="pubdate"]', "content"),
        ('meta[name="date"]', "content"),
        ('meta[property="og:article:published_time"]', "content"),
        ("time[datetime]", "datetime"),
    ]

    for sel, attr in meta_selectors:
        elem = soup.select_one(sel)
        if elem and elem.get(attr):
            return elem.get(attr)

    date_selectors = [
        ".entry-date",
        ".post-date",
        ".published",
        ".date",
        "time",
        ".meta-date",
        ".article-date",
    ]

    for sel in date_selectors:
        elem = soup.select_one(sel)
        if elem:
            date_text = elem.get("datetime") or elem.get_text(strip=True)
            if date_text:
                return date_text

    return None


def extract_author(soup: BeautifulSoup) -> Optional[str]:
    """Extract author name."""
    selectors = [
        ('meta[name="author"]', "content"),
        ('meta[property="article:author"]', "content"),
        (".author-name", None),
        (".author", None),
        (".byline", None),
        (".entry-author", None),
        ('a[rel="author"]', None),
    ]

    for sel, attr in selectors:
        elem = soup.select_one(sel)
        if elem:
            if attr:
                return elem.get(attr)
            return clean_text(elem.get_text())

    return None


def extract_images(soup: BeautifulSoup, base_url: str) -> List[Dict[str, str]]:
    """Extract images from article."""
    images = []

    # Find main content container
    content_selectors = [
        "article",
        ".entry-content",
        ".post-content",
        ".content",
        "main",
    ]

    content = None
    for sel in content_selectors:
        content = soup.select_one(sel)
        if content:
            break

    if not content:
        content = soup

    seen_urls = set()

    for img in content.find_all("img"):
        src = (
            img.get("src")
            or img.get("data-src")
            or img.get("data-lazy-src")
            or img.get("data-original")
        )

        if not src:
            continue

        # Skip small images
        skip_patterns = [
            "avatar",
            "icon",
            "logo",
            "emoji",
            "pixel",
            "1x1",
            "tracking",
            "button",
            "badge",
        ]
        if any(p in src.lower() for p in skip_patterns):
            continue

        full_url = urljoin(base_url, src)

        # Skip duplicates
        if full_url in seen_urls:
            continue
        seen_urls.add(full_url)

        alt = img.get("alt", "")
        title = img.get("title", "")

        images.append(
            {
                "url": full_url,
                "alt": clean_text(alt),
                "title": clean_text(title),
            }
        )

        if len(images) >= config.MAX_IMAGES_PER_ARTICLE:
            break

    return images


def extract_tags(soup: BeautifulSoup) -> List[str]:
    """Extract tags/categories."""
    tags = []
    seen = set()

    selectors = [
        ".tags a",
        ".post-tags a",
        ".entry-tags a",
        ".categories a",
        'a[rel="tag"]',
        ".tag-links a",
        ".article-tags a",
    ]

    for sel in selectors:
        for elem in soup.select(sel):
            tag = clean_text(elem.get_text())
            if tag and tag.lower() not in seen:
                tags.append(tag)
                seen.add(tag.lower())

    return tags


def extract_summary(soup: BeautifulSoup, content: str) -> str:
    """Extract or generate article summary."""
    # Try meta description
    meta = soup.select_one('meta[name="description"]')
    if meta and meta.get("content"):
        return clean_text(meta.get("content"))

    # Try og:description
    og = soup.select_one('meta[property="og:description"]')
    if og and og.get("content"):
        return clean_text(og.get("content"))

    # Generate from content
    if content:
        sentences = content.split(".")
        summary = ". ".join(sentences[:3])
        if len(summary) > 300:
            summary = summary[:297] + "..."
        return summary

    return ""


# =============================================================================
# Main Scrape Functions
# =============================================================================


def scrape_url(url: str) -> Dict[str, Any]:
    """
    Scrape a single URL and extract article data.
    Synchronous version for backward compatibility.
    """
    html = fetch_html(url)
    soup = soup_from_html(html)

    content = extract_content(soup)

    article = {
        "id": generate_id(url),
        "url": url,
        "domain": extract_domain(url),
        "title": extract_title(soup),
        "content": content,
        "published_date": extract_date(soup),
        "author": extract_author(soup),
        "images": extract_images(soup, url),
        "tags": extract_tags(soup),
        "summary": extract_summary(soup, content),
        "scraped_at": datetime.utcnow().isoformat(),
        "content_hash": generate_content_hash(content) if content else None,
        "word_count": len(content.split()) if content else 0,
    }

    return article


async def async_scrape_url(
    url: str, session: Optional[aiohttp.ClientSession] = None
) -> Dict[str, Any]:
    """
    Async scrape a single URL and extract article data.
    """
    html, status = await async_fetch_html(url, session=session)

    if status != 200:
        raise Exception(f"HTTP {status} for {url}")

    soup = soup_from_html(html)
    content = extract_content(soup)

    article = {
        "id": generate_id(url),
        "url": url,
        "domain": extract_domain(url),
        "title": extract_title(soup),
        "content": content,
        "published_date": extract_date(soup),
        "author": extract_author(soup),
        "images": extract_images(soup, url),
        "tags": extract_tags(soup),
        "summary": extract_summary(soup, content),
        "scraped_at": datetime.utcnow().isoformat(),
        "content_hash": generate_content_hash(content) if content else None,
        "word_count": len(content.split()) if content else 0,
    }

    return article


async def async_scrape_urls(
    urls: List[str],
    max_concurrent: int = None,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
) -> List[Dict[str, Any]]:
    """
    Scrape multiple URLs concurrently.

    Args:
        urls: List of URLs to scrape
        max_concurrent: Maximum concurrent requests
        progress_callback: Callback(current, total, url) for progress updates

    Returns:
        List of article dictionaries
    """
    max_concurrent = max_concurrent or config.MAX_CONCURRENT_REQUESTS
    semaphore = asyncio.Semaphore(max_concurrent)
    articles = []
    errors = []

    async def scrape_with_semaphore(url: str, index: int):
        async with semaphore:
            try:
                if progress_callback:
                    progress_callback(index, len(urls), url)

                article = await async_scrape_url(url)
                articles.append(article)
                logger.info(f"  ✔ Scraped: {article['title'][:50]}...")

            except Exception as e:
                error_type = classify_error(e)
                errors.append({"url": url, "error": str(e), "type": error_type.value})
                logger.error(f"  ✖ Error scraping {url}: {e}")

    # Create tasks
    tasks = [scrape_with_semaphore(url, i) for i, url in enumerate(urls, 1)]

    # Execute
    await asyncio.gather(*tasks, return_exceptions=True)

    if errors:
        logger.warning(f"Completed with {len(errors)} errors out of {len(urls)} URLs")

    return articles


# =============================================================================
# Run Async from Sync
# =============================================================================


def run_async(coro):
    """Run async coroutine from sync context."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # If there's already a running loop, use it
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, coro)
                return future.result()
        else:
            return loop.run_until_complete(coro)
    except RuntimeError:
        return asyncio.run(coro)

"""
XENODATA Intelligent Scraper - Advanced Adaptive Scraping System
================================================================
Handles difficult websites with:
- Automatic strategy alternation
- Multiple fallback mechanisms
- Anti-detection measures
- Rate limiting adaptation
- Proxy rotation
- User-agent rotation
- Session management
- Captcha detection
- Cloudflare bypass attempts
- Dynamic content handling
"""

import logging
import random
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum, auto
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse, urljoin
import json
import re

import requests

# bs4 import removed (not used directly here)

import config

logger = logging.getLogger(__name__)


# =============================================================================
# Enums and Constants
# =============================================================================


class ScrapingStrategy(Enum):
    """Available scraping strategies."""

    DIRECT_REQUEST = auto()  # Simple requests
    SESSION_BASED = auto()  # With cookies/session
    BROWSER_EMULATION = auto()  # Full browser headers
    DELAYED_REQUEST = auto()  # With random delays
    CHUNKED_REQUEST = auto()  # Request in parts
    CACHED_FIRST = auto()  # Try cache first
    API_DISCOVERY = auto()  # Look for hidden APIs
    RSS_FEED = auto()  # Try RSS/Atom feeds
    SITEMAP_CRAWL = auto()  # Use sitemap.xml
    WAYBACK_MACHINE = auto()  # Archive.org fallback


class FailureReason(Enum):
    """Reasons for scraping failure."""

    TIMEOUT = auto()
    CONNECTION_ERROR = auto()
    SSL_ERROR = auto()
    HTTP_403_FORBIDDEN = auto()
    HTTP_429_RATE_LIMITED = auto()
    HTTP_503_UNAVAILABLE = auto()
    CAPTCHA_DETECTED = auto()
    CLOUDFLARE_BLOCKED = auto()
    EMPTY_CONTENT = auto()
    PARSE_ERROR = auto()
    ROBOT_BLOCKED = auto()
    GEO_BLOCKED = auto()
    UNKNOWN = auto()


class AdaptiveAction(Enum):
    """Actions to take after failure."""

    RETRY_SAME = auto()
    SWITCH_STRATEGY = auto()
    INCREASE_DELAY = auto()
    ROTATE_PROXY = auto()
    ROTATE_USER_AGENT = auto()
    USE_CACHE = auto()
    SKIP_SOURCE = auto()
    ALERT_ADMIN = auto()


# =============================================================================
# Data Classes
# =============================================================================


@dataclass
class ScrapingAttempt:
    """Record of a scraping attempt."""

    url: str
    strategy: ScrapingStrategy
    timestamp: datetime
    success: bool
    failure_reason: Optional[FailureReason] = None
    response_code: Optional[int] = None
    response_time_ms: float = 0
    content_length: int = 0
    error_message: str = ""


@dataclass
class SourceProfile:
    """Profile of a source's behavior and best strategies."""

    domain: str
    successful_strategies: List[ScrapingStrategy] = field(default_factory=list)
    failed_strategies: List[ScrapingStrategy] = field(default_factory=list)
    avg_response_time_ms: float = 0
    optimal_delay_seconds: float = 1.0
    requires_session: bool = False
    requires_javascript: bool = False
    has_api: bool = False
    has_rss: bool = False
    has_sitemap: bool = False
    cloudflare_protected: bool = False
    rate_limit_requests: int = 10
    rate_limit_window_seconds: int = 60
    last_success: Optional[datetime] = None
    last_failure: Optional[datetime] = None
    consecutive_failures: int = 0
    total_attempts: int = 0
    success_rate: float = 0.0


@dataclass
class FlowState:
    """Current state of the intelligent flow."""

    current_strategy: ScrapingStrategy
    attempts: List[ScrapingAttempt] = field(default_factory=list)
    current_delay: float = 1.0
    current_user_agent_index: int = 0
    current_proxy_index: int = 0
    session_cookies: Dict[str, str] = field(default_factory=dict)
    is_blocked: bool = False
    cooldown_until: Optional[datetime] = None


# =============================================================================
# User Agents Pool
# =============================================================================

USER_AGENTS = [
    # Chrome Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    # Chrome Mac
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    # Firefox Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) "
    "Gecko/20100101 Firefox/121.0",
    # Firefox Mac
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14.2; rv:121.0) "
    "Gecko/20100101 Firefox/121.0",
    # Safari Mac
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_2) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    # Edge Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
    # Chrome Linux
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    # Mobile Chrome Android
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    # Mobile Safari iOS
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 "
    "Mobile/15E148 Safari/604.1",
]


# =============================================================================
# Strategy Handlers
# =============================================================================


class StrategyHandler(ABC):
    """Base class for scraping strategy handlers."""

    @abstractmethod
    def execute(
        self, url: str, state: FlowState, profile: SourceProfile
    ) -> Tuple[Optional[str], Optional[FailureReason]]:
        """Execute the strategy and return content or failure reason."""
        pass

    def get_headers(self, state: FlowState) -> Dict[str, str]:
        """Get headers for request."""
        ua = USER_AGENTS[state.current_user_agent_index % len(USER_AGENTS)]
        return {
            "User-Agent": ua,
            "Accept": (
                "text/html,application/xhtml+xml,application/xml;"
                "q=0.9,image/webp,*/*;q=0.8"
            ),
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Cache-Control": "max-age=0",
        }


class DirectRequestHandler(StrategyHandler):
    """Simple direct HTTP request."""

    def execute(
        self, url: str, state: FlowState, profile: SourceProfile
    ) -> Tuple[Optional[str], Optional[FailureReason]]:
        try:
            response = requests.get(
                url,
                headers=self.get_headers(state),
                timeout=config.REQUEST_TIMEOUT,
                verify=getattr(config, "SSL_VERIFY", True),
            )

            if response.status_code == 200:
                return response.text, None
            elif response.status_code == 403:
                return None, FailureReason.HTTP_403_FORBIDDEN
            elif response.status_code == 429:
                return None, FailureReason.HTTP_429_RATE_LIMITED
            elif response.status_code == 503:
                return None, FailureReason.HTTP_503_UNAVAILABLE
            else:
                return None, FailureReason.UNKNOWN

        except requests.exceptions.Timeout:
            return None, FailureReason.TIMEOUT
        except requests.exceptions.SSLError:
            return None, FailureReason.SSL_ERROR
        except requests.exceptions.ConnectionError:
            return None, FailureReason.CONNECTION_ERROR
        except Exception as e:
            logger.error(f"Direct request failed: {e}")
            return None, FailureReason.UNKNOWN


class SessionBasedHandler(StrategyHandler):
    """Session-based requests with cookie persistence."""

    _sessions: Dict[str, requests.Session] = {}

    def get_session(self, domain: str) -> requests.Session:
        """Get or create session for domain."""
        if domain not in self._sessions:
            self._sessions[domain] = requests.Session()
        return self._sessions[domain]

    def execute(
        self, url: str, state: FlowState, profile: SourceProfile
    ) -> Tuple[Optional[str], Optional[FailureReason]]:
        domain = urlparse(url).netloc
        session = self.get_session(domain)

        try:
            # First, visit homepage to get cookies
            base_url = f"https://{domain}"
            session.get(base_url, headers=self.get_headers(state), timeout=10)

            # Small delay to appear more human
            time.sleep(random.uniform(0.5, 1.5))

            # Now request the actual page
            response = session.get(
                url,
                headers=self.get_headers(state),
                timeout=config.REQUEST_TIMEOUT,
            )

            if response.status_code == 200:
                # Save cookies to state
                state.session_cookies = dict(session.cookies)
                return response.text, None

            return None, self._map_status_code(response.status_code)

        except requests.exceptions.Timeout:
            return None, FailureReason.TIMEOUT
        except requests.exceptions.SSLError:
            return None, FailureReason.SSL_ERROR
        except Exception as e:
            logger.error(f"Session request failed: {e}")
            return None, FailureReason.UNKNOWN

    def _map_status_code(self, code: int) -> FailureReason:
        mapping = {
            403: FailureReason.HTTP_403_FORBIDDEN,
            429: FailureReason.HTTP_429_RATE_LIMITED,
            503: FailureReason.HTTP_503_UNAVAILABLE,
        }
        return mapping.get(code, FailureReason.UNKNOWN)


class BrowserEmulationHandler(StrategyHandler):
    """Full browser emulation with realistic behavior."""

    def execute(
        self, url: str, state: FlowState, profile: SourceProfile
    ) -> Tuple[Optional[str], Optional[FailureReason]]:
        session = requests.Session()
        domain = urlparse(url).netloc

        # Full browser-like headers
        headers = {
            "User-Agent": USER_AGENTS[
                state.current_user_agent_index % len(USER_AGENTS)
            ],
            "Accept": (
                "text/html,application/xhtml+xml,application/xml;"
                "q=0.9,image/avif,image/webp,image/apng,*/*;"
                "q=0.8,application/signed-exchange;v=b3;q=0.7"
            ),
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
            "Sec-Ch-Ua": (
                '"Not_A Brand";v="8", "Chromium";v="120", ' '"Google Chrome";v="120"'
            ),
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"Windows"',
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Upgrade-Insecure-Requests": "1",
        }

        try:
            # Simulate visiting homepage first
            base_url = f"https://{domain}"
            session.get(base_url, headers=headers, timeout=10)

            # Random human-like delay
            time.sleep(random.uniform(1.0, 3.0))

            # Add referer for internal navigation
            headers["Referer"] = base_url
            headers["Sec-Fetch-Site"] = "same-origin"

            response = session.get(
                url,
                headers=headers,
                timeout=config.REQUEST_TIMEOUT,
            )

            if response.status_code == 200:
                # Check for Cloudflare challenge
                if self._is_cloudflare_challenge(response.text):
                    return None, FailureReason.CLOUDFLARE_BLOCKED
                # Check for captcha
                if self._has_captcha(response.text):
                    return None, FailureReason.CAPTCHA_DETECTED
                return response.text, None

            return None, self._map_status_code(response.status_code)

        except Exception as e:
            logger.error(f"Browser emulation failed: {e}")
            return None, FailureReason.UNKNOWN

    def _is_cloudflare_challenge(self, html: str) -> bool:
        """Detect Cloudflare challenge page."""
        indicators = [
            "cf-browser-verification",
            "cloudflare",
            "ray id",
            "checking your browser",
            "ddos-guard",
        ]
        html_lower = html.lower()
        return any(ind in html_lower for ind in indicators)

    def _has_captcha(self, html: str) -> bool:
        """Detect captcha on page."""
        indicators = [
            "captcha",
            "recaptcha",
            "hcaptcha",
            "g-recaptcha",
            "h-captcha",
            "verify you are human",
        ]
        html_lower = html.lower()
        return any(ind in html_lower for ind in indicators)

    def _map_status_code(self, code: int) -> FailureReason:
        mapping = {
            403: FailureReason.HTTP_403_FORBIDDEN,
            429: FailureReason.HTTP_429_RATE_LIMITED,
            503: FailureReason.HTTP_503_UNAVAILABLE,
        }
        return mapping.get(code, FailureReason.UNKNOWN)


class DelayedRequestHandler(StrategyHandler):
    """Requests with adaptive delays."""

    def execute(
        self, url: str, state: FlowState, profile: SourceProfile
    ) -> Tuple[Optional[str], Optional[FailureReason]]:
        # Use exponential backoff based on failures
        base_delay = profile.optimal_delay_seconds
        delay = base_delay * (1.5**profile.consecutive_failures)
        delay = min(delay, 30)  # Cap at 30 seconds

        # Add jitter
        delay += random.uniform(0, delay * 0.3)

        logger.debug(f"Waiting {delay:.1f}s before request to {url}")
        time.sleep(delay)

        # Use direct request after delay
        direct_handler = DirectRequestHandler()
        return direct_handler.execute(url, state, profile)


class APIDiscoveryHandler(StrategyHandler):
    """Try to find and use hidden APIs."""

    COMMON_API_PATTERNS = [
        "/api/v1/articles",
        "/api/v2/posts",
        "/api/content",
        "/wp-json/wp/v2/posts",
        "/ghost/api/v3/content/posts",
        "/_api/articles",
        "/graphql",
        "/feed.json",
        "/posts.json",
    ]

    def execute(
        self, url: str, state: FlowState, profile: SourceProfile
    ) -> Tuple[Optional[str], Optional[FailureReason]]:
        parsed = urlparse(url)
        base_url = f"{parsed.scheme}://{parsed.netloc}"

        for pattern in self.COMMON_API_PATTERNS:
            api_url = urljoin(base_url, pattern)
            try:
                response = requests.get(
                    api_url,
                    headers={
                        "Accept": "application/json",
                        "User-Agent": USER_AGENTS[0],
                    },
                    timeout=10,
                )

                if response.status_code == 200:
                    try:
                        # Try to parse as JSON
                        data = response.json()
                        if data:
                            profile.has_api = True
                            logger.info(f"Found API at {api_url}")
                            return json.dumps(data), None
                    except json.JSONDecodeError:
                        continue

            except Exception:
                continue

        return None, FailureReason.UNKNOWN


class RSSFeedHandler(StrategyHandler):
    """Try to find and use RSS/Atom feeds."""

    RSS_PATTERNS = [
        "/feed",
        "/rss",
        "/rss.xml",
        "/feed.xml",
        "/atom.xml",
        "/feeds/posts/default",
        "/index.xml",
        "/?feed=rss2",
    ]

    def execute(
        self, url: str, state: FlowState, profile: SourceProfile
    ) -> Tuple[Optional[str], Optional[FailureReason]]:
        parsed = urlparse(url)
        base_url = f"{parsed.scheme}://{parsed.netloc}"

        for pattern in self.RSS_PATTERNS:
            feed_url = urljoin(base_url, pattern)
            try:
                response = requests.get(
                    feed_url,
                    headers=self.get_headers(state),
                    timeout=10,
                )

                if response.status_code == 200:
                    content = response.text
                    # Check if it's valid RSS/Atom
                    if "<rss" in content or "<feed" in content:
                        profile.has_rss = True
                        logger.info(f"Found RSS feed at {feed_url}")
                        return content, None

            except Exception:
                continue

        return None, FailureReason.UNKNOWN


class SitemapCrawlHandler(StrategyHandler):
    """Use sitemap.xml to find content."""

    def execute(
        self, url: str, state: FlowState, profile: SourceProfile
    ) -> Tuple[Optional[str], Optional[FailureReason]]:
        parsed = urlparse(url)
        base_url = f"{parsed.scheme}://{parsed.netloc}"

        sitemap_urls = [
            f"{base_url}/sitemap.xml",
            f"{base_url}/sitemap_index.xml",
            f"{base_url}/sitemap-news.xml",
            f"{base_url}/post-sitemap.xml",
        ]

        for sitemap_url in sitemap_urls:
            try:
                response = requests.get(
                    sitemap_url,
                    headers=self.get_headers(state),
                    timeout=10,
                )

                if response.status_code == 200 and "<urlset" in response.text:
                    profile.has_sitemap = True
                    logger.info(f"Found sitemap at {sitemap_url}")
                    return response.text, None

            except Exception:
                continue

        return None, FailureReason.UNKNOWN


class WaybackMachineHandler(StrategyHandler):
    """Fallback to Internet Archive's Wayback Machine."""

    WAYBACK_API = "https://archive.org/wayback/available"

    def execute(
        self, url: str, state: FlowState, profile: SourceProfile
    ) -> Tuple[Optional[str], Optional[FailureReason]]:
        try:
            # Check if URL is archived
            response = requests.get(
                self.WAYBACK_API,
                params={"url": url},
                timeout=10,
            )

            if response.status_code == 200:
                data = response.json()
                snapshots = data.get("archived_snapshots", {})
                closest = snapshots.get("closest", {})

                if closest.get("available"):
                    archive_url = closest.get("url")
                    logger.info(f"Found Wayback archive: {archive_url}")

                    # Fetch archived version
                    archive_response = requests.get(
                        archive_url,
                        headers=self.get_headers(state),
                        timeout=20,
                    )

                    if archive_response.status_code == 200:
                        return archive_response.text, None

        except Exception as e:
            logger.error(f"Wayback Machine failed: {e}")

        return None, FailureReason.UNKNOWN


# =============================================================================
# Intelligent Flow Engine
# =============================================================================


class IntelligentScraperFlow:
    """
    Main intelligent scraping flow engine.
    Automatically adapts strategies based on failures and successes.
    """

    # Strategy priority order (most preferred first)
    STRATEGY_PRIORITY = [
        ScrapingStrategy.DIRECT_REQUEST,
        ScrapingStrategy.SESSION_BASED,
        ScrapingStrategy.BROWSER_EMULATION,
        ScrapingStrategy.DELAYED_REQUEST,
        ScrapingStrategy.RSS_FEED,
        ScrapingStrategy.API_DISCOVERY,
        ScrapingStrategy.SITEMAP_CRAWL,
        ScrapingStrategy.WAYBACK_MACHINE,
    ]

    # Map strategies to handlers
    HANDLERS: Dict[ScrapingStrategy, StrategyHandler] = {
        ScrapingStrategy.DIRECT_REQUEST: DirectRequestHandler(),
        ScrapingStrategy.SESSION_BASED: SessionBasedHandler(),
        ScrapingStrategy.BROWSER_EMULATION: BrowserEmulationHandler(),
        ScrapingStrategy.DELAYED_REQUEST: DelayedRequestHandler(),
        ScrapingStrategy.RSS_FEED: RSSFeedHandler(),
        ScrapingStrategy.API_DISCOVERY: APIDiscoveryHandler(),
        ScrapingStrategy.SITEMAP_CRAWL: SitemapCrawlHandler(),
        ScrapingStrategy.WAYBACK_MACHINE: WaybackMachineHandler(),
    }

    # Failure to action mapping
    FAILURE_ACTIONS: Dict[FailureReason, List[AdaptiveAction]] = {
        FailureReason.HTTP_403_FORBIDDEN: [
            AdaptiveAction.ROTATE_USER_AGENT,
            AdaptiveAction.SWITCH_STRATEGY,
            AdaptiveAction.INCREASE_DELAY,
        ],
        FailureReason.HTTP_429_RATE_LIMITED: [
            AdaptiveAction.INCREASE_DELAY,
            AdaptiveAction.SWITCH_STRATEGY,
        ],
        FailureReason.CLOUDFLARE_BLOCKED: [
            AdaptiveAction.SWITCH_STRATEGY,
            AdaptiveAction.USE_CACHE,
        ],
        FailureReason.CAPTCHA_DETECTED: [
            AdaptiveAction.SWITCH_STRATEGY,
            AdaptiveAction.USE_CACHE,
        ],
        FailureReason.TIMEOUT: [
            AdaptiveAction.RETRY_SAME,
            AdaptiveAction.INCREASE_DELAY,
        ],
        FailureReason.SSL_ERROR: [
            AdaptiveAction.SWITCH_STRATEGY,
        ],
        FailureReason.CONNECTION_ERROR: [
            AdaptiveAction.RETRY_SAME,
            AdaptiveAction.INCREASE_DELAY,
        ],
    }

    def __init__(self):
        self.profiles: Dict[str, SourceProfile] = {}
        self.states: Dict[str, FlowState] = {}
        self.cache: Dict[str, Tuple[str, datetime]] = {}
        self.cache_ttl_hours = 24

    def get_profile(self, url: str) -> SourceProfile:
        """Get or create profile for domain."""
        domain = urlparse(url).netloc
        if domain not in self.profiles:
            self.profiles[domain] = SourceProfile(domain=domain)
        return self.profiles[domain]

    def get_state(self, url: str) -> FlowState:
        """Get or create state for domain."""
        domain = urlparse(url).netloc
        if domain not in self.states:
            self.states[domain] = FlowState(
                current_strategy=ScrapingStrategy.DIRECT_REQUEST
            )
        return self.states[domain]

    def scrape(
        self, url: str, max_attempts: int = 5
    ) -> Tuple[Optional[str], List[ScrapingAttempt]]:
        """
        Main scraping method with intelligent strategy selection.

        Returns:
            Tuple of (content, list of attempts)
        """
        profile = self.get_profile(url)
        state = self.get_state(url)
        attempts: List[ScrapingAttempt] = []

        # Check cooldown
        if state.cooldown_until and datetime.now() < state.cooldown_until:
            wait_time = (state.cooldown_until - datetime.now()).seconds
            logger.warning(f"Domain on cooldown for {wait_time}s more")
            # Try cache
            cached = self._get_from_cache(url)
            if cached:
                return cached, attempts
            return None, attempts

        # Determine starting strategy
        if profile.successful_strategies:
            # Use most recently successful strategy
            state.current_strategy = profile.successful_strategies[-1]
        else:
            state.current_strategy = self._get_best_initial_strategy(profile)

        for attempt_num in range(max_attempts):
            strategy = state.current_strategy
            handler = self.HANDLERS.get(strategy)

            if not handler:
                logger.error(f"No handler for strategy {strategy}")
                continue

            logger.info(
                f"Attempt {attempt_num + 1}/{max_attempts} "
                f"for {url} using {strategy.name}"
            )

            start_time = time.time()
            content, failure = handler.execute(url, state, profile)
            elapsed_ms = (time.time() - start_time) * 1000

            # Record attempt
            attempt = ScrapingAttempt(
                url=url,
                strategy=strategy,
                timestamp=datetime.now(),
                success=content is not None,
                failure_reason=failure,
                response_time_ms=elapsed_ms,
                content_length=len(content) if content else 0,
            )
            attempts.append(attempt)
            state.attempts.append(attempt)

            if content:
                # Success!
                self._record_success(url, strategy, profile, state)
                self._add_to_cache(url, content)
                return content, attempts
            else:
                # Failure - adapt
                self._record_failure(url, strategy, failure, profile, state)
                should_continue = self._adapt_strategy(failure, profile, state)
                if not should_continue:
                    break

        # All attempts failed - try cache as last resort
        cached = self._get_from_cache(url)
        if cached:
            logger.info(f"Returning cached content for {url}")
            return cached, attempts

        return None, attempts

    def _get_best_initial_strategy(self, profile: SourceProfile) -> ScrapingStrategy:
        """Determine best initial strategy based on profile."""
        # If we know characteristics, pick accordingly
        if profile.has_rss:
            return ScrapingStrategy.RSS_FEED
        if profile.has_api:
            return ScrapingStrategy.API_DISCOVERY
        if profile.cloudflare_protected:
            return ScrapingStrategy.BROWSER_EMULATION
        if profile.requires_session:
            return ScrapingStrategy.SESSION_BASED

        # Default to direct request
        return ScrapingStrategy.DIRECT_REQUEST

    def _record_success(
        self,
        url: str,
        strategy: ScrapingStrategy,
        profile: SourceProfile,
        state: FlowState,
    ):
        """Record successful scrape."""
        if strategy not in profile.successful_strategies:
            profile.successful_strategies.append(strategy)
        if strategy in profile.failed_strategies:
            profile.failed_strategies.remove(strategy)

        profile.last_success = datetime.now()
        profile.consecutive_failures = 0
        profile.total_attempts += 1

        # Update success rate
        successes = len([a for a in state.attempts if a.success])
        profile.success_rate = successes / profile.total_attempts

        logger.info(f"Success with {strategy.name} for {urlparse(url).netloc}")

    def _record_failure(
        self,
        url: str,
        strategy: ScrapingStrategy,
        failure: Optional[FailureReason],
        profile: SourceProfile,
        state: FlowState,
    ):
        """Record failed scrape."""
        if strategy not in profile.failed_strategies:
            profile.failed_strategies.append(strategy)

        profile.last_failure = datetime.now()
        profile.consecutive_failures += 1
        profile.total_attempts += 1

        # Update success rate
        successes = len([a for a in state.attempts if a.success])
        profile.success_rate = (
            successes / profile.total_attempts if profile.total_attempts > 0 else 0
        )

        # Detect Cloudflare
        if failure == FailureReason.CLOUDFLARE_BLOCKED:
            profile.cloudflare_protected = True

        logger.warning(
            f"Failed with {strategy.name} "
            f"({failure.name if failure else 'unknown'}) "
            f"for {urlparse(url).netloc}"
        )

    def _adapt_strategy(
        self, failure: Optional[FailureReason], profile: SourceProfile, state: FlowState
    ) -> bool:
        """
        Adapt strategy based on failure.
        Returns True if should continue trying, False if should give up.
        """
        if not failure:
            failure = FailureReason.UNKNOWN

        actions = self.FAILURE_ACTIONS.get(failure, [AdaptiveAction.SWITCH_STRATEGY])

        for action in actions:
            if action == AdaptiveAction.RETRY_SAME:
                # Just retry with same strategy
                logger.debug("Retrying with same strategy")
                return True

            elif action == AdaptiveAction.SWITCH_STRATEGY:
                next_strategy = self._get_next_strategy(state.current_strategy, profile)
                if next_strategy:
                    state.current_strategy = next_strategy
                    logger.info(f"Switching to {next_strategy.name}")
                    return True
                else:
                    logger.warning("No more strategies to try")
                    return False

            elif action == AdaptiveAction.INCREASE_DELAY:
                state.current_delay = min(state.current_delay * 2, 60)
                profile.optimal_delay_seconds = state.current_delay
                logger.debug(f"Increased delay to {state.current_delay}s")
                # Continue with same strategy
                return True

            elif action == AdaptiveAction.ROTATE_USER_AGENT:
                state.current_user_agent_index += 1
                logger.debug("Rotated user agent")
                return True

            elif action == AdaptiveAction.USE_CACHE:
                # Signal to use cache (handled by caller)
                return False

            elif action == AdaptiveAction.SKIP_SOURCE:
                # Set cooldown
                state.cooldown_until = datetime.now() + timedelta(hours=1)
                logger.warning("Source on 1-hour cooldown")
                return False

        return False

    def _get_next_strategy(
        self, current: ScrapingStrategy, profile: SourceProfile
    ) -> Optional[ScrapingStrategy]:
        """Get next strategy to try."""
        try:
            current_idx = self.STRATEGY_PRIORITY.index(current)
        except ValueError:
            current_idx = -1

        # Try strategies after current
        for strategy in self.STRATEGY_PRIORITY[current_idx + 1 :]:
            if strategy not in profile.failed_strategies:
                return strategy

        return None

    def _get_from_cache(self, url: str) -> Optional[str]:
        """Get content from cache if available and not expired."""
        if url in self.cache:
            content, timestamp = self.cache[url]
            age = datetime.now() - timestamp
            if age.total_seconds() < self.cache_ttl_hours * 3600:
                return content
            else:
                del self.cache[url]
        return None

    def _add_to_cache(self, url: str, content: str):
        """Add content to cache."""
        self.cache[url] = (content, datetime.now())

    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about the flow engine."""
        total_profiles = len(self.profiles)
        blocked_domains = [
            p.domain for p in self.profiles.values() if p.cloudflare_protected
        ]

        return {
            "total_domains_profiled": total_profiles,
            "cloudflare_protected_domains": blocked_domains,
            "cache_size": len(self.cache),
            "profiles": {
                domain: {
                    "success_rate": f"{p.success_rate:.1%}",
                    "total_attempts": p.total_attempts,
                    "consecutive_failures": p.consecutive_failures,
                    "successful_strategies": [s.name for s in p.successful_strategies],
                    "has_rss": p.has_rss,
                    "has_api": p.has_api,
                    "cloudflare": p.cloudflare_protected,
                }
                for domain, p in self.profiles.items()
            },
        }

    def save_profiles(self, filepath: str = "scraper_profiles.json"):
        """Save profiles to file for persistence."""
        data = {}
        for domain, profile in self.profiles.items():
            data[domain] = {
                "successful_strategies": [
                    s.name for s in profile.successful_strategies
                ],
                "failed_strategies": [s.name for s in profile.failed_strategies],
                "avg_response_time_ms": profile.avg_response_time_ms,
                "optimal_delay_seconds": profile.optimal_delay_seconds,
                "requires_session": profile.requires_session,
                "requires_javascript": profile.requires_javascript,
                "has_api": profile.has_api,
                "has_rss": profile.has_rss,
                "has_sitemap": profile.has_sitemap,
                "cloudflare_protected": profile.cloudflare_protected,
                "rate_limit_requests": profile.rate_limit_requests,
                "success_rate": profile.success_rate,
            }

        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)
        logger.info(f"Saved {len(data)} profiles to {filepath}")

    def load_profiles(self, filepath: str = "scraper_profiles.json"):
        """Load profiles from file."""
        try:
            with open(filepath, "r") as f:
                data = json.load(f)

            for domain, profile_data in data.items():
                profile = SourceProfile(domain=domain)

                # Restore strategies
                for name in profile_data.get("successful_strategies", []):
                    try:
                        profile.successful_strategies.append(ScrapingStrategy[name])
                    except KeyError:
                        pass

                for name in profile_data.get("failed_strategies", []):
                    try:
                        profile.failed_strategies.append(ScrapingStrategy[name])
                    except KeyError:
                        pass

                # Restore other fields
                profile.optimal_delay_seconds = profile_data.get(
                    "optimal_delay_seconds", 1.0
                )
                profile.requires_session = profile_data.get("requires_session", False)
                profile.has_api = profile_data.get("has_api", False)
                profile.has_rss = profile_data.get("has_rss", False)
                profile.has_sitemap = profile_data.get("has_sitemap", False)
                profile.cloudflare_protected = profile_data.get(
                    "cloudflare_protected", False
                )
                profile.success_rate = profile_data.get("success_rate", 0.0)

                self.profiles[domain] = profile

            logger.info(f"Loaded {len(data)} profiles from {filepath}")

        except FileNotFoundError:
            logger.info("No saved profiles found")
        except Exception as e:
            logger.error(f"Error loading profiles: {e}")


# =============================================================================
# Convenience Functions
# =============================================================================

# Global instance
_intelligent_flow: Optional[IntelligentScraperFlow] = None


def get_intelligent_flow() -> IntelligentScraperFlow:
    """Get global intelligent flow instance."""
    global _intelligent_flow
    if _intelligent_flow is None:
        _intelligent_flow = IntelligentScraperFlow()
        # Try to load saved profiles
        _intelligent_flow.load_profiles()
    return _intelligent_flow


def intelligent_scrape(
    url: str, max_attempts: int = 5
) -> Tuple[Optional[str], List[ScrapingAttempt]]:
    """
    Convenience function to scrape with intelligent flow.

    Example:
        content, attempts = intelligent_scrape("https://example.com/article")
        if content:
            print(f"Success after {len(attempts)} attempts")
        else:
            print(f"Failed after {len(attempts)} attempts")
    """
    flow = get_intelligent_flow()
    return flow.scrape(url, max_attempts)


def scrape_with_fallback(
    url: str, fallback_urls: Optional[List[str]] = None
) -> Tuple[Optional[str], str]:
    """
    Scrape with fallback URLs.

    Returns:
        Tuple of (content, source_url that worked)
    """
    flow = get_intelligent_flow()

    # Try primary URL
    content, _ = flow.scrape(url)
    if content:
        return content, url

    # Try fallback URLs
    for fallback_url in fallback_urls or []:
        content, _ = flow.scrape(fallback_url)
        if content:
            return content, fallback_url

    return None, url


# =============================================================================
# CLI for Testing
# =============================================================================

if __name__ == "__main__":
    import sys

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
    )

    if len(sys.argv) < 2:
        print("Usage: python intelligent_scraper.py <url>")
        sys.exit(1)

    url = sys.argv[1]
    print(f"\n🔍 Intelligent scraping: {url}\n")

    content, attempts = intelligent_scrape(url)

    print(f"\n📊 Results:")
    print(f"   Attempts: {len(attempts)}")
    for i, attempt in enumerate(attempts, 1):
        status = "✅" if attempt.success else "❌"
        print(
            f"   {i}. {status} {attempt.strategy.name} "
            f"({attempt.response_time_ms:.0f}ms)"
        )

    if content:
        print(f"\n✅ Success! Got {len(content)} chars of content")
    else:
        print("\n❌ Failed to scrape content")

    # Show stats
    flow = get_intelligent_flow()
    print(f"\n📈 Engine Stats:")
    stats = flow.get_stats()
    print(f"   Domains profiled: {stats['total_domains_profiled']}")
    print(f"   Cache size: {stats['cache_size']}")

    # Save profiles
    flow.save_profiles()

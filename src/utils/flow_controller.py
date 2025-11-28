"""
Advanced Flow Controller for Hard-to-Scrape Websites
=====================================================

This module provides intelligent flow orchestration with:
- Automatic strategy alternation
- Site-specific profiles
- Learning from failures
- Proxy rotation
- Rate limiting bypass
- Bot detection avoidance
"""

import asyncio
import json
import logging
import random
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SiteCategory(Enum):
    """Categories of website difficulty."""

    EASY = auto()  # Standard static sites
    MODERATE = auto()  # Some JS, basic protection
    HARD = auto()  # Heavy JS, bot detection
    EXTREME = auto()  # Cloudflare, captchas, etc.
    UNKNOWN = auto()  # Not yet categorized


class ProtectionType(Enum):
    """Types of protection encountered."""

    NONE = auto()
    RATE_LIMIT = auto()
    BOT_DETECTION = auto()
    CLOUDFLARE = auto()
    CAPTCHA = auto()
    LOGIN_REQUIRED = auto()
    GEO_BLOCKED = auto()
    JS_REQUIRED = auto()
    API_REQUIRED = auto()


@dataclass
class SiteProfile:
    """Profile for a specific website."""

    domain: str
    category: SiteCategory = SiteCategory.UNKNOWN
    protections: Set[ProtectionType] = field(default_factory=set)
    best_strategy: Optional[str] = None
    avg_response_time: float = 0.0
    success_rate: float = 0.0
    last_success: Optional[datetime] = None
    last_failure: Optional[datetime] = None
    failure_count: int = 0
    total_attempts: int = 0
    notes: List[str] = field(default_factory=list)
    custom_headers: Dict[str, str] = field(default_factory=dict)
    required_cookies: Dict[str, str] = field(default_factory=dict)
    min_delay: float = 1.0
    max_delay: float = 5.0
    requires_proxy: bool = False
    requires_browser: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage."""
        return {
            "domain": self.domain,
            "category": self.category.name,
            "protections": [p.name for p in self.protections],
            "best_strategy": self.best_strategy,
            "avg_response_time": self.avg_response_time,
            "success_rate": self.success_rate,
            "last_success": (
                self.last_success.isoformat() if self.last_success else None
            ),
            "last_failure": (
                self.last_failure.isoformat() if self.last_failure else None
            ),
            "failure_count": self.failure_count,
            "total_attempts": self.total_attempts,
            "notes": self.notes,
            "custom_headers": self.custom_headers,
            "required_cookies": self.required_cookies,
            "min_delay": self.min_delay,
            "max_delay": self.max_delay,
            "requires_proxy": self.requires_proxy,
            "requires_browser": self.requires_browser,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SiteProfile":
        """Create from dictionary."""
        profile = cls(domain=data["domain"])
        profile.category = SiteCategory[data.get("category", "UNKNOWN")]
        protections_list = data.get("protections", [])
        profile.protections = {ProtectionType[p] for p in protections_list}
        profile.best_strategy = data.get("best_strategy")
        profile.avg_response_time = data.get("avg_response_time", 0.0)
        profile.success_rate = data.get("success_rate", 0.0)
        if data.get("last_success"):
            profile.last_success = datetime.fromisoformat(data["last_success"])
        if data.get("last_failure"):
            profile.last_failure = datetime.fromisoformat(data["last_failure"])
        profile.failure_count = data.get("failure_count", 0)
        profile.total_attempts = data.get("total_attempts", 0)
        profile.notes = data.get("notes", [])
        profile.custom_headers = data.get("custom_headers", {})
        profile.required_cookies = data.get("required_cookies", {})
        profile.min_delay = data.get("min_delay", 1.0)
        profile.max_delay = data.get("max_delay", 5.0)
        profile.requires_proxy = data.get("requires_proxy", False)
        profile.requires_browser = data.get("requires_browser", False)
        return profile


@dataclass
class ProxyConfig:
    """Proxy configuration."""

    host: str
    port: int
    username: Optional[str] = None
    password: Optional[str] = None
    protocol: str = "http"
    country: Optional[str] = None
    is_residential: bool = False
    failures: int = 0
    last_used: Optional[datetime] = None

    @property
    def url(self) -> str:
        """Get proxy URL."""
        if self.username and self.password:
            auth = f"{self.username}:{self.password}@"
        else:
            auth = ""
        return f"{self.protocol}://{auth}{self.host}:{self.port}"


class ProxyManager:
    """Manages proxy rotation and health."""

    def __init__(self) -> None:
        self.proxies: List[ProxyConfig] = []
        self.current_index: int = 0
        self.banned_proxies: Set[str] = set()
        self.last_rotation: datetime = datetime.now()

    def add_proxy(self, proxy: ProxyConfig) -> None:
        """Add a proxy to the pool."""
        self.proxies.append(proxy)

    def add_proxies_from_list(self, proxy_strings: List[str]) -> None:
        """Add proxies from string list (host:port or host:port:user:pass)."""
        for proxy_str in proxy_strings:
            parts = proxy_str.split(":")
            if len(parts) >= 2:
                proxy = ProxyConfig(
                    host=parts[0],
                    port=int(parts[1]),
                    username=parts[2] if len(parts) > 2 else None,
                    password=parts[3] if len(parts) > 3 else None,
                )
                self.add_proxy(proxy)

    def get_next_proxy(self) -> Optional[ProxyConfig]:
        """Get next available proxy (round-robin)."""
        available = [
            p
            for p in self.proxies
            if p.url not in self.banned_proxies and p.failures < 3
        ]
        if not available:
            return None

        proxy = available[self.current_index % len(available)]
        self.current_index += 1
        proxy.last_used = datetime.now()
        profiles_info: Dict[str, Dict[str, Any]] = {}
        for domain, p in self.profiles.items():
            profiles_info[domain] = {
                "success_rate": f"{p.success_rate:.1%}",
                "total_attempts": p.total_attempts,
                "consecutive_failures": p.consecutive_failures,
                "successful_strategies": [s.name for s in p.successful_strategies],
                "has_rss": p.has_rss,
                "has_api": p.has_api,
                "cloudflare": p.cloudflare_protected,
            }

        return {
            "total_domains_profiled": total_profiles,
            "cloudflare_protected_domains": blocked_domains,
            "cache_size": len(self.cache),
            "profiles": profiles_info,
        }
        """Mark a proxy as failed."""
        proxy.failures += 1
        if proxy.failures >= 3:
            self.banned_proxies.add(proxy.url)
            logger.warning(f"Proxy banned: {proxy.host}:{proxy.port}")

    def reset_proxy(self, proxy: ProxyConfig) -> None:
        """Reset proxy failure count."""
        proxy.failures = 0
        self.banned_proxies.discard(proxy.url)


class UserAgentRotator:
    """Rotates user agents to avoid detection."""

    DESKTOP_AGENTS = [
        # Chrome Windows
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36",
        # Chrome Mac
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36",
        # Firefox Windows
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) "
        "Gecko/20100101 Firefox/121.0",
        # Firefox Mac
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:121.0) "
        "Gecko/20100101 Firefox/121.0",
        # Edge
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
        # Safari
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/17.2 Safari/605.1.15",
    ]

    MOBILE_AGENTS = [
        # iPhone
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/17.2 Mobile/15E148 Safari/604.1",
        # Android Chrome
        "Mozilla/5.0 (Linux; Android 14; SM-S918B) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.6099.144 Mobile Safari/537.36",
        # iPad
        "Mozilla/5.0 (iPad; CPU OS 17_2 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/17.2 Mobile/15E148 Safari/604.1",
    ]

    def __init__(self, prefer_mobile: bool = False):
        self.prefer_mobile = prefer_mobile
        self.used_agents: List[str] = []

    def get_random(self) -> str:
        """Get a random user agent."""
        if self.prefer_mobile:
            agents = self.MOBILE_AGENTS + self.DESKTOP_AGENTS
        else:
            agents = self.DESKTOP_AGENTS + self.MOBILE_AGENTS

        # Prefer agents not recently used
        unused = [a for a in agents if a not in self.used_agents[-5:]]
        if unused:
            agent = random.choice(unused)
        else:
            agent = random.choice(agents)

        self.used_agents.append(agent)
        return agent

    def get_consistent(self, seed: str) -> str:
        """Get consistent user agent for a domain (for session persistence)."""
        random.seed(hash(seed))
        agent = random.choice(self.DESKTOP_AGENTS)
        random.seed()  # Reset seed
        return agent


@dataclass
class FlowStep:
    """A single step in a scraping flow."""

    name: str
    strategy: str
    timeout: float = 30.0
    retries: int = 3
    delay_before: float = 0.0
    delay_after: float = 1.0
    use_proxy: bool = False
    stealth_mode: bool = False
    custom_headers: Dict[str, str] = field(default_factory=dict)
    success_callback: Optional[Callable] = None
    failure_callback: Optional[Callable] = None


@dataclass
class FlowResult:
    """Result of a flow execution."""

    success: bool
    data: Any = None
    error: Optional[str] = None
    strategy_used: Optional[str] = None
    attempts: int = 0
    total_time: float = 0.0
    steps_completed: int = 0
    protection_detected: Optional[ProtectionType] = None


class FlowController:
    """
    Advanced flow controller for intelligent scraping.

    Features:
    - Automatic strategy alternation
    - Proxy rotation
    - User agent rotation
    - Rate limiting
    - Site profiling
    - Learning from failures
    """

    # Pre-configured flows for common difficult sites
    PRESET_FLOWS: Dict[str, List[FlowStep]] = {
        "cloudflare": [
            FlowStep(
                name="browser_bypass",
                strategy="BROWSER_REAL",
                timeout=60.0,
                retries=2,
                stealth_mode=True,
                delay_after=5.0,
            ),
            FlowStep(
                name="cf_clearance",
                strategy="CLOUDFLARE_BYPASS",
                timeout=45.0,
                retries=3,
                use_proxy=True,
            ),
        ],
        "rate_limited": [
            FlowStep(
                name="slow_basic",
                strategy="BASIC_HTTP",
                timeout=30.0,
                retries=5,
                delay_before=random.uniform(3, 7),
                delay_after=random.uniform(5, 10),
            ),
            FlowStep(
                name="proxy_rotation",
                strategy="STEALTH_HTTP",
                timeout=30.0,
                retries=3,
                use_proxy=True,
                delay_after=2.0,
            ),
        ],
        "js_heavy": [
            FlowStep(
                name="headless_browser",
                strategy="BROWSER_HEADLESS",
                timeout=45.0,
                retries=2,
                delay_after=3.0,
            ),
            FlowStep(
                name="real_browser",
                strategy="BROWSER_REAL",
                timeout=60.0,
                retries=2,
                stealth_mode=True,
            ),
        ],
        "api_detection": [
            FlowStep(
                name="find_api",
                strategy="API_DISCOVERY",
                timeout=30.0,
                retries=1,
            ),
            FlowStep(
                name="use_api",
                strategy="API_EXTRACTION",
                timeout=20.0,
                retries=3,
            ),
        ],
        "aggressive": [
            FlowStep(
                name="basic_try",
                strategy="BASIC_HTTP",
                timeout=15.0,
                retries=1,
            ),
            FlowStep(
                name="stealth_try",
                strategy="STEALTH_HTTP",
                timeout=20.0,
                retries=2,
                stealth_mode=True,
            ),
            FlowStep(
                name="browser_try",
                strategy="BROWSER_HEADLESS",
                timeout=30.0,
                retries=2,
            ),
            FlowStep(
                name="real_browser",
                strategy="BROWSER_REAL",
                timeout=45.0,
                retries=2,
                stealth_mode=True,
            ),
            FlowStep(
                name="proxy_stealth",
                strategy="STEALTH_HTTP",
                timeout=30.0,
                retries=3,
                use_proxy=True,
                stealth_mode=True,
            ),
        ],
    }

    def __init__(
        self, profiles_path: Optional[str] = None, enable_learning: bool = True
    ):
        self.profiles: Dict[str, SiteProfile] = {}
        self.proxy_manager = ProxyManager()
        self.ua_rotator = UserAgentRotator()
        self.profiles_path = profiles_path or "data/site_profiles.json"
        self.enable_learning = enable_learning
        self.global_rate_limit: float = 1.0  # Min seconds between any request
        self.last_request_time: datetime = datetime.now()

        self._load_profiles()

    def _load_profiles(self) -> None:
        """Load site profiles from storage."""
        path = Path(self.profiles_path)
        if path.exists():
            try:
                with open(path, "r") as f:
                    data = json.load(f)
                for domain, profile_data in data.items():
                    self.profiles[domain] = SiteProfile.from_dict(profile_data)
                logger.info(f"Loaded {len(self.profiles)} site profiles")
            except Exception as e:
                logger.warning(f"Failed to load profiles: {e}")

    def _save_profiles(self) -> None:
        """Save site profiles to storage."""
        path = Path(self.profiles_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            data = {
                domain: profile.to_dict() for domain, profile in self.profiles.items()
            }
            with open(path, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save profiles: {e}")

    def get_profile(self, url: str) -> SiteProfile:
        """Get or create profile for a URL."""
        domain = urlparse(url).netloc
        if domain not in self.profiles:
            self.profiles[domain] = SiteProfile(domain=domain)
        return self.profiles[domain]

    def update_profile_success(
        self, url: str, strategy: str, response_time: float
    ) -> None:
        """Update profile after successful scrape."""
        profile = self.get_profile(url)
        profile.total_attempts += 1
        profile.last_success = datetime.now()
        profile.best_strategy = strategy

        # Update rolling average response time
        if profile.avg_response_time == 0:
            profile.avg_response_time = response_time
        else:
            profile.avg_response_time = (profile.avg_response_time * 0.8) + (
                response_time * 0.2
            )

        # Update success rate
        profile.success_rate = (
            profile.total_attempts - profile.failure_count
        ) / profile.total_attempts

        if self.enable_learning:
            self._save_profiles()

    def update_profile_failure(
        self, url: str, protection: Optional[ProtectionType] = None
    ) -> None:
        """Update profile after failed scrape."""
        profile = self.get_profile(url)
        profile.total_attempts += 1
        profile.failure_count += 1
        profile.last_failure = datetime.now()

        if protection:
            profile.protections.add(protection)
            # Upgrade category based on protection
            if protection in (
                ProtectionType.CLOUDFLARE,
                ProtectionType.CAPTCHA,
            ):
                profile.category = SiteCategory.EXTREME
            elif protection in (
                ProtectionType.BOT_DETECTION,
                ProtectionType.JS_REQUIRED,
            ):
                if profile.category.value < SiteCategory.HARD.value:
                    profile.category = SiteCategory.HARD

        if profile.total_attempts > 0:
            success_val = (
                profile.total_attempts - profile.failure_count
            ) / profile.total_attempts
        else:
            success_val = 0.0
        profile.success_rate = success_val

        if self.enable_learning:
            self._save_profiles()

    def detect_protection(
        self, response_text: str, status_code: int
    ) -> Optional[ProtectionType]:
        """Detect protection type from response."""
        text_lower = response_text.lower() if response_text else ""

        # Cloudflare detection
        cf_indicators = [
            "cloudflare",
            "cf-ray",
            "cf-cache-status",
            "checking your browser",
            "ddos protection by",
        ]
        if any(ind in text_lower for ind in cf_indicators):
            return ProtectionType.CLOUDFLARE

        # Rate limit detection
        if status_code == 429:
            return ProtectionType.RATE_LIMIT
        rate_indicators = [
            "rate limit",
            "too many requests",
            "slow down",
            "please wait",
            "temporarily blocked",
        ]
        if any(ind in text_lower for ind in rate_indicators):
            return ProtectionType.RATE_LIMIT

        # Bot detection
        bot_indicators = [
            "bot detected",
            "automated",
            "unusual traffic",
            "verify you are human",
            "access denied",
            "blocked",
        ]
        if any(ind in text_lower for ind in bot_indicators):
            return ProtectionType.BOT_DETECTION

        # Captcha detection
        captcha_indicators = ["captcha", "recaptcha", "hcaptcha", "verify"]
        if any(ind in text_lower for ind in captcha_indicators):
            return ProtectionType.CAPTCHA

        # Geo blocking
        if status_code == 403:
            geo_indicators = [
                "not available in your",
                "geo",
                "country",
                "region",
                "location",
            ]
            if any(ind in text_lower for ind in geo_indicators):
                return ProtectionType.GEO_BLOCKED

        return None

    def get_recommended_flow(self, url: str) -> List[FlowStep]:
        """Get recommended flow for a URL based on profile."""
        profile = self.get_profile(url)

        # If we have a known best strategy, prioritize it
        if profile.best_strategy and profile.success_rate > 0.7:
            return [
                FlowStep(
                    name="learned_best",
                    strategy=profile.best_strategy,
                    timeout=30.0,
                    retries=3,
                    delay_after=profile.min_delay,
                )
            ]

        # Based on detected protections
        if ProtectionType.CLOUDFLARE in profile.protections:
            return self.PRESET_FLOWS["cloudflare"]
        if ProtectionType.RATE_LIMIT in profile.protections:
            return self.PRESET_FLOWS["rate_limited"]
        if ProtectionType.JS_REQUIRED in profile.protections:
            return self.PRESET_FLOWS["js_heavy"]
        if ProtectionType.API_REQUIRED in profile.protections:
            return self.PRESET_FLOWS["api_detection"]

        # Based on category
        if profile.category == SiteCategory.EXTREME:
            return self.PRESET_FLOWS["aggressive"]
        if profile.category == SiteCategory.HARD:
            return self.PRESET_FLOWS["js_heavy"]
        if profile.category == SiteCategory.MODERATE:
            return [
                FlowStep(
                    name="basic_first", strategy="BASIC_HTTP", timeout=20.0, retries=2
                ),
                FlowStep(
                    name="stealth_fallback",
                    strategy="STEALTH_HTTP",
                    timeout=25.0,
                    retries=2,
                    stealth_mode=True,
                ),
            ]

        # Default flow for unknown/easy sites
        return [
            FlowStep(name="basic", strategy="BASIC_HTTP", timeout=15.0, retries=2),
        ]

    async def apply_rate_limit(self) -> None:
        """Apply global rate limiting."""
        elapsed = (datetime.now() - self.last_request_time).total_seconds()
        if elapsed < self.global_rate_limit:
            delay = self.global_rate_limit - elapsed
            await asyncio.sleep(delay)
        self.last_request_time = datetime.now()

    def get_smart_delay(self, profile: SiteProfile) -> float:
        """Get intelligent delay based on profile."""
        base = random.uniform(profile.min_delay, profile.max_delay)

        # Increase delay if recently failed
        if profile.last_failure:
            time_since_fail = (datetime.now() - profile.last_failure).total_seconds()
            if time_since_fail < 60:  # Within last minute
                base *= 2
            elif time_since_fail < 300:  # Within last 5 minutes
                base *= 1.5

        # Increase delay for difficult sites
        if profile.category == SiteCategory.EXTREME:
            base *= 1.5
        elif profile.category == SiteCategory.HARD:
            base *= 1.2

        # Add jitter
        jitter = random.uniform(-0.5, 0.5)
        return max(0.5, base + jitter)

    def build_request_headers(
        self, url: str, profile: SiteProfile, stealth: bool = False
    ) -> Dict[str, str]:
        """Build request headers with optional stealth mode."""
        headers = {
            "User-Agent": self.ua_rotator.get_consistent(profile.domain),
            "Accept": (
                "text/html,application/xhtml+xml,application/xml;"
                "q=0.9,image/webp,*/*;q=0.8"
            ),
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
        }

        if stealth:
            headers.update(
                {
                    "Sec-Fetch-Dest": "document",
                    "Sec-Fetch-Mode": "navigate",
                    "Sec-Fetch-Site": "none",
                    "Sec-Fetch-User": "?1",
                    "Upgrade-Insecure-Requests": "1",
                    "Cache-Control": "max-age=0",
                }
            )
            # Random referer
            referers = [
                "https://www.google.com/",
                "https://www.bing.com/",
                "https://duckduckgo.com/",
            ]
            headers["Referer"] = random.choice(referers)

        # Apply custom headers from profile
        headers.update(profile.custom_headers)

        return headers


class AlternatingFlow:
    """
    Flow that automatically alternates between strategies
    based on success/failure patterns.
    """

    def __init__(
        self, controller: FlowController, strategies: Optional[List[str]] = None
    ):
        self.controller = controller
        self.strategies = strategies or [
            "BASIC_HTTP",
            "STEALTH_HTTP",
            "BROWSER_HEADLESS",
            "BROWSER_REAL",
            "API_EXTRACTION",
        ]
        self.current_index = 0
        self.consecutive_failures: Dict[str, int] = {}

    def get_next_strategy(self, url: str) -> str:
        """Get next strategy to try."""
        domain = urlparse(url).netloc
        profile = self.controller.get_profile(url)

        # If we have a known good strategy, prefer it
        if (
            profile.best_strategy
            and profile.success_rate > 0.5
            and self.consecutive_failures.get(domain, 0) < 2
        ):
            return profile.best_strategy

        # Alternate through strategies
        strategy = self.strategies[self.current_index % len(self.strategies)]
        self.current_index += 1
        return strategy

    def on_success(self, url: str, strategy: str) -> None:
        """Record success."""
        domain = urlparse(url).netloc
        self.consecutive_failures[domain] = 0

    def on_failure(self, url: str) -> None:
        """Record failure and potentially skip to next strategy."""
        domain = urlparse(url).netloc
        self.consecutive_failures[domain] = self.consecutive_failures.get(domain, 0) + 1


# Convenience function for quick use
def create_smart_flow(
    url: str, proxies: Optional[List[str]] = None
) -> Tuple[FlowController, List[FlowStep]]:
    """
    Create a smart flow for a URL.

    Returns:
        Tuple of (FlowController, recommended flow steps)
    """
    controller = FlowController()

    if proxies:
        controller.proxy_manager.add_proxies_from_list(proxies)

    flow = controller.get_recommended_flow(url)

    return controller, flow


# CLI interface
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python flow_controller.py <url>")
        print("\nExample:")
        print("  python flow_controller.py https://example.com")
        sys.exit(1)

    url = sys.argv[1]
    controller, flow = create_smart_flow(url)
    profile = controller.get_profile(url)

    print(f"\n{'=' * 60}")
    print(f"INTELLIGENT FLOW ANALYSIS FOR: {url}")
    print(f"{'=' * 60}")
    print(f"\nDomain: {profile.domain}")
    print(f"Category: {profile.category.name}")
    print(f"Known Protections: {[p.name for p in profile.protections]}")
    print(f"Success Rate: {profile.success_rate:.1%}")
    print(f"Best Known Strategy: {profile.best_strategy or 'Unknown'}")
    print(f"\nRecommended Flow ({len(flow)} steps):")
    print("-" * 40)
    for i, step in enumerate(flow, 1):
        print(f"  {i}. {step.name}")
        print(f"     Strategy: {step.strategy}")
        print(f"     Timeout: {step.timeout}s")
        print(f"     Retries: {step.retries}")
        if step.use_proxy:
            print("     Uses Proxy: Yes")
        if step.stealth_mode:
            print("     Stealth Mode: Yes")
    print(f"{'=' * 60}\n")

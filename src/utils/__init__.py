"""
XENODATA Utils - Utility Modules
=================================
Storage, caching, notifications, and helper utilities.
"""

# Storage
from .storage import (
    save_results,
    save_articles_json,
    get_article_count,
    get_recent_articles,
    search_articles,
    get_scrape_stats,
)

# Scheduler
from .scheduler import run_scheduler_blocking, scheduled_scrape_job

# Cache
try:
    from .cache import CacheManager, get_cache

    CACHE_AVAILABLE = True
except ImportError:
    CACHE_AVAILABLE = False

# Notifications
try:
    from .notifications import NotificationManager, get_notification_manager

    NOTIFICATIONS_AVAILABLE = True
except ImportError:
    NOTIFICATIONS_AVAILABLE = False

# SSL Solutions
try:
    from .ssl_solutions import SSLManager

    SSL_AVAILABLE = True
except ImportError:
    SSL_AVAILABLE = False

# Smart Images
try:
    from .smart_images import SmartImageProcessor, get_image_processor

    SMART_IMAGES_AVAILABLE = True
except ImportError:
    SMART_IMAGES_AVAILABLE = False

# Adapters
try:
    from .adapters import SourceAdapter, get_adapter

    ADAPTERS_AVAILABLE = True
except ImportError:
    ADAPTERS_AVAILABLE = False

__all__ = [
    # Storage
    "save_results",
    "save_articles_json",
    "get_article_count",
    "get_recent_articles",
    "search_articles",
    "get_scrape_stats",
    # Scheduler
    "run_scheduler_blocking",
    "scheduled_scrape_job",
    # Cache
    "CacheManager",
    "get_cache",
    "CACHE_AVAILABLE",
    # Notifications
    "NotificationManager",
    "get_notification_manager",
    "NOTIFICATIONS_AVAILABLE",
    # SSL
    "SSLManager",
    "SSL_AVAILABLE",
    # Smart Images
    "SmartImageProcessor",
    "get_image_processor",
    "SMART_IMAGES_AVAILABLE",
    # Adapters
    "SourceAdapter",
    "get_adapter",
    "ADAPTERS_AVAILABLE",
]

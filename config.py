"""
XENODATA SCRAPER - Advanced Configuration
==========================================
Enterprise-grade configuration management for the web scraper system.
"""

from pathlib import Path
from typing import Optional
import os

# === Version ===
VERSION = "2.0.0"

# === Base Paths ===
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "scraped_data"
LEGACY_DATA_DIR = BASE_DIR / "data"  # For backward compatibility

# === Advanced Folder Structure ===
NEWS_DIR = DATA_DIR / "news"
IMAGES_DIR = DATA_DIR / "images"
UFO_REPORTS_DIR = DATA_DIR / "ufo-reports"
DATABASES_DIR = DATA_DIR / "databases"
LOGS_DIR = DATA_DIR / "logs"
BACKUPS_DIR = DATA_DIR / "databases" / "backups"
METADATA_DIR = NEWS_DIR / "_metadata"

# Image subdirectories
STANDALONE_IMAGES_DIR = IMAGES_DIR / "standalone"
PROCESSED_IMAGES_DIR = IMAGES_DIR / "processed"
THUMBNAILS_DIR = IMAGES_DIR / "standalone" / "_thumbnails"

# UFO Report directories
MUFON_DIR = UFO_REPORTS_DIR / "mufon"
NUFORC_DIR = UFO_REPORTS_DIR / "nuforc"

# === Database Paths ===
DB_PATH = DATABASES_DIR / "content.db"
METADATA_DB_PATH = DATABASES_DIR / "metadata.db"
SOURCES_FILE = BASE_DIR / "sources.json"
OUTPUT_FILE = DATA_DIR / "output.json"  # Legacy compatibility

# Legacy paths for backward compatibility
JSON_DIR = LEGACY_DATA_DIR / "json"

# === HTTP Configuration ===
REQUEST_TIMEOUT = 30  # Default timeout in seconds
CONNECT_TIMEOUT = 10  # Connection timeout
READ_TIMEOUT = 30  # Read timeout
MAX_RETRIES = 3
BASE_DELAY = 1.5  # Base delay between requests (rate limiting)
MAX_DELAY = 60  # Maximum delay for exponential backoff
REQUEST_DELAY = BASE_DELAY  # Alias for backward compatibility

# === User-Agent Rotation Pool ===
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
]
USER_AGENT = USER_AGENTS[0]  # Default/Legacy compatibility

# === Async Configuration ===
ASYNC_ENABLED = True
MAX_CONCURRENT_REQUESTS = 10  # Maximum concurrent HTTP requests
ASYNC_BATCH_SIZE = 5  # Number of URLs to process in parallel
THREAD_POOL_SIZE = 4  # Thread pool for CPU-bound tasks

# === Circuit Breaker Settings ===
CIRCUIT_BREAKER_ENABLED = True
CIRCUIT_BREAKER_THRESHOLD = 5  # Number of failures before opening circuit
CIRCUIT_BREAKER_TIMEOUT = 300  # Seconds before attempting to close circuit
CIRCUIT_BREAKER_HALF_OPEN_MAX = 3  # Max requests in half-open state

# === Rate Limiting (per domain) ===
RATE_LIMIT_ENABLED = True
RATE_LIMIT_REQUESTS_PER_MINUTE = 30  # Max requests per domain per minute
RATE_LIMIT_BURST = 5  # Allow burst of requests

# === Pagination & Scraping Limits ===
DEFAULT_MAX_PAGES = 3  # Default max pages to scrape per source
MAX_ARTICLES_PER_SOURCE = 100  # Maximum articles to scrape per source per run
MAX_ARTICLES_PER_PAGE = 50  # Maximum article links expected per page
PAGINATION_DELAY = 2.0  # Delay between pagination requests
TARGET_NEWS_COUNT = 50  # Target number of news items to collect

# === Scheduler Configuration ===
SCHEDULER_INTERVAL_MINUTES = 30
SCHEDULER_ENABLED = True
SCHEDULER_MAX_INSTANCES = 3  # Max concurrent scheduler instances
SCHEDULER_COALESCE = True  # Coalesce missed job executions
SCHEDULER_MISFIRE_GRACE_TIME = 60  # Grace time for missed jobs (seconds)

# === Image Processing ===
DOWNLOAD_IMAGES = True
MAX_IMAGES_PER_ARTICLE = 10
IMAGE_MIN_SIZE = 100  # Minimum image dimension (pixels)
IMAGE_MAX_SIZE = 5000  # Maximum image dimension
GENERATE_THUMBNAILS = True
THUMBNAIL_SIZE = (300, 300)
ALLOWED_IMAGE_EXTENSIONS = [".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"]
IMAGE_QUALITY = 85  # JPEG quality for optimized images

# === Content Validation ===
MIN_CONTENT_LENGTH = 100  # Minimum article content length
MAX_CONTENT_LENGTH = 500000  # Maximum content length
MIN_TITLE_LENGTH = 5  # Minimum title length
DUPLICATE_THRESHOLD = 0.85  # Similarity threshold for duplicate detection

# === SSL / TLS Configuration ===
VERIFY_SSL = True
ALLOW_INSECURE_FALLBACK = True
SSL_CERT_PATH: Optional[str] = None  # Custom SSL certificate path

# === Logging Configuration ===
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
LOG_MAX_SIZE = 10 * 1024 * 1024  # 10 MB
LOG_BACKUP_COUNT = 5
TERMINAL_LOG_FILE = LOGS_DIR / "terminal-output.log"
SCRAPING_LOG_FILE = LOGS_DIR / "scraping.log"
ERROR_LOG_FILE = LOGS_DIR / "errors.log"

# === Web Interface Configuration ===
WEB_SERVER_ENABLED = True
WEB_SERVER_HOST = "127.0.0.1"
WEB_SERVER_PORT = 5000
WEB_SERVER_DEBUG = False
WEB_SECRET_KEY = os.environ.get(
    "SCRAPER_SECRET_KEY", "xenodata-scraper-secret-key-change-in-production"
)
WEB_TEMPLATE_DIR = BASE_DIR / "templates"
WEB_STATIC_DIR = BASE_DIR / "static"
WEBSOCKET_ENABLED = True

# === API Configuration ===
API_ENABLED = True
API_PREFIX = "/api/v1"
API_KEY_REQUIRED = False
API_KEY = os.environ.get("SCRAPER_API_KEY", "")
API_RATE_LIMIT = 100  # Requests per minute

# === Notification Settings ===
NOTIFICATIONS_ENABLED = False
EMAIL_HOST = ""
EMAIL_PORT = 587
EMAIL_USER = ""
EMAIL_PASSWORD = os.environ.get("EMAIL_PASSWORD", "")
SLACK_WEBHOOK_URL = os.environ.get("SLACK_WEBHOOK_URL", "")

# === UFO Report Sources ===
MUFON_URL = "https://mufoncms.com/last_20_public.html"
NUFORC_URL = "https://nuforc.org/subndx/?id=highlights"
NUFORC_WEBREPORTS_URL = "https://nuforc.org/webreports/"

# UFO-specific sources (list of enabled source names)
UFO_SOURCES = [
    "UFO Sightings Daily",
    "Coast to Coast AM",
    "Latest UFO Sightings",
    "NUFORC Reports",
    "The Black Vault",
    "The Debrief",
    "Liberation Times",
]

# === Performance Monitoring ===
MONITORING_ENABLED = True
METRICS_RETENTION_DAYS = 30
HEALTH_CHECK_INTERVAL = 60  # Seconds

# === Backup Configuration ===
AUTO_BACKUP_ENABLED = True
BACKUP_INTERVAL_HOURS = 24
MAX_BACKUPS = 7  # Keep last 7 backups

# === Deduplication Settings ===
DEDUP_ENABLED = True
DEDUP_CHECK_URL = True
DEDUP_CHECK_TITLE = True
DEDUP_CHECK_CONTENT = True  # Uses fuzzy matching

# === Process Control ===
PROCESS_TIMEOUT = 300  # Max time for a single scraping operation (seconds)
STUCK_PROCESS_THRESHOLD = 120  # Time before considering a process stuck
AUTO_RESTART_ON_STUCK = True

# === Export Configuration ===
EXPORT_FORMATS = ["json", "csv", "excel", "sqlite"]
DEFAULT_EXPORT_FORMAT = "json"
EXCEL_MAX_ROWS = 65536  # Excel 97-2003 limit

# === Feature Flags ===
FEATURES = {
    "async_scraping": True,
    "circuit_breaker": True,
    "rate_limiting": True,
    "image_download": True,
    "thumbnail_generation": True,
    "content_validation": True,
    "duplicate_detection": True,
    "auto_backup": True,
    "web_interface": True,
    "api_server": True,
    "websocket_updates": True,
    "ufo_reports": True,
    "robots_txt_compliance": True,
    "auto_recovery": True,
    "nlp_tagging": False,  # Requires additional setup
    "sentiment_analysis": False,  # Requires additional setup
}


# === Create Directory Structure ===
def init_directories():
    """Initialize all required directories."""
    directories = [
        DATA_DIR,
        NEWS_DIR,
        IMAGES_DIR,
        UFO_REPORTS_DIR,
        DATABASES_DIR,
        LOGS_DIR,
        BACKUPS_DIR,
        METADATA_DIR,
        STANDALONE_IMAGES_DIR,
        PROCESSED_IMAGES_DIR,
        THUMBNAILS_DIR,
        MUFON_DIR,
        NUFORC_DIR,
        # Legacy directories
        LEGACY_DATA_DIR,
        JSON_DIR,
        LEGACY_DATA_DIR / "images",
        LEGACY_DATA_DIR / "logs",
        # Web directories
        WEB_TEMPLATE_DIR,
        WEB_STATIC_DIR,
        WEB_STATIC_DIR / "css",
        WEB_STATIC_DIR / "js",
        WEB_STATIC_DIR / "img",
    ]

    for d in directories:
        d.mkdir(parents=True, exist_ok=True)


# Initialize directories on import
init_directories()


# === Environment-specific overrides ===
def load_env_overrides():
    """Load configuration overrides from environment variables."""
    global REQUEST_TIMEOUT, MAX_RETRIES, WEB_SERVER_PORT, LOG_LEVEL
    global SCHEDULER_INTERVAL_MINUTES, MAX_CONCURRENT_REQUESTS

    if os.environ.get("SCRAPER_REQUEST_TIMEOUT"):
        REQUEST_TIMEOUT = int(os.environ["SCRAPER_REQUEST_TIMEOUT"])

    if os.environ.get("SCRAPER_MAX_RETRIES"):
        MAX_RETRIES = int(os.environ["SCRAPER_MAX_RETRIES"])

    if os.environ.get("SCRAPER_WEB_PORT"):
        WEB_SERVER_PORT = int(os.environ["SCRAPER_WEB_PORT"])

    if os.environ.get("SCRAPER_LOG_LEVEL"):
        LOG_LEVEL = os.environ["SCRAPER_LOG_LEVEL"]

    if os.environ.get("SCRAPER_INTERVAL"):
        SCHEDULER_INTERVAL_MINUTES = int(os.environ["SCRAPER_INTERVAL"])

    if os.environ.get("SCRAPER_MAX_CONCURRENT"):
        MAX_CONCURRENT_REQUESTS = int(os.environ["SCRAPER_MAX_CONCURRENT"])


load_env_overrides()

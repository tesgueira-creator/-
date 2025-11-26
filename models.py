"""
XENODATA SCRAPER - Data Models
==============================
Defines all data structures, enums, and type hints for the system.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Optional, List, Dict, Any
import json


class SourceType(Enum):
    """Types of content sources."""

    NEWS_SITE = "news_site"
    UFO_REPORT = "ufo_report"
    RSS_FEED = "rss_feed"
    IMAGE_GALLERY = "image_gallery"
    FORUM = "forum"
    CUSTOM = "custom"


class ContentType(Enum):
    """Types of content."""

    ARTICLE = "article"
    UFO_REPORT = "ufo_report"
    IMAGE = "image"
    PDF = "pdf"
    VIDEO = "video"


class ScrapeStatus(Enum):
    """Status of a scraping operation."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PAUSED = "paused"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


class CircuitState(Enum):
    """Circuit breaker states."""

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class Priority(Enum):
    """Task priority levels."""

    LOW = 1
    NORMAL = 2
    HIGH = 3
    URGENT = 4


class ErrorType(Enum):
    """Types of errors that can occur."""

    CONNECTION = "connection"
    TIMEOUT = "timeout"
    PARSING = "parsing"
    RATE_LIMIT = "rate_limit"
    SSL = "ssl"
    NOT_FOUND = "not_found"
    FORBIDDEN = "forbidden"
    SERVER_ERROR = "server_error"
    UNKNOWN = "unknown"


@dataclass
class Article:
    """Represents a scraped article."""

    id: str
    url: str
    domain: str
    title: str
    content: str
    published_date: Optional[str] = None
    author: Optional[str] = None
    images: List[Dict[str, str]] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    category: Optional[str] = None
    summary: Optional[str] = None
    scraped_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    source_name: Optional[str] = None
    content_hash: Optional[str] = None
    word_count: int = 0
    language: str = "en"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "url": self.url,
            "domain": self.domain,
            "title": self.title,
            "content": self.content,
            "published_date": self.published_date,
            "author": self.author,
            "images": self.images,
            "tags": self.tags,
            "category": self.category,
            "summary": self.summary,
            "scraped_at": self.scraped_at,
            "source_name": self.source_name,
            "content_hash": self.content_hash,
            "word_count": self.word_count,
            "language": self.language,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Article":
        """Create from dictionary."""
        return cls(
            id=data.get("id", ""),
            url=data.get("url", ""),
            domain=data.get("domain", ""),
            title=data.get("title", ""),
            content=data.get("content", ""),
            published_date=data.get("published_date"),
            author=data.get("author"),
            images=data.get("images", []),
            tags=data.get("tags", []),
            category=data.get("category"),
            summary=data.get("summary"),
            scraped_at=data.get("scraped_at", datetime.utcnow().isoformat()),
            source_name=data.get("source_name"),
            content_hash=data.get("content_hash"),
            word_count=data.get("word_count", 0),
            language=data.get("language", "en"),
        )


@dataclass
class UFOReport:
    """Represents a UFO sighting report."""

    id: str
    source: str  # MUFON, NUFORC, etc.
    case_number: Optional[str] = None
    date_submitted: Optional[str] = None
    date_of_event: Optional[str] = None
    location_city: Optional[str] = None
    location_state: Optional[str] = None
    location_country: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    description: str = ""
    short_description: Optional[str] = None
    shape: Optional[str] = None
    duration: Optional[str] = None
    witnesses: int = 1
    attachments: List[str] = field(default_factory=list)
    images: List[Dict[str, str]] = field(default_factory=list)
    scraped_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    raw_data: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "source": self.source,
            "case_number": self.case_number,
            "date_submitted": self.date_submitted,
            "date_of_event": self.date_of_event,
            "location_city": self.location_city,
            "location_state": self.location_state,
            "location_country": self.location_country,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "description": self.description,
            "short_description": self.short_description,
            "shape": self.shape,
            "duration": self.duration,
            "witnesses": self.witnesses,
            "attachments": self.attachments,
            "images": self.images,
            "scraped_at": self.scraped_at,
            "raw_data": self.raw_data,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UFOReport":
        """Create from dictionary."""
        return cls(
            id=data.get("id", ""),
            source=data.get("source", ""),
            case_number=data.get("case_number"),
            date_submitted=data.get("date_submitted"),
            date_of_event=data.get("date_of_event"),
            location_city=data.get("location_city"),
            location_state=data.get("location_state"),
            location_country=data.get("location_country"),
            latitude=data.get("latitude"),
            longitude=data.get("longitude"),
            description=data.get("description", ""),
            short_description=data.get("short_description"),
            shape=data.get("shape"),
            duration=data.get("duration"),
            witnesses=data.get("witnesses", 1),
            attachments=data.get("attachments", []),
            images=data.get("images", []),
            scraped_at=data.get("scraped_at", datetime.utcnow().isoformat()),
            raw_data=data.get("raw_data"),
        )


@dataclass
class ImageData:
    """Represents image data."""

    id: str
    url: str
    local_path: Optional[str] = None
    thumbnail_path: Optional[str] = None
    alt_text: Optional[str] = None
    caption: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    file_size: Optional[int] = None
    mime_type: Optional[str] = None
    article_id: Optional[str] = None
    category: Optional[str] = None
    downloaded_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "url": self.url,
            "local_path": self.local_path,
            "thumbnail_path": self.thumbnail_path,
            "alt_text": self.alt_text,
            "caption": self.caption,
            "width": self.width,
            "height": self.height,
            "file_size": self.file_size,
            "mime_type": self.mime_type,
            "article_id": self.article_id,
            "category": self.category,
            "downloaded_at": self.downloaded_at,
        }


@dataclass
class Source:
    """Represents a content source."""

    name: str
    domain: str
    list_url: str
    source_type: SourceType = SourceType.NEWS_SITE
    article_link_selector: str = ""
    next_page_selector: Optional[str] = None
    max_pages: int = 3
    max_articles: int = 100
    enabled: bool = True
    rate_limit: float = 1.5
    custom_headers: Dict[str, str] = field(default_factory=dict)
    requires_js: bool = False
    login_required: bool = False
    robots_txt_respected: bool = True
    last_scraped: Optional[str] = None
    success_count: int = 0
    failure_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "domain": self.domain,
            "list_url": self.list_url,
            "source_type": self.source_type.value,
            "article_link_selector": self.article_link_selector,
            "next_page_selector": self.next_page_selector,
            "max_pages": self.max_pages,
            "max_articles": self.max_articles,
            "enabled": self.enabled,
            "rate_limit": self.rate_limit,
            "custom_headers": self.custom_headers,
            "requires_js": self.requires_js,
            "login_required": self.login_required,
            "robots_txt_respected": self.robots_txt_respected,
            "last_scraped": self.last_scraped,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Source":
        """Create from dictionary."""
        source_type = data.get("source_type", "news_site")
        if isinstance(source_type, str):
            source_type = SourceType(source_type)

        return cls(
            name=data.get("name", ""),
            domain=data.get("domain", ""),
            list_url=data.get("list_url", ""),
            source_type=source_type,
            article_link_selector=data.get("article_link_selector", ""),
            next_page_selector=data.get("next_page_selector"),
            max_pages=data.get("max_pages", 3),
            max_articles=data.get("max_articles", 100),
            enabled=data.get("enabled", True),
            rate_limit=data.get("rate_limit", 1.5),
            custom_headers=data.get("custom_headers", {}),
            requires_js=data.get("requires_js", False),
            login_required=data.get("login_required", False),
            robots_txt_respected=data.get("robots_txt_respected", True),
            last_scraped=data.get("last_scraped"),
            success_count=data.get("success_count", 0),
            failure_count=data.get("failure_count", 0),
        )


@dataclass
class ScrapeJob:
    """Represents a scraping job/task."""

    id: str
    source_name: str
    url: str
    job_type: ContentType = ContentType.ARTICLE
    status: ScrapeStatus = ScrapeStatus.PENDING
    priority: Priority = Priority.NORMAL
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    articles_found: int = 0
    articles_new: int = 0
    error_message: Optional[str] = None
    error_type: Optional[ErrorType] = None
    retry_count: int = 0
    max_retries: int = 3

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "source_name": self.source_name,
            "url": self.url,
            "job_type": self.job_type.value,
            "status": self.status.value,
            "priority": self.priority.value,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "articles_found": self.articles_found,
            "articles_new": self.articles_new,
            "error_message": self.error_message,
            "error_type": (self.error_type.value if self.error_type else None),
            "retry_count": self.retry_count,
            "max_retries": self.max_retries,
        }


@dataclass
class ScrapeStats:
    """Statistics for scraping operations."""

    total_articles: int = 0
    total_images: int = 0
    total_ufo_reports: int = 0
    session_articles: int = 0
    session_images: int = 0
    session_ufo_reports: int = 0
    success_count: int = 0
    failure_count: int = 0
    timeout_count: int = 0
    total_bytes_downloaded: int = 0
    avg_scrape_time: float = 0.0
    items_per_minute: float = 0.0
    by_source: Dict[str, int] = field(default_factory=dict)
    by_category: Dict[str, int] = field(default_factory=dict)
    by_date: Dict[str, int] = field(default_factory=dict)
    error_frequency: Dict[str, int] = field(default_factory=dict)
    uptime_seconds: float = 0.0
    last_updated: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "total_articles": self.total_articles,
            "total_images": self.total_images,
            "total_ufo_reports": self.total_ufo_reports,
            "session_articles": self.session_articles,
            "session_images": self.session_images,
            "session_ufo_reports": self.session_ufo_reports,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "timeout_count": self.timeout_count,
            "total_bytes_downloaded": self.total_bytes_downloaded,
            "avg_scrape_time": self.avg_scrape_time,
            "items_per_minute": self.items_per_minute,
            "by_source": self.by_source,
            "by_category": self.by_category,
            "by_date": self.by_date,
            "error_frequency": self.error_frequency,
            "uptime_seconds": self.uptime_seconds,
            "last_updated": self.last_updated,
        }


@dataclass
class CircuitBreaker:
    """Circuit breaker state for a domain."""

    domain: str
    state: CircuitState = CircuitState.CLOSED
    failure_count: int = 0
    success_count: int = 0
    last_failure_time: Optional[str] = None
    last_success_time: Optional[str] = None
    opened_at: Optional[str] = None
    half_open_requests: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "domain": self.domain,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "last_failure_time": self.last_failure_time,
            "last_success_time": self.last_success_time,
            "opened_at": self.opened_at,
            "half_open_requests": self.half_open_requests,
        }


@dataclass
class ProcessInfo:
    """Information about a running process."""

    pid: int
    name: str
    status: str
    started_at: str
    last_activity: str
    cpu_percent: float = 0.0
    memory_mb: float = 0.0
    current_task: Optional[str] = None
    is_stuck: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "pid": self.pid,
            "name": self.name,
            "status": self.status,
            "started_at": self.started_at,
            "last_activity": self.last_activity,
            "cpu_percent": self.cpu_percent,
            "memory_mb": self.memory_mb,
            "current_task": self.current_task,
            "is_stuck": self.is_stuck,
        }


@dataclass
class LogEntry:
    """Represents a log entry."""

    timestamp: str
    level: str
    message: str
    source: Optional[str] = None
    details: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "timestamp": self.timestamp,
            "level": self.level,
            "message": self.message,
            "source": self.source,
            "details": self.details,
        }


@dataclass
class ExportOptions:
    """Options for exporting data."""

    format: str = "json"
    include_images: bool = True
    include_content: bool = True
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    sources: List[str] = field(default_factory=list)
    categories: List[str] = field(default_factory=list)
    max_records: Optional[int] = None
    output_path: Optional[str] = None

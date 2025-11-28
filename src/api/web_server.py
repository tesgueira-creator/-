"""
XENODATA SCRAPER - Web Server
=============================
Flask web interface with real-time monitoring and API endpoints.

Extended Features (v3.0):
- Full-text search with FTS5
- Authentication & multi-user support
- Notification system (Email, Slack, Discord, Telegram)
- Data quality scoring
- API documentation (OpenAPI 3.0)
- Advanced caching (Memory, SQLite, Redis)
- Browser automation integration
"""

import logging
import sys
import threading
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Optional, Dict, Any, List

# Add project root to path
_project_root = Path(__file__).parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from flask import (  # type: ignore[import]
    Flask,
    render_template,
    jsonify,
    request,
    send_from_directory,
)
from flask_socketio import SocketIO, emit  # type: ignore[import]

import config

# Import new v3.0 modules
try:
    from src.analysis.search_engine import get_search_engine
    from src.analysis.search_engine import SearchEngine as _SearchEngine  # noqa: F401

    SEARCH_AVAILABLE = True
except ImportError:
    SEARCH_AVAILABLE = False

try:
    from src.api.realtime import get_event_manager  # noqa: F401

    REALTIME_AVAILABLE = True
except ImportError:
    REALTIME_AVAILABLE = False

try:
    from src.utils.smart_images import get_image_processor

    SMART_IMAGES_AVAILABLE = True
except ImportError:
    SMART_IMAGES_AVAILABLE = False

try:
    from src.analysis.analytics_engine import get_analytics_engine

    ANALYTICS_AVAILABLE = True
except ImportError:
    ANALYTICS_AVAILABLE = False

try:
    from src.api.auth import get_auth_manager, Role  # noqa: F401

    AUTH_AVAILABLE = True
except ImportError:
    AUTH_AVAILABLE = False

try:
    from src.utils.notifications import get_notification_manager

    NOTIFICATIONS_AVAILABLE = True
except ImportError:
    NOTIFICATIONS_AVAILABLE = False

try:
    from src.ui.browser_automation import BrowserAutomation

    BROWSER_AUTOMATION_AVAILABLE = True
except ImportError:
    BROWSER_AUTOMATION_AVAILABLE = False

try:
    from src.utils.cache import get_cache_manager, cached  # noqa: F401

    CACHE_AVAILABLE = True
except ImportError:
    CACHE_AVAILABLE = False

try:
    from src.analysis.quality import get_quality_manager, QualityLevel  # noqa: F401

    QUALITY_AVAILABLE = True
except ImportError:
    QUALITY_AVAILABLE = False

try:
    from src.api.api_docs import APIDocumentation  # noqa: F401

    API_DOCS_AVAILABLE = True
except ImportError:
    API_DOCS_AVAILABLE = False

logger = logging.getLogger(__name__)


# =============================================================================
# Flask App Setup
# =============================================================================

app = Flask(
    __name__,
    template_folder=str(config.WEB_TEMPLATE_DIR),
    static_folder=str(config.WEB_STATIC_DIR),
)

app.secret_key = config.WEB_SECRET_KEY
socketio = SocketIO(app, cors_allowed_origins="*")


# =============================================================================
# Global State
# =============================================================================


class ScraperState:
    """Global scraper state for web interface."""

    def __init__(self):
        self.is_running = False
        self.current_task = None
        self.progress = 0
        self.total = 0
        self.logs: List[Dict[str, Any]] = []
        self.stats: Dict[str, Any] = {}
        self.errors: List[Dict[str, Any]] = []
        self.last_update = datetime.utcnow().isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_running": self.is_running,
            "current_task": self.current_task,
            "progress": self.progress,
            "total": self.total,
            "last_update": self.last_update,
        }

    def add_log(self, message: str, level: str = "INFO"):
        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": level,
            "message": message,
        }
        self.logs.append(entry)
        if len(self.logs) > 100:
            self.logs = self.logs[-100:]
        if len(self.logs) > 100:
            self.logs = self.logs[-100:]

        # Emit to websocket
        socketio.emit("log", entry)

    def update_progress(
        self, current: int, total: int, task: Optional[str] = None
    ) -> None:
        self.progress = current
        self.total = total
        if task:
            self.current_task = task
        self.last_update = datetime.utcnow().isoformat()

        socketio.emit(
            "progress",
            {
                "current": current,
                "total": total,
                "task": task,
                "percentage": int((current / total * 100)) if total else 0,
            },
        )


state = ScraperState()


# =============================================================================
# API Key Authentication
# =============================================================================


def require_api_key(f):
    """Decorator for API key authentication."""

    @wraps(f)
    def decorated(*args, **kwargs):
        if not config.API_KEY_REQUIRED:
            return f(*args, **kwargs)

        api_key = request.headers.get("X-API-Key")
        if api_key and api_key == config.API_KEY:
            return f(*args, **kwargs)

        return jsonify({"error": "Invalid or missing API key"}), 401

    return decorated


# =============================================================================
# Template Helpers
# =============================================================================


@app.context_processor
def utility_processor():
    """Add utility functions to templates."""

    def format_datetime(dt_str):
        if not dt_str:
            return "N/A"
        try:
            dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
            return dt.strftime("%Y-%m-%d %H:%M")
        except Exception:
            return dt_str[:16] if len(dt_str) > 16 else dt_str

    def format_number(num):
        if num is None:
            return "0"
        return "{:,}".format(int(num))

    return {
        "format_datetime": format_datetime,
        "format_number": format_number,
        "now": datetime.utcnow(),
    }


# =============================================================================
# Web Routes - Pages
# =============================================================================


@app.route("/")
def index():
    """Dashboard home page."""
    from storage import get_scrape_stats, get_article_count

    stats = get_scrape_stats()
    stats["total_articles"] = get_article_count()

    # Pass state dict with logs included
    state_data = state.to_dict()
    state_data["logs"] = state.logs

    return render_template("dashboard.html", stats=stats, state=state_data)


@app.route("/sources")
def sources_page():
    """Sources management page."""
    from crawler import load_sources

    sources = load_sources()
    return render_template("sources.html", sources=sources)


@app.route("/logs")
def logs_page():
    """Logs viewer page."""
    return render_template("logs.html", logs=state.logs[-50:])


@app.route("/articles")
def articles_page():
    """Articles browser page."""
    from storage import get_recent_articles, search_articles

    query = request.args.get("q", "")
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))

    if query:
        articles = search_articles(query, limit=per_page * page)
    else:
        articles = get_recent_articles(limit=per_page * page)

    # Paginate
    start = (page - 1) * per_page
    articles = articles[start : start + per_page]

    return render_template(
        "articles.html",
        articles=articles,
        query=query,
        page=page,
        per_page=per_page,
    )


@app.route("/ufo-reports")
def ufo_reports_page():
    """UFO reports page."""
    return render_template("ufo_reports.html")


@app.route("/images")
def images_page():
    """Image gallery page."""
    return render_template("images.html")


@app.route("/admin")
def admin_page():
    """Admin control panel."""
    import platform
    import sys
    import os

    system_info = {
        "python_version": sys.version,
        "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
    }

    current_config = {
        "request_timeout": config.REQUEST_TIMEOUT,
        "max_retries": config.MAX_RETRIES,
        "rate_limit": config.RATE_LIMIT_REQUESTS_PER_MINUTE,
        "scheduler_interval": config.SCHEDULER_INTERVAL_MINUTES,
        "download_images": config.DOWNLOAD_IMAGES,
        "max_pages": config.DEFAULT_MAX_PAGES,
        "ssl_verify": getattr(config, "SSL_VERIFY", True),
        "ssl_fallback": getattr(config, "SSL_FALLBACK", True),
    }

    return render_template(
        "admin.html",
        config=current_config,
        system=system_info,
    )


@app.route("/analytics")
def analytics_page():
    """Analytics dashboard page."""
    from storage import get_scrape_stats, get_article_count

    stats = get_scrape_stats()
    stats["total_articles"] = get_article_count()

    return render_template("analytics.html", stats=stats)


@app.route("/ssl-health")
def ssl_health_page():
    """SSL health monitoring page."""
    return render_template("ssl_health.html")


@app.route("/terminal")
def terminal_page():
    """DeepShell terminal page."""
    return render_template("terminal.html")


@app.route("/settings")
def settings_page():
    """Settings page."""
    current_config = {
        "request_timeout": config.REQUEST_TIMEOUT,
        "max_retries": config.MAX_RETRIES,
        "rate_limit": config.RATE_LIMIT_REQUESTS_PER_MINUTE,
        "scheduler_interval": config.SCHEDULER_INTERVAL_MINUTES,
        "download_images": config.DOWNLOAD_IMAGES,
        "max_pages": config.DEFAULT_MAX_PAGES,
    }
    return render_template("settings.html", config=current_config)


# =============================================================================
# Page Routes - New v3.0 Features
# =============================================================================


@app.route("/search")
def search_page():
    """Advanced search page."""
    return render_template("search.html")


@app.route("/notifications")
def notifications_page():
    """Notifications management page."""
    return render_template("notifications.html")


@app.route("/quality")
def quality_page():
    """Data quality dashboard."""
    return render_template("quality.html")


@app.route("/api-docs")
def api_docs_page():
    """API documentation page (Swagger UI)."""
    if API_DOCS_AVAILABLE:
        api_docs = APIDocumentation(app)
        return api_docs.get_swagger_ui_html()
    return "API Documentation not available", 503


@app.route("/api-docs/redoc")
def api_docs_redoc_page():
    """API documentation page (ReDoc)."""
    if API_DOCS_AVAILABLE:
        api_docs = APIDocumentation(app)
        return api_docs.get_redoc_html()
    return "API Documentation not available", 503


# =============================================================================
# API Routes - Data
# =============================================================================


@app.route("/api/v1/stats")
@require_api_key
def api_stats():
    """Get scraping statistics."""
    from storage import get_scrape_stats, get_article_count

    stats = get_scrape_stats()
    stats["total_articles"] = get_article_count()
    stats["scraper_state"] = state.to_dict()

    return jsonify(stats)


@app.route("/api/v1/articles")
@require_api_key
def api_articles():
    """Get articles list."""
    from storage import get_recent_articles, search_articles

    query = request.args.get("q", "")
    limit = int(request.args.get("limit", 20))
    offset = int(request.args.get("offset", 0))
    source = request.args.get("source", "")

    if query:
        articles = search_articles(query, limit=limit + offset)
    else:
        articles = get_recent_articles(limit=limit + offset)

    # Filter by source if specified
    if source:
        articles = [a for a in articles if a.get("source") == source]

    articles = articles[offset : offset + limit]

    return jsonify(
        {
            "articles": articles,
            "total": len(articles),
            "limit": limit,
            "offset": offset,
        }
    )


@app.route("/api/v1/article/<article_id>")
@require_api_key
def api_article(article_id):
    """Get single article."""
    from storage import get_article_by_id

    article = get_article_by_id(article_id)
    if article:
        return jsonify(article)
    return jsonify({"error": "Article not found"}), 404


@app.route("/api/v1/sources")
@require_api_key
def api_sources():
    """Get configured sources."""
    from crawler import load_sources

    sources = load_sources()
    return jsonify({"sources": sources})


@app.route("/api/v1/logs")
@require_api_key
def api_logs():
    """Get recent logs."""
    limit = int(request.args.get("limit", 50))
    level = request.args.get("level", "")

    logs = state.logs[-limit:]
    if level:
        logs = [log for log in logs if log["level"] == level.upper()]

    return jsonify({"logs": logs})


# =============================================================================
# API Routes - Full-Text Search (v3.0)
# =============================================================================


@app.route("/api/v1/search")
@require_api_key
def api_search():
    """Full-text search with advanced features."""
    if not SEARCH_AVAILABLE:
        return jsonify({"error": "Search module not available"}), 503

    query = request.args.get("q", "")
    limit = int(request.args.get("limit", 20))
    offset = int(request.args.get("offset", 0))
    source_filter = request.args.get("source")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    sort_by = request.args.get("sort", "relevance")

    if not query:
        return jsonify({"error": "Query parameter 'q' required"}), 400

    try:
        search_engine = get_search_engine()
        results = search_engine.search(
            query=query,
            limit=limit,
            offset=offset,
            source=source_filter,
            date_from=date_from,
            date_to=date_to,
            sort_by=sort_by,
        )
        return jsonify(results)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/search/autocomplete")
@require_api_key
def api_search_autocomplete():
    """Get search autocomplete suggestions."""
    if not SEARCH_AVAILABLE:
        return jsonify({"error": "Search module not available"}), 503

    query = request.args.get("q", "")
    limit = int(request.args.get("limit", 10))

    if not query or len(query) < 2:
        return jsonify({"suggestions": []})

    try:
        search_engine = get_search_engine()
        suggestions = search_engine.autocomplete(query, limit=limit)
        return jsonify({"suggestions": suggestions})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/search/saved", methods=["GET"])
@require_api_key
def api_get_saved_searches():
    """Get saved searches for current user."""
    if not SEARCH_AVAILABLE:
        return jsonify({"error": "Search module not available"}), 503

    user_id = request.args.get("user_id", "default")

    try:
        search_engine = get_search_engine()
        searches = search_engine.get_saved_searches(user_id)
        return jsonify({"saved_searches": searches})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/search/saved", methods=["POST"])
@require_api_key
def api_save_search():
    """Save a search query."""
    if not SEARCH_AVAILABLE:
        return jsonify({"error": "Search module not available"}), 503

    data = request.get_json() or {}
    user_id = data.get("user_id", "default")
    name = data.get("name")
    query = data.get("query")

    if not name or not query:
        return jsonify({"error": "name and query required"}), 400

    try:
        search_engine = get_search_engine()
        search_id = search_engine.save_search(user_id, name, query)
        return jsonify({"status": "saved", "search_id": search_id})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/search/saved/<search_id>", methods=["DELETE"])
@require_api_key
def api_delete_saved_search(search_id):
    """Delete a saved search."""
    if not SEARCH_AVAILABLE:
        return jsonify({"error": "Search module not available"}), 503

    try:
        search_engine = get_search_engine()
        search_engine.delete_saved_search(search_id)
        return jsonify({"status": "deleted"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/search/facets")
@require_api_key
def api_search_facets():
    """Get search facets (sources, date ranges, etc.)."""
    if not SEARCH_AVAILABLE:
        return jsonify({"error": "Search module not available"}), 503

    try:
        search_engine = get_search_engine()
        facets = search_engine.get_facets()
        return jsonify(facets)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =============================================================================
# API Routes - Authentication (v3.0)
# =============================================================================


@app.route("/api/v1/auth/register", methods=["POST"])
def api_auth_register():
    """Register a new user."""
    if not AUTH_AVAILABLE:
        return jsonify({"error": "Auth module not available"}), 503

    data = request.get_json() or {}
    username = data.get("username")
    email = data.get("email")
    password = data.get("password")

    if not all([username, email, password]):
        return jsonify({"error": "username, email, password required"}), 400

    try:
        auth_manager = get_auth_manager()
        user = auth_manager.create_user(
            username=username, email=email, password=password, role=Role.USER
        )
        return (
            jsonify(
                {
                    "status": "registered",
                    "user_id": user.id,
                    "username": user.username,
                }
            ),
            201,
        )
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/auth/login", methods=["POST"])
def api_auth_login():
    """Authenticate and get JWT token."""
    if not AUTH_AVAILABLE:
        return jsonify({"error": "Auth module not available"}), 503

    data = request.get_json() or {}
    username = data.get("username")
    password = data.get("password")

    if not all([username, password]):
        return jsonify({"error": "username and password required"}), 400

    try:
        auth_manager = get_auth_manager()
        result = auth_manager.authenticate(username, password)
        if result:
            return jsonify(result)
        return jsonify({"error": "Invalid credentials"}), 401
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/auth/refresh", methods=["POST"])
def api_auth_refresh():
    """Refresh JWT token."""
    if not AUTH_AVAILABLE:
        return jsonify({"error": "Auth module not available"}), 503

    data = request.get_json() or {}
    refresh_token = data.get("refresh_token")

    if not refresh_token:
        return jsonify({"error": "refresh_token required"}), 400

    try:
        auth_manager = get_auth_manager()
        result = auth_manager.refresh_token(refresh_token)
        if result:
            return jsonify(result)
        return jsonify({"error": "Invalid refresh token"}), 401
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/auth/me")
@require_api_key
def api_auth_me():
    """Get current user info."""
    if not AUTH_AVAILABLE:
        return jsonify({"error": "Auth module not available"}), 503

    # Get token from Authorization header
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
        try:
            auth_manager = get_auth_manager()
            payload = auth_manager.verify_token(token)
            if payload:
                user = auth_manager.get_user_by_id(payload.get("user_id"))
                if user:
                    return jsonify(
                        {
                            "user_id": user.id,
                            "username": user.username,
                            "email": user.email,
                            "role": user.role.value,
                        }
                    )
        except Exception:
            pass

    return jsonify({"error": "Not authenticated"}), 401


# =============================================================================
# API Routes - Notifications (v3.0)
# =============================================================================


@app.route("/api/v1/notifications/channels")
@require_api_key
def api_notification_channels():
    """Get configured notification channels."""
    if not NOTIFICATIONS_AVAILABLE:
        return jsonify({"error": "Notifications module not available"}), 503

    try:
        nm = get_notification_manager()
        channels = nm.get_channel_status()
        return jsonify({"channels": channels})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/notifications/channels/<channel_type>", methods=["POST"])
@require_api_key
def api_configure_notification_channel(channel_type):
    """Configure a notification channel."""
    if not NOTIFICATIONS_AVAILABLE:
        return jsonify({"error": "Notifications module not available"}), 503

    data = request.get_json() or {}

    try:
        nm = get_notification_manager()
        nm.configure_channel(channel_type, data)
        return jsonify({"status": "configured", "channel": channel_type})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/notifications/test/<channel_type>", methods=["POST"])
@require_api_key
def api_test_notification_channel(channel_type):
    """Send test notification to channel."""
    if not NOTIFICATIONS_AVAILABLE:
        return jsonify({"error": "Notifications module not available"}), 503

    try:
        nm = get_notification_manager()
        success = nm.send_test(channel_type)
        if success:
            return jsonify({"status": "sent", "channel": channel_type})
        return jsonify({"error": "Failed to send test"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/notifications/alerts")
@require_api_key
def api_get_alerts():
    """Get configured alerts."""
    if not NOTIFICATIONS_AVAILABLE:
        return jsonify({"error": "Notifications module not available"}), 503

    try:
        nm = get_notification_manager()
        alerts = nm.get_alerts()
        return jsonify({"alerts": alerts})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/notifications/alerts", methods=["POST"])
@require_api_key
def api_create_alert():
    """Create a new alert."""
    if not NOTIFICATIONS_AVAILABLE:
        return jsonify({"error": "Notifications module not available"}), 503

    data = request.get_json() or {}

    try:
        nm = get_notification_manager()
        alert_id = nm.create_alert(
            name=data.get("name"),
            condition=data.get("condition"),
            channels=data.get("channels", []),
            message_template=data.get("message_template"),
        )
        return jsonify({"status": "created", "alert_id": alert_id}), 201
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/notifications/alerts/<alert_id>", methods=["DELETE"])
@require_api_key
def api_delete_alert(alert_id):
    """Delete an alert."""
    if not NOTIFICATIONS_AVAILABLE:
        return jsonify({"error": "Notifications module not available"}), 503

    try:
        nm = get_notification_manager()
        nm.delete_alert(alert_id)
        return jsonify({"status": "deleted"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =============================================================================
# API Routes - Data Quality (v3.0)
# =============================================================================


@app.route("/api/v1/quality/score", methods=["POST"])
@require_api_key
def api_quality_score():
    """Score data quality for an item."""
    if not QUALITY_AVAILABLE:
        return jsonify({"error": "Quality module not available"}), 503

    data = request.get_json() or {}
    item_type = data.get("type", "article")

    try:
        qm = get_quality_manager()

        if item_type == "article":
            result = qm.score_article(data.get("article", {}))
        elif item_type == "ufo_report":
            result = qm.score_ufo_report(data.get("report", {}))
        elif item_type == "image":
            result = qm.score_image(data.get("image_path"))
        else:
            return jsonify({"error": "Invalid type"}), 400

        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/quality/batch", methods=["POST"])
@require_api_key
def api_quality_batch():
    """Score quality for multiple items."""
    if not QUALITY_AVAILABLE:
        return jsonify({"error": "Quality module not available"}), 503

    data = request.get_json() or {}
    items = data.get("items", [])
    item_type = data.get("type", "article")

    if not items:
        return jsonify({"error": "items array required"}), 400

    try:
        qm = get_quality_manager()
        results = qm.batch_score(items, item_type)
        return jsonify({"results": results})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/quality/stats")
@require_api_key
def api_quality_stats():
    """Get quality statistics across all data."""
    if not QUALITY_AVAILABLE:
        return jsonify({"error": "Quality module not available"}), 503

    try:
        qm = get_quality_manager()
        stats = qm.get_quality_stats()
        return jsonify(stats)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/quality/issues")
@require_api_key
def api_quality_issues():
    """Get items with quality issues."""
    if not QUALITY_AVAILABLE:
        return jsonify({"error": "Quality module not available"}), 503

    level = request.args.get("level", "low")
    limit = int(request.args.get("limit", 50))

    try:
        qm = get_quality_manager()
        issues = qm.get_quality_issues(
            min_level=QualityLevel[level.upper()], limit=limit
        )
        return jsonify({"issues": issues})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =============================================================================
# API Routes - Cache Management (v3.0)
# =============================================================================


@app.route("/api/v1/cache/stats")
@require_api_key
def api_cache_stats():
    """Get cache statistics."""
    if not CACHE_AVAILABLE:
        return jsonify({"error": "Cache module not available"}), 503

    try:
        cm = get_cache_manager()
        stats = cm.get_stats()
        return jsonify(stats)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/cache/clear", methods=["POST"])
@require_api_key
def api_cache_clear_v3():
    """Clear cache (v3 with tiered support)."""
    if not CACHE_AVAILABLE:
        # Fall back to legacy cache clear
        import shutil

        cache_dir = config.DATA_DIR / "cache"
        try:
            if cache_dir.exists():
                shutil.rmtree(cache_dir)
                cache_dir.mkdir(parents=True, exist_ok=True)
            return jsonify({"status": "success", "message": "Cache cleared"})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    data = request.get_json() or {}
    tier = data.get("tier")  # memory, sqlite, redis, or None for all

    try:
        cm = get_cache_manager()
        cm.clear(tier=tier)
        tier_msg = f" (tier: {tier})" if tier else ""
        return jsonify(
            {
                "status": "success",
                "message": "Cache cleared" + tier_msg,
            }
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/cache/keys")
@require_api_key
def api_cache_keys():
    """List cache keys (for debugging)."""
    if not CACHE_AVAILABLE:
        return jsonify({"error": "Cache module not available"}), 503

    pattern = request.args.get("pattern", "*")
    limit = int(request.args.get("limit", 100))

    try:
        cm = get_cache_manager()
        keys = cm.list_keys(pattern=pattern, limit=limit)
        return jsonify({"keys": keys, "count": len(keys)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =============================================================================
# API Routes - API Documentation (v3.0)
# =============================================================================


@app.route("/api/v1/openapi.json")
def api_openapi_spec():
    """Get OpenAPI 3.0 specification."""
    if not API_DOCS_AVAILABLE:
        return jsonify({"error": "API docs module not available"}), 503

    try:
        api_docs = APIDocumentation(app)
        spec = api_docs.generate_spec()
        return jsonify(spec)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =============================================================================
# API Routes - Smart Images (v3.0)
# =============================================================================


@app.route("/api/v1/images/analyze", methods=["POST"])
@require_api_key
def api_analyze_image():
    """Analyze an image for quality and categorization."""
    if not SMART_IMAGES_AVAILABLE:
        return jsonify({"error": "Smart images module not available"}), 503

    data = request.get_json() or {}
    image_path = data.get("path")
    image_url = data.get("url")

    if not image_path and not image_url:
        return jsonify({"error": "path or url required"}), 400

    try:
        processor = get_image_processor()
        result = processor.analyze_image(path=image_path, url=image_url)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/images/duplicates")
@require_api_key
def api_find_duplicate_images():
    """Find duplicate images using perceptual hashing."""
    if not SMART_IMAGES_AVAILABLE:
        return jsonify({"error": "Smart images module not available"}), 503

    threshold = float(request.args.get("threshold", 0.9))

    try:
        processor = get_image_processor()
        duplicates = processor.find_duplicates(threshold=threshold)
        return jsonify({"duplicates": duplicates})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/images/process", methods=["POST"])
@require_api_key
def api_process_images():
    """Process images (resize, optimize, generate thumbnails)."""
    if not SMART_IMAGES_AVAILABLE:
        return jsonify({"error": "Smart images module not available"}), 503

    data = request.get_json() or {}
    paths = data.get("paths", [])
    operations = data.get("operations", ["thumbnail"])

    if not paths:
        return jsonify({"error": "paths array required"}), 400

    try:
        processor = get_image_processor()
        results = processor.batch_process(paths, operations)
        return jsonify({"results": results})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =============================================================================
# API Routes - Advanced Analytics (v3.0)
# =============================================================================


@app.route("/api/v1/analytics/trends")
@require_api_key
def api_analytics_trends():
    """Get trend analysis for scraped data."""
    if not ANALYTICS_AVAILABLE:
        return jsonify({"error": "Analytics module not available"}), 503

    period = request.args.get("period", "week")
    metric = request.args.get("metric", "articles")

    try:
        engine = get_analytics_engine()
        trends = engine.get_trends(period=period, metric=metric)
        return jsonify(trends)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/analytics/export/<format_type>", methods=["POST"])
@require_api_key
def api_analytics_export_v3(format_type):
    """Export data in various formats (v3 with more options)."""
    if not ANALYTICS_AVAILABLE:
        return jsonify({"error": "Analytics module not available"}), 503

    data = request.get_json() or {}
    filters = data.get("filters", {})

    try:
        engine = get_analytics_engine()
        result = engine.export(format_type=format_type, filters=filters)
        return jsonify(result)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/analytics/report", methods=["POST"])
@require_api_key
def api_generate_report():
    """Generate a comprehensive analytics report."""
    if not ANALYTICS_AVAILABLE:
        return jsonify({"error": "Analytics module not available"}), 503

    data = request.get_json() or {}
    report_type = data.get("type", "summary")
    date_range = data.get("date_range", "week")

    try:
        engine = get_analytics_engine()
        report = engine.generate_report(
            report_type=report_type,
            date_range=date_range,
        )
        return jsonify(report)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =============================================================================
# API Routes - Browser Automation (v3.0)
# =============================================================================


@app.route("/api/v1/automation/scrape", methods=["POST"])
@require_api_key
def api_automation_scrape():
    """Scrape a JavaScript-rendered page using browser automation."""
    if not BROWSER_AUTOMATION_AVAILABLE:
        return jsonify({"error": "Browser automation not available"}), 503

    data = request.get_json() or {}
    url = data.get("url")
    wait_for = data.get("wait_for")
    screenshot = data.get("screenshot", False)

    if not url:
        return jsonify({"error": "url required"}), 400

    try:
        automation = BrowserAutomation()
        result = automation.scrape_page(
            url=url, wait_for=wait_for, screenshot=screenshot
        )
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/automation/status")
@require_api_key
def api_automation_status():
    """Get browser automation status."""
    if not BROWSER_AUTOMATION_AVAILABLE:
        return jsonify(
            {
                "available": False,
                "error": "Browser automation module not available",
            }
        )

    try:
        automation = BrowserAutomation()
        status = automation.get_status()
        return jsonify({"available": True, **status})
    except Exception as e:
        return jsonify({"available": False, "error": str(e)})


# =============================================================================
# API Routes - Images
# =============================================================================


@app.route("/api/v1/images")
@require_api_key
def api_images():
    """Get scraped images."""
    source = request.args.get("source", "")
    limit = int(request.args.get("limit", 50))
    offset = int(request.args.get("offset", 0))

    # Get images from data directory
    images_dir = config.DATA_DIR / "images"
    images = []

    if images_dir.exists():
        for source_dir in images_dir.iterdir():
            if source_dir.is_dir():
                if source and source_dir.name != source:
                    continue
                for img_file in source_dir.iterdir():
                    if img_file.suffix.lower() in [
                        ".jpg",
                        ".jpeg",
                        ".png",
                        ".gif",
                        ".webp",
                    ]:
                        images.append(
                            {
                                "id": img_file.stem,
                                "filename": img_file.name,
                                "source": source_dir.name,
                                "path": (
                                    f"/data/images/{source_dir.name}"
                                    f"/{img_file.name}"
                                ),
                                "size": img_file.stat().st_size,
                                "modified": datetime.fromtimestamp(
                                    img_file.stat().st_mtime
                                ).isoformat(),
                            }
                        )

    # Sort by modified date
    images.sort(key=lambda x: x["modified"], reverse=True)

    return jsonify(
        {
            "images": images[offset : offset + limit],
            "total": len(images),
            "limit": limit,
            "offset": offset,
        }
    )


@app.route("/api/v1/images/scrape", methods=["POST"])
@require_api_key
def api_scrape_images():
    """Scrape images from UFO reports."""
    data = request.get_json() or {}
    url = data.get("url")
    source = data.get("source", "general")

    if not url:
        return jsonify({"error": "URL required"}), 400

    try:
        from image_scraper import ImageScraper

        scraper = ImageScraper()
        images = scraper.scrape_report_images(url, source)

        result = {
            "success": True,
            "images_found": len(images),
            "images": images,
        }
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =============================================================================
# API Routes - Analytics
# =============================================================================


@app.route("/api/v1/analytics")
@require_api_key
def api_analytics():
    """Get comprehensive analytics data."""
    from storage import get_scrape_stats, get_article_count
    from storage import get_recent_articles
    from crawler import load_sources

    stats = get_scrape_stats()
    stats["total_articles"] = get_article_count()
    sources = load_sources()

    # Calculate source distribution
    source_dist = {}
    articles = get_recent_articles(limit=1000)
    for article in articles:
        src = article.get("source", "unknown")
        source_dist[src] = source_dist.get(src, 0) + 1

    # Weekly activity (simulated from recent data)
    weekly_activity = {
        "labels": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "data": [0, 0, 0, 0, 0, 0, 0],
    }

    for article in articles:
        try:
            date_str = article.get("published") or article.get("scraped_at")
            if date_str:
                dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                day_of_week = dt.weekday()
                weekly_activity["data"][day_of_week] += 1
        except Exception:
            pass

    return jsonify(
        {
            "stats": stats,
            "source_distribution": source_dist,
            "source_count": len(sources),
            "weekly_activity": weekly_activity,
            "success_rate": 95.0,  # Placeholder
        }
    )


@app.route("/api/v1/analytics/export", methods=["POST"])
@require_api_key
def api_analytics_export():
    """Export analytics report."""
    data = request.get_json() or {}
    format_type = data.get("format", "json")

    # Generate report
    from storage import export_data

    try:
        filepath = export_data(format_type)
        return jsonify({"status": "success", "file": str(filepath)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =============================================================================
# API Routes - Admin
# =============================================================================


@app.route("/api/v1/config", methods=["GET"])
@require_api_key
def api_get_config():
    """Get current configuration."""
    return jsonify(
        {
            "request_timeout": config.REQUEST_TIMEOUT,
            "max_retries": config.MAX_RETRIES,
            "rate_limit": config.RATE_LIMIT_REQUESTS_PER_MINUTE,
            "scheduler_interval": config.SCHEDULER_INTERVAL_MINUTES,
            "download_images": config.DOWNLOAD_IMAGES,
            "max_pages": config.DEFAULT_MAX_PAGES,
            "ssl_verify": getattr(config, "SSL_VERIFY", True),
            "ssl_fallback": getattr(config, "SSL_FALLBACK", True),
        }
    )


@app.route("/api/v1/config", methods=["POST"])
@require_api_key
def api_update_config():
    """Update configuration."""
    data = request.get_json() or {}

    updated = []
    if "request_timeout" in data:
        config.REQUEST_TIMEOUT = int(data["request_timeout"])
        updated.append("request_timeout")
    if "max_retries" in data:
        config.MAX_RETRIES = int(data["max_retries"])
        updated.append("max_retries")
    if "rate_limit" in data:
        config.RATE_LIMIT_REQUESTS_PER_MINUTE = int(data["rate_limit"])
        updated.append("rate_limit")
    if "download_images" in data:
        config.DOWNLOAD_IMAGES = bool(data["download_images"])
        updated.append("download_images")
    if "ssl_verify" in data:
        config.SSL_VERIFY = bool(data["ssl_verify"])
        updated.append("ssl_verify")
    if "ssl_fallback" in data:
        config.SSL_FALLBACK = bool(data["ssl_fallback"])
        updated.append("ssl_fallback")

    return jsonify({"status": "updated", "updated_fields": updated})


@app.route("/api/v1/admin/database/stats")
@require_api_key
def api_database_stats():
    """Get database statistics."""
    db_path = config.DATA_DIR / "scraper.db"
    json_dir = config.DATA_DIR / "json"
    images_dir = config.DATA_DIR / "images"

    stats = {
        "database_size": 0,
        "json_files": 0,
        "images_count": 0,
        "total_size_mb": 0,
    }

    if db_path.exists():
        stats["database_size"] = db_path.stat().st_size

    if json_dir.exists():
        for f in json_dir.rglob("*.json"):
            stats["json_files"] += 1

    if images_dir.exists():
        for f in images_dir.rglob("*"):
            if f.is_file():
                stats["images_count"] += 1

    # Calculate total size
    total = 0
    if config.DATA_DIR.exists():
        for f in config.DATA_DIR.rglob("*"):
            if f.is_file():
                total += f.stat().st_size
    stats["total_size_mb"] = round(total / (1024 * 1024), 2)

    return jsonify(stats)


@app.route("/api/v1/admin/database/optimize", methods=["POST"])
@require_api_key
def api_optimize_database():
    """Optimize SQLite database."""
    try:
        from storage import optimize_database

        optimize_database()
        return jsonify({"status": "success", "message": "Database optimized"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/admin/cache/clear", methods=["POST"])
@require_api_key
def api_clear_cache():
    """Clear cache."""
    import shutil

    cache_dir = config.DATA_DIR / "cache"

    try:
        if cache_dir.exists():
            shutil.rmtree(cache_dir)
            cache_dir.mkdir(parents=True, exist_ok=True)
        return jsonify({"status": "success", "message": "Cache cleared"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =============================================================================
# API Routes - SSL Health
# =============================================================================


@app.route("/api/v1/ssl/status")
@require_api_key
def api_ssl_status():
    """Get SSL status for all sources."""
    from crawler import load_sources
    from ssl_solutions import SSLSolutionManager

    sources = load_sources()
    ssl_manager = SSLSolutionManager()

    results = []
    for source in sources:
        url = source.get("url", "")
        domain = url.split("//")[1].split("/")[0] if "//" in url else url

        result = {
            "id": source.get("name", "").replace(" ", "_").lower(),
            "name": source.get("name", "Unknown"),
            "url": url,
            "status": "unknown",
            "issuer": None,
            "expiry_date": None,
            "days_until_expiry": None,
            "bypassed": ssl_manager.is_bypassed(domain),
        }

        # Quick SSL check
        try:
            import ssl
            import socket

            context = ssl.create_default_context()
            with socket.create_connection((domain, 443), timeout=5) as sock:
                ssock = context.wrap_socket(sock, server_hostname=domain)
                with ssock:
                    cert = ssock.getpeercert()
                    not_after = cert.get("notAfter", "")
                    if not_after:
                        from datetime import datetime as dt

                        expiry = dt.strptime(not_after, "%b %d %H:%M:%S %Y %Z")
                        result["expiry_date"] = expiry.strftime("%Y-%m-%d")
                        days_left = (expiry - dt.utcnow()).days
                        result["days_until_expiry"] = days_left
                        if days_left > 30:
                            result["status"] = "valid"
                        else:
                            result["status"] = "expiring"
                    result["issuer"] = dict(cert.get("issuer", [[]])[-1]).get(
                        "organizationName", "Unknown"
                    )
        except Exception as e:
            result["status"] = "error"
            result["error"] = str(e)

        results.append(result)

    return jsonify(results)


@app.route("/api/v1/ssl/check/<source_id>", methods=["POST"])
@require_api_key
def api_check_ssl(source_id):
    """Check SSL for specific source."""
    from crawler import load_sources
    from ssl_solutions import SSLSolutionManager

    sources = load_sources()
    ssl_manager = SSLSolutionManager()

    # Find source
    source = None
    for s in sources:
        if s.get("name", "").replace(" ", "_").lower() == source_id:
            source = s
            break

    if not source:
        return jsonify({"error": "Source not found"}), 404

    url = source.get("url", "")
    diagnosis = ssl_manager.diagnose_ssl(url)

    return jsonify(diagnosis)


@app.route("/api/v1/ssl/bypass/<source_id>", methods=["POST"])
@require_api_key
def api_bypass_ssl(source_id):
    """Bypass SSL verification for source."""
    from crawler import load_sources
    from ssl_solutions import SSLSolutionManager

    sources = load_sources()
    ssl_manager = SSLSolutionManager()

    # Find source
    source = None
    for s in sources:
        if s.get("name", "").replace(" ", "_").lower() == source_id:
            source = s
            break

    if not source:
        return jsonify({"error": "Source not found"}), 404

    url = source.get("url", "")
    domain = url.split("//")[1].split("/")[0] if "//" in url else url

    ssl_manager.add_bypass(domain)
    state.add_log(f"SSL bypass enabled for {domain}", "WARNING")

    return jsonify({"status": "bypassed", "domain": domain})


@app.route("/api/v1/ssl/enable/<source_id>", methods=["POST"])
@require_api_key
def api_enable_ssl(source_id):
    """Re-enable SSL verification for source."""
    from crawler import load_sources
    from ssl_solutions import SSLSolutionManager

    sources = load_sources()
    ssl_manager = SSLSolutionManager()

    # Find source
    source = None
    for s in sources:
        if s.get("name", "").replace(" ", "_").lower() == source_id:
            source = s
            break

    if not source:
        return jsonify({"error": "Source not found"}), 404

    url = source.get("url", "")
    domain = url.split("//")[1].split("/")[0] if "//" in url else url

    ssl_manager.remove_bypass(domain)
    state.add_log(f"SSL verification enabled for {domain}", "INFO")

    return jsonify({"status": "enabled", "domain": domain})


# =============================================================================
# API Routes - Actions
# =============================================================================


@app.route("/api/v1/scrape/start", methods=["POST"])
@require_api_key
def api_start_scrape():
    """Start scraping operation."""
    data = request.get_json() or {}
    source_names = data.get("sources", [])

    if state.is_running:
        return jsonify({"error": "Scrape already running"}), 400

    def run_scrape():
        from crawler import scrape_standard_sources
        from storage import save_results

        state.is_running = True
        state.current_task = "Scraping sources"
        state.add_log("Starting scrape operation", "INFO")

        try:
            articles = scrape_standard_sources(
                source_names=source_names if source_names else None
            )

            if articles:
                stats = save_results(articles)
                state.add_log(
                    f"Scrape completed: {len(articles)} articles found, "
                    f"{stats['json_new']} new",
                    "SUCCESS",
                )
            else:
                state.add_log("No articles found", "WARNING")

        except Exception as e:
            state.add_log(f"Scrape error: {e}", "ERROR")
        finally:
            state.is_running = False
            state.current_task = None

    thread = threading.Thread(target=run_scrape)
    thread.start()

    return jsonify({"status": "started"})


@app.route("/api/v1/scrape/stop", methods=["POST"])
@require_api_key
def api_stop_scrape():
    """Stop scraping operation."""
    # Implement stop logic
    state.is_running = False
    state.add_log("Scrape stopped by user", "WARNING")
    return jsonify({"status": "stopped"})


@app.route("/api/v1/scrape/ufo", methods=["POST"])
@require_api_key
def api_scrape_ufo():
    """Scrape UFO reports."""
    if state.is_running:
        return jsonify({"error": "Scrape already running"}), 400

    def run_ufo_scrape():
        from adapters import scrape_ufo_reports

        state.is_running = True
        state.current_task = "Scraping UFO reports"
        state.add_log("Starting UFO reports scrape", "INFO")

        try:
            results = scrape_ufo_reports()
            total = sum(len(v) for v in results.values())
            state.add_log(f"UFO scrape completed: {total} reports", "SUCCESS")
        except Exception as e:
            state.add_log(f"UFO scrape error: {e}", "ERROR")
        finally:
            state.is_running = False
            state.current_task = None

    thread = threading.Thread(target=run_ufo_scrape)
    thread.start()

    return jsonify({"status": "started"})


@app.route("/api/v1/terminal/execute", methods=["POST"])
@require_api_key
def api_terminal_execute():
    """Execute a safe set of terminal commands via the web UI.

    This endpoint maps a limited set of textual commands to server actions
    (scraping, status, stats, sources, stop). It intentionally avoids
    executing arbitrary shell commands for security.
    """
    data = request.get_json() or {}
    cmd = (data.get("command") or "").strip()
    if not cmd:
        return jsonify({"error": "command required"}), 400

    # Normalize
    cmd_norm = cmd.lower().strip()

    # Built-in help
    if cmd_norm in ("help", "commands"):
        allowed = [
            "help",
            "scrape all",
            "scrape ufo",
            "scrape <source>",
            "status",
            "stats",
            "sources",
            "stop",
        ]
        msg = "Available commands: " + ", ".join(allowed)
        return jsonify({"output": [{"text": msg, "type": "info"}]})

    # Status - return current state
    if cmd_norm == "status":
        response_payload = {
            "output": [
                {"text": str(state.to_dict()), "type": "info"},
            ],
        }
        return jsonify(response_payload)

    # Stats - return basic metrics
    if cmd_norm == "stats":
        try:
            from storage import get_scrape_stats

            stats = get_scrape_stats()
            return jsonify({"output": [{"text": str(stats), "type": "info"}]})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    # Sources - list configured sources
    if cmd_norm == "sources":
        try:
            from crawler import load_sources

            srcs = load_sources()
            names = [s.get("name") for s in srcs]
            return jsonify({"output": [{"text": str(names), "type": "info"}]})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    # Stop - stop scrapers
    if cmd_norm == "stop":
        # Reuse existing stop logic
        return api_stop_scrape()

    # Scrape unkown source or standard
    if cmd_norm.startswith("scrape"):
        # 'scrape all' -> start full scrape
        if cmd_norm == "scrape all":
            return api_start_scrape()

        if cmd_norm == "scrape ufo":
            return api_scrape_ufo()

        # 'scrape <source>' - run a targeted scrape for one source
        parts = cmd.split(" ", 1)
        if len(parts) == 2:
            target = parts[1].strip()
            if target:
                # Start thread running scrape_standard_sources with this source
                def run_targeted():
                    from crawler import scrape_standard_sources
                    from storage import save_results

                    state.is_running = True
                    state.current_task = f"Scraping {target}"
                    msg = f"Starting targeted scrape: {target}"
                    state.add_log(msg, "INFO")
                    try:
                        articles = scrape_standard_sources(
                            source_names=[target],
                        )
                        if articles:
                            stats = save_results(articles)
                            found_count = stats.get("json_new", 0)
                            completed_msg = (
                                f"Targeted scrape completed: {len(articles)} "
                                f"articles found, {found_count} new"
                            )
                            state.add_log(completed_msg, "SUCCESS")
                        else:
                            state.add_log("No articles found", "WARNING")
                    except Exception as e:
                        state.add_log(f"Targeted scrape error: {e}", "ERROR")
                    finally:
                        state.is_running = False
                        state.current_task = None

                t = threading.Thread(target=run_targeted)
                t.start()
                text_msg = f"Targeted scrape for '{target}' started"
                return jsonify(
                    {
                        "output": [
                            {
                                "text": text_msg,
                                "type": "info",
                            }
                        ]
                    }
                )

    # Unknown command
    return (
        jsonify(
            {
                "error": (
                    "Unknown or unsupported command. Use 'help' to list "
                    "available commands."
                )
            }
        ),
        400,
    )


@app.route("/api/v1/export", methods=["POST"])
@require_api_key
def api_export():
    """Export data."""
    data = request.get_json() or {}
    format_type = data.get("format", "json")

    from storage import export_data

    try:
        filepath = export_data(format_type)
        return jsonify(
            {
                "status": "success",
                "file": str(filepath),
            }
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/test-url", methods=["POST"])
@require_api_key
def api_test_url():
    """Test URL scrapeability."""
    data = request.get_json() or {}
    url = data.get("url")

    if not url:
        return jsonify({"error": "URL required"}), 400

    try:
        from engine import scrape_url

        article = scrape_url(url)

        return jsonify(
            {
                "success": True,
                "title": article.get("title"),
                "content_length": len(article.get("content", "")),
                "images": len(article.get("images", [])),
                "tags": article.get("tags", []),
            }
        )
    except Exception as e:
        return jsonify(
            {
                "success": False,
                "error": str(e),
            }
        )


@app.route("/api/v1/scrape/url", methods=["POST"])
@require_api_key
def api_scrape_url():
    """Scrape a single URL and save result."""
    data = request.get_json() or {}
    url = data.get("url")

    if not url:
        return jsonify({"error": "URL required"}), 400

    try:
        from engine import scrape_url
        from storage import save_results

        article = scrape_url(url)
        if not article:
            return (
                jsonify({"success": False, "error": "No content scraped"}),
                400,
            )

        stats = save_results([article])
        state.add_log(
            f"Scraped URL {url} (new: {stats.get('json_new', 0)})",
            "INFO",
        )
        return jsonify(
            {
                "success": True,
                "saved": stats,
                "article": {
                    "id": article.get("id"),
                    "title": article.get("title"),
                },
            }
        )
    except Exception as e:
        state.add_log(f"Scrape URL error: {e}", "ERROR")
        return jsonify({"success": False, "error": str(e)}), 500


# =============================================================================
# API Routes - Smart Analysis (AI-free text analysis)
# =============================================================================

# Import smart analysis modules
try:
    import hashlib
    from concurrent.futures import ThreadPoolExecutor, TimeoutError

    from text_analyzer import TextAnalyzer
    from advanced_filters import ArticleFilter
    from collections_manager import CollectionManager
    from trend_analysis import TrendAnalyzer
    from related_articles import RelatedArticles

    SMART_ANALYSIS_AVAILABLE = True
except ImportError:
    SMART_ANALYSIS_AVAILABLE = False


# Helper: build cache key for articles list
def _articles_key_from_list(articles: List[Dict]) -> str:
    # Build lightweight fingerprint from id and timestamp to detect updates
    key_parts = []
    for a in articles:
        aid = a.get("id") or a.get("url")
        ts = a.get("scraped_at") or a.get("published_date") or a.get("updated_at") or ""
        key_parts.append(f"{aid}:{ts}")
    joined = "|".join(key_parts)
    # Avoid huge keys; compress with md5 if long
    if len(joined) > 512:
        return hashlib.md5(joined.encode()).hexdigest()
    return joined


# Cache the recommender construction to avoid recomputation
def _recommender_key(articles: List[Dict]) -> str:
    # Use hashed fingerprint for the cache key
    return hashlib.md5(_articles_key_from_list(articles).encode()).hexdigest()


@cached(namespace="api", ttl=1800, key_func=_recommender_key)
def get_recommender_from_articles(articles: List[Dict]):
    return RelatedArticles(articles)


def _recommendation_key(
    articles: List[Dict],
    article_id: Optional[str] = None,
    index: Optional[int] = None,
    top_n: int = 5,
    min_similarity: float = 0.05,
) -> str:
    base = _articles_key_from_list(articles)
    # Compose a stable key
    parts = [base, f"top={top_n}", f"min={min_similarity}"]
    if article_id:
        parts.append(f"id={article_id}")
    elif index is not None:
        parts.append(f"idx={index}")
    joined = ":".join(parts)
    return hashlib.md5(joined.encode()).hexdigest()


@cached(namespace="api", ttl=900, key_func=_recommendation_key)
def get_recommendations(
    articles: List[Dict],
    article_id: Optional[str] = None,
    index: Optional[int] = None,
    top_n: int = 5,
    min_similarity: float = 0.05,
):
    recs = []
    recommender = get_recommender_from_articles(articles)
    import json as _json

    def _derive_thumbnail_and_tags(article_obj):
        # Thumbnail: try common fields, or images[] first item
        thumbnail = article_obj.get("thumbnail") or article_obj.get("image")
        images_val = article_obj.get("images")
        if not thumbnail and images_val:
            try:
                # images could be a JSON string or list
                imgs = (
                    _json.loads(images_val)
                    if isinstance(images_val, str)
                    else images_val
                )
                if isinstance(imgs, list) and imgs:
                    # imgs may be list of url strings or dicts with url fields
                    first = imgs[0]
                    if isinstance(first, dict):
                        thumbnail = first.get("url") or first.get("src") or thumbnail
                    elif isinstance(first, str):
                        thumbnail = first
            except Exception:
                # leave thumbnail if unable to parse
                pass

        # Tags: may be JSON string or list
        tags_val = article_obj.get("tags")
        tags = []
        if tags_val:
            try:
                if isinstance(tags_val, str):
                    tags = _json.loads(tags_val)
                else:
                    tags = tags_val
            except Exception:
                # fallback if tags is a simple comma-separated string
                if isinstance(tags_val, str):
                    tags = [t.strip() for t in tags_val.split(",") if t.strip()]
        if tags is None:
            tags = []
        return thumbnail, tags

    if article_id:
        sims = recommender.recommend_for_article_id(
            article_id, top_n=top_n, min_similarity=min_similarity
        )
        id_map = {a.get("id") or a.get("url"): a for a in articles}
        for rid, score in sims:
            article_obj = id_map.get(rid) or {}
            content_val = article_obj.get("content")
            snippet = str(content_val)[:200] if content_val else ""
            thumbnail, tags = _derive_thumbnail_and_tags(article_obj)
            source_val = article_obj.get("source_name") or article_obj.get("source")
            recs.append(
                {
                    "id": rid,
                    "title": article_obj.get("title"),
                    "url": article_obj.get("url"),
                    "source": source_val,
                    "score": score,
                    "snippet": snippet,
                    "thumbnail": thumbnail,
                    "tags": tags,
                }
            )
        return recs
    elif index is not None:
        sims = recommender.recommend_for_index(
            index, top_n=top_n, min_similarity=min_similarity
        )
        for i, score in sims:
            art = articles[i]
            snippet = art.get("content")[:200] if art.get("content") else ""
            thumbnail, tags = _derive_thumbnail_and_tags(art)
            recs.append(
                {
                    "index": i,
                    "id": art.get("id") or art.get("url"),
                    "title": art.get("title"),
                    "url": art.get("url"),
                    "source": art.get("source_name") or art.get("source"),
                    "score": score,
                    "snippet": snippet,
                    "thumbnail": thumbnail,
                    "tags": tags,
                }
            )
        return recs
    return recs


@app.route("/api/v1/analysis/summarize", methods=["POST"])
@require_api_key
def api_summarize_article():
    """Generate extractive summary of article content."""
    if not SMART_ANALYSIS_AVAILABLE:
        return jsonify({"error": "Smart analysis module not available"}), 503

    data = request.get_json() or {}
    content = data.get("content", "")
    title = data.get("title", "")
    num_sentences = int(data.get("num_sentences", 3))

    if not content:
        return jsonify({"error": "content required"}), 400

    try:
        analyzer = TextAnalyzer()
        summary = analyzer.extract_summary(content, num_sentences)
        insights = analyzer.generate_article_insights(content, title)
        return jsonify({"summary": summary, "insights": insights})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/analysis/related", methods=["POST"])
@require_api_key
def api_related_articles():
    """Return related articles for a given article id or index."""
    if not SMART_ANALYSIS_AVAILABLE:
        return jsonify({"error": "Smart analysis module not available"}), 503

    data = request.get_json() or {}
    article_id = data.get("article_id")
    try:
        index_val = data.get("index")
        index = int(index_val) if index_val is not None else None
    except Exception:
        index = None

    top_n = int(data.get("top_n", 5))
    min_sim = float(data.get("min_similarity", 0.05))

    try:
        # Use recent articles as the corpus
        from storage import get_recent_articles

        articles = get_recent_articles(200)
        if not articles:
            return jsonify({"error": "no articles found"}), 404

        # Use cached recommendation computation with timeout guard
        try:
            with ThreadPoolExecutor(max_workers=1) as ex:
                future = ex.submit(
                    get_recommendations,
                    articles,
                    article_id,
                    index,
                    top_n,
                    min_sim,
                )
                recs = future.result(timeout=5)
                return jsonify({"related": recs})
        except TimeoutError:
            return jsonify({"error": "related computation timed out"}), 504
        except Exception as err:
            logger.exception("recommendation computation failed: %s", err)
            # Fallback: try computing recommendations without executor/caching
            try:
                recs = get_recommendations(
                    articles,
                    article_id=article_id,
                    index=index,
                    top_n=top_n,
                    min_similarity=min_sim,
                )
                return jsonify({"related": recs})
            except Exception as err2:
                errmsg = "Fallback recommendation computation failed"
                logger.exception("%s: %s", errmsg, err2)
                return jsonify({"error": str(err2)}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/analysis/keywords", methods=["POST"])
@require_api_key
def api_extract_keywords():
    """Extract keywords from content."""
    if not SMART_ANALYSIS_AVAILABLE:
        return jsonify({"error": "Smart analysis module not available"}), 503

    data = request.get_json() or {}
    content = data.get("content", "")
    num_keywords = int(data.get("num_keywords", 10))

    if not content:
        return jsonify({"error": "content required"}), 400

    try:
        analyzer = TextAnalyzer()
        keywords = analyzer.extract_keywords(content, num_keywords)

        kw_list = [{"word": w, "score": s} for w, s in keywords]
        return jsonify({"keywords": kw_list})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/analysis/auto-tag", methods=["POST"])
@require_api_key
def api_auto_tag():
    """Auto-tag content based on rules."""
    if not SMART_ANALYSIS_AVAILABLE:
        return jsonify({"error": "Smart analysis module not available"}), 503

    data = request.get_json() or {}
    content = data.get("content", "")
    title = data.get("title", "")

    if not content:
        return jsonify({"error": "content required"}), 400

    try:
        analyzer = TextAnalyzer()
        tags = analyzer.auto_tag(content, title)

        return jsonify({"tags": tags})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/analysis/trends")
@require_api_key
def api_smart_trends():
    """Analyze trends in article data."""
    if not SMART_ANALYSIS_AVAILABLE:
        return jsonify({"error": "Smart analysis module not available"}), 503

    from storage import get_recent_articles

    days = int(request.args.get("days", 30))
    limit = int(request.args.get("limit", 500))

    try:
        articles = get_recent_articles(limit)
        analyzer = TrendAnalyzer()
        trends = analyzer.analyze_trends(articles, days)

        return jsonify(trends)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/analysis/topic-evolution")
@require_api_key
def api_topic_evolution():
    """Track topic evolution over time."""
    if not SMART_ANALYSIS_AVAILABLE:
        return jsonify({"error": "Smart analysis module not available"}), 503

    from storage import get_recent_articles

    topics = request.args.get("topics", "").split(",")
    topics = [t.strip() for t in topics if t.strip()]

    if not topics:
        err = "topics parameter required (comma-separated)"
        return jsonify({"error": err}), 400

    try:
        articles = get_recent_articles(500)
        analyzer = TrendAnalyzer()
        evolution = analyzer.get_topic_evolution(articles, topics)

        return jsonify({"evolution": evolution})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/analysis/filter", methods=["POST"])
@require_api_key
def api_advanced_filter():
    """Apply advanced filters to articles."""
    if not SMART_ANALYSIS_AVAILABLE:
        return jsonify({"error": "Smart analysis module not available"}), 503

    from storage import get_recent_articles

    data = request.get_json() or {}
    limit = int(data.get("limit", 500))

    try:
        articles = get_recent_articles(limit)
        filter_obj = ArticleFilter()

        results = filter_obj.filter(
            articles,
            date_from=data.get("date_from"),
            date_to=data.get("date_to"),
            sources=data.get("sources"),
            domains=data.get("domains"),
            content_types=data.get("content_types"),
            min_quality=data.get("min_quality"),
            has_images=data.get("has_images"),
            keywords=data.get("keywords"),
            exclude_keywords=data.get("exclude_keywords"),
        )

        return jsonify(
            {"results": results[:100], "total": len(results)}
        )  # Limit response size
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/collections", methods=["GET"])
@require_api_key
def api_list_collections():
    """List all collections."""
    if not SMART_ANALYSIS_AVAILABLE:
        return jsonify({"error": "Smart analysis module not available"}), 503

    try:
        manager = CollectionManager()
        collections = manager.list_collections()
        return jsonify({"collections": collections})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/collections", methods=["POST"])
@require_api_key
def api_create_collection():
    """Create a new collection."""
    if not SMART_ANALYSIS_AVAILABLE:
        return jsonify({"error": "Smart analysis module not available"}), 503

    data = request.get_json() or {}
    name = data.get("name")
    description = data.get("description", "")

    if not name:
        return jsonify({"error": "name required"}), 400

    try:
        manager = CollectionManager()
        collection_id = manager.create_collection(name, description)
        result = {
            "id": collection_id,
            "name": name,
            "description": description,
        }
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/collections/<int:collection_id>", methods=["GET"])
@require_api_key
def api_get_collection(collection_id):
    """Get collection contents."""
    if not SMART_ANALYSIS_AVAILABLE:
        return jsonify({"error": "Smart analysis module not available"}), 503

    try:
        manager = CollectionManager()
        articles = manager.get_collection_articles(collection_id)
        return jsonify({"articles": articles})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/collections/<int:collection_id>", methods=["DELETE"])
@require_api_key
def api_delete_collection(collection_id):
    """Delete a collection."""
    if not SMART_ANALYSIS_AVAILABLE:
        return jsonify({"error": "Smart analysis module not available"}), 503

    try:
        manager = CollectionManager()
        manager.delete_collection(collection_id)
        return jsonify({"status": "deleted"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route(
    "/api/v1/collections/<int:collection_id>/articles", methods=["POST"]
)  # noqa: E501
@require_api_key
def api_add_to_collection(collection_id):
    """Add article to collection."""
    if not SMART_ANALYSIS_AVAILABLE:
        return jsonify({"error": "Smart analysis module not available"}), 503

    data = request.get_json() or {}
    article_id = data.get("article_id")

    if not article_id:
        return jsonify({"error": "article_id required"}), 400

    try:
        manager = CollectionManager()
        success = manager.add_to_collection(collection_id, article_id)
        return jsonify({"status": "added" if success else "failed"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route(
    "/api/v1/collections/<int:collection_id>/articles/<path:article_id>",
    methods=["DELETE"],
)
@require_api_key
def api_remove_from_collection(collection_id, article_id):
    """Remove article from collection."""
    if not SMART_ANALYSIS_AVAILABLE:
        return jsonify({"error": "Smart analysis module not available"}), 503

    try:
        manager = CollectionManager()
        success = manager.remove_from_collection(collection_id, article_id)
        return jsonify({"status": "removed" if success else "failed"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/analysis/batch", methods=["POST"])
@require_api_key
def api_batch_analysis():
    """Batch analyze multiple articles."""
    if not SMART_ANALYSIS_AVAILABLE:
        return jsonify({"error": "Smart analysis module not available"}), 503

    from storage import get_recent_articles

    data = request.get_json() or {}
    count = int(data.get("count", 10))

    try:
        articles = get_recent_articles(count)
        analyzer = TextAnalyzer()

        results = []
        for article in articles:
            content = article.get("content", "")
            title = article.get("title", "")

            if content:
                insights = analyzer.generate_article_insights(content, title)
                results.append(
                    {
                        "title": title[:100],
                        "url": article.get("url", ""),
                        "sentiment": insights.get("sentiment", "neutral"),
                        "readability": insights.get("readability", 0),
                        "word_count": insights.get("word_count", 0),
                        "tags": insights.get("tags", [])[:5],
                        "keywords": insights.get("keywords", [])[:5],
                    }
                )

        # Calculate aggregate stats
        sentiments = [r["sentiment"] for r in results]
        total_readability = sum(r["readability"] for r in results)
        avg_readability = total_readability / len(results) if results else 0

        return jsonify(
            {
                "results": results,
                "aggregate": {
                    "total_analyzed": len(results),
                    "sentiment_distribution": {
                        "positive": sentiments.count("positive"),
                        "negative": sentiments.count("negative"),
                        "neutral": sentiments.count("neutral"),
                    },
                    "average_readability": round(avg_readability, 2),
                },
            }
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/v1/analysis/status")
def api_analysis_status():
    """Check smart analysis module availability."""
    return jsonify(
        {
            "available": SMART_ANALYSIS_AVAILABLE,
            "modules": {
                "text_analyzer": SMART_ANALYSIS_AVAILABLE,
                "advanced_filters": SMART_ANALYSIS_AVAILABLE,
                "collections": SMART_ANALYSIS_AVAILABLE,
                "trend_analysis": SMART_ANALYSIS_AVAILABLE,
            },
        }
    )


# =============================================================================
# WebSocket Events
# =============================================================================


@socketio.on("connect")
def handle_connect():
    """Handle client connection."""
    emit("connected", {"status": "ok"})
    emit("state", state.to_dict())


@socketio.on("get_state")
def handle_get_state():
    """Send current state."""
    emit("state", state.to_dict())


@socketio.on("get_logs")
def handle_get_logs():
    """Send recent logs."""
    emit("logs", state.logs[-50:])


# =============================================================================
# Static Files
# =============================================================================


@app.route("/static/<path:filename>")
def static_files(filename):
    """Serve static files."""
    return send_from_directory(config.WEB_STATIC_DIR, filename)


@app.route("/data/<path:filename>")
def data_files(filename):
    """Serve data files (images, etc)."""
    return send_from_directory(config.DATA_DIR, filename)


# =============================================================================
# Server Runner
# =============================================================================


def run_server(
    host: Optional[str] = None,
    port: Optional[int] = None,
    debug: Optional[bool] = None,
) -> None:
    """Run the web server."""
    _host = host or config.WEB_SERVER_HOST
    _port = port or config.WEB_SERVER_PORT
    _debug = debug if debug is not None else config.WEB_SERVER_DEBUG

    logger.info(f"Starting web server at http://{_host}:{_port}")

    if config.WEBSOCKET_ENABLED:
        socketio.run(app, host=_host, port=_port, debug=_debug)
    else:
        app.run(host=_host, port=_port, debug=_debug)


def run_server_background(
    host: Optional[str] = None, port: Optional[int] = None
) -> threading.Thread:
    """Run web server in background thread."""
    thread = threading.Thread(
        target=run_server,
        kwargs={"host": host, "port": port, "debug": False},
        daemon=True,
    )
    thread.start()
    return thread


# =============================================================================
# CLI Entry Point
# =============================================================================

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="XENODATA Web Server")
    parser.add_argument(
        "--host", "-H", default=config.WEB_SERVER_HOST, help="Host to bind to"
    )
    parser.add_argument(
        "--port",
        "-p",
        type=int,
        default=config.WEB_SERVER_PORT,
        help="Port to bind to",
    )
    parser.add_argument(
        "--debug",
        "-d",
        action="store_true",
        help="Enable debug mode",
    )

    args = parser.parse_args()
    run_server(args.host, args.port, args.debug)

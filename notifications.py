"""
XENODATA SCRAPER - Notification System
=======================================
Email, Slack, Discord webhook alerts for scraping events.
"""

import json
import logging
import os
import smtplib
import sqlite3
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from enum import Enum
from pathlib import Path
from typing import Optional, List, Dict, Any, Callable
from urllib.request import Request, urlopen
from urllib.error import URLError

from config import DATABASES_DIR, LOGS_DIR

logger = logging.getLogger(__name__)


# =============================================================================
# Configuration
# =============================================================================

NOTIFICATIONS_DB_PATH = DATABASES_DIR / "notifications.db"

# Default notification settings
NOTIFICATION_SETTINGS = {
    "email": {
        "enabled": os.environ.get("EMAIL_ENABLED", "false").lower() == "true",
        "smtp_host": os.environ.get("SMTP_HOST", "smtp.gmail.com"),
        "smtp_port": int(os.environ.get("SMTP_PORT", "587")),
        "smtp_user": os.environ.get("SMTP_USER", ""),
        "smtp_password": os.environ.get("SMTP_PASSWORD", ""),
        "from_address": os.environ.get("EMAIL_FROM", ""),
        "to_addresses": os.environ.get("EMAIL_TO", "").split(","),
        "use_tls": True,
    },
    "slack": {
        "enabled": os.environ.get("SLACK_ENABLED", "false").lower() == "true",
        "webhook_url": os.environ.get("SLACK_WEBHOOK_URL", ""),
        "channel": os.environ.get("SLACK_CHANNEL", "#alerts"),
        "username": "XENODATA Bot",
        "icon_emoji": ":alien:",
    },
    "discord": {
        "enabled": os.environ.get("DISCORD_ENABLED", "false").lower() == "true",
        "webhook_url": os.environ.get("DISCORD_WEBHOOK_URL", ""),
        "username": "XENODATA Scraper",
        "avatar_url": "",
    },
    "telegram": {
        "enabled": os.environ.get("TELEGRAM_ENABLED", "false").lower() == "true",
        "bot_token": os.environ.get("TELEGRAM_BOT_TOKEN", ""),
        "chat_id": os.environ.get("TELEGRAM_CHAT_ID", ""),
    },
}


class NotificationEvent(Enum):
    """Types of notification events."""

    # Scrape events
    SCRAPE_STARTED = "scrape_started"
    SCRAPE_COMPLETED = "scrape_completed"
    SCRAPE_FAILED = "scrape_failed"
    SCRAPE_PROGRESS = "scrape_progress"

    # Content events
    NEW_ARTICLE = "new_article"
    NEW_IMAGE = "new_image"
    NEW_UFO_REPORT = "new_ufo_report"
    CONTENT_ALERT = "content_alert"  # Keyword matches

    # System events
    SYSTEM_ERROR = "system_error"
    SYSTEM_WARNING = "system_warning"
    SYSTEM_INFO = "system_info"

    # Health events
    SOURCE_DOWN = "source_down"
    SOURCE_RECOVERED = "source_recovered"
    RATE_LIMIT_HIT = "rate_limit_hit"

    # Scheduled events
    DAILY_SUMMARY = "daily_summary"
    WEEKLY_REPORT = "weekly_report"


class NotificationPriority(Enum):
    """Notification priority levels."""

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class Notification:
    """Notification model."""

    id: str
    event: NotificationEvent
    title: str
    message: str
    priority: NotificationPriority = NotificationPriority.NORMAL
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    # Optional fields
    source: Optional[str] = None
    url: Optional[str] = None
    data: Dict[str, Any] = field(default_factory=dict)

    # Status
    sent: bool = False
    sent_to: List[str] = field(default_factory=list)
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            **asdict(self),
            "event": self.event.value,
            "priority": self.priority.value,
        }


@dataclass
class NotificationRule:
    """Rule for triggering notifications."""

    id: str
    name: str
    event: NotificationEvent
    channels: List[str]  # email, slack, discord, telegram
    enabled: bool = True

    # Filters
    min_priority: NotificationPriority = NotificationPriority.NORMAL
    sources: Optional[List[str]] = None  # Only specific sources
    keywords: Optional[List[str]] = None  # Keyword matching

    # Rate limiting
    cooldown_minutes: int = 0  # Min time between notifications
    max_per_hour: int = 0  # Max notifications per hour (0 = unlimited)

    last_triggered: Optional[str] = None
    trigger_count: int = 0


# =============================================================================
# Notification Channels (Abstract Base)
# =============================================================================


class NotificationChannel(ABC):
    """Abstract base class for notification channels."""

    @abstractmethod
    def send(self, notification: Notification) -> bool:
        """Send a notification."""
        pass

    @abstractmethod
    def test(self) -> bool:
        """Test the channel connection."""
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """Channel name."""
        pass


# =============================================================================
# Email Channel
# =============================================================================


class EmailChannel(NotificationChannel):
    """Email notification channel."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or NOTIFICATION_SETTINGS["email"]

    @property
    def name(self) -> str:
        return "email"

    def send(self, notification: Notification) -> bool:
        """Send email notification."""
        if not self.config.get("enabled"):
            return False

        to_addresses = self.config.get("to_addresses", [])
        if not to_addresses or not to_addresses[0]:
            logger.warning("No email recipients configured")
            return False

        try:
            # Create message
            msg = MIMEMultipart("alternative")
            msg["Subject"] = (
                f"[{notification.priority.value.upper()}] {notification.title}"
            )
            msg["From"] = self.config.get("from_address")
            msg["To"] = ", ".join(to_addresses)

            # Plain text version
            text_body = f"""
XENODATA SCRAPER NOTIFICATION
=============================

{notification.title}

{notification.message}

Event: {notification.event.value}
Priority: {notification.priority.value}
Time: {notification.timestamp}
"""
            if notification.source:
                text_body += f"Source: {notification.source}\n"
            if notification.url:
                text_body += f"URL: {notification.url}\n"

            # HTML version
            priority_color = {
                NotificationPriority.LOW: "#6c757d",
                NotificationPriority.NORMAL: "#17a2b8",
                NotificationPriority.HIGH: "#ffc107",
                NotificationPriority.CRITICAL: "#dc3545",
            }[notification.priority]

            html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: {priority_color}; color: white; padding: 15px; border-radius: 8px 8px 0 0; }}
        .content {{ background: #f8f9fa; padding: 20px; border-radius: 0 0 8px 8px; }}
        .priority {{ display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 12px; }}
        .meta {{ color: #6c757d; font-size: 14px; margin-top: 15px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h2 style="margin: 0;">🛸 {notification.title}</h2>
            <span class="priority">{notification.priority.value.upper()}</span>
        </div>
        <div class="content">
            <p>{notification.message}</p>
            <div class="meta">
                <p><strong>Event:</strong> {notification.event.value}</p>
                <p><strong>Time:</strong> {notification.timestamp}</p>
                {"<p><strong>Source:</strong> " + notification.source + "</p>" if notification.source else ""}
                {"<p><a href='" + notification.url + "'>View Details</a></p>" if notification.url else ""}
            </div>
        </div>
    </div>
</body>
</html>
"""

            msg.attach(MIMEText(text_body, "plain"))
            msg.attach(MIMEText(html_body, "html"))

            # Send email
            smtp_host = self.config.get("smtp_host")
            smtp_port = self.config.get("smtp_port")

            with smtplib.SMTP(smtp_host, smtp_port) as server:
                if self.config.get("use_tls"):
                    server.starttls()

                smtp_user = self.config.get("smtp_user")
                smtp_password = self.config.get("smtp_password")

                if smtp_user and smtp_password:
                    server.login(smtp_user, smtp_password)

                server.sendmail(
                    self.config.get("from_address"), to_addresses, msg.as_string()
                )

            logger.info(f"Email sent: {notification.title}")
            return True

        except Exception as e:
            logger.error(f"Email send failed: {e}")
            return False

    def test(self) -> bool:
        """Test email connection."""
        try:
            smtp_host = self.config.get("smtp_host")
            smtp_port = self.config.get("smtp_port")

            with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
                if self.config.get("use_tls"):
                    server.starttls()

                smtp_user = self.config.get("smtp_user")
                smtp_password = self.config.get("smtp_password")

                if smtp_user and smtp_password:
                    server.login(smtp_user, smtp_password)

                return True
        except Exception as e:
            logger.error(f"Email test failed: {e}")
            return False


# =============================================================================
# Slack Channel
# =============================================================================


class SlackChannel(NotificationChannel):
    """Slack webhook notification channel."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or NOTIFICATION_SETTINGS["slack"]

    @property
    def name(self) -> str:
        return "slack"

    def send(self, notification: Notification) -> bool:
        """Send Slack notification."""
        if not self.config.get("enabled"):
            return False

        webhook_url = self.config.get("webhook_url")
        if not webhook_url:
            logger.warning("No Slack webhook URL configured")
            return False

        try:
            # Priority emoji mapping
            priority_emoji = {
                NotificationPriority.LOW: "ℹ️",
                NotificationPriority.NORMAL: "📢",
                NotificationPriority.HIGH: "⚠️",
                NotificationPriority.CRITICAL: "🚨",
            }

            # Build Slack message
            blocks = [
                {
                    "type": "header",
                    "text": {
                        "type": "plain_text",
                        "text": f"{priority_emoji[notification.priority]} {notification.title}",
                        "emoji": True,
                    },
                },
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": notification.message},
                },
                {
                    "type": "context",
                    "elements": [
                        {
                            "type": "mrkdwn",
                            "text": f"*Event:* {notification.event.value} | *Priority:* {notification.priority.value}",
                        }
                    ],
                },
            ]

            if notification.source:
                blocks[2]["elements"].append(
                    {"type": "mrkdwn", "text": f"*Source:* {notification.source}"}
                )

            if notification.url:
                blocks.append(
                    {
                        "type": "actions",
                        "elements": [
                            {
                                "type": "button",
                                "text": {"type": "plain_text", "text": "View Details"},
                                "url": notification.url,
                            }
                        ],
                    }
                )

            payload = {
                "username": self.config.get("username", "XENODATA Bot"),
                "icon_emoji": self.config.get("icon_emoji", ":alien:"),
                "blocks": blocks,
            }

            if self.config.get("channel"):
                payload["channel"] = self.config["channel"]

            # Send webhook
            return self._send_webhook(webhook_url, payload)

        except Exception as e:
            logger.error(f"Slack send failed: {e}")
            return False

    def _send_webhook(self, url: str, payload: Dict[str, Any]) -> bool:
        """Send webhook request."""
        try:
            data = json.dumps(payload).encode("utf-8")
            req = Request(url, data=data, headers={"Content-Type": "application/json"})

            with urlopen(req, timeout=10) as response:
                return response.status == 200
        except URLError as e:
            logger.error(f"Webhook request failed: {e}")
            return False

    def test(self) -> bool:
        """Test Slack webhook."""
        try:
            test_notification = Notification(
                id="test",
                event=NotificationEvent.SYSTEM_INFO,
                title="Test Notification",
                message="This is a test from XENODATA Scraper",
                priority=NotificationPriority.LOW,
            )
            return self.send(test_notification)
        except Exception:
            return False


# =============================================================================
# Discord Channel
# =============================================================================


class DiscordChannel(NotificationChannel):
    """Discord webhook notification channel."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or NOTIFICATION_SETTINGS["discord"]

    @property
    def name(self) -> str:
        return "discord"

    def send(self, notification: Notification) -> bool:
        """Send Discord notification."""
        if not self.config.get("enabled"):
            return False

        webhook_url = self.config.get("webhook_url")
        if not webhook_url:
            logger.warning("No Discord webhook URL configured")
            return False

        try:
            # Priority color mapping
            priority_colors = {
                NotificationPriority.LOW: 0x6C757D,
                NotificationPriority.NORMAL: 0x17A2B8,
                NotificationPriority.HIGH: 0xFFC107,
                NotificationPriority.CRITICAL: 0xDC3545,
            }

            # Build Discord embed
            embed = {
                "title": f"🛸 {notification.title}",
                "description": notification.message,
                "color": priority_colors[notification.priority],
                "timestamp": notification.timestamp,
                "footer": {"text": f"XENODATA Scraper | {notification.event.value}"},
                "fields": [
                    {
                        "name": "Priority",
                        "value": notification.priority.value.upper(),
                        "inline": True,
                    }
                ],
            }

            if notification.source:
                embed["fields"].append(
                    {"name": "Source", "value": notification.source, "inline": True}
                )

            if notification.url:
                embed["url"] = notification.url

            payload = {
                "username": self.config.get("username", "XENODATA Scraper"),
                "embeds": [embed],
            }

            if self.config.get("avatar_url"):
                payload["avatar_url"] = self.config["avatar_url"]

            # Send webhook
            return self._send_webhook(webhook_url, payload)

        except Exception as e:
            logger.error(f"Discord send failed: {e}")
            return False

    def _send_webhook(self, url: str, payload: Dict[str, Any]) -> bool:
        """Send webhook request."""
        try:
            data = json.dumps(payload).encode("utf-8")
            req = Request(url, data=data, headers={"Content-Type": "application/json"})

            with urlopen(req, timeout=10) as response:
                return response.status in (200, 204)
        except URLError as e:
            logger.error(f"Webhook request failed: {e}")
            return False

    def test(self) -> bool:
        """Test Discord webhook."""
        try:
            test_notification = Notification(
                id="test",
                event=NotificationEvent.SYSTEM_INFO,
                title="Test Notification",
                message="This is a test from XENODATA Scraper",
                priority=NotificationPriority.LOW,
            )
            return self.send(test_notification)
        except Exception:
            return False


# =============================================================================
# Telegram Channel
# =============================================================================


class TelegramChannel(NotificationChannel):
    """Telegram bot notification channel."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or NOTIFICATION_SETTINGS["telegram"]

    @property
    def name(self) -> str:
        return "telegram"

    def send(self, notification: Notification) -> bool:
        """Send Telegram notification."""
        if not self.config.get("enabled"):
            return False

        bot_token = self.config.get("bot_token")
        chat_id = self.config.get("chat_id")

        if not bot_token or not chat_id:
            logger.warning("Telegram bot token or chat ID not configured")
            return False

        try:
            # Priority emoji mapping
            priority_emoji = {
                NotificationPriority.LOW: "ℹ️",
                NotificationPriority.NORMAL: "📢",
                NotificationPriority.HIGH: "⚠️",
                NotificationPriority.CRITICAL: "🚨",
            }

            # Build message
            text = f"""
{priority_emoji[notification.priority]} *{notification.title}*

{notification.message}

📊 Event: `{notification.event.value}`
⏰ Time: `{notification.timestamp}`
"""
            if notification.source:
                text += f"🌐 Source: `{notification.source}`\n"
            if notification.url:
                text += f"🔗 [View Details]({notification.url})"

            url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
            payload = {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "Markdown",
                "disable_web_page_preview": True,
            }

            data = json.dumps(payload).encode("utf-8")
            req = Request(url, data=data, headers={"Content-Type": "application/json"})

            with urlopen(req, timeout=10) as response:
                result = json.loads(response.read().decode())
                return result.get("ok", False)

        except Exception as e:
            logger.error(f"Telegram send failed: {e}")
            return False

    def test(self) -> bool:
        """Test Telegram bot."""
        try:
            test_notification = Notification(
                id="test",
                event=NotificationEvent.SYSTEM_INFO,
                title="Test Notification",
                message="This is a test from XENODATA Scraper",
                priority=NotificationPriority.LOW,
            )
            return self.send(test_notification)
        except Exception:
            return False


# =============================================================================
# Notification Manager
# =============================================================================


class NotificationManager:
    """Central notification management system."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or NOTIFICATIONS_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        # Initialize channels
        self.channels: Dict[str, NotificationChannel] = {
            "email": EmailChannel(),
            "slack": SlackChannel(),
            "discord": DiscordChannel(),
            "telegram": TelegramChannel(),
        }

        # Event listeners
        self._listeners: Dict[NotificationEvent, List[Callable]] = {}

        # Initialize database
        self._init_database()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_database(self):
        """Initialize notifications database."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS notifications (
                id TEXT PRIMARY KEY,
                event TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                priority TEXT DEFAULT 'normal',
                timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
                source TEXT,
                url TEXT,
                data TEXT DEFAULT '{}',
                sent INTEGER DEFAULT 0,
                sent_to TEXT DEFAULT '[]',
                error TEXT
            )
        """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS rules (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                event TEXT NOT NULL,
                channels TEXT DEFAULT '[]',
                enabled INTEGER DEFAULT 1,
                min_priority TEXT DEFAULT 'normal',
                sources TEXT,
                keywords TEXT,
                cooldown_minutes INTEGER DEFAULT 0,
                max_per_hour INTEGER DEFAULT 0,
                last_triggered TEXT,
                trigger_count INTEGER DEFAULT 0
            )
        """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """
        )

        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_notifications_event ON notifications(event)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_notifications_timestamp ON notifications(timestamp)"
        )
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_rules_event ON rules(event)")

        conn.commit()
        conn.close()

        # Create default rules if none exist
        self._create_default_rules()

    def _create_default_rules(self):
        """Create default notification rules."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM rules")
        if cursor.fetchone()[0] == 0:
            # Default rules
            default_rules = [
                NotificationRule(
                    id="scrape_completed",
                    name="Scrape Completed",
                    event=NotificationEvent.SCRAPE_COMPLETED,
                    channels=["discord", "slack"],
                    min_priority=NotificationPriority.NORMAL,
                ),
                NotificationRule(
                    id="scrape_failed",
                    name="Scrape Failed",
                    event=NotificationEvent.SCRAPE_FAILED,
                    channels=["email", "discord", "slack"],
                    min_priority=NotificationPriority.HIGH,
                ),
                NotificationRule(
                    id="system_error",
                    name="System Error",
                    event=NotificationEvent.SYSTEM_ERROR,
                    channels=["email", "discord", "slack"],
                    min_priority=NotificationPriority.CRITICAL,
                ),
                NotificationRule(
                    id="source_down",
                    name="Source Down",
                    event=NotificationEvent.SOURCE_DOWN,
                    channels=["discord", "slack"],
                    min_priority=NotificationPriority.HIGH,
                    cooldown_minutes=30,
                ),
                NotificationRule(
                    id="daily_summary",
                    name="Daily Summary",
                    event=NotificationEvent.DAILY_SUMMARY,
                    channels=["email"],
                    min_priority=NotificationPriority.NORMAL,
                ),
            ]

            for rule in default_rules:
                cursor.execute(
                    """
                    INSERT INTO rules (id, name, event, channels, min_priority, cooldown_minutes)
                    VALUES (?, ?, ?, ?, ?, ?)
                """,
                    (
                        rule.id,
                        rule.name,
                        rule.event.value,
                        json.dumps(rule.channels),
                        rule.min_priority.value,
                        rule.cooldown_minutes,
                    ),
                )

        conn.commit()
        conn.close()

    def notify(self, notification: Notification) -> bool:
        """Send a notification through appropriate channels."""
        import secrets

        # Generate ID if not set
        if not notification.id or notification.id == "test":
            notification.id = secrets.token_urlsafe(16)

        # Get applicable rules
        rules = self._get_rules_for_event(notification.event)

        sent_to = []

        for rule in rules:
            if not self._should_notify(rule, notification):
                continue

            for channel_name in rule.channels:
                channel = self.channels.get(channel_name)
                if channel:
                    try:
                        if channel.send(notification):
                            sent_to.append(channel_name)
                    except Exception as e:
                        logger.error(f"Channel {channel_name} failed: {e}")

            # Update rule trigger
            self._update_rule_trigger(rule.id)

        # Save notification
        notification.sent = len(sent_to) > 0
        notification.sent_to = sent_to
        self._save_notification(notification)

        # Notify listeners
        self._notify_listeners(notification)

        return notification.sent

    def _get_rules_for_event(self, event: NotificationEvent) -> List[NotificationRule]:
        """Get enabled rules for an event."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT * FROM rules WHERE event = ? AND enabled = 1
        """,
            (event.value,),
        )

        rows = cursor.fetchall()
        conn.close()

        rules = []
        for row in rows:
            rules.append(
                NotificationRule(
                    id=row["id"],
                    name=row["name"],
                    event=NotificationEvent(row["event"]),
                    channels=json.loads(row["channels"]),
                    enabled=bool(row["enabled"]),
                    min_priority=NotificationPriority(row["min_priority"]),
                    sources=json.loads(row["sources"]) if row["sources"] else None,
                    keywords=json.loads(row["keywords"]) if row["keywords"] else None,
                    cooldown_minutes=row["cooldown_minutes"],
                    max_per_hour=row["max_per_hour"],
                    last_triggered=row["last_triggered"],
                    trigger_count=row["trigger_count"],
                )
            )

        return rules

    def _should_notify(
        self, rule: NotificationRule, notification: Notification
    ) -> bool:
        """Check if notification should be sent based on rule."""
        # Check priority
        priority_order = [
            NotificationPriority.LOW,
            NotificationPriority.NORMAL,
            NotificationPriority.HIGH,
            NotificationPriority.CRITICAL,
        ]

        notification_priority_idx = priority_order.index(notification.priority)
        min_priority_idx = priority_order.index(rule.min_priority)

        if notification_priority_idx < min_priority_idx:
            return False

        # Check source filter
        if rule.sources and notification.source:
            if notification.source not in rule.sources:
                return False

        # Check keyword filter
        if rule.keywords:
            text = f"{notification.title} {notification.message}".lower()
            if not any(kw.lower() in text for kw in rule.keywords):
                return False

        # Check cooldown
        if rule.cooldown_minutes > 0 and rule.last_triggered:
            last = datetime.fromisoformat(rule.last_triggered)
            cooldown_until = last + timedelta(minutes=rule.cooldown_minutes)
            if datetime.utcnow() < cooldown_until:
                return False

        return True

    def _update_rule_trigger(self, rule_id: str):
        """Update rule trigger timestamp and count."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE rules SET 
                last_triggered = ?,
                trigger_count = trigger_count + 1
            WHERE id = ?
        """,
            (datetime.utcnow().isoformat(), rule_id),
        )

        conn.commit()
        conn.close()

    def _save_notification(self, notification: Notification):
        """Save notification to database."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO notifications 
            (id, event, title, message, priority, timestamp, source, url, data, sent, sent_to, error)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                notification.id,
                notification.event.value,
                notification.title,
                notification.message,
                notification.priority.value,
                notification.timestamp,
                notification.source,
                notification.url,
                json.dumps(notification.data),
                int(notification.sent),
                json.dumps(notification.sent_to),
                notification.error,
            ),
        )

        conn.commit()
        conn.close()

    def _notify_listeners(self, notification: Notification):
        """Notify registered listeners."""
        listeners = self._listeners.get(notification.event, [])
        for listener in listeners:
            try:
                listener(notification)
            except Exception as e:
                logger.error(f"Listener error: {e}")

    def add_listener(self, event: NotificationEvent, callback: Callable):
        """Add a listener for an event."""
        if event not in self._listeners:
            self._listeners[event] = []
        self._listeners[event].append(callback)

    def remove_listener(self, event: NotificationEvent, callback: Callable):
        """Remove a listener."""
        if event in self._listeners:
            self._listeners[event] = [
                listener for listener in self._listeners[event] if listener != callback
            ]

    # Convenience methods for common notifications
    def notify_scrape_started(self, source: str, total_urls: int = 0):
        """Notify that a scrape has started."""
        return self.notify(
            Notification(
                id="",
                event=NotificationEvent.SCRAPE_STARTED,
                title=f"Scrape Started: {source}",
                message=f"Started scraping {source}"
                + (f" ({total_urls} URLs)" if total_urls else ""),
                priority=NotificationPriority.NORMAL,
                source=source,
                data={"total_urls": total_urls},
            )
        )

    def notify_scrape_completed(
        self,
        source: str,
        articles: int = 0,
        images: int = 0,
        duration_seconds: float = 0,
    ):
        """Notify that a scrape has completed."""
        return self.notify(
            Notification(
                id="",
                event=NotificationEvent.SCRAPE_COMPLETED,
                title=f"Scrape Completed: {source}",
                message=f"Scraped {articles} articles, {images} images in {duration_seconds:.1f}s",
                priority=NotificationPriority.NORMAL,
                source=source,
                data={
                    "articles": articles,
                    "images": images,
                    "duration": duration_seconds,
                },
            )
        )

    def notify_scrape_failed(self, source: str, error: str):
        """Notify that a scrape has failed."""
        return self.notify(
            Notification(
                id="",
                event=NotificationEvent.SCRAPE_FAILED,
                title=f"Scrape Failed: {source}",
                message=f"Error: {error}",
                priority=NotificationPriority.HIGH,
                source=source,
                data={"error": error},
            )
        )

    def notify_error(
        self,
        title: str,
        message: str,
        priority: NotificationPriority = NotificationPriority.HIGH,
    ):
        """Notify about a system error."""
        return self.notify(
            Notification(
                id="",
                event=NotificationEvent.SYSTEM_ERROR,
                title=title,
                message=message,
                priority=priority,
            )
        )

    def get_notification_history(
        self, limit: int = 100, event: Optional[NotificationEvent] = None
    ) -> List[Notification]:
        """Get notification history."""
        conn = self._get_connection()
        cursor = conn.cursor()

        if event:
            cursor.execute(
                """
                SELECT * FROM notifications 
                WHERE event = ?
                ORDER BY timestamp DESC LIMIT ?
            """,
                (event.value, limit),
            )
        else:
            cursor.execute(
                """
                SELECT * FROM notifications 
                ORDER BY timestamp DESC LIMIT ?
            """,
                (limit,),
            )

        rows = cursor.fetchall()
        conn.close()

        notifications = []
        for row in rows:
            notifications.append(
                Notification(
                    id=row["id"],
                    event=NotificationEvent(row["event"]),
                    title=row["title"],
                    message=row["message"],
                    priority=NotificationPriority(row["priority"]),
                    timestamp=row["timestamp"],
                    source=row["source"],
                    url=row["url"],
                    data=json.loads(row["data"]),
                    sent=bool(row["sent"]),
                    sent_to=json.loads(row["sent_to"]),
                    error=row["error"],
                )
            )

        return notifications

    def get_all_rules(self) -> List[NotificationRule]:
        """Get all notification rules."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM rules ORDER BY name")
        rows = cursor.fetchall()
        conn.close()

        return [
            NotificationRule(
                id=row["id"],
                name=row["name"],
                event=NotificationEvent(row["event"]),
                channels=json.loads(row["channels"]),
                enabled=bool(row["enabled"]),
                min_priority=NotificationPriority(row["min_priority"]),
                sources=json.loads(row["sources"]) if row["sources"] else None,
                keywords=json.loads(row["keywords"]) if row["keywords"] else None,
                cooldown_minutes=row["cooldown_minutes"],
                max_per_hour=row["max_per_hour"],
                last_triggered=row["last_triggered"],
                trigger_count=row["trigger_count"],
            )
            for row in rows
        ]

    def test_channel(self, channel_name: str) -> bool:
        """Test a notification channel."""
        channel = self.channels.get(channel_name)
        if not channel:
            return False
        return channel.test()

    def test_all_channels(self) -> Dict[str, bool]:
        """Test all notification channels."""
        results = {}
        for name, channel in self.channels.items():
            results[name] = channel.test()
        return results


# =============================================================================
# Convenience Functions
# =============================================================================

_notification_manager: Optional[NotificationManager] = None


def get_notification_manager() -> NotificationManager:
    """Get singleton notification manager."""
    global _notification_manager
    if _notification_manager is None:
        _notification_manager = NotificationManager()
    return _notification_manager


def notify(
    event: NotificationEvent,
    title: str,
    message: str,
    priority: NotificationPriority = NotificationPriority.NORMAL,
    source: Optional[str] = None,
    url: Optional[str] = None,
    data: Optional[Dict[str, Any]] = None,
) -> bool:
    """Convenience function to send a notification."""
    manager = get_notification_manager()
    return manager.notify(
        Notification(
            id="",
            event=event,
            title=title,
            message=message,
            priority=priority,
            source=source,
            url=url,
            data=data or {},
        )
    )

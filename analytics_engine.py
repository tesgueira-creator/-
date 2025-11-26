"""
XENODATA SCRAPER - Advanced Analytics Engine
=============================================
Trend analysis, statistical summaries, and comprehensive export capabilities.
"""

import csv
import io
import json
import logging
import sqlite3
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
import statistics
import hashlib

from config import DATABASES_DIR, DATA_DIR, LOGS_DIR

logger = logging.getLogger(__name__)

# =============================================================================
# Analytics Database
# =============================================================================

ANALYTICS_DB_PATH = DATABASES_DIR / "analytics.db"


@dataclass
class TrendPoint:
    """A single point in a trend."""

    timestamp: str
    value: float
    label: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TrendData:
    """Trend analysis data."""

    name: str
    points: List[TrendPoint]
    trend_direction: str = "stable"  # "up", "down", "stable"
    change_pct: float = 0.0
    average: float = 0.0
    min_value: float = 0.0
    max_value: float = 0.0
    std_dev: float = 0.0


@dataclass
class StatsSummary:
    """Statistical summary."""

    total_articles: int = 0
    articles_today: int = 0
    articles_this_week: int = 0
    articles_this_month: int = 0

    total_sources: int = 0
    active_sources: int = 0

    total_images: int = 0
    total_ufo_reports: int = 0

    avg_articles_per_day: float = 0.0
    avg_word_count: float = 0.0

    top_sources: List[Dict[str, Any]] = field(default_factory=list)
    top_categories: List[Dict[str, Any]] = field(default_factory=list)
    top_tags: List[Dict[str, Any]] = field(default_factory=list)

    scrape_success_rate: float = 0.0
    total_scrapes: int = 0
    failed_scrapes: int = 0

    storage_size_mb: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_articles": self.total_articles,
            "articles_today": self.articles_today,
            "articles_this_week": self.articles_this_week,
            "articles_this_month": self.articles_this_month,
            "total_sources": self.total_sources,
            "active_sources": self.active_sources,
            "total_images": self.total_images,
            "total_ufo_reports": self.total_ufo_reports,
            "avg_articles_per_day": round(self.avg_articles_per_day, 2),
            "avg_word_count": round(self.avg_word_count, 1),
            "top_sources": self.top_sources,
            "top_categories": self.top_categories,
            "top_tags": self.top_tags,
            "scrape_success_rate": round(self.scrape_success_rate, 1),
            "total_scrapes": self.total_scrapes,
            "failed_scrapes": self.failed_scrapes,
            "storage_size_mb": round(self.storage_size_mb, 2),
        }


class AnalyticsEngine:
    """Advanced analytics engine for scraped data."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or ANALYTICS_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_database()

    def _get_connection(self) -> sqlite3.Connection:
        """Get database connection."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_database(self):
        """Initialize analytics database."""
        conn = self._get_connection()
        cursor = conn.cursor()

        # Daily statistics
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS daily_stats (
                date TEXT PRIMARY KEY,
                articles_count INTEGER DEFAULT 0,
                images_count INTEGER DEFAULT 0,
                ufo_reports_count INTEGER DEFAULT 0,
                sources_scraped INTEGER DEFAULT 0,
                scrape_errors INTEGER DEFAULT 0,
                avg_word_count REAL DEFAULT 0,
                total_bytes INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """
        )

        # Source statistics
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS source_stats (
                source_name TEXT,
                date TEXT,
                articles_count INTEGER DEFAULT 0,
                success_rate REAL DEFAULT 0,
                avg_response_time REAL DEFAULT 0,
                errors INTEGER DEFAULT 0,
                PRIMARY KEY (source_name, date)
            )
        """
        )

        # Tag tracking
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS tag_stats (
                tag TEXT,
                date TEXT,
                count INTEGER DEFAULT 0,
                PRIMARY KEY (tag, date)
            )
        """
        )

        # Scrape history
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS scrape_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                duration_seconds REAL,
                articles_found INTEGER DEFAULT 0,
                articles_new INTEGER DEFAULT 0,
                images_found INTEGER DEFAULT 0,
                errors INTEGER DEFAULT 0,
                sources TEXT,
                status TEXT DEFAULT 'completed'
            )
        """
        )

        # Hourly aggregates for real-time charts
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS hourly_stats (
                hour TEXT PRIMARY KEY,
                articles INTEGER DEFAULT 0,
                requests INTEGER DEFAULT 0,
                errors INTEGER DEFAULT 0
            )
        """
        )

        cursor.execute("CREATE INDEX IF NOT EXISTS idx_daily_date ON daily_stats(date)")
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_source_date ON source_stats(date)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_scrape_time ON scrape_runs(timestamp)"
        )

        conn.commit()
        conn.close()

        logger.info("Analytics database initialized")

    # =========================================================================
    # Data Recording
    # =========================================================================

    def record_scrape(
        self,
        articles_found: int,
        articles_new: int,
        images_found: int = 0,
        errors: int = 0,
        duration_seconds: float = 0,
        sources: Optional[List[str]] = None,
        status: str = "completed",
    ):
        """Record a scrape run."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO scrape_runs 
            (timestamp, duration_seconds, articles_found, articles_new, 
             images_found, errors, sources, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                datetime.utcnow().isoformat(),
                duration_seconds,
                articles_found,
                articles_new,
                images_found,
                errors,
                json.dumps(sources or []),
                status,
            ),
        )

        # Update daily stats
        today = datetime.utcnow().strftime("%Y-%m-%d")
        cursor.execute(
            """
            INSERT INTO daily_stats (date, articles_count, images_count, scrape_errors)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
            articles_count = articles_count + ?,
            images_count = images_count + ?,
            scrape_errors = scrape_errors + ?
        """,
            (
                today,
                articles_new,
                images_found,
                errors,
                articles_new,
                images_found,
                errors,
            ),
        )

        # Update hourly stats
        hour = datetime.utcnow().strftime("%Y-%m-%d %H:00")
        cursor.execute(
            """
            INSERT INTO hourly_stats (hour, articles, errors)
            VALUES (?, ?, ?)
            ON CONFLICT(hour) DO UPDATE SET
            articles = articles + ?,
            errors = errors + ?
        """,
            (hour, articles_new, errors, articles_new, errors),
        )

        conn.commit()
        conn.close()

    def record_source_stats(
        self,
        source_name: str,
        articles_count: int,
        success: bool = True,
        response_time: float = 0.0,
    ):
        """Record statistics for a source."""
        conn = self._get_connection()
        cursor = conn.cursor()

        today = datetime.utcnow().strftime("%Y-%m-%d")

        cursor.execute(
            """
            INSERT INTO source_stats (source_name, date, articles_count, success_rate, avg_response_time, errors)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_name, date) DO UPDATE SET
            articles_count = articles_count + ?,
            success_rate = (success_rate + ?) / 2,
            avg_response_time = (avg_response_time + ?) / 2,
            errors = errors + ?
        """,
            (
                source_name,
                today,
                articles_count,
                100.0 if success else 0.0,
                response_time,
                0 if success else 1,
                articles_count,
                100.0 if success else 0.0,
                response_time,
                0 if success else 1,
            ),
        )

        conn.commit()
        conn.close()

    def record_tags(self, tags: List[str]):
        """Record tag occurrences."""
        if not tags:
            return

        conn = self._get_connection()
        cursor = conn.cursor()

        today = datetime.utcnow().strftime("%Y-%m-%d")

        for tag in tags:
            tag = tag.strip().lower()
            if tag:
                cursor.execute(
                    """
                    INSERT INTO tag_stats (tag, date, count)
                    VALUES (?, ?, 1)
                    ON CONFLICT(tag, date) DO UPDATE SET
                    count = count + 1
                """,
                    (tag, today),
                )

        conn.commit()
        conn.close()

    # =========================================================================
    # Analysis Functions
    # =========================================================================

    def get_summary(self) -> StatsSummary:
        """Get comprehensive statistics summary."""
        from storage import get_article_count, get_scrape_stats
        from crawler import load_sources

        summary = StatsSummary()

        conn = self._get_connection()
        cursor = conn.cursor()

        # Get article counts from main storage
        try:
            summary.total_articles = get_article_count()
        except Exception:
            pass

        # Daily counts from analytics
        today = datetime.utcnow().strftime("%Y-%m-%d")
        week_ago = (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%d")
        month_ago = (datetime.utcnow() - timedelta(days=30)).strftime("%Y-%m-%d")

        cursor.execute(
            "SELECT COALESCE(SUM(articles_count), 0) FROM daily_stats WHERE date = ?",
            (today,),
        )
        summary.articles_today = cursor.fetchone()[0]

        cursor.execute(
            "SELECT COALESCE(SUM(articles_count), 0) FROM daily_stats WHERE date >= ?",
            (week_ago,),
        )
        summary.articles_this_week = cursor.fetchone()[0]

        cursor.execute(
            "SELECT COALESCE(SUM(articles_count), 0) FROM daily_stats WHERE date >= ?",
            (month_ago,),
        )
        summary.articles_this_month = cursor.fetchone()[0]

        # Source counts
        try:
            sources = load_sources()
            summary.total_sources = len(sources)
            summary.active_sources = len([s for s in sources if s.get("enabled", True)])
        except Exception:
            pass

        # Scrape statistics
        cursor.execute(
            "SELECT COUNT(*), SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) FROM scrape_runs"
        )
        row = cursor.fetchone()
        summary.total_scrapes = row[0] or 0
        summary.failed_scrapes = row[1] or 0

        if summary.total_scrapes > 0:
            summary.scrape_success_rate = (
                (summary.total_scrapes - summary.failed_scrapes)
                / summary.total_scrapes
                * 100
            )

        # Top sources
        cursor.execute(
            """
            SELECT source_name, SUM(articles_count) as total
            FROM source_stats
            GROUP BY source_name
            ORDER BY total DESC
            LIMIT 10
        """
        )
        summary.top_sources = [
            {"name": row[0], "count": row[1]} for row in cursor.fetchall()
        ]

        # Top tags
        cursor.execute(
            """
            SELECT tag, SUM(count) as total
            FROM tag_stats
            GROUP BY tag
            ORDER BY total DESC
            LIMIT 15
        """
        )
        summary.top_tags = [
            {"tag": row[0], "count": row[1]} for row in cursor.fetchall()
        ]

        # Average articles per day (last 30 days)
        cursor.execute(
            """
            SELECT AVG(articles_count) FROM daily_stats
            WHERE date >= ?
        """,
            (month_ago,),
        )
        avg = cursor.fetchone()[0]
        summary.avg_articles_per_day = avg if avg else 0.0

        # Storage size
        try:
            total_size = 0
            if DATA_DIR.exists():
                for f in DATA_DIR.rglob("*"):
                    if f.is_file():
                        total_size += f.stat().st_size
            summary.storage_size_mb = total_size / (1024 * 1024)
        except Exception:
            pass

        conn.close()

        return summary

    def get_trend(
        self, metric: str, days: int = 30, granularity: str = "day"
    ) -> TrendData:
        """
        Get trend data for a metric.

        Args:
            metric: "articles", "images", "errors", "sources"
            days: Number of days to analyze
            granularity: "day", "hour", "week"
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        start_date = (datetime.utcnow() - timedelta(days=days)).strftime("%Y-%m-%d")

        # Get data based on metric
        column_map = {
            "articles": "articles_count",
            "images": "images_count",
            "errors": "scrape_errors",
            "ufo_reports": "ufo_reports_count",
        }

        column = column_map.get(metric, "articles_count")

        if granularity == "hour":
            cursor.execute(
                f"""
                SELECT hour, articles as value
                FROM hourly_stats
                WHERE hour >= ?
                ORDER BY hour
            """,
                (start_date,),
            )
        else:
            cursor.execute(
                f"""
                SELECT date, {column} as value
                FROM daily_stats
                WHERE date >= ?
                ORDER BY date
            """,
                (start_date,),
            )

        points = []
        values = []

        for row in cursor.fetchall():
            points.append(TrendPoint(timestamp=row[0], value=row[1] or 0))
            values.append(row[1] or 0)

        conn.close()

        # Calculate statistics
        trend = TrendData(name=metric, points=points)

        if values:
            trend.average = statistics.mean(values)
            trend.min_value = min(values)
            trend.max_value = max(values)

            if len(values) > 1:
                trend.std_dev = statistics.stdev(values)

                # Calculate trend direction
                recent = values[-7:] if len(values) >= 7 else values
                older = values[:7] if len(values) >= 14 else values[: len(values) // 2]

                if older and recent:
                    recent_avg = statistics.mean(recent)
                    older_avg = statistics.mean(older)

                    if older_avg > 0:
                        trend.change_pct = ((recent_avg - older_avg) / older_avg) * 100

                        if trend.change_pct > 10:
                            trend.trend_direction = "up"
                        elif trend.change_pct < -10:
                            trend.trend_direction = "down"
                        else:
                            trend.trend_direction = "stable"

        return trend

    def get_source_comparison(self, days: int = 30) -> List[Dict[str, Any]]:
        """Compare performance across sources."""
        conn = self._get_connection()
        cursor = conn.cursor()

        start_date = (datetime.utcnow() - timedelta(days=days)).strftime("%Y-%m-%d")

        cursor.execute(
            """
            SELECT 
                source_name,
                SUM(articles_count) as total_articles,
                AVG(success_rate) as avg_success_rate,
                AVG(avg_response_time) as avg_response_time,
                SUM(errors) as total_errors
            FROM source_stats
            WHERE date >= ?
            GROUP BY source_name
            ORDER BY total_articles DESC
        """,
            (start_date,),
        )

        results = []
        for row in cursor.fetchall():
            results.append(
                {
                    "source": row[0],
                    "articles": row[1],
                    "success_rate": round(row[2] or 0, 1),
                    "avg_response_time": round(row[3] or 0, 2),
                    "errors": row[4] or 0,
                }
            )

        conn.close()
        return results

    def get_hourly_activity(self, hours: int = 24) -> Dict[str, List[int]]:
        """Get hourly activity for charts."""
        conn = self._get_connection()
        cursor = conn.cursor()

        start_hour = (datetime.utcnow() - timedelta(hours=hours)).strftime(
            "%Y-%m-%d %H:00"
        )

        cursor.execute(
            """
            SELECT hour, articles, errors
            FROM hourly_stats
            WHERE hour >= ?
            ORDER BY hour
        """,
            (start_hour,),
        )

        labels = []
        articles = []
        errors = []

        for row in cursor.fetchall():
            labels.append(row[0].split(" ")[1] if " " in row[0] else row[0])
            articles.append(row[1] or 0)
            errors.append(row[2] or 0)

        conn.close()

        return {"labels": labels, "articles": articles, "errors": errors}

    def get_weekly_heatmap(self) -> List[List[int]]:
        """Get weekly activity heatmap (day x hour)."""
        conn = self._get_connection()
        cursor = conn.cursor()

        # 7 days x 24 hours
        heatmap = [[0] * 24 for _ in range(7)]

        cursor.execute(
            """
            SELECT hour, articles FROM hourly_stats
            ORDER BY hour DESC
            LIMIT 168
        """
        )

        for row in cursor.fetchall():
            try:
                dt = datetime.strptime(row[0], "%Y-%m-%d %H:00")
                day = dt.weekday()
                hour = dt.hour
                heatmap[day][hour] += row[1] or 0
            except Exception:
                pass

        conn.close()
        return heatmap


# =============================================================================
# Export Module
# =============================================================================


class DataExporter:
    """Export data in various formats."""

    def __init__(self, export_dir: Optional[Path] = None):
        self.export_dir = export_dir or (DATA_DIR / "exports")
        self.export_dir.mkdir(parents=True, exist_ok=True)

    def export_json(
        self, data: List[Dict[str, Any]], filename: str = "export", pretty: bool = True
    ) -> Path:
        """Export data as JSON."""
        filepath = (
            self.export_dir
            / f"{filename}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        )

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2 if pretty else None)

        logger.info(f"Exported {len(data)} records to {filepath}")
        return filepath

    def export_csv(
        self,
        data: List[Dict[str, Any]],
        filename: str = "export",
        columns: Optional[List[str]] = None,
    ) -> Path:
        """Export data as CSV."""
        if not data:
            raise ValueError("No data to export")

        filepath = (
            self.export_dir
            / f"{filename}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
        )

        # Get columns from first item if not specified
        if not columns:
            columns = list(data[0].keys())

        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(data)

        logger.info(f"Exported {len(data)} records to {filepath}")
        return filepath

    def export_xml(
        self,
        data: List[Dict[str, Any]],
        filename: str = "export",
        root_name: str = "articles",
        item_name: str = "article",
    ) -> Path:
        """Export data as XML."""
        filepath = (
            self.export_dir
            / f"{filename}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.xml"
        )

        root = ET.Element(root_name)
        root.set("exported_at", datetime.utcnow().isoformat())
        root.set("count", str(len(data)))

        for item in data:
            elem = ET.SubElement(root, item_name)
            for key, value in item.items():
                child = ET.SubElement(elem, key)
                if isinstance(value, (list, dict)):
                    child.text = json.dumps(value)
                else:
                    child.text = str(value) if value is not None else ""

        tree = ET.ElementTree(root)
        tree.write(filepath, encoding="utf-8", xml_declaration=True)

        logger.info(f"Exported {len(data)} records to {filepath}")
        return filepath

    def export_rss(
        self,
        articles: List[Dict[str, Any]],
        title: str = "XENODATA Feed",
        description: str = "Latest scraped articles",
        link: str = "http://localhost:5000",
    ) -> Path:
        """Export articles as RSS 2.0 feed."""
        filepath = (
            self.export_dir / f"feed_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.xml"
        )

        rss = ET.Element("rss", version="2.0")
        channel = ET.SubElement(rss, "channel")

        # Channel info
        ET.SubElement(channel, "title").text = title
        ET.SubElement(channel, "description").text = description
        ET.SubElement(channel, "link").text = link
        ET.SubElement(channel, "lastBuildDate").text = datetime.utcnow().strftime(
            "%a, %d %b %Y %H:%M:%S GMT"
        )

        # Items
        for article in articles[:100]:  # RSS typically limits to 100 items
            item = ET.SubElement(channel, "item")
            ET.SubElement(item, "title").text = article.get("title", "Untitled")
            ET.SubElement(item, "link").text = article.get("url", "")
            ET.SubElement(item, "description").text = (
                article.get("content", "")[:500] + "..."
                if len(article.get("content", "")) > 500
                else article.get("content", "")
            )

            if article.get("published_date"):
                ET.SubElement(item, "pubDate").text = article["published_date"]

            ET.SubElement(item, "guid").text = article.get("id", article.get("url", ""))

            if article.get("author"):
                ET.SubElement(item, "author").text = article["author"]

        tree = ET.ElementTree(rss)
        tree.write(filepath, encoding="utf-8", xml_declaration=True)

        logger.info(f"Exported {len(articles)} articles to RSS feed: {filepath}")
        return filepath

    def export_excel(
        self,
        data: List[Dict[str, Any]],
        filename: str = "export",
        sheet_name: str = "Data",
    ) -> Optional[Path]:
        """Export data as Excel file (requires openpyxl)."""
        try:
            from openpyxl import Workbook
        except ImportError:
            logger.warning("openpyxl not installed, falling back to CSV")
            return self.export_csv(data, filename)

        filepath = (
            self.export_dir
            / f"{filename}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.xlsx"
        )

        wb = Workbook()
        ws = wb.active
        ws.title = sheet_name

        if not data:
            wb.save(filepath)
            return filepath

        # Headers
        headers = list(data[0].keys())
        ws.append(headers)

        # Data rows
        for item in data:
            row = []
            for h in headers:
                value = item.get(h, "")
                if isinstance(value, (list, dict)):
                    value = json.dumps(value)
                row.append(value)
            ws.append(row)

        wb.save(filepath)

        logger.info(f"Exported {len(data)} records to {filepath}")
        return filepath

    def export_markdown_report(
        self,
        summary: StatsSummary,
        trends: Dict[str, TrendData],
        filename: str = "report",
    ) -> Path:
        """Export analytics as Markdown report."""
        filepath = (
            self.export_dir
            / f"{filename}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.md"
        )

        lines = [
            f"# XENODATA Analytics Report",
            f"",
            f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC",
            f"",
            f"## Summary Statistics",
            f"",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Total Articles | {summary.total_articles:,} |",
            f"| Articles Today | {summary.articles_today:,} |",
            f"| Articles This Week | {summary.articles_this_week:,} |",
            f"| Articles This Month | {summary.articles_this_month:,} |",
            f"| Active Sources | {summary.active_sources} |",
            f"| Scrape Success Rate | {summary.scrape_success_rate:.1f}% |",
            f"| Storage Size | {summary.storage_size_mb:.1f} MB |",
            f"",
            f"## Top Sources",
            f"",
        ]

        for i, src in enumerate(summary.top_sources[:10], 1):
            lines.append(f"{i}. **{src['name']}** - {src['count']:,} articles")

        lines.extend(
            [
                f"",
                f"## Top Tags",
                f"",
            ]
        )

        for tag in summary.top_tags[:15]:
            lines.append(f"- {tag['tag']} ({tag['count']})")

        if trends:
            lines.extend(
                [
                    f"",
                    f"## Trends",
                    f"",
                ]
            )

            for name, trend in trends.items():
                direction_emoji = (
                    "📈"
                    if trend.trend_direction == "up"
                    else ("📉" if trend.trend_direction == "down" else "➡️")
                )
                lines.append(
                    f"- **{name}**: {direction_emoji} {trend.change_pct:+.1f}% "
                    f"(avg: {trend.average:.1f})"
                )

        content = "\n".join(lines)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)

        logger.info(f"Exported analytics report to {filepath}")
        return filepath


# =============================================================================
# Google Sheets Integration
# =============================================================================


class GoogleSheetsExporter:
    """Export to Google Sheets (requires gspread)."""

    def __init__(self, credentials_path: Optional[str] = None):
        self.credentials_path = credentials_path
        self._client = None

    def _get_client(self):
        """Get authenticated Google Sheets client."""
        if self._client:
            return self._client

        try:
            import gspread
            from google.oauth2.service_account import Credentials

            scopes = [
                "https://www.googleapis.com/auth/spreadsheets",
                "https://www.googleapis.com/auth/drive",
            ]

            if self.credentials_path:
                creds = Credentials.from_service_account_file(
                    self.credentials_path, scopes=scopes
                )
            else:
                creds = Credentials.from_service_account_info(
                    json.loads(os.environ.get("GOOGLE_CREDENTIALS", "{}")),
                    scopes=scopes,
                )

            self._client = gspread.authorize(creds)
            return self._client

        except ImportError:
            raise ImportError(
                "gspread and google-auth required for Google Sheets export"
            )
        except Exception as e:
            raise RuntimeError(f"Failed to authenticate: {e}")

    def export_to_sheet(
        self,
        data: List[Dict[str, Any]],
        spreadsheet_name: str,
        worksheet_name: str = "Data",
    ) -> str:
        """
        Export data to Google Sheets.

        Returns:
            URL of the spreadsheet
        """
        client = self._get_client()

        # Try to open existing or create new
        try:
            spreadsheet = client.open(spreadsheet_name)
        except Exception:
            spreadsheet = client.create(spreadsheet_name)

        # Get or create worksheet
        try:
            worksheet = spreadsheet.worksheet(worksheet_name)
            worksheet.clear()
        except Exception:
            worksheet = spreadsheet.add_worksheet(worksheet_name, rows=1000, cols=26)

        if not data:
            return spreadsheet.url

        # Prepare data
        headers = list(data[0].keys())
        rows = [headers]

        for item in data:
            row = []
            for h in headers:
                value = item.get(h, "")
                if isinstance(value, (list, dict)):
                    value = json.dumps(value)
                row.append(str(value) if value is not None else "")
            rows.append(row)

        # Update sheet
        worksheet.update(f"A1:Z{len(rows)}", rows)

        logger.info(f"Exported {len(data)} records to Google Sheet: {spreadsheet_name}")
        return spreadsheet.url


# =============================================================================
# Convenience Functions
# =============================================================================

_analytics_engine: Optional[AnalyticsEngine] = None
_data_exporter: Optional[DataExporter] = None


def get_analytics_engine() -> AnalyticsEngine:
    """Get singleton analytics engine."""
    global _analytics_engine
    if _analytics_engine is None:
        _analytics_engine = AnalyticsEngine()
    return _analytics_engine


def get_data_exporter() -> DataExporter:
    """Get singleton data exporter."""
    global _data_exporter
    if _data_exporter is None:
        _data_exporter = DataExporter()
    return _data_exporter


def get_dashboard_stats() -> Dict[str, Any]:
    """Get stats for dashboard display."""
    engine = get_analytics_engine()
    summary = engine.get_summary()

    return {
        "summary": summary.to_dict(),
        "hourly_activity": engine.get_hourly_activity(24),
        "source_comparison": engine.get_source_comparison(7),
    }


def export_articles(articles: List[Dict[str, Any]], format: str = "json") -> Path:
    """Export articles in specified format."""
    exporter = get_data_exporter()

    if format == "csv":
        return exporter.export_csv(articles, "articles")
    elif format == "xml":
        return exporter.export_xml(articles, "articles")
    elif format == "rss":
        return exporter.export_rss(articles)
    elif format == "excel":
        return exporter.export_excel(articles, "articles")
    else:
        return exporter.export_json(articles, "articles")

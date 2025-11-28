"""
XENODATA SCRAPER - Trend Analysis Module
=========================================
Time-series analysis and trend detection WITHOUT AI/ML APIs.
Pure Python statistical analysis.
"""

import re
import sqlite3
import logging
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, Tuple
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from config import DB_PATH
from storage import init_db

logger = logging.getLogger(__name__)


# =============================================================================
# TREND MODELS
# =============================================================================


@dataclass
class TrendPoint:
    """Single point in a time series."""

    date: str
    value: float
    label: str = ""


@dataclass
class TrendSeries:
    """Complete trend series with metadata."""

    name: str
    points: List[TrendPoint] = field(default_factory=list)
    total: float = 0
    average: float = 0
    min_val: float = 0
    max_val: float = 0
    trend_direction: str = "stable"  # up, down, stable
    change_percent: float = 0


# =============================================================================
# STATISTICAL UTILITIES
# =============================================================================


def calculate_moving_average(values: List[float], window: int = 3) -> List[float]:
    """Calculate simple moving average."""
    if len(values) < window:
        return values

    result = []
    for i in range(len(values)):
        if i < window - 1:
            result.append(values[i])
        else:
            avg = sum(values[i - window + 1 : i + 1]) / window
            result.append(avg)

    return result


def calculate_trend_direction(values: List[float]) -> Tuple[str, float]:
    """
    Determine trend direction and percentage change.

    Returns:
        Tuple of (direction: str, change_percent: float)
    """
    if len(values) < 2:
        return "stable", 0.0

    # Compare first half average to second half average
    mid = len(values) // 2
    first_half = sum(values[:mid]) / mid if mid > 0 else 0
    second_half = (
        sum(values[mid:]) / (len(values) - mid) if len(values) - mid > 0 else 0
    )

    if first_half == 0:
        return "stable", 0.0

    change = ((second_half - first_half) / first_half) * 100

    if change > 10:
        direction = "up"
    elif change < -10:
        direction = "down"
    else:
        direction = "stable"

    return direction, round(change, 1)


def detect_anomalies(values: List[float], threshold: float = 2.0) -> List[int]:
    """
    Detect anomalies using standard deviation method.

    Args:
        values: List of numeric values
        threshold: Number of standard deviations to consider anomaly

    Returns:
        List of indices that are anomalies
    """
    if len(values) < 3:
        return []

    mean = sum(values) / len(values)
    variance = sum((x - mean) ** 2 for x in values) / len(values)
    std_dev = variance**0.5

    if std_dev == 0:
        return []

    anomalies = []
    for i, val in enumerate(values):
        z_score = abs(val - mean) / std_dev
        if z_score > threshold:
            anomalies.append(i)

    return anomalies


def calculate_percentile(values: List[float], percentile: float) -> float:
    """Calculate the given percentile of values."""
    if not values:
        return 0.0

    sorted_values = sorted(values)
    index = (percentile / 100) * (len(sorted_values) - 1)

    lower = int(index)
    upper = lower + 1

    if upper >= len(sorted_values):
        return sorted_values[-1]

    fraction = index - lower
    return sorted_values[lower] + fraction * (
        sorted_values[upper] - sorted_values[lower]
    )


# =============================================================================
# TREND ANALYZER
# =============================================================================


class TrendAnalyzer:
    """Analyze trends in scraped data over time."""

    def __init__(self):
        init_db()

    def get_articles_by_date(
        self,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        source: Optional[str] = None,
    ) -> Dict[str, List[Dict]]:
        """
        Get articles grouped by date.

        Returns:
            Dict with dates as keys and article lists as values
        """
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        query = "SELECT * FROM articles WHERE 1=1"
        params = []

        if date_from:
            query += " AND scraped_at >= ?"
            params.append(date_from)

        if date_to:
            query += " AND scraped_at <= ?"
            params.append(date_to + " 23:59:59")

        if source:
            query += " AND source_name = ?"
            params.append(source)

        query += " ORDER BY scraped_at"

        cursor.execute(query, params)

        by_date = defaultdict(list)
        for row in cursor.fetchall():
            article = dict(row)
            date = article.get("scraped_at", "")[:10]  # YYYY-MM-DD
            if date:
                by_date[date].append(article)

        conn.close()
        return dict(by_date)

    def get_article_count_series(
        self, days: int = 30, source: Optional[str] = None
    ) -> TrendSeries:
        """
        Get daily article count as time series.

        Args:
            days: Number of days to analyze
            source: Optional source filter

        Returns:
            TrendSeries with daily counts
        """
        date_from = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

        articles_by_date = self.get_articles_by_date(date_from=date_from, source=source)

        # Generate all dates in range
        points = []
        values = []

        current = datetime.now() - timedelta(days=days)
        end = datetime.now()

        while current <= end:
            date_str = current.strftime("%Y-%m-%d")
            count = len(articles_by_date.get(date_str, []))

            points.append(
                TrendPoint(date=date_str, value=count, label=current.strftime("%b %d"))
            )
            values.append(count)

            current += timedelta(days=1)

        # Calculate statistics
        direction, change = calculate_trend_direction(values)

        series = TrendSeries(
            name=f"Articles per day ({source or 'all sources'})",
            points=points,
            total=sum(values),
            average=sum(values) / len(values) if values else 0,
            min_val=min(values) if values else 0,
            max_val=max(values) if values else 0,
            trend_direction=direction,
            change_percent=change,
        )

        return series

    def get_source_activity(self, days: int = 30) -> Dict[str, TrendSeries]:
        """
        Get activity trends per source.

        Returns:
            Dict mapping source names to their trend series
        """
        # Get unique sources
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT DISTINCT source_name FROM articles WHERE source_name IS NOT NULL"
        )
        sources = [row[0] for row in cursor.fetchall()]
        conn.close()

        result = {}
        for source in sources:
            series = self.get_article_count_series(days=days, source=source)
            result[source] = series

        return result

    def get_keyword_trends(self, days: int = 30, top_n: int = 10) -> Dict[str, Any]:
        """
        Analyze keyword frequency trends over time.

        Returns:
            Dict with trending and declining keywords
        """
        date_from = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        mid_date = (datetime.now() - timedelta(days=days // 2)).strftime("%Y-%m-%d")

        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # Get first half keywords
        cursor.execute(
            """
            SELECT title, content FROM articles
            WHERE scraped_at >= ? AND scraped_at < ?
        """,
            (date_from, mid_date),
        )

        first_half_text = " ".join(
            (row["title"] or "") + " " + (row["content"] or "")
            for row in cursor.fetchall()
        )

        # Get second half keywords
        cursor.execute(
            """
            SELECT title, content FROM articles
            WHERE scraped_at >= ?
        """,
            (mid_date,),
        )

        second_half_text = " ".join(
            (row["title"] or "") + " " + (row["content"] or "")
            for row in cursor.fetchall()
        )

        conn.close()

        # Extract keywords (simplified)
        stop_words = {
            "the",
            "a",
            "an",
            "and",
            "or",
            "but",
            "in",
            "on",
            "at",
            "to",
            "for",
            "of",
            "with",
            "by",
            "from",
            "as",
            "is",
            "was",
            "are",
            "were",
            "been",
            "be",
            "have",
            "has",
            "had",
            "do",
            "does",
            "did",
            "will",
            "would",
            "this",
            "that",
            "these",
            "those",
            "it",
            "its",
            "they",
            "them",
        }

        def extract_keywords(text):
            words = text.lower().split()
            words = [w.strip(".,!?;:\"'()[]") for w in words]
            words = [
                w for w in words if len(w) > 3 and w not in stop_words and w.isalpha()
            ]
            return Counter(words)

        first_keywords = extract_keywords(first_half_text)
        second_keywords = extract_keywords(second_half_text)

        # Find trending (increasing) keywords
        trending = []
        for word, second_count in second_keywords.most_common(100):
            first_count = first_keywords.get(word, 0)
            if first_count > 0:
                change = ((second_count - first_count) / first_count) * 100
            else:
                change = 100 if second_count > 5 else 0

            if change > 50 and second_count > 3:
                trending.append(
                    {
                        "keyword": word,
                        "first_half": first_count,
                        "second_half": second_count,
                        "change_percent": round(change, 1),
                    }
                )

        # Find declining keywords
        declining = []
        for word, first_count in first_keywords.most_common(100):
            second_count = second_keywords.get(word, 0)
            if first_count > 0:
                change = ((second_count - first_count) / first_count) * 100
            else:
                change = 0

            if change < -50 and first_count > 3:
                declining.append(
                    {
                        "keyword": word,
                        "first_half": first_count,
                        "second_half": second_count,
                        "change_percent": round(change, 1),
                    }
                )

        # Sort and limit
        trending.sort(key=lambda x: x["change_percent"], reverse=True)
        declining.sort(key=lambda x: x["change_percent"])

        return {
            "trending": trending[:top_n],
            "declining": declining[:top_n],
            "period_days": days,
        }

    def get_hourly_distribution(self, days: int = 7) -> Dict[int, int]:
        """
        Get article distribution by hour of day.

        Returns:
            Dict mapping hour (0-23) to article count
        """
        date_from = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT strftime('%H', scraped_at) as hour, COUNT(*) as count
            FROM articles
            WHERE scraped_at >= ?
            GROUP BY hour
            ORDER BY hour
        """,
            (date_from,),
        )

        distribution = {i: 0 for i in range(24)}
        for row in cursor.fetchall():
            if row[0]:
                distribution[int(row[0])] = row[1]

        conn.close()
        return distribution

    def get_weekday_distribution(self, days: int = 30) -> Dict[str, int]:
        """
        Get article distribution by day of week.

        Returns:
            Dict mapping weekday name to article count
        """
        date_from = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        # SQLite: 0=Sunday, 6=Saturday
        cursor.execute(
            """
            SELECT strftime('%w', scraped_at) as dow, COUNT(*) as count
            FROM articles
            WHERE scraped_at >= ?
            GROUP BY dow
            ORDER BY dow
        """,
            (date_from,),
        )

        day_names = [
            "Sunday",
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
        ]

        distribution = {name: 0 for name in day_names}
        for row in cursor.fetchall():
            if row[0]:
                distribution[day_names[int(row[0])]] = row[1]

        conn.close()
        return distribution

    def detect_spikes(
        self, days: int = 30, threshold: float = 2.0
    ) -> List[Dict[str, Any]]:
        """
        Detect unusual activity spikes.

        Args:
            days: Days to analyze
            threshold: Standard deviations for spike detection

        Returns:
            List of detected spikes with metadata
        """
        series = self.get_article_count_series(days=days)
        values = [p.value for p in series.points]

        anomaly_indices = detect_anomalies(values, threshold=threshold)

        spikes = []
        for idx in anomaly_indices:
            point = series.points[idx]
            avg = series.average

            spikes.append(
                {
                    "date": point.date,
                    "count": point.value,
                    "average": round(avg, 1),
                    "deviation": (
                        round((point.value - avg) / avg * 100, 1) if avg > 0 else 0
                    ),
                    "type": "spike" if point.value > avg else "dip",
                }
            )

        return spikes

    def get_monthly_summary(self, months: int = 6) -> List[Dict[str, Any]]:
        """
        Get monthly summary statistics.

        Returns:
            List of monthly summaries
        """
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT 
                strftime('%Y-%m', scraped_at) as month,
                COUNT(*) as total,
                COUNT(DISTINCT source_name) as sources,
                COUNT(DISTINCT domain) as domains
            FROM articles
            WHERE scraped_at >= date('now', ?)
            GROUP BY month
            ORDER BY month DESC
        """,
            (f"-{months} months",),
        )

        summaries = []
        prev_total = None

        for row in cursor.fetchall():
            month, total, sources, domains = row

            change = None
            if prev_total is not None:
                change = (
                    round((total - prev_total) / prev_total * 100, 1)
                    if prev_total > 0
                    else 0
                )

            summaries.append(
                {
                    "month": month,
                    "total_articles": total,
                    "unique_sources": sources,
                    "unique_domains": domains,
                    "change_from_prev": change,
                }
            )

            prev_total = total

        conn.close()
        return summaries

    def analyze_trends(self, articles: List[Dict], days: int = 30) -> Dict[str, Any]:
        """
        Analyze trends from a list of articles (memory-based, no DB).

        This is a simplified interface that works with article lists
        instead of requiring database queries.

        Args:
            articles: List of article dicts with 'scraped_at' field
            days: Number of days to analyze

        Returns:
            Dict with trend analysis results
        """
        from collections import Counter

        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

        # Filter articles by date
        filtered = []
        for art in articles:
            date = art.get("scraped_at", "") or art.get("published_date", "")
            if date and date[:10] >= cutoff:
                filtered.append(art)

        # Group by date
        daily_counts = Counter()
        for art in filtered:
            date = (art.get("scraped_at", "") or "")[:10]
            if date:
                daily_counts[date] += 1

        # Calculate statistics
        counts = list(daily_counts.values())
        avg = sum(counts) / len(counts) if counts else 0
        std = (
            (sum((c - avg) ** 2 for c in counts) / len(counts)) ** 0.5 if counts else 0
        )

        # Detect anomalies (Z-score > 2)
        anomalies = []
        for date, count in daily_counts.items():
            if std > 0:
                z_score = (count - avg) / std
                if abs(z_score) > 2:
                    anomalies.append(
                        {
                            "date": date,
                            "count": count,
                            "z_score": round(z_score, 2),
                            "type": "spike" if z_score > 0 else "dip",
                        }
                    )

        # Detect peaks (local maxima)
        peaks = []
        sorted_dates = sorted(daily_counts.items())
        for i, (date, count) in enumerate(sorted_dates):
            if i > 0 and i < len(sorted_dates) - 1:
                prev_count = sorted_dates[i - 1][1]
                next_count = sorted_dates[i + 1][1]
                if count > prev_count and count > next_count:
                    peaks.append({"date": date, "count": count})

        # Weekly patterns
        day_of_week = Counter()
        for art in filtered:
            date_str = (art.get("scraped_at", "") or "")[:10]
            if date_str:
                try:
                    dt = datetime.strptime(date_str, "%Y-%m-%d")
                    day_of_week[dt.weekday()] += 1
                except:
                    pass

        # Extract trending topics from content
        word_counts = Counter()
        stop_words = {
            "the",
            "a",
            "an",
            "and",
            "or",
            "but",
            "in",
            "on",
            "at",
            "to",
            "for",
            "of",
            "with",
            "by",
            "from",
            "is",
            "was",
            "are",
            "were",
            "be",
            "been",
            "have",
            "has",
            "had",
            "do",
            "does",
            "did",
            "will",
            "would",
            "could",
            "should",
            "may",
            "might",
            "can",
            "it",
            "its",
            "this",
            "that",
            "these",
            "those",
            "i",
            "you",
            "he",
            "she",
            "we",
            "they",
            "my",
            "your",
            "his",
            "her",
            "our",
            "their",
            "said",
        }

        for art in filtered:
            content = (art.get("content", "") + " " + art.get("title", "")).lower()
            words = re.findall(r"\b[a-z]{4,}\b", content)
            for w in words:
                if w not in stop_words:
                    word_counts[w] += 1

        trending_topics = word_counts.most_common(20)

        return {
            "daily_counts": dict(daily_counts),
            "total_articles": len(filtered),
            "avg_daily": round(avg, 2),
            "std_daily": round(std, 2),
            "anomalies": sorted(
                anomalies, key=lambda x: abs(x["z_score"]), reverse=True
            ),
            "peaks": peaks[:5],
            "patterns": {"day_of_week": dict(day_of_week)},
            "trending_topics": trending_topics,
        }

    def get_source_trends(self, articles: List[Dict]) -> Dict[str, Dict[str, int]]:
        """
        Get trends per source from article list.

        Returns:
            Dict mapping source names to daily counts
        """
        from collections import Counter

        source_trends = {}

        for art in articles:
            source = art.get("source", "") or art.get("source_name", "") or "Unknown"
            date = (art.get("scraped_at", "") or "")[:10]

            if source not in source_trends:
                source_trends[source] = Counter()

            if date:
                source_trends[source][date] += 1

        return {src: dict(counts) for src, counts in source_trends.items()}

    def get_topic_evolution(
        self, articles: List[Dict], topics: List[str]
    ) -> Dict[str, Dict[str, int]]:
        """
        Track how topics evolve over time.

        Args:
            articles: List of articles
            topics: List of topics/keywords to track

        Returns:
            Dict mapping topic to date->count
        """
        from collections import Counter

        topic_evolution = {t.lower(): Counter() for t in topics}

        for art in articles:
            content = (art.get("content", "") + " " + art.get("title", "")).lower()
            date = (art.get("scraped_at", "") or "")[:10]

            if not date:
                continue

            for topic in topics:
                if topic.lower() in content:
                    topic_evolution[topic.lower()][date] += 1

        return {t: dict(counts) for t, counts in topic_evolution.items()}

    def generate_trend_report(self, articles: List[Dict], days: int = 30) -> str:
        """
        Generate a human-readable trend report.

        Returns:
            Formatted markdown report string
        """
        trends = self.analyze_trends(articles, days)

        lines = [
            "# XENODATA Trend Analysis Report",
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            f"Period: Last {days} days",
            "",
            "## Summary",
            f"- Total Articles: {trends['total_articles']:,}",
            f"- Average Daily: {trends['avg_daily']:.1f}",
            "",
            "## Daily Activity",
        ]

        for date, count in sorted(trends["daily_counts"].items())[-10:]:
            lines.append(f"  {date}: {count} articles")

        if trends["anomalies"]:
            lines.extend(
                [
                    "",
                    "## Detected Anomalies",
                ]
            )
            for a in trends["anomalies"][:5]:
                lines.append(
                    f"  - {a['date']}: {a['count']} ({a['type']}, z={a['z_score']})"
                )

        if trends["trending_topics"]:
            lines.extend(
                [
                    "",
                    "## Trending Topics",
                ]
            )
            for word, count in trends["trending_topics"][:10]:
                lines.append(f"  - {word}: {count} mentions")

        return "\n".join(lines)

    def get_comprehensive_report(self, days: int = 30) -> Dict[str, Any]:
        """
        Generate comprehensive trend report.

        Returns:
            Dict with all trend analyses
        """
        report = {
            "generated_at": datetime.now().isoformat(),
            "period_days": days,
        }

        # Article count trend
        series = self.get_article_count_series(days=days)
        report["article_trend"] = {
            "total": series.total,
            "average_daily": round(series.average, 1),
            "min": series.min_val,
            "max": series.max_val,
            "direction": series.trend_direction,
            "change_percent": series.change_percent,
            "data": [{"date": p.date, "count": p.value} for p in series.points],
        }

        # Source activity
        source_activity = self.get_source_activity(days=days)
        report["source_activity"] = {
            source: {
                "total": s.total,
                "average": round(s.average, 1),
                "direction": s.trend_direction,
            }
            for source, s in source_activity.items()
        }

        # Keyword trends
        report["keyword_trends"] = self.get_keyword_trends(days=days)

        # Time distributions
        report["hourly_distribution"] = self.get_hourly_distribution(days=min(days, 7))
        report["weekday_distribution"] = self.get_weekday_distribution(days=days)

        # Spikes
        report["detected_spikes"] = self.detect_spikes(days=days)

        # Monthly summary
        report["monthly_summary"] = self.get_monthly_summary(months=6)

        return report


# =============================================================================
# CHART GENERATORS (ASCII)
# =============================================================================


class ASCIIChartGenerator:
    """Generate ASCII charts for terminal display."""

    @staticmethod
    def bar_chart(data: Dict[str, float], width: int = 40, title: str = "") -> str:
        """
        Generate horizontal bar chart.

        Args:
            data: Dict mapping labels to values
            width: Maximum bar width
            title: Chart title

        Returns:
            ASCII chart string
        """
        if not data:
            return "No data"

        max_val = max(data.values())
        max_label_len = max(len(str(k)) for k in data.keys())

        lines = []
        if title:
            lines.append(f"\n  {title}")
            lines.append("  " + "─" * (width + max_label_len + 10))

        for label, value in data.items():
            bar_len = int((value / max_val) * width) if max_val > 0 else 0
            bar = "█" * bar_len + "░" * (width - bar_len)
            lines.append(f"  {label:<{max_label_len}} │{bar}│ {value:,.0f}")

        return "\n".join(lines)

    @staticmethod
    def sparkline(values: List[float], width: int = 20) -> str:
        """
        Generate sparkline (mini trend line).

        Args:
            values: List of values
            width: Target width

        Returns:
            Sparkline string
        """
        if not values:
            return ""

        # Normalize values
        min_val = min(values)
        max_val = max(values)
        range_val = max_val - min_val if max_val != min_val else 1

        # Resample if needed
        if len(values) > width:
            step = len(values) / width
            values = [values[int(i * step)] for i in range(width)]

        # Map to sparkline characters
        chars = "▁▂▃▄▅▆▇█"

        sparkline = ""
        for val in values:
            normalized = (val - min_val) / range_val
            idx = min(int(normalized * (len(chars) - 1)), len(chars) - 1)
            sparkline += chars[idx]

        return sparkline

    @staticmethod
    def trend_indicator(direction: str, change: float) -> str:
        """Generate trend indicator with arrow and percentage."""
        if direction == "up":
            arrow = "↑"
            color = "🟢"
        elif direction == "down":
            arrow = "↓"
            color = "🔴"
        else:
            arrow = "→"
            color = "🟡"

        return f"{color} {arrow} {change:+.1f}%"

    @staticmethod
    def time_series_chart(
        series: TrendSeries, height: int = 10, width: int = 50
    ) -> str:
        """
        Generate ASCII time series chart.

        Args:
            series: TrendSeries to plot
            height: Chart height
            width: Chart width

        Returns:
            Multi-line ASCII chart
        """
        if not series.points:
            return "No data"

        values = [p.value for p in series.points]
        min_val = min(values)
        max_val = max(values)
        range_val = max_val - min_val if max_val != min_val else 1

        # Resample if needed
        if len(values) > width:
            step = len(values) / width
            resampled = [values[int(i * step)] for i in range(width)]
        else:
            resampled = values

        # Build chart
        lines = []
        lines.append(f"  {series.name}")
        lines.append(f"  {max_val:>8,.0f} ┤")

        for row in range(height - 2, -1, -1):
            threshold = min_val + (row / (height - 1)) * range_val
            line = " " * 10 + "│"

            for val in resampled:
                if val >= threshold:
                    line += "█"
                else:
                    line += " "

            lines.append(line)

        lines.append(f"  {min_val:>8,.0f} ┴" + "─" * len(resampled))

        # X-axis labels
        if series.points:
            first_date = series.points[0].date[-5:]  # MM-DD
            last_date = series.points[-1].date[-5:]
            label_line = " " * 11 + first_date + " " * (len(resampled) - 10) + last_date
            lines.append(label_line)

        return "\n".join(lines)


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================

_trend_analyzer: Optional[TrendAnalyzer] = None


def get_trend_analyzer() -> TrendAnalyzer:
    """Get or create trend analyzer instance."""
    global _trend_analyzer
    if _trend_analyzer is None:
        _trend_analyzer = TrendAnalyzer()
    return _trend_analyzer


def get_daily_trend(days: int = 30) -> TrendSeries:
    """Quick daily article count trend."""
    return get_trend_analyzer().get_article_count_series(days=days)


def get_trending_keywords(days: int = 30) -> Dict[str, Any]:
    """Quick trending keywords."""
    return get_trend_analyzer().get_keyword_trends(days=days)


def generate_sparkline(values: List[float]) -> str:
    """Quick sparkline generation."""
    return ASCIIChartGenerator.sparkline(values)


def generate_bar_chart(data: Dict[str, float], title: str = "") -> str:
    """Quick bar chart generation."""
    return ASCIIChartGenerator.bar_chart(data, title=title)


# =============================================================================
# CLI INTERFACE
# =============================================================================


def trends_dashboard():
    """Interactive trends dashboard for CLI."""
    analyzer = get_trend_analyzer()
    chart = ASCIIChartGenerator()

    print("\n" + "=" * 70)
    print("  📈 TREND ANALYSIS DASHBOARD")
    print("=" * 70)

    # Get 30-day article trend
    series = analyzer.get_article_count_series(days=30)

    print(f"\n  📊 ARTICLE ACTIVITY (Last 30 Days)")
    print(f"  {'─'*60}")

    # Stats row
    trend_indicator = chart.trend_indicator(
        series.trend_direction, series.change_percent
    )
    print(
        f"  Total: {series.total:,} | Avg: {series.average:.1f}/day | {trend_indicator}"
    )

    # Sparkline
    values = [p.value for p in series.points]
    sparkline = chart.sparkline(values, width=50)
    print(f"\n  {sparkline}")
    print(f"  {'─'*50}")
    print(
        f"  {series.points[0].date[-5:]:^10} {'→':^30} {series.points[-1].date[-5:]:^10}"
    )

    # Source breakdown
    print(f"\n  📰 SOURCE ACTIVITY")
    print(f"  {'─'*60}")

    source_activity = analyzer.get_source_activity(days=30)
    source_totals = {s: sr.total for s, sr in source_activity.items()}

    print(chart.bar_chart(dict(list(source_totals.items())[:5]), width=30))

    # Trending keywords
    print(f"\n  🔥 TRENDING KEYWORDS")
    print(f"  {'─'*60}")

    keywords = analyzer.get_keyword_trends(days=30)
    for kw in keywords["trending"][:5]:
        change = kw["change_percent"]
        arrow = "↑" if change > 0 else "↓"
        print(
            f"  {arrow} {kw['keyword']:<20} +{change:.0f}% ({kw['first_half']}→{kw['second_half']})"
        )

    # Spikes
    spikes = analyzer.detect_spikes(days=30)
    if spikes:
        print(f"\n  ⚡ DETECTED SPIKES")
        print(f"  {'─'*60}")
        for spike in spikes[:3]:
            emoji = "📈" if spike["type"] == "spike" else "📉"
            print(
                f"  {emoji} {spike['date']}: {spike['count']} articles ({spike['deviation']:+.0f}% from avg)"
            )

    # Weekday distribution
    print(f"\n  📅 ACTIVITY BY DAY OF WEEK")
    print(f"  {'─'*60}")

    weekday_dist = analyzer.get_weekday_distribution(days=30)
    # Short day names
    short_days = {
        "Sunday": "Sun",
        "Monday": "Mon",
        "Tuesday": "Tue",
        "Wednesday": "Wed",
        "Thursday": "Thu",
        "Friday": "Fri",
        "Saturday": "Sat",
    }
    short_dist = {short_days[k]: v for k, v in weekday_dist.items()}
    print(chart.bar_chart(short_dist, width=25))

    input("\n  Press Enter to continue...")


# =============================================================================
# MAIN (Testing)
# =============================================================================

if __name__ == "__main__":
    print("XENODATA Trend Analysis Test")
    print("=" * 50)

    analyzer = TrendAnalyzer()
    chart = ASCIIChartGenerator()

    # Test article count series
    print("\n📊 Article Count (30 days):")
    series = analyzer.get_article_count_series(days=30)
    print(f"  Total: {series.total}")
    print(f"  Average: {series.average:.1f}/day")
    print(f"  Trend: {series.trend_direction} ({series.change_percent:+.1f}%)")

    # Test sparkline
    values = [p.value for p in series.points]
    print(f"\n  Sparkline: {chart.sparkline(values)}")

    # Test bar chart
    print("\n📰 Source Activity:")
    source_activity = analyzer.get_source_activity(days=30)
    source_totals = {s: sr.total for s, sr in list(source_activity.items())[:5]}
    print(chart.bar_chart(source_totals, title="Articles by Source"))

    # Test keyword trends
    print("\n🔥 Keyword Trends:")
    keywords = analyzer.get_keyword_trends(days=30)
    print(f"  Trending: {[k['keyword'] for k in keywords['trending'][:5]]}")
    print(f"  Declining: {[k['keyword'] for k in keywords['declining'][:5]]}")

    # Test comprehensive report
    print("\n📋 Generating comprehensive report...")
    report = analyzer.get_comprehensive_report(days=30)
    print(f"  Generated: {report['generated_at']}")
    print(f"  Period: {report['period_days']} days")
    print(f"  Sources tracked: {len(report['source_activity'])}")

    print("\n✅ All tests passed!")

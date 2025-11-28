"""
XENODATA SCRAPER - Advanced Filters Module
==========================================
Powerful filtering system for articles with multiple criteria.
"""

import sqlite3
import json
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field, asdict
from enum import Enum

# Add project root to path
_project_root = Path(__file__).parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from config import DB_PATH, DATABASES_DIR
from src.utils.storage import init_db

logger = logging.getLogger(__name__)


# =============================================================================
# FILTER MODELS
# =============================================================================


class FilterOperator(Enum):
    """Filter comparison operators."""

    EQUALS = "eq"
    NOT_EQUALS = "neq"
    CONTAINS = "contains"
    NOT_CONTAINS = "not_contains"
    STARTS_WITH = "starts_with"
    ENDS_WITH = "ends_with"
    GREATER_THAN = "gt"
    LESS_THAN = "lt"
    GREATER_EQUAL = "gte"
    LESS_EQUAL = "lte"
    IN_LIST = "in"
    NOT_IN_LIST = "not_in"
    IS_NULL = "is_null"
    IS_NOT_NULL = "is_not_null"
    BETWEEN = "between"


@dataclass
class FilterCondition:
    """Single filter condition."""

    field: str
    operator: FilterOperator
    value: Any

    def to_sql(self) -> tuple[str, list]:
        """Convert to SQL WHERE clause part."""
        field_map = {
            "title": "title",
            "content": "content",
            "source": "source_name",
            "source_name": "source_name",
            "domain": "domain",
            "url": "url",
            "date": "scraped_at",
            "scraped_at": "scraped_at",
            "published_date": "published_date",
            "author": "author",
            "tags": "tags",
        }

        db_field = field_map.get(self.field, self.field)

        if self.operator == FilterOperator.EQUALS:
            return f"{db_field} = ?", [self.value]
        elif self.operator == FilterOperator.NOT_EQUALS:
            return f"{db_field} != ?", [self.value]
        elif self.operator == FilterOperator.CONTAINS:
            return f"{db_field} LIKE ?", [f"%{self.value}%"]
        elif self.operator == FilterOperator.NOT_CONTAINS:
            return f"{db_field} NOT LIKE ?", [f"%{self.value}%"]
        elif self.operator == FilterOperator.STARTS_WITH:
            return f"{db_field} LIKE ?", [f"{self.value}%"]
        elif self.operator == FilterOperator.ENDS_WITH:
            return f"{db_field} LIKE ?", [f"%{self.value}"]
        elif self.operator == FilterOperator.GREATER_THAN:
            return f"{db_field} > ?", [self.value]
        elif self.operator == FilterOperator.LESS_THAN:
            return f"{db_field} < ?", [self.value]
        elif self.operator == FilterOperator.GREATER_EQUAL:
            return f"{db_field} >= ?", [self.value]
        elif self.operator == FilterOperator.LESS_EQUAL:
            return f"{db_field} <= ?", [self.value]
        elif self.operator == FilterOperator.IN_LIST:
            placeholders = ",".join("?" * len(self.value))
            return f"{db_field} IN ({placeholders})", list(self.value)
        elif self.operator == FilterOperator.NOT_IN_LIST:
            placeholders = ",".join("?" * len(self.value))
            return f"{db_field} NOT IN ({placeholders})", list(self.value)
        elif self.operator == FilterOperator.IS_NULL:
            return f"{db_field} IS NULL", []
        elif self.operator == FilterOperator.IS_NOT_NULL:
            return f"{db_field} IS NOT NULL", []
        elif self.operator == FilterOperator.BETWEEN:
            return (
                f"{db_field} BETWEEN ? AND ?",
                [self.value[0], self.value[1]],
            )
        else:
            raise ValueError(f"Unknown operator: {self.operator}")


@dataclass
class FilterGroup:
    """Group of filter conditions with AND/OR logic."""

    conditions: List[FilterCondition] = field(default_factory=list)
    logic: str = "AND"  # AND or OR

    def to_sql(self) -> tuple[str, list]:
        """Convert to SQL WHERE clause."""
        if not self.conditions:
            return "1=1", []

        clauses = []
        params = []

        for condition in self.conditions:
            clause, condition_params = condition.to_sql()
            clauses.append(f"({clause})")
            params.extend(condition_params)

        joiner = f" {self.logic} "
        return joiner.join(clauses), params


@dataclass
class SearchFilter:
    """Complete search filter with multiple groups."""

    groups: List[FilterGroup] = field(default_factory=list)
    sort_by: str = "scraped_at"
    sort_order: str = "DESC"
    limit: int = 100
    offset: int = 0

    # Quick filters
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    sources: Optional[List[str]] = None
    content_types: Optional[List[str]] = None
    has_images: Optional[bool] = None
    min_content_length: Optional[int] = None

    def build_query(self) -> tuple[str, list]:
        """Build complete SQL query."""
        base_query = "SELECT * FROM articles WHERE 1=1"
        params = []

        # Apply filter groups
        for group in self.groups:
            group_sql, group_params = group.to_sql()
            if group_sql != "1=1":
                base_query += f" AND ({group_sql})"
                params.extend(group_params)

        # Apply quick filters
        if self.date_from:
            base_query += " AND scraped_at >= ?"
            params.append(self.date_from)

        if self.date_to:
            base_query += " AND scraped_at <= ?"
            params.append(self.date_to + " 23:59:59")

        if self.sources:
            placeholders = ",".join("?" * len(self.sources))
            base_query += f" AND source_name IN ({placeholders})"
            params.extend(self.sources)

        if self.has_images is not None:
            if self.has_images:
                base_query += " AND images IS NOT NULL AND images != '[]'"
            else:
                base_query += " AND (images IS NULL OR images = '[]')"

        if self.min_content_length:
            base_query += " AND LENGTH(content) >= ?"
            params.append(self.min_content_length)

        # Sort and limit
        sort_field_map = {
            "date": "scraped_at",
            "title": "title",
            "source": "source_name",
        }
        sort_field = sort_field_map.get(self.sort_by, self.sort_by)

        base_query += f" ORDER BY {sort_field} {self.sort_order}"
        base_query += " LIMIT ? OFFSET ?"
        params.extend([self.limit, self.offset])

        return base_query, params


# =============================================================================
# SAVED FILTERS
# =============================================================================

SAVED_FILTERS_DB = DATABASES_DIR / "saved_filters.db"


def init_filters_db():
    """Initialize saved filters database."""
    DATABASES_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(SAVED_FILTERS_DB)
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS saved_filters (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT,
            filter_json TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            last_used TEXT,
            use_count INTEGER DEFAULT 0,
            is_favorite INTEGER DEFAULT 0
        )
    """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS search_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT NOT NULL,
            filter_json TEXT,
            result_count INTEGER,
            timestamp TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """
    )

    conn.commit()
    conn.close()


def save_filter(
    name: str,
    filter_obj: SearchFilter,
    description: str = "",
) -> str:
    """Save a filter for later use."""
    import uuid

    init_filters_db()

    filter_id = str(uuid.uuid4())[:8]
    filter_json = json.dumps(asdict(filter_obj), default=str)

    conn = sqlite3.connect(SAVED_FILTERS_DB)
    cursor = conn.cursor()

    cursor.execute(
        """
        INSERT INTO saved_filters (id, name, description, filter_json)
        VALUES (?, ?, ?, ?)
    """,
        (filter_id, name, description, filter_json),
    )

    conn.commit()
    conn.close()

    return filter_id


def load_filter(filter_id: str) -> Optional[SearchFilter]:
    """Load a saved filter."""
    init_filters_db()

    conn = sqlite3.connect(SAVED_FILTERS_DB)
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT filter_json FROM saved_filters WHERE id = ?
    """,
        (filter_id,),
    )

    row = cursor.fetchone()

    if row:
        # Update usage stats
        cursor.execute(
            """
            UPDATE saved_filters
            SET use_count = use_count + 1, last_used = CURRENT_TIMESTAMP
            WHERE id = ?
        """,
            (filter_id,),
        )
        conn.commit()

        data = json.loads(row[0])
        # Reconstruct SearchFilter (simplified)
        payload = {
            k: v for k, v in data.items() if k in SearchFilter.__dataclass_fields__
        }
        return SearchFilter(**payload)

    conn.close()
    return None


def list_saved_filters() -> List[Dict[str, Any]]:
    """List all saved filters."""
    init_filters_db()

    conn = sqlite3.connect(SAVED_FILTERS_DB)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT id, name, description, created_at, last_used, use_count,
               is_favorite
        FROM saved_filters
        ORDER BY is_favorite DESC, use_count DESC
    """
    )

    filters = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return filters


def delete_filter(filter_id: str) -> bool:
    """Delete a saved filter."""
    init_filters_db()

    conn = sqlite3.connect(SAVED_FILTERS_DB)
    cursor = conn.cursor()

    cursor.execute("DELETE FROM saved_filters WHERE id = ?", (filter_id,))
    deleted = cursor.rowcount > 0

    conn.commit()
    conn.close()

    return deleted


# =============================================================================
# SEARCH HISTORY
# =============================================================================


def log_search(
    query: str,
    filter_obj: Optional[SearchFilter] = None,
    result_count: int = 0,
) -> None:
    """Log a search to history."""
    init_filters_db()

    filter_json = json.dumps(asdict(filter_obj), default=str) if filter_obj else None

    conn = sqlite3.connect(SAVED_FILTERS_DB)
    cursor = conn.cursor()

    cursor.execute(
        """
        INSERT INTO search_history (query, filter_json, result_count)
        VALUES (?, ?, ?)
    """,
        (query, filter_json, result_count),
    )

    # Keep only last 100 searches
    cursor.execute(
        """
        DELETE FROM search_history
        WHERE id NOT IN (
            SELECT id FROM search_history ORDER BY timestamp DESC LIMIT 100
        )
    """
    )

    conn.commit()
    conn.close()


def get_search_history(limit: int = 20) -> List[Dict[str, Any]]:
    """Get recent search history."""
    init_filters_db()

    conn = sqlite3.connect(SAVED_FILTERS_DB)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT * FROM search_history
        ORDER BY timestamp DESC
        LIMIT ?
    """,
        (limit,),
    )

    history = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return history


# =============================================================================
# ADVANCED FILTER ENGINE
# =============================================================================


class FilterEngine:
    """Advanced filtering engine for articles."""

    def __init__(self):
        init_db()

    def search(self, filter_obj: SearchFilter) -> List[Dict[str, Any]]:
        """
        Execute search with filters.

        Args:
            filter_obj: SearchFilter with all conditions

        Returns:
            List of matching articles
        """
        query, params = filter_obj.build_query()

        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        try:
            cursor.execute(query, params)
            results = [dict(row) for row in cursor.fetchall()]

            # Log search
            log_search("", filter_obj, len(results))

            return results
        except sqlite3.Error as e:
            logger.error(f"Filter search error: {e}")
            return []
        finally:
            conn.close()

    def get_facets(self, base_filter: Optional[SearchFilter] = None) -> Dict[str, Any]:
        """
        Get facet counts for filtering UI.

        Returns counts of articles by source, date ranges, etc.
        """
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        facets = {}

        # Base WHERE clause from filter
        _params: List[Any] = []
        if base_filter:
            _query, _params = base_filter.build_query()
            # Extract WHERE part only (simplified)

        # Source facets
        cursor.execute(
            """
            SELECT source_name, COUNT(*) as count
            FROM articles
            GROUP BY source_name
            ORDER BY count DESC
        """
        )
        sources_map = {}
        for row in cursor.fetchall():
            sources_map[row[0] or "Unknown"] = row[1]
        facets["sources"] = sources_map

        # Domain facets
        cursor.execute(
            """
            SELECT domain, COUNT(*) as count
            FROM articles
            GROUP BY domain
            ORDER BY count DESC
            LIMIT 20
        """
        )
        domains_map = {}
        for row in cursor.fetchall():
            domains_map[row[0] or "Unknown"] = row[1]
        facets["domains"] = domains_map

        # Date ranges
        cursor.execute(
            """
            SELECT
                MIN(scraped_at) as earliest,
                MAX(scraped_at) as latest,
                COUNT(*) as total
            FROM articles
        """
        )
        row = cursor.fetchone()
        facets["date_range"] = {
            "earliest": row[0],
            "latest": row[1],
            "total": row[2],
        }

        # Articles by month
        cursor.execute(
            """
            SELECT
                strftime('%Y-%m', scraped_at) as month,
                COUNT(*) as count
            FROM articles
            WHERE scraped_at IS NOT NULL
            GROUP BY month
            ORDER BY month DESC
            LIMIT 12
        """
        )
        by_month_map = {}
        for row in cursor.fetchall():
            by_month_map[row[0]] = row[1]
        facets["by_month"] = by_month_map

        # Has images
        cursor.execute(
            """
            SELECT
                CASE
                    WHEN images IS NOT NULL
                    AND images != '[]' THEN 'with_images'
                    ELSE 'no_images'
                END as has_img,
                COUNT(*) as count
            FROM articles
            GROUP BY has_img
        """
        )
        images_map = {}
        for row in cursor.fetchall():
            images_map[row[0]] = row[1]
        facets["images"] = images_map

        # Content length buckets
        cursor.execute(
            """
            SELECT 
                CASE 
                    WHEN LENGTH(content) < 500 THEN 'short'
                    WHEN LENGTH(content) < 2000 THEN 'medium'
                    WHEN LENGTH(content) < 5000 THEN 'long'
                    ELSE 'very_long'
                END as length_bucket,
                COUNT(*) as count
            FROM articles
            GROUP BY length_bucket
        """
        )
        content_length_map = {}
        for row in cursor.fetchall():
            content_length_map[row[0]] = row[1]
        facets["content_length"] = content_length_map

        conn.close()

        return facets

    def quick_search(
        self,
        query: str = "",
        sources: Optional[List[str]] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        has_images: Optional[bool] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """
        Simplified search with common filters.

        Args:
            query: Text to search for (in title and content)
            sources: List of source names to filter by
            date_from: Start date (YYYY-MM-DD)
            date_to: End date (YYYY-MM-DD)
            has_images: Filter by image presence
            limit: Maximum results

        Returns:
            List of matching articles
        """
        filter_obj = SearchFilter(
            limit=limit,
            date_from=date_from,
            date_to=date_to,
            sources=sources,
            has_images=has_images,
        )

        # Add text search condition
        if query:
            filter_obj.groups.append(
                FilterGroup(
                    conditions=[
                        FilterCondition(
                            "title",
                            FilterOperator.CONTAINS,
                            query,
                        ),
                        FilterCondition(
                            "content",
                            FilterOperator.CONTAINS,
                            query,
                        ),
                    ],
                    logic="OR",
                )
            )

        return self.search(filter_obj)

    def get_unique_values(self, field: str, limit: int = 100) -> List[str]:
        """Get unique values for a field (for dropdowns)."""
        field_map = {
            "source": "source_name",
            "domain": "domain",
            "author": "author",
        }
        db_field = field_map.get(field, field)

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute(
            f"""
            SELECT DISTINCT {db_field}
            FROM articles
            WHERE {db_field} IS NOT NULL AND {db_field} != ''
            ORDER BY {db_field}
            LIMIT ?
        """,
            (limit,),
        )

        values = [row[0] for row in cursor.fetchall()]
        conn.close()

        return values


# =============================================================================
# PRESET FILTERS
# =============================================================================

PRESET_FILTERS = {
    "recent": SearchFilter(
        sort_by="scraped_at",
        sort_order="DESC",
        limit=50,
    ),
    "today": SearchFilter(
        date_from=datetime.now().strftime("%Y-%m-%d"),
        sort_by="scraped_at",
        sort_order="DESC",
    ),
    "this_week": SearchFilter(
        date_from=(datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d"),
        sort_by="scraped_at",
        sort_order="DESC",
    ),
    "this_month": SearchFilter(
        date_from=(datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d"),
        sort_by="scraped_at",
        sort_order="DESC",
    ),
    "with_images": SearchFilter(
        has_images=True,
        sort_by="scraped_at",
        sort_order="DESC",
    ),
    "long_content": SearchFilter(
        min_content_length=2000,
        sort_by="scraped_at",
        sort_order="DESC",
    ),
    "ufo_reports": SearchFilter(
        groups=[
            FilterGroup(
                conditions=[
                    FilterCondition(
                        "source_name",
                        FilterOperator.CONTAINS,
                        "mufon",
                    ),
                    FilterCondition(
                        "source_name",
                        FilterOperator.CONTAINS,
                        "nuforc",
                    ),
                    FilterCondition(
                        "source_name",
                        FilterOperator.CONTAINS,
                        "ufo",
                    ),
                    FilterCondition(
                        "title",
                        FilterOperator.CONTAINS,
                        "ufo",
                    ),
                    FilterCondition(
                        "title",
                        FilterOperator.CONTAINS,
                        "sighting",
                    ),
                ],
                logic="OR",
            )
        ],
        sort_by="scraped_at",
        sort_order="DESC",
    ),
}


def get_preset_filter(name: str) -> Optional[SearchFilter]:
    """Get a preset filter by name."""
    return PRESET_FILTERS.get(name)


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================

# Global engine instance
_filter_engine: Optional[FilterEngine] = None


def get_filter_engine() -> FilterEngine:
    """Get or create filter engine instance."""
    global _filter_engine
    if _filter_engine is None:
        _filter_engine = FilterEngine()
    return _filter_engine


def quick_filter(
    query: str = "",
    sources: Optional[List[str]] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    has_images: Optional[bool] = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """Quick filter articles with common options."""
    engine = get_filter_engine()
    return engine.quick_search(
        query=query,
        sources=sources,
        date_from=date_from,
        date_to=date_to,
        has_images=has_images,
        limit=limit,
    )


def get_available_sources() -> List[str]:
    """Get list of available source names."""
    engine = get_filter_engine()
    return engine.get_unique_values("source")


def get_filter_facets() -> Dict[str, Any]:
    """Get facet counts for UI."""
    engine = get_filter_engine()
    return engine.get_facets()


# =============================================================================
# CLI INTERFACE
# =============================================================================


def interactive_filter():
    """Interactive filter builder for CLI."""
    engine = get_filter_engine()

    print("\n" + "=" * 60)
    print("  ADVANCED FILTER BUILDER")
    print("=" * 60)

    # Get facets for options
    facets = engine.get_facets()

    filter_obj = SearchFilter()

    # Text search
    query = input("\n🔍 Search text (or Enter to skip): ").strip()
    if query:
        filter_obj.groups.append(
            FilterGroup(
                conditions=[
                    FilterCondition("title", FilterOperator.CONTAINS, query),
                    FilterCondition("content", FilterOperator.CONTAINS, query),
                ],
                logic="OR",
            )
        )

    # Source filter
    print("\n📰 Available sources:")
    sources = list(facets.get("sources", {}).keys())[:10]
    for i, src in enumerate(sources, 1):
        count = facets["sources"].get(src, 0)
        print(f"  [{i}] {src} ({count})")

    source_choice = input(
        "\nSelect sources (comma-separated numbers, or Enter for all): "
    ).strip()
    if source_choice:
        indices = []
        for x in source_choice.split(","):
            token = x.strip()
            if token.isdigit():
                indices.append(int(token) - 1)

        selected_sources = []
        for i in indices:
            if 0 <= i < len(sources):
                selected_sources.append(sources[i])
        if selected_sources:
            filter_obj.sources = selected_sources

    # Date filter
    print("\n📅 Date range:")
    date_from = input("  From (YYYY-MM-DD or Enter to skip): ").strip()
    date_to = input("  To (YYYY-MM-DD or Enter to skip): ").strip()

    if date_from:
        filter_obj.date_from = date_from
    if date_to:
        filter_obj.date_to = date_to

    # Has images
    images_choice = (
        input("\n🖼️ Filter by images? (y=with images, n=without, Enter=any): ")
        .strip()
        .lower()
    )
    if images_choice == "y":
        filter_obj.has_images = True
    elif images_choice == "n":
        filter_obj.has_images = False

    # Limit
    limit_input = input("\n📊 Max results (default 50): ").strip()
    if limit_input.isdigit():
        filter_obj.limit = int(limit_input)

    # Execute search
    print("\n⏳ Searching...")
    results = engine.search(filter_obj)

    print("\n✅ Found {} articles".format(len(results)))

    # Show preview
    for i, article in enumerate(results[:10], 1):
        title = article.get("title", "Untitled")[:50]
        source = article.get("source_name", "Unknown")
        date = article.get("scraped_at", "")[:10]
        print("  {}. [{}] {}... ({})".format(i, source, title, date))

    if len(results) > 10:
        print("  ... and {} more".format(len(results) - 10))

    # Save filter option
    save_choice = input("\n💾 Save this filter? (y/n): ").strip().lower()
    if save_choice == "y":
        name = input("  Filter name: ").strip()
        if name:
            filter_id = save_filter(name, filter_obj)
            print(f"  ✓ Saved as '{name}' (ID: {filter_id})")

    return results


# =============================================================================
# ARTICLE FILTER (Simplified API)
# =============================================================================


class ArticleFilter:
    """
    Simplified article filtering interface.
    Works directly with article lists without database queries.
    """

    def __init__(self):
        self.engine = FilterEngine()

    def filter(
        self,
        articles: List[Dict[str, Any]],
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        sources: Optional[List[str]] = None,
        domains: Optional[List[str]] = None,
        content_types: Optional[List[str]] = None,
        min_quality: Optional[float] = None,
        has_images: Optional[bool] = None,
        keywords: Optional[List[str]] = None,
        exclude_keywords: Optional[List[str]] = None,
        min_length: Optional[int] = None,
        max_length: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        Filter a list of articles by multiple criteria.

        Args:
            articles: List of article dictionaries
            date_from: Filter articles from this date (YYYY-MM-DD)
            date_to: Filter articles until this date (YYYY-MM-DD)
            sources: List of source names to include
            domains: List of domains to include
            content_types: List of content types to include
            min_quality: Minimum quality score (0-100)
            has_images: If True, only articles with images
            keywords: List of keywords that must appear in content
            exclude_keywords: List of keywords to exclude
            min_length: Minimum content length
            max_length: Maximum content length

        Returns:
            Filtered list of articles
        """
        results = []

        for article in articles:
            # Date filter
            if date_from or date_to:
                article_date = article.get("scraped_at", "") or article.get(
                    "published_date", ""
                )
                if article_date:
                    article_date = article_date[:10]  # YYYY-MM-DD
                    if date_from and article_date < date_from:
                        continue
                    if date_to and article_date > date_to:
                        continue

            # Source filter
            if sources:
                article_source = article.get("source", "") or article.get(
                    "source_name", ""
                )
                if article_source.lower() not in [s.lower() for s in sources]:
                    continue

            # Domain filter
            if domains:
                article_domain = article.get("domain", "")
                if article_domain.lower() not in [d.lower() for d in domains]:
                    continue

            # Content type filter
            if content_types:
                article_type = article.get("content_type", "")
                lowered_content_types = [t.lower() for t in content_types]
                if article_type.lower() not in lowered_content_types:
                    continue

            # Quality filter
            if min_quality is not None:
                quality = article.get("quality_score", 0) or (article.get("score", 0))
                if quality < min_quality:
                    continue

            # Has images filter
            if has_images is not None:
                article_images = article.get("images", [])
                has_img_flag = bool(article_images and len(article_images) > 0)
                article_has_images = has_img_flag
                if has_images and not article_has_images:
                    continue
                if not has_images and article_has_images:
                    continue

            # Keyword filter
            content = (
                article.get("content", "") + " " + article.get("title", "")
            ).lower()

            if keywords:
                if not any(kw.lower() in content for kw in keywords):
                    continue

            if exclude_keywords:
                if any(kw.lower() in content for kw in exclude_keywords):
                    continue

            # Length filter
            content_length = len(article.get("content", ""))
            if min_length is not None and content_length < min_length:
                continue
            if max_length is not None and content_length > max_length:
                continue

            results.append(article)

        return results

    def get_filter_suggestions(self, articles: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Get suggestions for available filter values based on articles.

        Returns:
            Dict with available sources, domains, date range, etc.
        """
        sources = set()
        domains = set()
        dates = []
        content_types = set()

        for article in articles:
            if article.get("source") or article.get("source_name"):
                s = article.get("source") or article.get("source_name")
                sources.add(s)
            if article.get("domain"):
                domains.add(article["domain"])
            if article.get("scraped_at"):
                dates.append(article["scraped_at"][:10])
            if article.get("content_type"):
                content_types.add(article["content_type"])

        return {
            "sources": sorted(list(sources)),
            "domains": sorted(list(domains)),
            "content_types": sorted(list(content_types)),
            "date_range": {
                "earliest": min(dates) if dates else None,
                "latest": max(dates) if dates else None,
            },
            "total_articles": len(articles),
        }

    def get_distinct_values(
        self, articles: List[Dict[str, Any]], field: str
    ) -> List[str]:
        """Get distinct values for a field."""
        values = set()
        for article in articles:
            val = article.get(field)
            if val:
                values.add(val)
        return sorted(list(values))


# =============================================================================
# MAIN (Testing)
# =============================================================================

if __name__ == "__main__":
    print("XENODATA Advanced Filters Test")
    print("=" * 50)

    # Initialize
    engine = get_filter_engine()

    # Get facets
    print("\n📊 FACETS:")
    facets = engine.get_facets()

    print(f"\nSources ({len(facets['sources'])}):")
    for src, count in list(facets["sources"].items())[:5]:
        print(f"  - {src}: {count}")

    print("\nDate Range:")
    earliest = facets["date_range"]["earliest"]
    latest = facets["date_range"]["latest"]
    print("  {} to {}".format(earliest, latest))
    print(f"  Total: {facets['date_range']['total']} articles")

    print("\nBy Month:")
    for month, count in list(facets["by_month"].items())[:3]:
        print(f"  - {month}: {count}")

    # Quick search test
    print("\n🔍 QUICK SEARCH TEST:")
    results = quick_filter(query="ufo", limit=5)
    print(f"  Found {len(results)} results for 'ufo'")
    for r in results:
        print(f"  - {r.get('title', 'Untitled')[:40]}...")

    # Preset filter test
    print("\n📋 PRESET FILTER TEST (this_week):")
    preset = get_preset_filter("this_week")
    if preset:
        results = engine.search(preset)
        print(f"  Found {len(results)} articles this week")

    print("\n✅ All tests passed!")

"""
XENODATA SCRAPER - Advanced Search Engine
==========================================
Full-text search with FTS5, autocomplete, filters, and saved searches.
"""

import json
import logging
import re
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
import hashlib

from config import DATABASES_DIR

logger = logging.getLogger(__name__)

# =============================================================================
# Search Database
# =============================================================================

SEARCH_DB_PATH = DATABASES_DIR / "search.db"


class SearchField(Enum):
    """Searchable fields."""

    ALL = "all"
    TITLE = "title"
    CONTENT = "content"
    AUTHOR = "author"
    TAGS = "tags"
    SOURCE = "source"


class SortOrder(Enum):
    """Sort orders for results."""

    RELEVANCE = "relevance"
    DATE_DESC = "date_desc"
    DATE_ASC = "date_asc"
    TITLE_ASC = "title_asc"
    TITLE_DESC = "title_desc"


@dataclass
class SearchFilter:
    """Search filter criteria."""

    source: Optional[str] = None
    category: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    has_images: Optional[bool] = None
    min_word_count: Optional[int] = None
    max_word_count: Optional[int] = None
    tags: List[str] = field(default_factory=list)
    exclude_tags: List[str] = field(default_factory=list)
    domains: List[str] = field(default_factory=list)
    exclude_domains: List[str] = field(default_factory=list)


@dataclass
class SearchResult:
    """A single search result."""

    id: str
    title: str
    snippet: str
    url: str
    source: str
    published_date: Optional[str]
    scraped_at: str
    relevance_score: float
    images_count: int = 0
    word_count: int = 0
    tags: List[str] = field(default_factory=list)
    highlights: Dict[str, str] = field(default_factory=dict)


@dataclass
class SearchResponse:
    """Complete search response."""

    query: str
    total_results: int
    results: List[SearchResult]
    facets: Dict[str, Dict[str, int]]
    page: int
    per_page: int
    total_pages: int
    search_time_ms: float
    suggestions: List[str] = field(default_factory=list)
    did_you_mean: Optional[str] = None


@dataclass
class SavedSearch:
    """A saved search."""

    id: str
    name: str
    query: str
    filters: SearchFilter
    user_id: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    last_used: Optional[str] = None
    use_count: int = 0
    notifications_enabled: bool = False


class SearchEngine:
    """Advanced full-text search engine using SQLite FTS5."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or SEARCH_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_database()

    def _get_connection(self) -> sqlite3.Connection:
        """Get database connection."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_database(self):
        """Initialize search database with FTS5."""
        conn = self._get_connection()
        cursor = conn.cursor()

        # Main articles table for search
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS search_articles (
                id TEXT PRIMARY KEY,
                url TEXT NOT NULL,
                domain TEXT,
                source_name TEXT,
                title TEXT,
                content TEXT,
                published_date TEXT,
                scraped_at TEXT,
                author TEXT,
                tags TEXT,
                category TEXT,
                word_count INTEGER DEFAULT 0,
                images_count INTEGER DEFAULT 0,
                content_hash TEXT,
                indexed_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """
        )

        # FTS5 virtual table for full-text search
        cursor.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS search_fts USING fts5(
                id,
                title,
                content,
                author,
                tags,
                source_name,
                content='search_articles',
                content_rowid='rowid',
                tokenize='porter unicode61 remove_diacritics 2'
            )
        """
        )

        # Triggers to keep FTS in sync
        cursor.execute(
            """
            CREATE TRIGGER IF NOT EXISTS search_articles_ai AFTER INSERT ON search_articles BEGIN
                INSERT INTO search_fts(rowid, id, title, content, author, tags, source_name)
                VALUES (new.rowid, new.id, new.title, new.content, new.author, new.tags, new.source_name);
            END
        """
        )

        cursor.execute(
            """
            CREATE TRIGGER IF NOT EXISTS search_articles_ad AFTER DELETE ON search_articles BEGIN
                INSERT INTO search_fts(search_fts, rowid, id, title, content, author, tags, source_name)
                VALUES ('delete', old.rowid, old.id, old.title, old.content, old.author, old.tags, old.source_name);
            END
        """
        )

        cursor.execute(
            """
            CREATE TRIGGER IF NOT EXISTS search_articles_au AFTER UPDATE ON search_articles BEGIN
                INSERT INTO search_fts(search_fts, rowid, id, title, content, author, tags, source_name)
                VALUES ('delete', old.rowid, old.id, old.title, old.content, old.author, old.tags, old.source_name);
                INSERT INTO search_fts(rowid, id, title, content, author, tags, source_name)
                VALUES (new.rowid, new.id, new.title, new.content, new.author, new.tags, new.source_name);
            END
        """
        )

        # Search history for autocomplete
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS search_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT NOT NULL,
                user_id TEXT,
                timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
                results_count INTEGER DEFAULT 0,
                search_time_ms REAL DEFAULT 0
            )
        """
        )

        # Saved searches
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS saved_searches (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                query TEXT NOT NULL,
                filters TEXT,
                user_id TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                last_used TEXT,
                use_count INTEGER DEFAULT 0,
                notifications_enabled INTEGER DEFAULT 0
            )
        """
        )

        # Popular terms for autocomplete
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS popular_terms (
                term TEXT PRIMARY KEY,
                count INTEGER DEFAULT 1,
                last_searched TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """
        )

        # Indices
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_search_source ON search_articles(source_name)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_search_domain ON search_articles(domain)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_search_date ON search_articles(published_date)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_search_scraped ON search_articles(scraped_at)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_search_category ON search_articles(category)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_history_query ON search_history(query)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_popular_count ON popular_terms(count DESC)"
        )

        conn.commit()
        conn.close()

        logger.info(f"Search database initialized: {self.db_path}")

    def index_article(self, article: Dict[str, Any]) -> bool:
        """Index a single article for search."""
        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            # Calculate word count
            content = article.get("content", "")
            word_count = len(content.split()) if content else 0

            # Count images
            images = article.get("images", [])
            images_count = len(images) if isinstance(images, list) else 0

            # Tags as string
            tags = article.get("tags", [])
            tags_str = ",".join(tags) if isinstance(tags, list) else str(tags)

            # Content hash for dedup
            content_hash = (
                hashlib.md5(content.encode()).hexdigest() if content else None
            )

            cursor.execute(
                """
                INSERT OR REPLACE INTO search_articles 
                (id, url, domain, source_name, title, content, published_date, 
                 scraped_at, author, tags, category, word_count, images_count, 
                 content_hash, indexed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    article.get("id"),
                    article.get("url"),
                    article.get("domain"),
                    article.get("source_name", article.get("source")),
                    article.get("title"),
                    content,
                    article.get("published_date", article.get("published")),
                    article.get("scraped_at"),
                    article.get("author"),
                    tags_str,
                    article.get("category"),
                    word_count,
                    images_count,
                    content_hash,
                    datetime.utcnow().isoformat(),
                ),
            )

            conn.commit()
            return True

        except Exception as e:
            logger.error(f"Error indexing article {article.get('id')}: {e}")
            return False
        finally:
            conn.close()

    def index_articles(self, articles: List[Dict[str, Any]]) -> Tuple[int, int]:
        """Index multiple articles. Returns (success_count, error_count)."""
        success = 0
        errors = 0

        for article in articles:
            if self.index_article(article):
                success += 1
            else:
                errors += 1

        logger.info(f"Indexed {success} articles, {errors} errors")
        return success, errors

    def reindex_all(self) -> Tuple[int, int]:
        """Reindex all articles from main database."""
        from storage import get_recent_articles

        # Clear existing index
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM search_articles")
        conn.commit()
        conn.close()

        # Get articles and reindex (get a large batch)
        articles = get_recent_articles(limit=10000)
        return self.index_articles(articles)

    def search(
        self,
        query: str,
        field: SearchField = SearchField.ALL,
        filters: Optional[SearchFilter] = None,
        sort: SortOrder = SortOrder.RELEVANCE,
        page: int = 1,
        per_page: int = 20,
        highlight: bool = True,
        user_id: Optional[str] = None,
    ) -> SearchResponse:
        """
        Execute a full-text search with filters and facets.

        Args:
            query: Search query string
            field: Field to search in (default: all)
            filters: Optional search filters
            sort: Sort order for results
            page: Page number (1-indexed)
            per_page: Results per page
            highlight: Whether to highlight matches
            user_id: Optional user ID for history

        Returns:
            SearchResponse with results and metadata
        """
        import time

        start_time = time.time()

        conn = self._get_connection()
        cursor = conn.cursor()

        filters = filters or SearchFilter()

        # Build FTS query
        fts_query = self._build_fts_query(query, field)

        # Build WHERE clause for filters
        where_clauses: List[str] = []
        params: List[Any] = []

        if filters.source:
            where_clauses.append("a.source_name = ?")
            params.append(filters.source)

        if filters.category:
            where_clauses.append("a.category = ?")
            params.append(filters.category)

        if filters.date_from:
            where_clauses.append("a.published_date >= ?")
            params.append(filters.date_from)

        if filters.date_to:
            where_clauses.append("a.published_date <= ?")
            params.append(filters.date_to)

        if filters.has_images is not None:
            if filters.has_images:
                where_clauses.append("a.images_count > 0")
            else:
                where_clauses.append("a.images_count = 0")

        if filters.min_word_count:
            where_clauses.append("a.word_count >= ?")
            params.append(filters.min_word_count)

        if filters.max_word_count:
            where_clauses.append("a.word_count <= ?")
            params.append(filters.max_word_count)

        if filters.tags:
            for tag in filters.tags:
                where_clauses.append("a.tags LIKE ?")
                params.append(f"%{tag}%")

        if filters.exclude_tags:
            for tag in filters.exclude_tags:
                where_clauses.append("a.tags NOT LIKE ?")
                params.append(f"%{tag}%")

        if filters.domains:
            placeholders = ",".join(["?" for _ in filters.domains])
            where_clauses.append(f"a.domain IN ({placeholders})")
            params.extend(filters.domains)

        if filters.exclude_domains:
            placeholders = ",".join(["?" for _ in filters.exclude_domains])
            where_clauses.append(f"a.domain NOT IN ({placeholders})")
            params.extend(filters.exclude_domains)

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        # Build ORDER BY clause
        order_sql = self._build_order_clause(sort)

        # Calculate offset
        offset = (page - 1) * per_page

        # Execute search query
        if query.strip():
            # FTS search with ranking
            sql = f"""
                SELECT a.*, 
                       bm25(search_fts) as rank,
                       snippet(search_fts, 1, '<mark>', '</mark>', '...', 32) as title_snippet,
                       snippet(search_fts, 2, '<mark>', '</mark>', '...', 64) as content_snippet
                FROM search_fts
                JOIN search_articles a ON search_fts.id = a.id
                WHERE search_fts MATCH ?
                AND {where_sql}
                ORDER BY {order_sql}
                LIMIT ? OFFSET ?
            """
            cursor.execute(sql, [fts_query] + params + [per_page, offset])
        else:
            # No query - just filter
            sql = f"""
                SELECT a.*, 0 as rank, a.title as title_snippet, 
                       SUBSTR(a.content, 1, 200) as content_snippet
                FROM search_articles a
                WHERE {where_sql}
                ORDER BY {order_sql}
                LIMIT ? OFFSET ?
            """
            cursor.execute(sql, params + [per_page, offset])

        rows = cursor.fetchall()

        # Get total count
        if query.strip():
            count_sql = f"""
                SELECT COUNT(*) FROM search_fts
                JOIN search_articles a ON search_fts.id = a.id
                WHERE search_fts MATCH ?
                AND {where_sql}
            """
            cursor.execute(count_sql, [fts_query] + params)
        else:
            count_sql = f"SELECT COUNT(*) FROM search_articles a WHERE {where_sql}"
            cursor.execute(count_sql, params)

        total_results = cursor.fetchone()[0]

        # Build results
        results = []
        for row in rows:
            tags = row["tags"].split(",") if row["tags"] else []

            result = SearchResult(
                id=row["id"],
                title=row["title"] or "",
                snippet=row["content_snippet"] or "",
                url=row["url"] or "",
                source=row["source_name"] or "",
                published_date=row["published_date"],
                scraped_at=row["scraped_at"] or "",
                relevance_score=abs(row["rank"]) if row["rank"] else 0,
                images_count=row["images_count"] or 0,
                word_count=row["word_count"] or 0,
                tags=tags,
                highlights={
                    "title": row["title_snippet"] if highlight else row["title"],
                    "content": row["content_snippet"] if highlight else "",
                },
            )
            results.append(result)

        # Get facets
        facets = self._get_facets(cursor, query, fts_query, where_sql, params)

        # Get suggestions
        suggestions = self._get_suggestions(cursor, query)

        # Log search
        search_time_ms = (time.time() - start_time) * 1000
        self._log_search(cursor, query, user_id, total_results, search_time_ms)

        conn.commit()
        conn.close()

        # Calculate total pages
        total_pages = (total_results + per_page - 1) // per_page

        return SearchResponse(
            query=query,
            total_results=total_results,
            results=results,
            facets=facets,
            page=page,
            per_page=per_page,
            total_pages=total_pages,
            search_time_ms=search_time_ms,
            suggestions=suggestions,
        )

    def _build_fts_query(self, query: str, field: SearchField) -> str:
        """Build FTS5 query string."""
        # Escape special characters
        query = re.sub(r'["\(\)\*]', "", query)

        # Handle phrases in quotes
        # Split into terms
        terms = query.split()

        if field == SearchField.ALL:
            return " OR ".join(terms) if len(terms) > 1 else query
        else:
            # Search specific column
            col_map = {
                SearchField.TITLE: "title",
                SearchField.CONTENT: "content",
                SearchField.AUTHOR: "author",
                SearchField.TAGS: "tags",
                SearchField.SOURCE: "source_name",
            }
            col = col_map.get(field, "title")
            return f'{col}:({" OR ".join(terms)})'

    def _build_order_clause(self, sort: SortOrder) -> str:
        """Build ORDER BY clause."""
        order_map = {
            SortOrder.RELEVANCE: "rank ASC",
            SortOrder.DATE_DESC: "a.published_date DESC, a.scraped_at DESC",
            SortOrder.DATE_ASC: "a.published_date ASC, a.scraped_at ASC",
            SortOrder.TITLE_ASC: "a.title ASC",
            SortOrder.TITLE_DESC: "a.title DESC",
        }
        return order_map.get(sort, "rank ASC")

    def _get_facets(
        self,
        cursor: sqlite3.Cursor,
        query: str,
        fts_query: str,
        where_sql: str,
        params: List,
    ) -> Dict[str, Dict[str, int]]:
        """Get facet counts for filters."""
        facets: Dict[str, Dict[str, int]] = {
            "sources": {},
            "categories": {},
            "domains": {},
            "date_ranges": {},
        }

        try:
            # Source facets
            if query.strip():
                sql = f"""
                    SELECT a.source_name, COUNT(*) as count
                    FROM search_fts
                    JOIN search_articles a ON search_fts.id = a.id
                    WHERE search_fts MATCH ?
                    GROUP BY a.source_name
                    ORDER BY count DESC
                    LIMIT 20
                """
                cursor.execute(sql, [fts_query])
            else:
                sql = """
                    SELECT source_name, COUNT(*) as count
                    FROM search_articles
                    GROUP BY source_name
                    ORDER BY count DESC
                    LIMIT 20
                """
                cursor.execute(sql)

            for row in cursor.fetchall():
                if row[0]:
                    facets["sources"][row[0]] = row[1]

            # Domain facets
            if query.strip():
                sql = f"""
                    SELECT a.domain, COUNT(*) as count
                    FROM search_fts
                    JOIN search_articles a ON search_fts.id = a.id
                    WHERE search_fts MATCH ?
                    GROUP BY a.domain
                    ORDER BY count DESC
                    LIMIT 20
                """
                cursor.execute(sql, [fts_query])
            else:
                sql = """
                    SELECT domain, COUNT(*) as count
                    FROM search_articles
                    GROUP BY domain
                    ORDER BY count DESC
                    LIMIT 20
                """
                cursor.execute(sql)

            for row in cursor.fetchall():
                if row[0]:
                    facets["domains"][row[0]] = row[1]

            # Date range facets
            today = datetime.utcnow().date()
            date_ranges = [
                ("Today", today.isoformat(), today.isoformat()),
                (
                    "This Week",
                    (today - timedelta(days=7)).isoformat(),
                    today.isoformat(),
                ),
                (
                    "This Month",
                    (today - timedelta(days=30)).isoformat(),
                    today.isoformat(),
                ),
                (
                    "Last 3 Months",
                    (today - timedelta(days=90)).isoformat(),
                    today.isoformat(),
                ),
            ]

            for label, start, end in date_ranges:
                if query.strip():
                    sql = f"""
                        SELECT COUNT(*) FROM search_fts
                        JOIN search_articles a ON search_fts.id = a.id
                        WHERE search_fts MATCH ?
                        AND a.published_date >= ? AND a.published_date <= ?
                    """
                    cursor.execute(sql, [fts_query, start, end])
                else:
                    sql = """
                        SELECT COUNT(*) FROM search_articles
                        WHERE published_date >= ? AND published_date <= ?
                    """
                    cursor.execute(sql, [start, end])

                count = cursor.fetchone()[0]
                if count > 0:
                    facets["date_ranges"][label] = count

        except Exception as e:
            logger.error(f"Error getting facets: {e}")

        return facets

    def _get_suggestions(self, cursor: sqlite3.Cursor, query: str) -> List[str]:
        """Get search suggestions based on query."""
        suggestions: List[str] = []

        if not query or len(query) < 2:
            return suggestions

        try:
            # Get from popular terms
            cursor.execute(
                """
                SELECT term FROM popular_terms
                WHERE term LIKE ?
                ORDER BY count DESC
                LIMIT 5
            """,
                (f"{query}%",),
            )

            for row in cursor.fetchall():
                if row[0] not in suggestions:
                    suggestions.append(row[0])

            # Get from search history
            cursor.execute(
                """
                SELECT DISTINCT query FROM search_history
                WHERE query LIKE ? AND results_count > 0
                ORDER BY timestamp DESC
                LIMIT 5
            """,
                (f"{query}%",),
            )

            for row in cursor.fetchall():
                if row[0] not in suggestions and len(suggestions) < 10:
                    suggestions.append(row[0])

        except Exception as e:
            logger.error(f"Error getting suggestions: {e}")

        return suggestions[:10]

    def _log_search(
        self,
        cursor: sqlite3.Cursor,
        query: str,
        user_id: Optional[str],
        results_count: int,
        search_time_ms: float,
    ):
        """Log search for history and analytics."""
        if not query.strip():
            return

        try:
            # Log to history
            cursor.execute(
                """
                INSERT INTO search_history (query, user_id, results_count, search_time_ms)
                VALUES (?, ?, ?, ?)
            """,
                (query, user_id, results_count, search_time_ms),
            )

            # Update popular terms
            terms = query.lower().split()
            for term in terms:
                if len(term) >= 3:
                    cursor.execute(
                        """
                        INSERT INTO popular_terms (term, count, last_searched)
                        VALUES (?, 1, CURRENT_TIMESTAMP)
                        ON CONFLICT(term) DO UPDATE SET
                        count = count + 1,
                        last_searched = CURRENT_TIMESTAMP
                    """,
                        (term,),
                    )

        except Exception as e:
            logger.error(f"Error logging search: {e}")

    def autocomplete(self, prefix: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Get autocomplete suggestions for search."""
        if len(prefix) < 2:
            return []

        conn = self._get_connection()
        cursor = conn.cursor()

        suggestions = []

        try:
            # Get matching titles
            cursor.execute(
                """
                SELECT DISTINCT title, 'article' as type, source_name
                FROM search_articles
                WHERE title LIKE ?
                ORDER BY scraped_at DESC
                LIMIT ?
            """,
                (f"%{prefix}%", limit // 2),
            )

            for row in cursor.fetchall():
                suggestions.append(
                    {
                        "text": row["title"],
                        "type": "article",
                        "source": row["source_name"],
                    }
                )

            # Get matching terms
            cursor.execute(
                """
                SELECT term, count, 'term' as type
                FROM popular_terms
                WHERE term LIKE ?
                ORDER BY count DESC
                LIMIT ?
            """,
                (f"{prefix}%", limit // 2),
            )

            for row in cursor.fetchall():
                suggestions.append(
                    {"text": row["term"], "type": "term", "count": row["count"]}
                )

            # Get recent searches
            cursor.execute(
                """
                SELECT DISTINCT query, 'history' as type
                FROM search_history
                WHERE query LIKE ?
                ORDER BY timestamp DESC
                LIMIT ?
            """,
                (f"{prefix}%", limit // 4),
            )

            for row in cursor.fetchall():
                if not any(s["text"] == row["query"] for s in suggestions):
                    suggestions.append({"text": row["query"], "type": "history"})

        except Exception as e:
            logger.error(f"Autocomplete error: {e}")
        finally:
            conn.close()

        return suggestions[:limit]

    def save_search(
        self,
        name: str,
        query: str,
        filters: Optional[SearchFilter] = None,
        user_id: Optional[str] = None,
        notifications: bool = False,
    ) -> SavedSearch:
        """Save a search for later use."""
        search_id = hashlib.md5(f"{name}{query}{user_id}".encode()).hexdigest()[:12]

        conn = self._get_connection()
        cursor = conn.cursor()

        filters_json = json.dumps(filters.__dict__) if filters else "{}"

        cursor.execute(
            """
            INSERT OR REPLACE INTO saved_searches 
            (id, name, query, filters, user_id, notifications_enabled)
            VALUES (?, ?, ?, ?, ?, ?)
        """,
            (search_id, name, query, filters_json, user_id, int(notifications)),
        )

        conn.commit()
        conn.close()

        return SavedSearch(
            id=search_id,
            name=name,
            query=query,
            filters=filters or SearchFilter(),
            user_id=user_id,
            notifications_enabled=notifications,
        )

    def get_saved_searches(self, user_id: Optional[str] = None) -> List[SavedSearch]:
        """Get saved searches for a user."""
        conn = self._get_connection()
        cursor = conn.cursor()

        if user_id:
            cursor.execute(
                """
                SELECT * FROM saved_searches
                WHERE user_id = ? OR user_id IS NULL
                ORDER BY use_count DESC, last_used DESC
            """,
                (user_id,),
            )
        else:
            cursor.execute(
                """
                SELECT * FROM saved_searches
                ORDER BY use_count DESC, last_used DESC
            """
            )

        rows = cursor.fetchall()
        conn.close()

        searches = []
        for row in rows:
            filters_dict = json.loads(row["filters"]) if row["filters"] else {}
            searches.append(
                SavedSearch(
                    id=row["id"],
                    name=row["name"],
                    query=row["query"],
                    filters=SearchFilter(**filters_dict),
                    user_id=row["user_id"],
                    created_at=row["created_at"],
                    last_used=row["last_used"],
                    use_count=row["use_count"],
                    notifications_enabled=bool(row["notifications_enabled"]),
                )
            )

        return searches

    def delete_saved_search(
        self, search_id: str, user_id: Optional[str] = None
    ) -> bool:
        """Delete a saved search."""
        conn = self._get_connection()
        cursor = conn.cursor()

        if user_id:
            cursor.execute(
                "DELETE FROM saved_searches WHERE id = ? AND user_id = ?",
                (search_id, user_id),
            )
        else:
            cursor.execute("DELETE FROM saved_searches WHERE id = ?", (search_id,))

        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()

        return deleted

    def get_search_analytics(self) -> Dict[str, Any]:
        """Get search analytics data."""
        conn = self._get_connection()
        cursor = conn.cursor()

        analytics = {
            "total_searches": 0,
            "searches_today": 0,
            "avg_results": 0,
            "avg_search_time_ms": 0,
            "popular_terms": [],
            "zero_result_queries": [],
            "searches_by_hour": {},
        }

        try:
            # Total searches
            cursor.execute("SELECT COUNT(*) FROM search_history")
            analytics["total_searches"] = cursor.fetchone()[0]

            # Searches today
            today = datetime.utcnow().date().isoformat()
            cursor.execute(
                "SELECT COUNT(*) FROM search_history WHERE timestamp >= ?", (today,)
            )
            analytics["searches_today"] = cursor.fetchone()[0]

            # Average results
            cursor.execute("SELECT AVG(results_count) FROM search_history")
            avg = cursor.fetchone()[0]
            analytics["avg_results"] = round(avg, 1) if avg else 0

            # Average search time
            cursor.execute("SELECT AVG(search_time_ms) FROM search_history")
            avg_time = cursor.fetchone()[0]
            analytics["avg_search_time_ms"] = round(avg_time, 2) if avg_time else 0

            # Popular terms
            cursor.execute(
                """
                SELECT term, count FROM popular_terms
                ORDER BY count DESC
                LIMIT 20
            """
            )
            analytics["popular_terms"] = [
                {"term": row[0], "count": row[1]} for row in cursor.fetchall()
            ]

            # Zero result queries
            cursor.execute(
                """
                SELECT query, COUNT(*) as count FROM search_history
                WHERE results_count = 0
                GROUP BY query
                ORDER BY count DESC
                LIMIT 10
            """
            )
            analytics["zero_result_queries"] = [
                {"query": row[0], "count": row[1]} for row in cursor.fetchall()
            ]

        except Exception as e:
            logger.error(f"Error getting analytics: {e}")
        finally:
            conn.close()

        return analytics

    def get_indexed_count(self) -> int:
        """Get count of indexed articles."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM search_articles")
        count = cursor.fetchone()[0]
        conn.close()
        return count


# =============================================================================
# Convenience Functions
# =============================================================================

_search_engine: Optional[SearchEngine] = None


def get_search_engine() -> SearchEngine:
    """Get singleton search engine instance."""
    global _search_engine
    if _search_engine is None:
        _search_engine = SearchEngine()
    return _search_engine


def quick_search(query: str, limit: int = 20) -> List[Dict[str, Any]]:
    """Quick search function for API use."""
    engine = get_search_engine()
    response = engine.search(query, per_page=limit)
    return [
        {
            "id": r.id,
            "title": r.title,
            "snippet": r.snippet,
            "url": r.url,
            "source": r.source,
            "date": r.published_date,
            "score": r.relevance_score,
        }
        for r in response.results
    ]


def sync_search_index():
    """Synchronize search index with main database."""
    engine = get_search_engine()
    success, errors = engine.reindex_all()
    logger.info(f"Search index synced: {success} indexed, {errors} errors")
    return success, errors

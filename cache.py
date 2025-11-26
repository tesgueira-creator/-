"""
XENODATA SCRAPER - Caching System
==================================
Redis and in-memory caching for faster page loads and reduced database queries.
"""

import hashlib
import json
import logging
import pickle
import sqlite3
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import wraps
from pathlib import Path
from typing import Optional, Any, Dict, List, Callable, TypeVar, Generic

from config import DATABASES_DIR

logger = logging.getLogger(__name__)


# =============================================================================
# Configuration
# =============================================================================

CACHE_DB_PATH = DATABASES_DIR / "cache.db"

# Default TTLs (in seconds)
DEFAULT_TTL = 3600  # 1 hour
SHORT_TTL = 300  # 5 minutes
MEDIUM_TTL = 1800  # 30 minutes
LONG_TTL = 86400  # 24 hours

# Cache key prefixes
CACHE_PREFIXES = {
    "article": "art:",
    "image": "img:",
    "search": "src:",
    "stats": "sts:",
    "source": "soc:",
    "page": "pge:",
    "api": "api:",
    "session": "ses:",
}


T = TypeVar("T")


@dataclass
class CacheEntry(Generic[T]):
    """Cache entry with metadata."""

    key: str
    value: T
    created_at: float = field(default_factory=time.time)
    expires_at: float = 0
    hits: int = 0
    size_bytes: int = 0
    tags: List[str] = field(default_factory=list)

    @property
    def is_expired(self) -> bool:
        return self.expires_at > 0 and time.time() > self.expires_at

    @property
    def ttl(self) -> int:
        """Remaining TTL in seconds."""
        if self.expires_at <= 0:
            return -1  # No expiry
        remaining = int(self.expires_at - time.time())
        return max(0, remaining)


@dataclass
class CacheStats:
    """Cache statistics."""

    hits: int = 0
    misses: int = 0
    sets: int = 0
    deletes: int = 0
    evictions: int = 0
    total_entries: int = 0
    total_size_bytes: int = 0

    @property
    def hit_rate(self) -> float:
        total = self.hits + self.misses
        return (self.hits / total * 100) if total > 0 else 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": f"{self.hit_rate:.1f}%",
            "sets": self.sets,
            "deletes": self.deletes,
            "evictions": self.evictions,
            "total_entries": self.total_entries,
            "total_size_mb": round(self.total_size_bytes / 1024 / 1024, 2),
        }


# =============================================================================
# Cache Backend Interface
# =============================================================================


class CacheBackend(ABC):
    """Abstract cache backend interface."""

    @abstractmethod
    def get(self, key: str) -> Optional[Any]:
        """Get value by key."""
        pass

    @abstractmethod
    def set(self, key: str, value: Any, ttl: int = DEFAULT_TTL, tags: List[str] = None):
        """Set value with optional TTL and tags."""
        pass

    @abstractmethod
    def delete(self, key: str) -> bool:
        """Delete a key."""
        pass

    @abstractmethod
    def exists(self, key: str) -> bool:
        """Check if key exists."""
        pass

    @abstractmethod
    def clear(self):
        """Clear all cache entries."""
        pass

    @abstractmethod
    def get_stats(self) -> CacheStats:
        """Get cache statistics."""
        pass

    def get_many(self, keys: List[str]) -> Dict[str, Any]:
        """Get multiple values."""
        return {key: self.get(key) for key in keys if self.exists(key)}

    def set_many(self, items: Dict[str, Any], ttl: int = DEFAULT_TTL):
        """Set multiple values."""
        for key, value in items.items():
            self.set(key, value, ttl)

    def delete_many(self, keys: List[str]) -> int:
        """Delete multiple keys."""
        count = 0
        for key in keys:
            if self.delete(key):
                count += 1
        return count

    def delete_by_tag(self, tag: str) -> int:
        """Delete all entries with a specific tag."""
        pass

    def delete_by_prefix(self, prefix: str) -> int:
        """Delete all entries with a specific prefix."""
        pass


# =============================================================================
# In-Memory Cache Backend
# =============================================================================


class MemoryCache(CacheBackend):
    """
    Thread-safe in-memory cache with LRU eviction.
    """

    def __init__(self, max_size: int = 10000, max_memory_mb: int = 100):
        self._cache: Dict[str, CacheEntry] = {}
        self._lock = threading.RLock()
        self._max_size = max_size
        self._max_memory = max_memory_mb * 1024 * 1024
        self._stats = CacheStats()

        # Tag index
        self._tag_index: Dict[str, set] = {}

    def get(self, key: str) -> Optional[Any]:
        with self._lock:
            entry = self._cache.get(key)

            if entry is None:
                self._stats.misses += 1
                return None

            if entry.is_expired:
                self._delete_entry(key)
                self._stats.misses += 1
                return None

            entry.hits += 1
            self._stats.hits += 1
            return entry.value

    def set(self, key: str, value: Any, ttl: int = DEFAULT_TTL, tags: List[str] = None):
        with self._lock:
            # Serialize to get size
            try:
                pickled = pickle.dumps(value)
                size = len(pickled)
            except Exception:
                size = 0

            # Evict if needed
            self._evict_if_needed(size)

            expires_at = time.time() + ttl if ttl > 0 else 0

            entry = CacheEntry(
                key=key,
                value=value,
                expires_at=expires_at,
                size_bytes=size,
                tags=tags or [],
            )

            # Remove old entry if exists
            if key in self._cache:
                self._delete_entry(key, update_stats=False)

            self._cache[key] = entry
            self._stats.sets += 1
            self._stats.total_entries = len(self._cache)
            self._stats.total_size_bytes += size

            # Update tag index
            for tag in entry.tags:
                if tag not in self._tag_index:
                    self._tag_index[tag] = set()
                self._tag_index[tag].add(key)

    def delete(self, key: str) -> bool:
        with self._lock:
            return self._delete_entry(key)

    def _delete_entry(self, key: str, update_stats: bool = True) -> bool:
        if key not in self._cache:
            return False

        entry = self._cache.pop(key)
        self._stats.total_size_bytes -= entry.size_bytes

        # Remove from tag index
        for tag in entry.tags:
            if tag in self._tag_index:
                self._tag_index[tag].discard(key)

        if update_stats:
            self._stats.deletes += 1
            self._stats.total_entries = len(self._cache)

        return True

    def exists(self, key: str) -> bool:
        with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                return False
            if entry.is_expired:
                self._delete_entry(key)
                return False
            return True

    def clear(self):
        with self._lock:
            self._cache.clear()
            self._tag_index.clear()
            self._stats.total_entries = 0
            self._stats.total_size_bytes = 0

    def get_stats(self) -> CacheStats:
        return self._stats

    def delete_by_tag(self, tag: str) -> int:
        with self._lock:
            if tag not in self._tag_index:
                return 0

            keys = list(self._tag_index[tag])
            count = 0
            for key in keys:
                if self._delete_entry(key):
                    count += 1

            return count

    def delete_by_prefix(self, prefix: str) -> int:
        with self._lock:
            keys = [k for k in self._cache.keys() if k.startswith(prefix)]
            count = 0
            for key in keys:
                if self._delete_entry(key):
                    count += 1
            return count

    def _evict_if_needed(self, new_size: int):
        """Evict entries if needed (LRU)."""
        # Check entry count
        while len(self._cache) >= self._max_size:
            self._evict_lru()

        # Check memory
        while (
            self._stats.total_size_bytes + new_size > self._max_memory and self._cache
        ):
            self._evict_lru()

    def _evict_lru(self):
        """Evict least recently used entry."""
        if not self._cache:
            return

        # Find LRU entry (oldest created with fewest hits)
        lru_key = min(
            self._cache.keys(),
            key=lambda k: (self._cache[k].hits, self._cache[k].created_at),
        )

        self._delete_entry(lru_key, update_stats=False)
        self._stats.evictions += 1
        self._stats.total_entries = len(self._cache)

    def cleanup_expired(self) -> int:
        """Remove all expired entries."""
        with self._lock:
            expired = [k for k, v in self._cache.items() if v.is_expired]
            for key in expired:
                self._delete_entry(key)
            return len(expired)


# =============================================================================
# SQLite Cache Backend
# =============================================================================


class SQLiteCache(CacheBackend):
    """
    SQLite-based persistent cache.
    Good for larger datasets that don't fit in memory.
    """

    def __init__(self, db_path: Path = None):
        self.db_path = db_path or CACHE_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._stats = CacheStats()
        self._lock = threading.RLock()
        self._init_database()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_database(self):
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS cache (
                key TEXT PRIMARY KEY,
                value BLOB NOT NULL,
                created_at REAL NOT NULL,
                expires_at REAL DEFAULT 0,
                hits INTEGER DEFAULT 0,
                size_bytes INTEGER DEFAULT 0,
                tags TEXT DEFAULT '[]'
            )
        """
        )

        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_cache_expires ON cache(expires_at)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_cache_created ON cache(created_at)"
        )

        conn.commit()
        conn.close()

    def get(self, key: str) -> Optional[Any]:
        with self._lock:
            conn = self._get_connection()
            cursor = conn.cursor()

            cursor.execute("SELECT value, expires_at FROM cache WHERE key = ?", (key,))
            row = cursor.fetchone()

            if row is None:
                self._stats.misses += 1
                conn.close()
                return None

            # Check expiry
            if row["expires_at"] > 0 and time.time() > row["expires_at"]:
                cursor.execute("DELETE FROM cache WHERE key = ?", (key,))
                conn.commit()
                conn.close()
                self._stats.misses += 1
                return None

            # Update hits
            cursor.execute("UPDATE cache SET hits = hits + 1 WHERE key = ?", (key,))
            conn.commit()

            self._stats.hits += 1

            try:
                value = pickle.loads(row["value"])
            except Exception:
                value = None

            conn.close()
            return value

    def set(self, key: str, value: Any, ttl: int = DEFAULT_TTL, tags: List[str] = None):
        with self._lock:
            try:
                pickled = pickle.dumps(value)
                size = len(pickled)
            except Exception as e:
                logger.error(f"Failed to serialize cache value: {e}")
                return

            expires_at = time.time() + ttl if ttl > 0 else 0
            tags_json = json.dumps(tags or [])

            conn = self._get_connection()
            cursor = conn.cursor()

            cursor.execute(
                """
                INSERT OR REPLACE INTO cache 
                (key, value, created_at, expires_at, size_bytes, tags)
                VALUES (?, ?, ?, ?, ?, ?)
            """,
                (key, pickled, time.time(), expires_at, size, tags_json),
            )

            conn.commit()
            conn.close()

            self._stats.sets += 1

    def delete(self, key: str) -> bool:
        with self._lock:
            conn = self._get_connection()
            cursor = conn.cursor()

            cursor.execute("DELETE FROM cache WHERE key = ?", (key,))
            deleted = cursor.rowcount > 0

            conn.commit()
            conn.close()

            if deleted:
                self._stats.deletes += 1

            return deleted

    def exists(self, key: str) -> bool:
        with self._lock:
            conn = self._get_connection()
            cursor = conn.cursor()

            cursor.execute("SELECT expires_at FROM cache WHERE key = ?", (key,))
            row = cursor.fetchone()
            conn.close()

            if row is None:
                return False

            if row["expires_at"] > 0 and time.time() > row["expires_at"]:
                self.delete(key)
                return False

            return True

    def clear(self):
        with self._lock:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM cache")
            conn.commit()
            conn.close()

    def get_stats(self) -> CacheStats:
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*), COALESCE(SUM(size_bytes), 0) FROM cache")
        row = cursor.fetchone()

        self._stats.total_entries = row[0]
        self._stats.total_size_bytes = row[1]

        conn.close()
        return self._stats

    def delete_by_prefix(self, prefix: str) -> int:
        with self._lock:
            conn = self._get_connection()
            cursor = conn.cursor()

            cursor.execute("DELETE FROM cache WHERE key LIKE ?", (f"{prefix}%",))
            count = cursor.rowcount

            conn.commit()
            conn.close()

            return count

    def delete_by_tag(self, tag: str) -> int:
        with self._lock:
            conn = self._get_connection()
            cursor = conn.cursor()

            # SQLite JSON support
            cursor.execute("DELETE FROM cache WHERE tags LIKE ?", (f'%"{tag}"%',))
            count = cursor.rowcount

            conn.commit()
            conn.close()

            return count

    def cleanup_expired(self) -> int:
        """Remove all expired entries."""
        with self._lock:
            conn = self._get_connection()
            cursor = conn.cursor()

            cursor.execute(
                "DELETE FROM cache WHERE expires_at > 0 AND expires_at < ?",
                (time.time(),),
            )
            count = cursor.rowcount

            conn.commit()
            conn.close()

            return count


# =============================================================================
# Redis Cache Backend
# =============================================================================


class RedisCache(CacheBackend):
    """
    Redis cache backend.
    Provides distributed caching with high performance.
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 6379,
        db: int = 0,
        password: str = None,
        prefix: str = "xenodata:",
    ):
        self.host = host
        self.port = port
        self.db = db
        self.password = password
        self.prefix = prefix

        self._redis = None
        self._stats = CacheStats()
        self._connect()

    def _connect(self):
        """Connect to Redis."""
        try:
            import redis

            self._redis = redis.Redis(
                host=self.host,
                port=self.port,
                db=self.db,
                password=self.password,
                decode_responses=False,
            )
            self._redis.ping()
            logger.info(f"Connected to Redis at {self.host}:{self.port}")
        except ImportError:
            logger.warning("Redis not installed. Run: pip install redis")
            self._redis = None
        except Exception as e:
            logger.error(f"Redis connection failed: {e}")
            self._redis = None

    @property
    def is_available(self) -> bool:
        if not self._redis:
            return False
        try:
            self._redis.ping()
            return True
        except Exception:
            return False

    def _key(self, key: str) -> str:
        """Add prefix to key."""
        return f"{self.prefix}{key}"

    def get(self, key: str) -> Optional[Any]:
        if not self._redis:
            return None

        try:
            data = self._redis.get(self._key(key))
            if data is None:
                self._stats.misses += 1
                return None

            self._stats.hits += 1
            return pickle.loads(data)

        except Exception as e:
            logger.error(f"Redis get error: {e}")
            return None

    def set(self, key: str, value: Any, ttl: int = DEFAULT_TTL, tags: List[str] = None):
        if not self._redis:
            return

        try:
            data = pickle.dumps(value)
            full_key = self._key(key)

            if ttl > 0:
                self._redis.setex(full_key, ttl, data)
            else:
                self._redis.set(full_key, data)

            # Store tags
            if tags:
                for tag in tags:
                    self._redis.sadd(f"{self.prefix}tag:{tag}", key)

            self._stats.sets += 1

        except Exception as e:
            logger.error(f"Redis set error: {e}")

    def delete(self, key: str) -> bool:
        if not self._redis:
            return False

        try:
            result = self._redis.delete(self._key(key))
            if result:
                self._stats.deletes += 1
            return result > 0

        except Exception as e:
            logger.error(f"Redis delete error: {e}")
            return False

    def exists(self, key: str) -> bool:
        if not self._redis:
            return False

        try:
            return self._redis.exists(self._key(key)) > 0
        except Exception:
            return False

    def clear(self):
        if not self._redis:
            return

        try:
            # Delete all keys with prefix
            cursor = 0
            while True:
                cursor, keys = self._redis.scan(cursor, match=f"{self.prefix}*")
                if keys:
                    self._redis.delete(*keys)
                if cursor == 0:
                    break
        except Exception as e:
            logger.error(f"Redis clear error: {e}")

    def get_stats(self) -> CacheStats:
        if self._redis:
            try:
                info = self._redis.info("memory")
                self._stats.total_size_bytes = info.get("used_memory", 0)

                # Count keys
                self._stats.total_entries = self._redis.dbsize()
            except Exception:
                pass

        return self._stats

    def delete_by_tag(self, tag: str) -> int:
        if not self._redis:
            return 0

        try:
            tag_key = f"{self.prefix}tag:{tag}"
            keys = self._redis.smembers(tag_key)

            count = 0
            for key in keys:
                if self.delete(key.decode() if isinstance(key, bytes) else key):
                    count += 1

            self._redis.delete(tag_key)
            return count

        except Exception as e:
            logger.error(f"Redis delete by tag error: {e}")
            return 0

    def delete_by_prefix(self, prefix: str) -> int:
        if not self._redis:
            return 0

        try:
            full_prefix = f"{self.prefix}{prefix}"
            cursor = 0
            count = 0

            while True:
                cursor, keys = self._redis.scan(cursor, match=f"{full_prefix}*")
                if keys:
                    count += self._redis.delete(*keys)
                if cursor == 0:
                    break

            return count

        except Exception as e:
            logger.error(f"Redis delete by prefix error: {e}")
            return 0

    def get_many(self, keys: List[str]) -> Dict[str, Any]:
        if not self._redis:
            return {}

        try:
            full_keys = [self._key(k) for k in keys]
            values = self._redis.mget(full_keys)

            result = {}
            for key, value in zip(keys, values):
                if value is not None:
                    try:
                        result[key] = pickle.loads(value)
                        self._stats.hits += 1
                    except Exception:
                        self._stats.misses += 1
                else:
                    self._stats.misses += 1

            return result

        except Exception as e:
            logger.error(f"Redis mget error: {e}")
            return {}


# =============================================================================
# Tiered Cache
# =============================================================================


class TieredCache(CacheBackend):
    """
    Multi-tier cache combining memory and persistent storage.
    L1: Memory (fast, limited size)
    L2: SQLite or Redis (slower, larger)
    """

    def __init__(
        self,
        l1_cache: CacheBackend = None,
        l2_cache: CacheBackend = None,
        l1_ttl_ratio: float = 0.5,  # L1 TTL is this ratio of original TTL
    ):
        self.l1 = l1_cache or MemoryCache(max_size=5000, max_memory_mb=50)
        self.l2 = l2_cache or SQLiteCache()
        self.l1_ttl_ratio = l1_ttl_ratio

    def get(self, key: str) -> Optional[Any]:
        # Try L1 first
        value = self.l1.get(key)
        if value is not None:
            return value

        # Try L2
        value = self.l2.get(key)
        if value is not None:
            # Promote to L1
            self.l1.set(key, value, ttl=300)  # Short TTL for promoted items
            return value

        return None

    def set(self, key: str, value: Any, ttl: int = DEFAULT_TTL, tags: List[str] = None):
        # Set in both tiers
        l1_ttl = int(ttl * self.l1_ttl_ratio) if ttl > 0 else 0

        self.l1.set(key, value, ttl=l1_ttl, tags=tags)
        self.l2.set(key, value, ttl=ttl, tags=tags)

    def delete(self, key: str) -> bool:
        l1_deleted = self.l1.delete(key)
        l2_deleted = self.l2.delete(key)
        return l1_deleted or l2_deleted

    def exists(self, key: str) -> bool:
        return self.l1.exists(key) or self.l2.exists(key)

    def clear(self):
        self.l1.clear()
        self.l2.clear()

    def get_stats(self) -> CacheStats:
        l1_stats = self.l1.get_stats()
        l2_stats = self.l2.get_stats()

        return CacheStats(
            hits=l1_stats.hits + l2_stats.hits,
            misses=l1_stats.misses + l2_stats.misses,
            sets=l1_stats.sets + l2_stats.sets,
            deletes=l1_stats.deletes + l2_stats.deletes,
            evictions=l1_stats.evictions,
            total_entries=l1_stats.total_entries + l2_stats.total_entries,
            total_size_bytes=l1_stats.total_size_bytes + l2_stats.total_size_bytes,
        )

    def delete_by_tag(self, tag: str) -> int:
        count = self.l1.delete_by_tag(tag)
        count += self.l2.delete_by_tag(tag)
        return count

    def delete_by_prefix(self, prefix: str) -> int:
        count = self.l1.delete_by_prefix(prefix)
        count += self.l2.delete_by_prefix(prefix)
        return count


# =============================================================================
# Cache Manager
# =============================================================================


class CacheManager:
    """
    Central cache management with namespace support.
    """

    def __init__(self, backend: CacheBackend = None):
        self.backend = backend or TieredCache()

        # Namespace TTLs
        self._namespace_ttls: Dict[str, int] = {
            "article": LONG_TTL,
            "image": LONG_TTL,
            "search": MEDIUM_TTL,
            "stats": SHORT_TTL,
            "source": MEDIUM_TTL,
            "page": MEDIUM_TTL,
            "api": SHORT_TTL,
            "session": MEDIUM_TTL,
        }

    def _make_key(self, namespace: str, key: str) -> str:
        """Create namespaced key."""
        prefix = CACHE_PREFIXES.get(namespace, f"{namespace}:")
        return f"{prefix}{key}"

    def get(self, namespace: str, key: str) -> Optional[Any]:
        """Get value from namespace."""
        full_key = self._make_key(namespace, key)
        return self.backend.get(full_key)

    def set(
        self,
        namespace: str,
        key: str,
        value: Any,
        ttl: int = None,
        tags: List[str] = None,
    ):
        """Set value in namespace."""
        full_key = self._make_key(namespace, key)

        if ttl is None:
            ttl = self._namespace_ttls.get(namespace, DEFAULT_TTL)

        # Add namespace as tag
        all_tags = [namespace] + (tags or [])

        self.backend.set(full_key, value, ttl=ttl, tags=all_tags)

    def delete(self, namespace: str, key: str) -> bool:
        """Delete value from namespace."""
        full_key = self._make_key(namespace, key)
        return self.backend.delete(full_key)

    def clear_namespace(self, namespace: str) -> int:
        """Clear all entries in a namespace."""
        prefix = CACHE_PREFIXES.get(namespace, f"{namespace}:")
        return self.backend.delete_by_prefix(prefix)

    def clear_all(self):
        """Clear entire cache."""
        self.backend.clear()

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        return self.backend.get_stats().to_dict()

    # Convenience methods
    def cache_article(self, article_id: str, article: Any, ttl: int = None):
        """Cache an article."""
        self.set("article", article_id, article, ttl)

    def get_article(self, article_id: str) -> Optional[Any]:
        """Get cached article."""
        return self.get("article", article_id)

    def cache_search_results(self, query_hash: str, results: Any, ttl: int = 900):
        """Cache search results."""
        self.set("search", query_hash, results, ttl)

    def get_search_results(self, query_hash: str) -> Optional[Any]:
        """Get cached search results."""
        return self.get("search", query_hash)


# =============================================================================
# Decorators
# =============================================================================


def cached(
    namespace: str = "default", ttl: int = DEFAULT_TTL, key_func: Callable = None
):
    """
    Decorator to cache function results.

    Usage:
        @cached("article", ttl=3600)
        def get_article(article_id: str):
            ...
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Generate cache key
            if key_func:
                cache_key = key_func(*args, **kwargs)
            else:
                # Default: hash of function name and arguments
                key_parts = [func.__name__] + [str(a) for a in args]
                key_parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()))
                cache_key = hashlib.md5(":".join(key_parts).encode()).hexdigest()

            # Try to get from cache
            cache = get_cache_manager()
            cached_value = cache.get(namespace, cache_key)

            if cached_value is not None:
                return cached_value

            # Execute function
            result = func(*args, **kwargs)

            # Store in cache
            cache.set(namespace, cache_key, result, ttl)

            return result

        return wrapper

    return decorator


def invalidate_cache(namespace: str, key: str = None):
    """
    Decorator to invalidate cache after function execution.

    Usage:
        @invalidate_cache("article", key="article_id")
        def update_article(article_id: str, data: dict):
            ...
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            result = func(*args, **kwargs)

            cache = get_cache_manager()

            if key:
                # Invalidate specific key
                cache_key = kwargs.get(key) or (args[0] if args else None)
                if cache_key:
                    cache.delete(namespace, str(cache_key))
            else:
                # Invalidate entire namespace
                cache.clear_namespace(namespace)

            return result

        return wrapper

    return decorator


# =============================================================================
# Singleton
# =============================================================================

_cache_manager: Optional[CacheManager] = None


def get_cache_manager() -> CacheManager:
    """Get singleton cache manager."""
    global _cache_manager
    if _cache_manager is None:
        # Try Redis first, fall back to SQLite
        try:
            import redis

            redis_cache = RedisCache()
            if redis_cache.is_available:
                _cache_manager = CacheManager(TieredCache(l2_cache=redis_cache))
                logger.info("Using Redis + Memory tiered cache")
            else:
                _cache_manager = CacheManager()
                logger.info("Using SQLite + Memory tiered cache")
        except ImportError:
            _cache_manager = CacheManager()
            logger.info("Using SQLite + Memory tiered cache")

    return _cache_manager


def init_cache(
    redis_host: str = None, redis_port: int = 6379, redis_password: str = None
) -> CacheManager:
    """Initialize cache with specific configuration."""
    global _cache_manager

    if redis_host:
        try:
            redis_cache = RedisCache(
                host=redis_host, port=redis_port, password=redis_password
            )
            if redis_cache.is_available:
                _cache_manager = CacheManager(TieredCache(l2_cache=redis_cache))
                return _cache_manager
        except Exception as e:
            logger.warning(f"Redis initialization failed: {e}")

    _cache_manager = CacheManager()
    return _cache_manager

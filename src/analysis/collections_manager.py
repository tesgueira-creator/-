"""
XENODATA SCRAPER - Collections & Bookmarks Module
==================================================
Personal article organization and bookmarking system.
"""

import sqlite3
import json
import sys
import uuid
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any
from pathlib import Path
from dataclasses import dataclass, field, asdict

# Add project root to path
_project_root = Path(__file__).parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from config import DATABASES_DIR, DATA_DIR
from src.utils.storage import get_article_by_id

logger = logging.getLogger(__name__)


# =============================================================================
# DATABASE SETUP
# =============================================================================

COLLECTIONS_DB = DATABASES_DIR / "collections.db"


def init_collections_db():
    """Initialize the collections database."""
    DATABASES_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(COLLECTIONS_DB)
    cursor = conn.cursor()

    # Collections table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS collections (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT,
            icon TEXT DEFAULT '📁',
            color TEXT DEFAULT '#00ff88',
            is_public INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            article_count INTEGER DEFAULT 0
        )
    """
    )

    # Collection items (articles in collections)
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS collection_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            collection_id TEXT NOT NULL,
            article_id TEXT NOT NULL,
            notes TEXT,
            added_at TEXT DEFAULT CURRENT_TIMESTAMP,
            is_read INTEGER DEFAULT 0,
            is_starred INTEGER DEFAULT 0,
            custom_tags TEXT,
            FOREIGN KEY (collection_id) REFERENCES collections(id) ON DELETE CASCADE,
            UNIQUE(collection_id, article_id)
        )
    """
    )

    # Bookmarks (quick access without collections)
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS bookmarks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            article_id TEXT UNIQUE NOT NULL,
            notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            is_read INTEGER DEFAULT 0,
            custom_tags TEXT
        )
    """
    )

    # Reading history
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS reading_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            article_id TEXT NOT NULL,
            read_at TEXT DEFAULT CURRENT_TIMESTAMP,
            read_duration_seconds INTEGER,
            scroll_percentage INTEGER
        )
    """
    )

    # Tags for organization
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS custom_tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            color TEXT DEFAULT '#888888',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            use_count INTEGER DEFAULT 0
        )
    """
    )

    # Create indexes
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_collection_items_collection "
        "ON collection_items(collection_id)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_collection_items_article "
        "ON collection_items(article_id)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_bookmarks_article " "ON bookmarks(article_id)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_reading_history_article "
        "ON reading_history(article_id)"
    )

    conn.commit()
    conn.close()

    logger.info(f"Collections database initialized: {COLLECTIONS_DB}")


# =============================================================================
# COLLECTION MODELS
# =============================================================================


@dataclass
class Collection:
    """Collection model."""

    id: str
    name: str
    description: str = ""
    icon: str = "📁"
    color: str = "#00ff88"
    is_public: bool = False
    created_at: str = ""
    updated_at: str = ""
    article_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Bookmark:
    """Bookmark model."""

    article_id: str
    notes: str = ""
    created_at: str = ""
    is_read: bool = False
    custom_tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        result["custom_tags"] = self.custom_tags
        return result


# =============================================================================
# COLLECTION MANAGEMENT
# =============================================================================


class CollectionManager:
    """Manager for collections and bookmarks."""

    def __init__(self):
        init_collections_db()

    # -------------------------------------------------------------------------
    # Collections CRUD
    # -------------------------------------------------------------------------

    def create_collection(
        self, name: str, description: str = "", icon: str = "📁", color: str = "#00ff88"
    ) -> str:
        """
        Create a new collection.

        Args:
            name: Collection name
            description: Optional description
            icon: Emoji icon
            color: Hex color code

        Returns:
            Collection ID
        """
        collection_id = str(uuid.uuid4())[:8]

        conn = sqlite3.connect(COLLECTIONS_DB)
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO collections (id, name, description, icon, color)
            VALUES (?, ?, ?, ?, ?)
        """,
            (collection_id, name, description, icon, color),
        )

        conn.commit()
        conn.close()

        logger.info(f"Created collection: {name} ({collection_id})")
        return collection_id

    def get_collection(self, collection_id: str) -> Optional[Collection]:
        """Get a collection by ID."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM collections WHERE id = ?", (collection_id,))
        row = cursor.fetchone()
        conn.close()

        if row:
            return Collection(
                id=row["id"],
                name=row["name"],
                description=row["description"] or "",
                icon=row["icon"],
                color=row["color"],
                is_public=bool(row["is_public"]),
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                article_count=row["article_count"],
            )
        return None

    def list_collections(self) -> List[Collection]:
        """List all collections as dicts."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT * FROM collections
            ORDER BY updated_at DESC
        """
        )

        collections: List[Collection] = []
        for row in cursor.fetchall():
            collections.append(
                Collection(
                    id=row["id"],
                    name=row["name"],
                    description=row["description"] or "",
                    icon=row["icon"],
                    color=row["color"],
                    is_public=bool(row["is_public"]),
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                    article_count=row["article_count"],
                )
            )

        conn.close()
        return collections

    def update_collection(
        self,
        collection_id: str,
        name: Optional[str] = None,
        description: Optional[str] = None,
        icon: Optional[str] = None,
        color: Optional[str] = None,
    ) -> bool:
        """Update collection properties."""
        updates = []
        params = []

        if name is not None:
            updates.append("name = ?")
            params.append(name)
        if description is not None:
            updates.append("description = ?")
            params.append(description)
        if icon is not None:
            updates.append("icon = ?")
            params.append(icon)
        if color is not None:
            updates.append("color = ?")
            params.append(color)

        if not updates:
            return False

        updates.append("updated_at = CURRENT_TIMESTAMP")
        params.append(collection_id)

        conn = sqlite3.connect(COLLECTIONS_DB)
        cursor = conn.cursor()

        cursor.execute(
            f"""
            UPDATE collections
            SET {', '.join(updates)}
            WHERE id = ?
        """,
            params,
        )

        updated = cursor.rowcount > 0
        conn.commit()
        conn.close()

        return updated

    def delete_collection(self, collection_id: str) -> bool:
        """Delete a collection and all its items."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        cursor = conn.cursor()

        # Delete items first
        cursor.execute(
            "DELETE FROM collection_items WHERE collection_id = ?", (collection_id,)
        )

        # Delete collection
        cursor.execute("DELETE FROM collections WHERE id = ?", (collection_id,))

        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()

        if deleted:
            logger.info(f"Deleted collection: {collection_id}")

        return deleted

    # -------------------------------------------------------------------------
    # Collection Items
    # -------------------------------------------------------------------------

    def add_to_collection(
        self, collection_id: str, article_id: str, notes: str = ""
    ) -> bool:
        """Add an article to a collection."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        cursor = conn.cursor()

        try:
            cursor.execute(
                """
                INSERT INTO collection_items (collection_id, article_id, notes)
                VALUES (?, ?, ?)
            """,
                (collection_id, article_id, notes),
            )

            # Update article count
            cursor.execute(
                """
                UPDATE collections
                SET article_count = article_count + 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """,
                (collection_id,),
            )

            conn.commit()
            logger.info(f"Added article {article_id} to collection {collection_id}")
            return True
        except sqlite3.IntegrityError:
            # Already in collection
            return False
        finally:
            conn.close()

    def remove_from_collection(self, collection_id: str, article_id: str) -> bool:
        """Remove an article from a collection."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        cursor = conn.cursor()

        cursor.execute(
            """
            DELETE FROM collection_items
            WHERE collection_id = ? AND article_id = ?
        """,
            (collection_id, article_id),
        )

        removed = cursor.rowcount > 0

        if removed:
            cursor.execute(
                """
                UPDATE collections
                SET article_count = article_count - 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """,
                (collection_id,),
            )

        conn.commit()
        conn.close()

        return removed

    def get_collection_items(self, collection_id: str) -> List[Dict[str, Any]]:
        """Get all articles in a collection with their metadata."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT ci.*, c.name as collection_name
            FROM collection_items ci
            JOIN collections c ON ci.collection_id = c.id
            WHERE ci.collection_id = ?
            ORDER BY ci.added_at DESC
        """,
            (collection_id,),
        )

        items = []
        for row in cursor.fetchall():
            item = dict(row)

            # Get full article data
            article = get_article_by_id(item["article_id"])
            if article:
                item["article"] = article

            items.append(item)

        conn.close()
        return items

    def get_collection_articles(self, collection_id) -> List[Dict[str, Any]]:
        """Alias for get_collection_items - for API compatibility."""
        return self.get_collection_items(str(collection_id))

    def move_to_collection(
        self, article_id: str, from_collection: str, to_collection: str
    ) -> bool:
        """Move an article from one collection to another."""
        self.remove_from_collection(from_collection, article_id)
        return self.add_to_collection(to_collection, article_id)

    def update_item_notes(
        self, collection_id: str, article_id: str, notes: str
    ) -> bool:
        """Update notes for an item in a collection."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE collection_items
            SET notes = ?
            WHERE collection_id = ? AND article_id = ?
        """,
            (notes, collection_id, article_id),
        )

        updated = cursor.rowcount > 0
        conn.commit()
        conn.close()

        return updated

    def mark_item_read(
        self, collection_id: str, article_id: str, is_read: bool = True
    ) -> bool:
        """Mark an item as read/unread."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE collection_items
            SET is_read = ?
            WHERE collection_id = ? AND article_id = ?
        """,
            (int(is_read), collection_id, article_id),
        )

        updated = cursor.rowcount > 0
        conn.commit()
        conn.close()

        return updated

    def star_item(
        self, collection_id: str, article_id: str, is_starred: bool = True
    ) -> bool:
        """Star/unstar an item."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE collection_items
            SET is_starred = ?
            WHERE collection_id = ? AND article_id = ?
        """,
            (int(is_starred), collection_id, article_id),
        )

        updated = cursor.rowcount > 0
        conn.commit()
        conn.close()

        return updated

    # -------------------------------------------------------------------------
    # Bookmarks
    # -------------------------------------------------------------------------

    def add_bookmark(self, article_id: str, notes: str = "") -> bool:
        """Add a bookmark."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        cursor = conn.cursor()

        try:
            cursor.execute(
                """
                INSERT INTO bookmarks (article_id, notes)
                VALUES (?, ?)
            """,
                (article_id, notes),
            )

            conn.commit()
            logger.info(f"Bookmarked article: {article_id}")
            return True
        except sqlite3.IntegrityError:
            return False
        finally:
            conn.close()

    def remove_bookmark(self, article_id: str) -> bool:
        """Remove a bookmark."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        cursor = conn.cursor()

        cursor.execute("DELETE FROM bookmarks WHERE article_id = ?", (article_id,))

        removed = cursor.rowcount > 0
        conn.commit()
        conn.close()

        return removed

    def is_bookmarked(self, article_id: str) -> bool:
        """Check if an article is bookmarked."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT 1 FROM bookmarks WHERE article_id = ?
        """,
            (article_id,),
        )

        exists = cursor.fetchone() is not None
        conn.close()

        return exists

    def get_bookmarks(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get all bookmarks with article data."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT * FROM bookmarks
            ORDER BY created_at DESC
            LIMIT ?
        """,
            (limit,),
        )

        bookmarks = []
        for row in cursor.fetchall():
            bookmark = dict(row)

            # Get full article data
            article = get_article_by_id(bookmark["article_id"])
            if article:
                bookmark["article"] = article

            bookmarks.append(bookmark)

        conn.close()
        return bookmarks

    def update_bookmark_notes(self, article_id: str, notes: str) -> bool:
        """Update bookmark notes."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE bookmarks SET notes = ? WHERE article_id = ?
        """,
            (notes, article_id),
        )

        updated = cursor.rowcount > 0
        conn.commit()
        conn.close()

        return updated

    # -------------------------------------------------------------------------
    # Reading History
    # -------------------------------------------------------------------------

    def log_read(
        self, article_id: str, duration_seconds: int = 0, scroll_percentage: int = 100
    ):
        """Log that an article was read."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO reading_history (article_id, read_duration_seconds, scroll_percentage)
            VALUES (?, ?, ?)
        """,
            (article_id, duration_seconds, scroll_percentage),
        )

        conn.commit()
        conn.close()

    def get_reading_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get reading history."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT DISTINCT article_id, MAX(read_at) as last_read,
                   COUNT(*) as read_count,
                   SUM(read_duration_seconds) as total_duration
            FROM reading_history
            GROUP BY article_id
            ORDER BY last_read DESC
            LIMIT ?
        """,
            (limit,),
        )

        history = []
        for row in cursor.fetchall():
            item = dict(row)

            # Get full article data
            article = get_article_by_id(item["article_id"])
            if article:
                item["article"] = article

            history.append(item)

        conn.close()
        return history

    def clear_reading_history(self, older_than_days: Optional[int] = None) -> int:
        """Clear reading history."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        cursor = conn.cursor()

        if older_than_days:
            cursor.execute(
                """
                DELETE FROM reading_history
                WHERE read_at < datetime('now', ?)
            """,
                (f"-{older_than_days} days",),
            )
        else:
            cursor.execute("DELETE FROM reading_history")

        deleted = cursor.rowcount
        conn.commit()
        conn.close()

        return deleted

    # -------------------------------------------------------------------------
    # Statistics
    # -------------------------------------------------------------------------

    def get_stats(self) -> Dict[str, Any]:
        """Get collections and bookmarks statistics."""
        conn = sqlite3.connect(COLLECTIONS_DB)
        cursor = conn.cursor()

        stats = {}

        # Collection stats
        cursor.execute("SELECT COUNT(*) FROM collections")
        stats["total_collections"] = cursor.fetchone()[0]

        cursor.execute("SELECT SUM(article_count) FROM collections")
        stats["total_items_in_collections"] = cursor.fetchone()[0] or 0

        # Bookmark stats
        cursor.execute("SELECT COUNT(*) FROM bookmarks")
        stats["total_bookmarks"] = cursor.fetchone()[0]

        # Reading history stats
        cursor.execute("SELECT COUNT(DISTINCT article_id) FROM reading_history")
        stats["unique_articles_read"] = cursor.fetchone()[0]

        cursor.execute("SELECT SUM(read_duration_seconds) FROM reading_history")
        stats["total_reading_seconds"] = cursor.fetchone()[0] or 0

        # Top collections
        cursor.execute(
            """
            SELECT name, article_count FROM collections
            ORDER BY article_count DESC
            LIMIT 5
        """
        )
        stats["top_collections"] = [
            {"name": row[0], "count": row[1]} for row in cursor.fetchall()
        ]

        conn.close()
        return stats

    # -------------------------------------------------------------------------
    # Export
    # -------------------------------------------------------------------------

    def export_collection(
        self, collection_id: str, format: str = "json"
    ) -> Optional[Path]:
        """
        Export a collection to file.

        Args:
            collection_id: Collection to export
            format: 'json', 'markdown', or 'csv'

        Returns:
            Path to exported file
        """
        collection = self.get_collection(collection_id)
        if not collection:
            return None

        items = self.get_collection_items(collection_id)

        export_dir = DATA_DIR / "exports" / "collections"
        export_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = "".join(c for c in collection.name if c.isalnum() or c in " -_")[
            :30
        ]

        if format == "json":
            filepath = export_dir / f"{safe_name}_{timestamp}.json"

            export_data = {
                "collection": collection.to_dict(),
                "items": items,
                "exported_at": datetime.now().isoformat(),
            }

            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(export_data, f, indent=2, ensure_ascii=False, default=str)

        elif format == "markdown":
            filepath = export_dir / f"{safe_name}_{timestamp}.md"

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(f"# {collection.icon} {collection.name}\n\n")
                f.write(f"{collection.description}\n\n")
                f.write(
                    f"*{len(items)} articles • Exported {datetime.now().strftime('%Y-%m-%d')}*\n\n"
                )
                f.write("---\n\n")

                for item in items:
                    article = item.get("article", {})
                    f.write(f"## {article.get('title', 'Untitled')}\n\n")
                    f.write(f"- **Source:** {article.get('source_name', 'Unknown')}\n")
                    f.write(
                        f"- **URL:** [{article.get('url', '')}]({article.get('url', '')})\n"
                    )
                    f.write(f"- **Added:** {item.get('added_at', '')[:10]}\n")

                    if item.get("notes"):
                        f.write(f"\n> 📝 **Notes:** {item['notes']}\n")

                    f.write("\n---\n\n")

        elif format == "csv":
            import csv

            filepath = export_dir / f"{safe_name}_{timestamp}.csv"

            with open(filepath, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(
                    ["Title", "URL", "Source", "Added", "Notes", "Read", "Starred"]
                )

                for item in items:
                    article = item.get("article", {})
                    writer.writerow(
                        [
                            article.get("title", ""),
                            article.get("url", ""),
                            article.get("source_name", ""),
                            item.get("added_at", ""),
                            item.get("notes", ""),
                            "Yes" if item.get("is_read") else "No",
                            "Yes" if item.get("is_starred") else "No",
                        ]
                    )

        else:
            return None

        logger.info(f"Exported collection to: {filepath}")
        return filepath


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================

_collection_manager: Optional[CollectionManager] = None


def get_collection_manager() -> CollectionManager:
    """Get or create collection manager instance."""
    global _collection_manager
    if _collection_manager is None:
        _collection_manager = CollectionManager()
    return _collection_manager


# Quick functions
def create_collection(name: str, description: str = "") -> str:
    """Quick create collection."""
    return get_collection_manager().create_collection(name, description)


def add_to_collection(collection_id: str, article_id: str) -> bool:
    """Quick add to collection."""
    return get_collection_manager().add_to_collection(collection_id, article_id)


def bookmark_article(article_id: str, notes: str = "") -> bool:
    """Quick bookmark."""
    return get_collection_manager().add_bookmark(article_id, notes)


def get_bookmarks(limit: int = 50) -> List[Dict[str, Any]]:
    """Get bookmarks."""
    return get_collection_manager().get_bookmarks(limit)


def list_collections() -> List[Collection]:
    """List all collections."""
    return get_collection_manager().list_collections()


# =============================================================================
# CLI INTERFACE
# =============================================================================


def collections_menu():
    """Interactive collections menu for CLI."""
    manager = get_collection_manager()

    while True:
        print("\n" + "=" * 60)
        print("  📚 COLLECTIONS & BOOKMARKS")
        print("=" * 60)

        # Show stats
        stats = manager.get_stats()
        print(
            f"\n  📁 {stats['total_collections']} collections | "
            f"🔖 {stats['total_bookmarks']} bookmarks | "
            f"📖 {stats['unique_articles_read']} read"
        )

        print("\n  [1] 📁 View Collections")
        print("  [2] ➕ Create Collection")
        print("  [3] 🔖 View Bookmarks")
        print("  [4] 📖 Reading History")
        print("  [5] 📊 Statistics")
        print("  [0] ↩️  Back")

        choice = input("\n  Select: ").strip()

        if choice == "1":
            view_collections_cli(manager)
        elif choice == "2":
            create_collection_cli(manager)
        elif choice == "3":
            view_bookmarks_cli(manager)
        elif choice == "4":
            view_history_cli(manager)
        elif choice == "5":
            view_stats_cli(manager)
        elif choice == "0":
            break


def view_collections_cli(manager: CollectionManager):
    """View collections in CLI."""
    collections = manager.list_collections()

    print("\n" + "-" * 50)
    print("  YOUR COLLECTIONS")
    print("-" * 50)

    if not collections:
        print("  No collections yet. Create one!")
        input("\n  Press Enter to continue...")
        return

    for i, col in enumerate(collections, 1):
        print(f"\n  [{i}] {col.icon} {col.name}")
        print(f"      {col.description[:50] if col.description else 'No description'}")
        print(f"      📊 {col.article_count} articles")

    choice = input("\n  Enter number to view, or 0 to go back: ").strip()

    if choice.isdigit() and 0 < int(choice) <= len(collections):
        col = collections[int(choice) - 1]
        view_collection_detail_cli(manager, col)


def view_collection_detail_cli(manager: CollectionManager, collection: Collection):
    """View collection details."""
    items = manager.get_collection_items(collection.id)

    print("\n" + "=" * 60)
    print(f"  {collection.icon} {collection.name}")
    print("=" * 60)
    print(f"  {collection.description}")
    print(f"  📊 {len(items)} articles\n")

    for i, item in enumerate(items[:20], 1):
        article = item.get("article", {})
        title = article.get("title", "Unknown")[:45]
        read = "✓" if item.get("is_read") else " "
        star = "⭐" if item.get("is_starred") else "  "

        print(f"  [{read}] {i:2}. {star} {title}...")

    if len(items) > 20:
        print(f"\n  ... and {len(items) - 20} more")

    input("\n  Press Enter to continue...")


def create_collection_cli(manager: CollectionManager):
    """Create collection in CLI."""
    print("\n" + "-" * 50)
    print("  CREATE NEW COLLECTION")
    print("-" * 50)

    name = input("\n  Collection name: ").strip()
    if not name:
        print("  ❌ Name required")
        return

    description = input("  Description (optional): ").strip()

    icons = ["📁", "👽", "📰", "🔮", "⭐", "🎯", "📚", "🔬"]
    print(f"\n  Icons: {' '.join(f'[{i}]{ic}' for i, ic in enumerate(icons, 1))}")
    icon_choice = input("  Choose icon (1-8) or Enter for default: ").strip()

    icon = (
        icons[int(icon_choice) - 1]
        if icon_choice.isdigit() and 0 < int(icon_choice) <= len(icons)
        else "📁"
    )

    collection_id = manager.create_collection(name, description, icon)
    print(f"\n  ✅ Created collection '{name}' (ID: {collection_id})")

    input("\n  Press Enter to continue...")


def view_bookmarks_cli(manager: CollectionManager):
    """View bookmarks in CLI."""
    bookmarks = manager.get_bookmarks(30)

    print("\n" + "-" * 50)
    print("  🔖 YOUR BOOKMARKS")
    print("-" * 50)

    if not bookmarks:
        print("  No bookmarks yet.")
        input("\n  Press Enter to continue...")
        return

    for i, bm in enumerate(bookmarks, 1):
        article = bm.get("article", {})
        title = article.get("title", "Unknown")[:50]
        date = bm.get("created_at", "")[:10]

        print(f"\n  {i}. {title}...")
        print(f"     📅 {date}")
        if bm.get("notes"):
            print(f"     📝 {bm['notes'][:40]}...")

    input("\n  Press Enter to continue...")


def view_history_cli(manager: CollectionManager):
    """View reading history in CLI."""
    history = manager.get_reading_history(20)

    print("\n" + "-" * 50)
    print("  📖 READING HISTORY")
    print("-" * 50)

    if not history:
        print("  No reading history yet.")
        input("\n  Press Enter to continue...")
        return

    for item in history:
        article = item.get("article", {})
        title = article.get("title", "Unknown")[:45]
        last_read = item.get("last_read", "")[:10]
        count = item.get("read_count", 1)

        print(f"\n  • {title}...")
        print(f"    Last: {last_read} | Read {count}x")

    input("\n  Press Enter to continue...")


def view_stats_cli(manager: CollectionManager):
    """View stats in CLI."""
    stats = manager.get_stats()

    print("\n" + "-" * 50)
    print("  📊 STATISTICS")
    print("-" * 50)

    print(f"\n  📁 Collections:     {stats['total_collections']}")
    print(f"  📄 Items saved:     {stats['total_items_in_collections']}")
    print(f"  🔖 Bookmarks:       {stats['total_bookmarks']}")
    print(f"  📖 Articles read:   {stats['unique_articles_read']}")

    total_mins = stats["total_reading_seconds"] // 60
    print(f"  ⏱️  Reading time:    {total_mins} minutes")

    if stats["top_collections"]:
        print("\n  📁 Top Collections:")
        for col in stats["top_collections"]:
            print(f"     • {col['name']}: {col['count']} articles")

    input("\n  Press Enter to continue...")


# =============================================================================
# MAIN (Testing)
# =============================================================================

if __name__ == "__main__":
    print("XENODATA Collections Test")
    print("=" * 50)

    manager = CollectionManager()

    # Create test collection
    print("\n📁 Creating test collection...")
    col_id = manager.create_collection(
        "UFO Research", "Important UFO sightings and evidence", "👽"
    )
    print(f"  Created: {col_id}")

    # List collections
    print("\n📋 Collections:")
    for col in manager.list_collections():
        print(f"  {col.icon} {col.name} ({col.article_count} items)")

    # Stats
    print("\n📊 Statistics:")
    stats = manager.get_stats()
    print(f"  Collections: {stats['total_collections']}")
    print(f"  Bookmarks: {stats['total_bookmarks']}")

    print("\n✅ Test completed!")

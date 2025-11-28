#!/usr/bin/env python3
"""
XENODATA Storage CLI
====================
Command-line interface for storage management operations.

Usage:
    python storage_cli.py export csv           # Export to CSV
    python storage_cli.py export markdown      # Export to Markdown
    python storage_cli.py export html          # Export to HTML
    python storage_cli.py search "ufo alien"   # Full-text search
    python storage_cli.py stats                # Show database stats
    python storage_cli.py backup               # Create backup
    python storage_cli.py cleanup              # Remove duplicates
    python storage_cli.py archive 30           # Archive articles older than 30 days
    python storage_cli.py vacuum               # Optimize database
"""

import sys
import argparse
from pathlib import Path

# Add project root to path
_project_root = Path(__file__).parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from src.utils.storage import (
    export_to_csv,
    export_to_markdown,
    export_to_html,
    search_fts,
    init_fts,
    rebuild_fts_index,
    get_scrape_stats,
    get_database_size,
    create_backup,
    remove_duplicates,
    remove_old_articles,
    archive_old_data,
    vacuum_database,
    get_recent_articles,
)
from config import OUTPUT_FILE, DB_PATH


def cmd_export(args):
    """Handle export commands."""
    format_type = args.format.lower()

    if format_type == "csv":
        path = export_to_csv(source_filter=args.source)
        print(f"✓ Exported to CSV: {path}")

    elif format_type in ("md", "markdown"):
        path = export_to_markdown(source_filter=args.source, limit=args.limit)
        print(f"✓ Exported to Markdown: {path}")

    elif format_type == "html":
        path = export_to_html(source_filter=args.source, limit=args.limit)
        print(f"✓ Exported to HTML: {path}")

    else:
        print(f"Unknown format: {format_type}")
        print("Available formats: csv, markdown/md, html")


def cmd_search(args):
    """Handle search commands."""
    query = " ".join(args.query)

    if not query:
        print("Please provide a search query")
        return

    print(f"🔍 Searching for: {query}\n")

    # Initialize FTS if needed
    init_fts()

    results = search_fts(query, limit=args.limit, highlight=True)

    if not results:
        print("No results found.")
        return

    print(f"Found {len(results)} results:\n")

    for i, article in enumerate(results, 1):
        title = article.get("title_highlight", article.get("title", "Untitled"))
        source = article.get("source_name", "Unknown")
        url = article.get("url", "")
        snippet = article.get("content_snippet", "")

        print(f"{i}. {title}")
        print(f"   Source: {source}")
        print(f"   URL: {url}")
        if snippet:
            print(f"   ...{snippet}...")
        print()


def cmd_stats(args):
    """Show database statistics."""
    print("📊 XENODATA Database Statistics\n")
    print("=" * 50)

    # Get stats
    stats = get_scrape_stats()
    sizes = get_database_size()

    print(f"\n📁 Storage Sizes:")
    if sizes.get("main_db_mb"):
        print(f"   SQLite DB: {sizes['main_db_mb']} MB")
    if sizes.get("json_db_mb"):
        print(f"   JSON DB: {sizes['json_db_mb']} MB")

    print(f"\n📰 Articles:")
    print(f"   Total: {stats.get('total_articles', 0)}")
    print(f"   Unique Domains: {stats.get('unique_domains', 0)}")

    print(f"\n📡 By Source:")
    for source, count in stats.get("by_source", {}).items():
        print(f"   {source}: {count}")

    print(f"\n🕐 Recent Scrape Runs:")
    for run in stats.get("recent_runs", [])[:5]:
        timestamp, source, found, new, status, _error = run
        status_icon = "✓" if status == "success" else "✗"
        print(f"   {status_icon} {timestamp[:16]} | {source}: {new} new/{found} found")


def cmd_backup(args):
    """Create database backup."""
    print("💾 Creating backups...\n")

    if DB_PATH.exists():
        backup = create_backup(DB_PATH)
        if backup:
            print(f"✓ SQLite backup: {backup}")
        else:
            print("✗ SQLite backup failed")

    if OUTPUT_FILE.exists():
        backup = create_backup(OUTPUT_FILE)
        if backup:
            print(f"✓ JSON backup: {backup}")
        else:
            print("✗ JSON backup failed")


def cmd_cleanup(args):
    """Clean up database."""
    print("🧹 Cleaning up database...\n")

    removed = remove_duplicates()
    print(f"✓ Removed {removed} duplicate articles")

    if args.vacuum:
        vacuum_database()
        print("✓ Database vacuumed")


def cmd_archive(args):
    """Archive old articles."""
    days = args.days

    print(f"📦 Archiving articles older than {days} days...\n")

    archive_path = archive_old_data(days)

    if archive_path:
        print(f"✓ Archived to: {archive_path}")

        if args.delete:
            removed = remove_old_articles(days)
            print(f"✓ Deleted {removed} old articles from database")
    else:
        print("No articles to archive.")


def cmd_rebuild_index(args):
    """Rebuild FTS index."""
    print("🔧 Rebuilding full-text search index...")
    rebuild_fts_index()
    print("✓ FTS index rebuilt")


def cmd_recent(args):
    """Show recent articles."""
    articles = get_recent_articles(args.limit)

    print(f"📰 Last {len(articles)} Articles\n")

    for i, article in enumerate(articles, 1):
        title = article.get("title", "Untitled")[:60]
        source = article.get("source_name", "Unknown")
        date = article.get("scraped_at", "")[:10]

        print(f"{i:2}. [{source}] {title}")
        print(f"     {date} | {article.get('url', '')[:50]}...")
        print()


def main():
    parser = argparse.ArgumentParser(
        description="XENODATA Storage Management CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Export command
    export_parser = subparsers.add_parser("export", help="Export articles")
    export_parser.add_argument(
        "format", choices=["csv", "markdown", "md", "html"], help="Export format"
    )
    export_parser.add_argument("--source", "-s", help="Filter by source name")
    export_parser.add_argument(
        "--limit", "-l", type=int, default=100, help="Max articles (default: 100)"
    )

    # Search command
    search_parser = subparsers.add_parser("search", help="Search articles")
    search_parser.add_argument("query", nargs="+", help="Search query")
    search_parser.add_argument(
        "--limit", "-l", type=int, default=20, help="Max results (default: 20)"
    )

    # Stats command
    subparsers.add_parser("stats", help="Show database statistics")

    # Backup command
    subparsers.add_parser("backup", help="Create database backups")

    # Cleanup command
    cleanup_parser = subparsers.add_parser("cleanup", help="Clean up database")
    cleanup_parser.add_argument(
        "--vacuum", "-v", action="store_true", help="Also vacuum database"
    )

    # Archive command
    archive_parser = subparsers.add_parser("archive", help="Archive old articles")
    archive_parser.add_argument(
        "days",
        type=int,
        default=30,
        nargs="?",
        help="Archive articles older than N days (default: 30)",
    )
    archive_parser.add_argument(
        "--delete",
        "-d",
        action="store_true",
        help="Delete archived articles from database",
    )

    # Rebuild index command
    subparsers.add_parser("rebuild-index", help="Rebuild FTS search index")

    # Recent articles command
    recent_parser = subparsers.add_parser("recent", help="Show recent articles")
    recent_parser.add_argument(
        "--limit", "-l", type=int, default=10, help="Number of articles (default: 10)"
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    # Route to command handler
    handlers = {
        "export": cmd_export,
        "search": cmd_search,
        "stats": cmd_stats,
        "backup": cmd_backup,
        "cleanup": cmd_cleanup,
        "archive": cmd_archive,
        "rebuild-index": cmd_rebuild_index,
        "recent": cmd_recent,
    }

    handler = handlers.get(args.command)
    if handler:
        handler(args)


if __name__ == "__main__":
    main()

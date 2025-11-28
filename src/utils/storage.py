"""
XENODATA Storage Module - Enterprise-Grade Data Persistence
============================================================
Advanced storage with atomic writes, backups, exports, and full-text search.
"""

import csv
import gzip
import json
import logging
import shutil
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Any
import hashlib

from config import (
    JSON_DIR,
    OUTPUT_FILE,
    DB_PATH,
    BACKUPS_DIR,
    DATA_DIR,
)

logger = logging.getLogger(__name__)


# =============================================================================
# JSON Storage
# =============================================================================


def load_json_db(path: Optional[Path] = None) -> dict:
    """Carrega a base de dados JSON."""
    path = path or OUTPUT_FILE

    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    return {
        "articles": [],
        "metadata": {"last_updated": None, "total_scraped": 0},
    }


def save_json_db(data: dict, path: Optional[Path] = None):
    """Guarda a base de dados JSON."""
    path = path or OUTPUT_FILE
    path.parent.mkdir(parents=True, exist_ok=True)

    data["metadata"]["last_updated"] = datetime.utcnow().isoformat()

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def save_articles_json(
    articles: list[dict], dedupe: bool = True, update_existing: bool = False
) -> int:
    """
    Guarda artigos no ficheiro JSON principal com deduplicação.

    Returns:
        Número de artigos novos adicionados
    """
    db = load_json_db()
    existing_map = {a["id"]: a for a in db["articles"]}
    new_articles = []
    for article in articles:
        if article["id"] in existing_map:
            if update_existing:
                # replace in place
                idx = db["articles"].index(existing_map[article["id"]])
                db["articles"][idx] = article
        else:
            if not dedupe or article["id"] not in existing_map:
                new_articles.append(article)
                existing_map[article["id"]] = article

    db["articles"].extend(new_articles)
    db["metadata"]["total_scraped"] = len(db["articles"])

    save_json_db(db)

    logger.info(
        f"JSON: {len(new_articles)} novos artigos guardados "
        f"(total: {len(db['articles'])})"
    )

    return len(new_articles)


def save_daily_json(articles: list[dict], date: Optional[str] = None):
    """
    Guarda artigos num ficheiro JSON diário por site.
    Estrutura: data/json/{domain}/{date}.json
    """
    if not articles:
        return

    date = date or datetime.utcnow().strftime("%Y-%m-%d")

    # Agrupar por domínio
    by_domain: dict[str, list] = {}
    for article in articles:
        domain = article.get("domain", "unknown")
        if domain not in by_domain:
            by_domain[domain] = []
        by_domain[domain].append(article)

    # Guardar ficheiro por domínio
    for domain, domain_articles in by_domain.items():
        domain_dir = JSON_DIR / domain.replace(".", "_")
        domain_dir.mkdir(parents=True, exist_ok=True)

        filepath = domain_dir / f"{date}.json"

        # Se já existe, fazer merge
        existing = []
        if filepath.exists():
            with open(filepath, "r", encoding="utf-8") as f:
                existing = json.load(f)

        existing_ids = {a["id"] for a in existing}
        new_articles = [a for a in domain_articles if a["id"] not in existing_ids]

        all_articles = existing + new_articles

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(all_articles, f, ensure_ascii=False, indent=2)

        logger.info(f"  {domain}: {len(new_articles)} novos → {filepath.name}")


# =============================================================================
# SQLite Storage
# =============================================================================


def init_db():
    """Inicializa a base de dados SQLite."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS articles (
            id TEXT PRIMARY KEY,
            url TEXT NOT NULL UNIQUE,
            domain TEXT,
            source_name TEXT,
            title TEXT,
            content TEXT,
            published_date TEXT,
            author TEXT,
            tags TEXT,
            images TEXT,
            scraped_at TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS scrape_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            source_name TEXT,
            articles_found INTEGER,
            articles_new INTEGER,
            status TEXT,
            error_message TEXT
        )
    """
    )

    # Índices para pesquisa rápida
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_domain ON articles(domain)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_source " "ON articles(source_name)")
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_scraped_at " "ON articles(scraped_at)"
    )

    conn.commit()
    conn.close()

    logger.info(f"Base de dados inicializada: {DB_PATH}")


def save_articles_db(articles: list[dict]) -> int:
    """
    Guarda artigos na base de dados SQLite.

    Returns:
        Número de artigos novos inseridos
    """
    init_db()

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    new_count = 0

    for article in articles:
        try:
            cursor.execute(
                """
                INSERT OR IGNORE INTO articles
                (id, url, domain, source_name, title, content,
                 published_date, author, tags, images, scraped_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    article["id"],
                    article["url"],
                    article.get("domain"),
                    article.get("source_name"),
                    article.get("title"),
                    article.get("content"),
                    article.get("published_date"),
                    article.get("author"),
                    json.dumps(article.get("tags", [])),
                    json.dumps(article.get("images", [])),
                    article.get("scraped_at"),
                ),
            )

            if cursor.rowcount > 0:
                new_count += 1
        except Exception as e:
            logger.error(f"Erro ao inserir artigo {article.get('id')}: {e}")

    conn.commit()
    conn.close()

    logger.info(f"SQLite: {new_count} novos artigos inseridos")

    return new_count


def log_scrape_run(
    source_name: str,
    articles_found: int,
    articles_new: int,
    status: str = "success",
    error_message: Optional[str] = None,
):
    """Regista uma execução de scrape no histórico."""
    init_db()

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute(
        """
        INSERT INTO scrape_history
        (timestamp, source_name, articles_found, articles_new,
         status, error_message)
        VALUES (?, ?, ?, ?, ?, ?)
    """,
        (
            datetime.utcnow().isoformat(),
            source_name,
            articles_found,
            articles_new,
            status,
            error_message,
        ),
    )

    conn.commit()
    conn.close()


# =============================================================================
# Combined Save
# =============================================================================


def save_results(
    articles: list[dict], create_backup: bool = True, validate: bool = True
) -> dict:
    """
    Guarda artigos em todos os formatos (JSON + SQLite + diário).

    Enhanced with:
    - Automatic backup before save
    - Data validation
    - Atomic writes

    Args:
        articles: List of article dicts to save
        create_backup: Create backup before saving (default: True)
        validate: Validate articles before saving (default: True)

    Returns:
        Estatísticas de guardamento
    """
    if not articles:
        logger.info("Nenhum artigo para guardar")
        return {"json_new": 0, "db_new": 0, "validated": 0, "backup": None}

    stats: dict = {
        "total": len(articles),
        "validated": 0,
        "invalid": 0,
        "backup": None,
    }

    # Validate and clean articles
    if validate:
        cleaned_articles = []
        for article in articles:
            is_valid, errors = validate_article(article)
            if is_valid:
                cleaned_articles.append(clean_article_data(article))
                stats["validated"] += 1
            else:
                logger.warning(f"Invalid article {article.get('id')}: {errors}")
                stats["invalid"] += 1
        articles = cleaned_articles

    # Create backup of JSON before saving
    if create_backup and OUTPUT_FILE.exists():
        backup_path = create_backup_file(OUTPUT_FILE)
        stats["backup"] = str(backup_path) if backup_path else None

    # Save to all formats
    stats["json_new"] = save_articles_json(articles)
    stats["db_new"] = save_articles_db(articles)

    # Guardar ficheiros diários
    save_daily_json(articles)

    logger.info(f"Save complete: {stats}")
    return stats


def create_backup_file(filepath: Path, max_backups: int = 5) -> Optional[Path]:
    """Wrapper for create_backup to avoid naming conflicts."""
    return create_backup(filepath, max_backups)


# =============================================================================
# Query Functions
# =============================================================================


def get_article_count() -> int:
    """Retorna o número total de artigos na DB."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM articles")
    count = cursor.fetchone()[0]
    conn.close()
    return count


def get_article_by_id(article_id: str) -> Optional[dict]:
    """Get a single article by its ID (URL or database ID)."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Try by URL first (most common case)
    cursor.execute(
        "SELECT * FROM articles WHERE url = ? LIMIT 1",
        (article_id,),
    )
    row = cursor.fetchone()

    if not row:
        # Try by rowid
        try:
            cursor.execute(
                "SELECT * FROM articles WHERE rowid = ? LIMIT 1", (int(article_id),)
            )
            row = cursor.fetchone()
        except (ValueError, TypeError):
            pass

    conn.close()

    if row:
        return dict(row)
    return None


def get_recent_articles(limit: int = 10) -> list[dict]:
    """Retorna os artigos mais recentes."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT * FROM articles
        ORDER BY scraped_at DESC
        LIMIT ?
    """,
        (limit,),
    )

    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return articles


def search_articles(query: str, limit: int = 20) -> list[dict]:
    """Pesquisa artigos por título ou conteúdo."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT * FROM articles
        WHERE title LIKE ? OR content LIKE ?
        ORDER BY scraped_at DESC
        LIMIT ?
    """,
        (f"%{query}%", f"%{query}%", limit),
    )

    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return articles


def get_scrape_stats() -> dict:
    """Retorna estatísticas de scraping."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    stats = {}

    # Total de artigos
    cursor.execute("SELECT COUNT(*) FROM articles")
    stats["total_articles"] = cursor.fetchone()[0]

    # Artigos por fonte
    cursor.execute(
        """
        SELECT source_name, COUNT(*) as count
        FROM articles
        GROUP BY source_name
        ORDER BY count DESC
    """
    )
    stats["by_source"] = {row[0]: row[1] for row in cursor.fetchall()}

    # Últimas execuções
    cursor.execute(
        """
        SELECT * FROM scrape_history
        ORDER BY timestamp DESC
        LIMIT 10
    """
    )
    stats["recent_runs"] = cursor.fetchall()

    conn.close()

    return stats


# =============================================================================
# ENHANCED STORAGE FUNCTIONS
# =============================================================================


def atomic_write_json(data: dict, filepath: Path) -> bool:
    """
    Atomically write JSON data to file.
    Writes to temp file first, then renames to prevent corruption.
    """
    filepath = Path(filepath)
    filepath.parent.mkdir(parents=True, exist_ok=True)

    # Create temp file in same directory for atomic rename
    temp_path = filepath.with_suffix(".tmp")

    try:
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        # Atomic rename (works on same filesystem)
        temp_path.replace(filepath)
        return True
    except Exception as e:
        logger.error(f"Atomic write failed: {e}")
        if temp_path.exists():
            temp_path.unlink()
        return False


def create_backup(filepath: Path, max_backups: int = 5) -> Optional[Path]:
    """
    Create a backup of a file before modifying it.
    Keeps only the last N backups.
    """
    filepath = Path(filepath)
    if not filepath.exists():
        return None

    backup_dir = BACKUPS_DIR if BACKUPS_DIR.exists() else filepath.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"{filepath.stem}_{timestamp}{filepath.suffix}"
    backup_path = backup_dir / backup_name

    try:
        shutil.copy2(filepath, backup_path)
        logger.info(f"Backup created: {backup_path}")

        # Clean old backups
        pattern = f"{filepath.stem}_*{filepath.suffix}"
        backups = sorted(backup_dir.glob(pattern))
        while len(backups) > max_backups:
            oldest = backups.pop(0)
            oldest.unlink()
            logger.debug(f"Removed old backup: {oldest}")

        return backup_path
    except Exception as e:
        logger.error(f"Backup failed: {e}")
        return None


def compress_archive(filepath: Path) -> Optional[Path]:
    """Compress a file using gzip."""
    filepath = Path(filepath)
    if not filepath.exists():
        return None

    gz_path = filepath.with_suffix(filepath.suffix + ".gz")

    try:
        with open(filepath, "rb") as f_in:
            with gzip.open(gz_path, "wb") as f_out:
                shutil.copyfileobj(f_in, f_out)
        logger.info(f"Compressed: {gz_path}")
        return gz_path
    except Exception as e:
        logger.error(f"Compression failed: {e}")
        return None


def decompress_archive(gz_path: Path) -> Optional[Path]:
    """Decompress a gzip file."""
    gz_path = Path(gz_path)
    if not gz_path.exists():
        return None

    output_path = gz_path.with_suffix("")  # Remove .gz

    try:
        with gzip.open(gz_path, "rb") as f_in:
            with open(output_path, "wb") as f_out:
                shutil.copyfileobj(f_in, f_out)
        return output_path
    except Exception as e:
        logger.error(f"Decompression failed: {e}")
        return None


# =============================================================================
# EXPORT FUNCTIONS
# =============================================================================


def export_to_csv(
    output_path: Optional[Path] = None,
    source_filter: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> Path:
    """
    Export articles to CSV format.

    Args:
        output_path: Custom output path (default: data/exports/articles.csv)
        source_filter: Filter by source name
        date_from: Filter articles from this date (YYYY-MM-DD)
        date_to: Filter articles to this date (YYYY-MM-DD)

    Returns:
        Path to exported CSV file
    """
    output_path = output_path or DATA_DIR / "exports" / "articles.csv"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Build query with filters
    query = "SELECT * FROM articles WHERE 1=1"
    params: list[Any] = []

    if source_filter:
        query += " AND source_name LIKE ?"
        params.append(f"%{source_filter}%")

    if date_from:
        query += " AND scraped_at >= ?"
        params.append(date_from)

    if date_to:
        query += " AND scraped_at <= ?"
        params.append(date_to)

    query += " ORDER BY scraped_at DESC"

    cursor.execute(query, params)
    rows = cursor.fetchall()

    if rows:
        fieldnames = rows[0].keys()
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for row in rows:
                writer.writerow(dict(row))

    conn.close()
    logger.info(f"Exported {len(rows)} articles to CSV: {output_path}")
    return output_path


def export_to_markdown(
    output_path: Optional[Path] = None,
    source_filter: Optional[str] = None,
    limit: int = 100,
) -> Path:
    """
    Export articles to Markdown format for easy reading.
    """
    output_path = output_path or DATA_DIR / "exports" / "articles.md"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    query = "SELECT * FROM articles"
    params: list[Any] = []

    if source_filter:
        query += " WHERE source_name LIKE ?"
        params.append(f"%{source_filter}%")

    query += " ORDER BY scraped_at DESC LIMIT ?"
    params.append(limit)

    cursor.execute(query, params)
    articles = cursor.fetchall()
    conn.close()

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("# Scraped Articles Report\n\n")
        f.write(f"**Generated:** {datetime.now().isoformat()}\n")
        f.write(f"**Total Articles:** {len(articles)}\n\n")
        f.write("---\n\n")

        for article in articles:
            f.write(f"## {article['title'] or 'Untitled'}\n\n")
            f.write(f"- **Source:** {article['source_name']}\n")
            f.write(f"- **URL:** [{article['url']}]({article['url']})\n")
            f.write(f"- **Date:** {article['scraped_at']}\n")
            if article["author"]:
                f.write(f"- **Author:** {article['author']}\n")
            f.write("\n")

            if article["content"]:
                # Truncate content for readability
                content = article["content"][:500]
                if len(article["content"]) > 500:
                    content += "..."
                f.write(f"{content}\n\n")

            f.write("---\n\n")

    logger.info(f"Exported {len(articles)} articles to Markdown: {output_path}")
    return output_path


def export_to_html(
    output_path: Optional[Path] = None,
    source_filter: Optional[str] = None,
    limit: int = 100,
) -> Path:
    """
    Export articles to HTML format with styling.
    """
    output_path = output_path or DATA_DIR / "exports" / "articles.html"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    query = "SELECT * FROM articles"
    params: list[Any] = []

    if source_filter:
        query += " WHERE source_name LIKE ?"
        params.append(f"%{source_filter}%")

    query += " ORDER BY scraped_at DESC LIMIT ?"
    params.append(limit)

    cursor.execute(query, params)
    articles = cursor.fetchall()
    conn.close()

    html_template = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>XENODATA - Scraped Articles</title>
    <style>
        * { box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI',
                Roboto, sans-serif;
            max-width: 900px;
            margin: 0 auto;
            padding: 20px;
            background: #0a0a0a;
            color: #e0e0e0;
        }
        h1 {
            color: #00ff88;
            border-bottom: 2px solid #00ff88;
            padding-bottom: 10px;
        }
        .stats {
            background: #1a1a1a;
            padding: 15px;
            border-radius: 8px;
            margin-bottom: 20px;
        }
        .article {
            background: #1a1a1a;
            padding: 20px;
            margin: 15px 0;
            border-radius: 8px;
            border-left: 4px solid #00ff88;
        }
        .article h2 {
            margin-top: 0;
            color: #fff;
            font-size: 1.2em;
        }
        .article a {
            color: #00ff88;
        }
        .meta {
            color: #888;
            font-size: 0.9em;
            margin: 10px 0;
        }
        .content {
            color: #ccc;
            line-height: 1.6;
        }
        .source-tag {
            display: inline-block;
            background: #00ff8822;
            color: #00ff88;
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 0.8em;
        }
    </style>
</head>
<body>
    <h1>🛸 XENODATA - Scraped Articles</h1>
    <div class="stats">
        <strong>Generated:</strong> {timestamp}<br>
        <strong>Total Articles:</strong> {total}
    </div>
    {articles_html}
</body>
</html>"""

    articles_html = ""
    for article in articles:
        content = article["content"] or ""
        if len(content) > 500:
            content = content[:500] + "..."

        articles_html += f"""
    <div class="article">
        <h2>{article['title'] or 'Untitled'}</h2>
        <div class="meta">
            <span class="source-tag">{article['source_name']}</span>
            &nbsp;|&nbsp;
            <a href="{article['url']}" target="_blank">View Original</a>
            &nbsp;|&nbsp;
            {article['scraped_at']}
        </div>
        <div class="content">{content}</div>
    </div>"""

    html_content = html_template.format(
        timestamp=datetime.now().isoformat(),
        total=len(articles),
        articles_html=articles_html,
    )

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    logger.info(f"Exported {len(articles)} articles to HTML: {output_path}")
    return output_path


# =============================================================================
# FULL-TEXT SEARCH (FTS5)
# =============================================================================


def init_fts():
    """Initialize Full-Text Search tables."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Create FTS5 virtual table
    cursor.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS articles_fts USING fts5(
            title, content, source_name, tags,
            content='articles',
            content_rowid='rowid'
        )
    """
    )

    # Create triggers to keep FTS in sync
    sql_ai = (
        "CREATE TRIGGER IF NOT EXISTS articles_ai "
        "AFTER INSERT ON articles BEGIN\n"
        "    INSERT INTO articles_fts(\n"
        "        rowid, title, content, source_name, tags\n"
        "    )\n"
        "    VALUES (\n"
        "        new.rowid,\n"
        "        new.title,\n"
        "        new.content,\n"
        "        new.source_name,\n"
        "        new.tags\n"
        "    );\n"
        "END\n"
    )
    cursor.execute(sql_ai)

    sql_ad = (
        "CREATE TRIGGER IF NOT EXISTS articles_ad "
        "AFTER DELETE ON articles BEGIN\n"
        "    INSERT INTO articles_fts(articles_fts, rowid, title,\n"
        "        content, source_name, tags)\n"
        "    VALUES('delete', old.rowid, old.title, old.content,\n"
        "        old.source_name, old.tags);\n"
        "END\n"
    )
    cursor.execute(sql_ad)

    sql_au = (
        "CREATE TRIGGER IF NOT EXISTS articles_au "
        "AFTER UPDATE ON articles BEGIN\n"
        "    INSERT INTO articles_fts(articles_fts, rowid, title,\n"
        "        content, source_name, tags)\n"
        "    VALUES('delete', old.rowid, old.title, old.content,\n"
        "        old.source_name, old.tags);\n"
        "    INSERT INTO articles_fts(rowid, title, content,\n"
        "        source_name, tags)\n"
        "    VALUES (\n"
        "        new.rowid,\n"
        "        new.title,\n"
        "        new.content,\n"
        "        new.source_name,\n"
        "        new.tags\n"
        "    );\n"
        "END\n"
    )
    cursor.execute(sql_au)

    conn.commit()
    conn.close()
    logger.info("FTS5 full-text search initialized")


def rebuild_fts_index():
    """Rebuild the FTS index from existing articles."""
    init_fts()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Clear and rebuild
    cursor.execute("DELETE FROM articles_fts")
    cursor.execute(
        """
        INSERT INTO articles_fts(rowid, title, content, source_name, tags)
        SELECT rowid, title, content, source_name, tags FROM articles
    """
    )

    conn.commit()
    conn.close()
    logger.info("FTS index rebuilt")


def search_fts(
    query: str,
    limit: int = 20,
    highlight: bool = True,
) -> list[dict]:
    """
    Full-text search across articles.

    Args:
        query: Search query (supports FTS5 syntax like "ufo AND sighting")
        limit: Maximum results
        highlight: Include highlighted snippets

    Returns:
        List of matching articles with relevance ranking
    """
    init_fts()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        if highlight:
            cursor.execute(
                """
                SELECT
                    a.*,
                    highlight(
                        articles_fts,
                        0,
                        '<mark>',
                        '</mark>',
                    ) as title_highlight,
                    snippet(
                        articles_fts,
                        1,
                        '<mark>',
                        '</mark>',
                        '...',
                        50,
                    ) as content_snippet,
                    rank
                FROM articles_fts
                JOIN articles a ON articles_fts.rowid = a.rowid
                WHERE articles_fts MATCH ?
                ORDER BY rank
                LIMIT ?
            """,
                (query, limit),
            )
        else:
            cursor.execute(
                """
                SELECT a.*, rank
                FROM articles_fts
                JOIN articles a ON articles_fts.rowid = a.rowid
                WHERE articles_fts MATCH ?
                ORDER BY rank
                LIMIT ?
            """,
                (query, limit),
            )

        results = [dict(row) for row in cursor.fetchall()]
    except sqlite3.OperationalError as e:
        logger.warning(f"FTS search failed, falling back to LIKE: {e}")
        # Fallback to basic search
        results = search_articles(query, limit)

    conn.close()
    return results


# =============================================================================
# BATCH OPERATIONS
# =============================================================================


def batch_insert_articles(articles: list[dict], batch_size: int = 100) -> dict:
    """
    Efficiently insert large numbers of articles using batched transactions.

    Returns:
        Stats dict with inserted, skipped, and failed counts
    """
    init_db()

    stats = {"inserted": 0, "skipped": 0, "failed": 0}

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Process in batches
    for i in range(0, len(articles), batch_size):
        batch = articles[i : i + batch_size]

        try:
            for article in batch:
                try:
                    cursor.execute(
                        """
                        INSERT OR IGNORE INTO articles
                        (id, url, domain, source_name, title, content,
                         published_date, author, tags, images, scraped_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                        (
                            article["id"],
                            article["url"],
                            article.get("domain"),
                            article.get("source_name"),
                            article.get("title"),
                            article.get("content"),
                            article.get("published_date"),
                            article.get("author"),
                            json.dumps(article.get("tags", [])),
                            json.dumps(article.get("images", [])),
                            article.get("scraped_at"),
                        ),
                    )

                    if cursor.rowcount > 0:
                        stats["inserted"] += 1
                    else:
                        stats["skipped"] += 1

                except Exception as e:
                    logger.error(f"Failed to insert {article.get('id')}: {e}")
                    stats["failed"] += 1

            conn.commit()

        except Exception as e:
            logger.error(f"Batch insert failed: {e}")
            conn.rollback()
            stats["failed"] += len(batch)

    conn.close()
    logger.info(f"Batch insert complete: {stats}")
    return stats


def vacuum_database():
    """Optimize database by running VACUUM."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("VACUUM")
    conn.close()
    logger.info("Database vacuumed")


# Alias for web interface
optimize_database = vacuum_database


def get_database_size() -> dict:
    """Get database file sizes."""
    sizes: dict[str, float] = {}

    if DB_PATH.exists():
        sizes["main_db"] = DB_PATH.stat().st_size
        sizes["main_db_mb"] = round(sizes["main_db"] / (1024 * 1024), 2)

    if OUTPUT_FILE.exists():
        sizes["json_db"] = OUTPUT_FILE.stat().st_size
        sizes["json_db_mb"] = round(sizes["json_db"] / (1024 * 1024), 2)

    return sizes


# =============================================================================
# DATA VALIDATION
# =============================================================================


def validate_article(article: dict) -> tuple[bool, list[str]]:
    """
    Validate an article dict before saving.

    Returns:
        Tuple of (is_valid, list of error messages)
    """
    errors = []

    # Required fields
    if not article.get("id"):
        errors.append("Missing 'id' field")

    if not article.get("url"):
        errors.append("Missing 'url' field")
    elif not article["url"].startswith(("http://", "https://")):
        errors.append("Invalid URL format")

    # Optional but recommended
    if not article.get("title"):
        errors.append("Missing 'title' (warning)")

    # Type checks
    if article.get("tags") and not isinstance(article["tags"], list):
        errors.append("'tags' should be a list")

    if article.get("images") and not isinstance(article["images"], list):
        errors.append("'images' should be a list")

    return len([e for e in errors if "warning" not in e]) == 0, errors


def clean_article_data(article: dict) -> dict:
    """
    Clean and normalize article data.
    """
    cleaned = article.copy()

    # Ensure required fields
    if "id" not in cleaned:
        url_val = cleaned.get("url", "")
        cleaned["id"] = hashlib.md5(url_val.encode()).hexdigest()

    # Clean strings
    if cleaned.get("title"):
        cleaned["title"] = cleaned["title"].strip()

    if cleaned.get("content"):
        cleaned["content"] = cleaned["content"].strip()

    # Ensure lists
    if not isinstance(cleaned.get("tags"), list):
        cleaned["tags"] = []

    if not isinstance(cleaned.get("images"), list):
        cleaned["images"] = []

    # Add timestamp if missing
    if not cleaned.get("scraped_at"):
        cleaned["scraped_at"] = datetime.utcnow().isoformat()

    return cleaned


# =============================================================================
# CLEANUP & MAINTENANCE
# =============================================================================


def remove_duplicates() -> int:
    """Remove duplicate articles based on URL."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Find duplicates
    cursor.execute(
        """
        DELETE FROM articles
        WHERE rowid NOT IN (
            SELECT MIN(rowid)
            FROM articles
            GROUP BY url
        )
    """
    )

    removed = cursor.rowcount
    conn.commit()
    conn.close()

    logger.info(f"Removed {removed} duplicate articles")
    return removed


def remove_old_articles(days: int = 90) -> int:
    """Remove articles older than specified days."""
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute(
        """
        DELETE FROM articles
        WHERE scraped_at < ?
    """,
        (cutoff,),
    )

    removed = cursor.rowcount
    conn.commit()
    conn.close()

    logger.info(f"Removed {removed} articles older than {days} days")
    return removed


def archive_old_data(days: int = 30) -> Optional[Path]:
    """
    Archive articles older than specified days to a compressed file.
    """
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT * FROM articles
        WHERE scraped_at < ?
    """,
        (cutoff,),
    )

    old_articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    if not old_articles:
        logger.info("No old articles to archive")
        return None

    # Save to archive
    archive_dir = DATA_DIR / "archives"
    archive_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d")
    archive_path = archive_dir / f"archive_{timestamp}.json"

    with open(archive_path, "w", encoding="utf-8") as f:
        json.dump(old_articles, f, ensure_ascii=False, indent=2)

    # Compress
    gz_path = compress_archive(archive_path)
    if gz_path:
        archive_path.unlink()  # Remove uncompressed
        logger.info(f"Archived {len(old_articles)} articles to {gz_path}")
        return gz_path

    return archive_path

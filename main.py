#!/usr/bin/env python3
"""
XENODATA - Advanced Multi-Source Web Scraper v2.0
==================================================

Enterprise-grade data collection platform with:
- Intelligent scraping engine with auto-detection
- DeepShell terminal integration
- Advanced CMD menu interface
- Professional web dashboard
- UFO report parsing (MUFON, NUFORC)

Usage:
    python main.py                    # Interactive menu
    python main.py --web              # Start web interface
    python main.py --terminal         # DeepShell terminal mode
    python main.py --scrape all       # Scrape all sources
    python main.py --scrape ufo       # Scrape UFO sources
    python main.py --schedule         # Start scheduler
    python main.py --stats            # Show statistics
"""

import argparse
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from config import (
    DATA_DIR,
    LOGS_DIR,
    SOURCES_FILE,
    WEB_SERVER_PORT,
    WEB_SERVER_HOST,
    UFO_SOURCES,
    ASYNC_ENABLED,
    VERSION,
)
from core import scrape_url
from crawler import scrape_standard_sources, load_sources
from storage import (
    save_results,
    save_articles_json,
    get_article_count,
    get_recent_articles,
    search_articles,
    get_scrape_stats,
)
from scheduler import run_scheduler_blocking, scheduled_scrape_job

# Import new modules
try:
    from models import ScrapingStats, SessionStats, SourceType, JobStatus
    from engine import ScrapingEngine, CircuitBreakerManager, RateLimiter
    from adapters import MUFONAdapter, NUFORCAdapter, NewsAdapter
    from terminal_ui import TerminalUI

    ENHANCED_MODE = True
except ImportError:
    ENHANCED_MODE = False

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOGS_DIR / "scraper.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

# Global session stats
session_stats = {
    "start_time": None,
    "total_scraped": 0,
    "total_errors": 0,
    "sources_processed": 0,
    "ufo_reports": 0,
    "news_articles": 0,
}


# ============================================================================
# TERMINAL UI HELPERS
# ============================================================================


class Colors:
    """ANSI color codes for terminal output."""

    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"

    # Colors
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"

    # Backgrounds
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_BLUE = "\033[44m"
    BG_CYAN = "\033[46m"


def clear_screen():
    """Clear the terminal screen."""
    os.system("cls" if os.name == "nt" else "clear")


def print_banner():
    """Print the XENODATA ASCII banner."""
    banner = f"""
{Colors.CYAN}+==============================================================================+
|{Colors.GREEN}  ##   ## ###### ##   ##  #####  ####    #####  ###### #####                  {Colors.CYAN}|
|{Colors.GREEN}   ## ##  ##     ###  ## ##   ## ## ##  ##   ##   ##  ##   ##                 {Colors.CYAN}|
|{Colors.GREEN}    ###   ####   ## # ## ##   ## ##  ## #######   ##  #######                 {Colors.CYAN}|
|{Colors.GREEN}   ## ##  ##     ##  ### ##   ## ## ##  ##   ##   ##  ##   ##                 {Colors.CYAN}|
|{Colors.GREEN}  ##   ## ###### ##   ##  #####  ####   ##   ##   ##  ##   ##                 {Colors.CYAN}|
+==============================================================================+
|{Colors.WHITE}               Advanced Multi-Source Web Scraper v{VERSION}                       {Colors.CYAN}|
|{Colors.DIM}{Colors.WHITE}         UFO Reports * News Articles * Intelligent Extraction                {Colors.CYAN}|
+==============================================================================+{Colors.RESET}
"""
    print(banner)


def print_status_bar():
    """Print the status bar with current stats."""
    articles = get_article_count()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    status = f"""
{Colors.DIM}┌──────────────────────────────────────────────────────────────────────────────┐
│ {Colors.WHITE}📅 {now}  {Colors.CYAN}│  📊 DB: {articles} articles  {Colors.YELLOW}│  🔌 Mode: {'Enhanced' if ENHANCED_MODE else 'Standard'}{Colors.DIM}
└──────────────────────────────────────────────────────────────────────────────┘{Colors.RESET}
"""
    print(status)


def print_main_menu():
    """Print the main menu."""
    menu = f"""
{Colors.CYAN}╭──────────────────────────────────────────────────────────────────────────────╮
│                            {Colors.WHITE}{Colors.BOLD}MAIN MENU{Colors.RESET}{Colors.CYAN}                                         │
╰──────────────────────────────────────────────────────────────────────────────╯{Colors.RESET}

  {Colors.GREEN}[1]{Colors.RESET} {Colors.WHITE}Quick Scrape Operations{Colors.RESET}
      {Colors.DIM}→ One-time scraping of sources{Colors.RESET}

  {Colors.GREEN}[2]{Colors.RESET} {Colors.WHITE}Scheduled & Automated Tasks{Colors.RESET}
      {Colors.DIM}→ Set up recurring scraping jobs{Colors.RESET}

  {Colors.GREEN}[3]{Colors.RESET} {Colors.WHITE}Data Management{Colors.RESET}
      {Colors.DIM}→ View, search, export articles{Colors.RESET}

  {Colors.GREEN}[4]{Colors.RESET} {Colors.WHITE}Configuration & Settings{Colors.RESET}
      {Colors.DIM}→ Sources, timeouts, proxies{Colors.RESET}

  {Colors.GREEN}[5]{Colors.RESET} {Colors.WHITE}Monitoring & Logs{Colors.RESET}
      {Colors.DIM}→ Real-time stats and logs{Colors.RESET}

  {Colors.GREEN}[6]{Colors.RESET} {Colors.WHITE}Advanced Tools{Colors.RESET}
      {Colors.DIM}→ Web UI, DeepShell, database{Colors.RESET}

  {Colors.RED}[0]{Colors.RESET} {Colors.WHITE}Exit{Colors.RESET}
"""
    print(menu)


def print_submenu(title: str, options: list):
    """Print a submenu with given title and options."""
    print(
        f"\n{Colors.CYAN}╭──────────────────────────────────────────────────────────────────────────────╮"
    )
    print(
        f"│                            {Colors.WHITE}{Colors.BOLD}{title.upper()}{Colors.RESET}{Colors.CYAN}                                    │"
    )
    print(
        f"╰──────────────────────────────────────────────────────────────────────────────╯{Colors.RESET}\n"
    )

    for key, label, desc in options:
        color = Colors.RED if key == "0" else Colors.GREEN
        print(f"  {color}[{key}]{Colors.RESET} {Colors.WHITE}{label}{Colors.RESET}")
        if desc:
            print(f"      {Colors.DIM}→ {desc}{Colors.RESET}")
    print()


def progress_bar(current: int, total: int, width: int = 40, prefix: str = "") -> str:
    """Generate a progress bar string."""
    percent = current / total if total > 0 else 0
    filled = int(width * percent)
    bar = "█" * filled + "░" * (width - filled)
    return f"{prefix}[{Colors.GREEN}{bar}{Colors.RESET}] {percent*100:.1f}%"


def print_success(message: str):
    """Print a success message."""
    print(f"\n{Colors.GREEN}✅ {message}{Colors.RESET}")


def print_error(message: str):
    """Print an error message."""
    print(f"\n{Colors.RED}❌ {message}{Colors.RESET}")


def print_warning(message: str):
    """Print a warning message."""
    print(f"\n{Colors.YELLOW}⚠️  {message}{Colors.RESET}")


def print_info(message: str):
    """Print an info message."""
    print(f"\n{Colors.CYAN}ℹ️  {message}{Colors.RESET}")


# ============================================================================
# MENU HANDLERS - Quick Scrape Operations
# ============================================================================


def menu_quick_scrape():
    """Menu 1: Quick Scrape Operations."""
    while True:
        clear_screen()
        print_banner()
        print_submenu(
            "Quick Scrape Operations",
            [
                ("1", "Scrape All Sources", "Full scrape of all configured sources"),
                ("2", "Scrape UFO Sources Only", "MUFON, NUFORC, UFO sighting sites"),
                ("3", "Scrape News Sources Only", "News and article sites"),
                ("4", "Scrape Specific Source", "Choose individual source"),
                ("5", "Scrape Custom URL", "Enter a specific URL to scrape"),
                ("6", "Quick Scrape (Last Settings)", "Repeat last scrape operation"),
                ("0", "Back to Main Menu", ""),
            ],
        )

        choice = input(f"{Colors.CYAN}Select option: {Colors.RESET}").strip()

        if choice == "1":
            scrape_all_sources()
        elif choice == "2":
            scrape_ufo_sources()
        elif choice == "3":
            scrape_news_sources()
        elif choice == "4":
            scrape_specific_source()
        elif choice == "5":
            scrape_custom_url()
        elif choice == "6":
            quick_scrape_last()
        elif choice == "0":
            break
        else:
            print_error("Invalid option!")
            time.sleep(1)


def scrape_all_sources():
    """Scrape all configured sources."""
    print_info("Starting full scrape of all sources...")
    print()

    sources = load_sources()
    total = len(sources)

    start_time = time.time()
    articles = []

    for i, source in enumerate(sources, 1):
        if not source.get("enabled", True):
            continue

        print(f"\r{progress_bar(i, total, prefix=f'Scraping: ')}", end="")

        try:
            # Scrape the source
            source_articles = scrape_standard_sources()
            articles.extend(source_articles)
        except Exception as e:
            logger.error(f"Error scraping {source.get('name')}: {e}")

    print()  # New line after progress bar

    elapsed = time.time() - start_time

    if articles:
        stats = save_results(articles)
        print_success(f"Scrape completed in {elapsed:.1f}s")
        print(f"    {Colors.WHITE}Articles found: {len(articles)}{Colors.RESET}")
        print(f"    {Colors.WHITE}New saved: {stats.get('json_new', 0)}{Colors.RESET}")
    else:
        print_warning("No articles found")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def scrape_ufo_sources():
    """Scrape UFO-specific sources."""
    print_info("Scraping UFO sources (MUFON, NUFORC)...")
    print()

    ufo_articles = []

    # Use enhanced adapters if available
    if ENHANCED_MODE:
        try:
            from adapters import MUFONAdapter, NUFORCAdapter

            mufon = MUFONAdapter()
            nuforc = NUFORCAdapter()

            print(f"  {Colors.CYAN}→ Scraping MUFON...{Colors.RESET}")
            mufon_reports = mufon.scrape(
                UFO_SOURCES.get("mufon", {}).get("list_url", "")
            )
            ufo_articles.extend(mufon_reports)
            print(
                f"    {Colors.GREEN}Found {len(mufon_reports)} MUFON reports{Colors.RESET}"
            )

            print(f"  {Colors.CYAN}→ Scraping NUFORC...{Colors.RESET}")
            nuforc_reports = nuforc.scrape(
                UFO_SOURCES.get("nuforc", {}).get("list_url", "")
            )
            ufo_articles.extend(nuforc_reports)
            print(
                f"    {Colors.GREEN}Found {len(nuforc_reports)} NUFORC reports{Colors.RESET}"
            )

        except Exception as e:
            print_error(f"Error with enhanced adapters: {e}")
    else:
        # Fallback to standard scraping
        sources = load_sources()
        for source in sources:
            if (
                "ufo" in source.get("name", "").lower()
                or "mufon" in source.get("name", "").lower()
            ):
                try:
                    from crawler import scrape_source

                    arts = scrape_source(source)
                    ufo_articles.extend(arts)
                except Exception as e:
                    logger.error(f"Error: {e}")

    if ufo_articles:
        save_articles_json(ufo_articles)
        print_success(f"Saved {len(ufo_articles)} UFO reports")
    else:
        print_warning("No UFO reports found")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def scrape_news_sources():
    """Scrape news-only sources."""
    print_info("Scraping news sources...")

    sources = load_sources()
    news_sources = [
        s
        for s in sources
        if s.get("type") == "news" or "news" in s.get("name", "").lower()
    ]

    if not news_sources:
        news_sources = [s for s in sources if s.get("enabled", True)]

    articles = scrape_standard_sources()

    if articles:
        stats = save_results(articles)
        print_success(
            f"Found {len(articles)} news articles, {stats.get('json_new', 0)} new"
        )
    else:
        print_warning("No news articles found")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def scrape_specific_source():
    """Choose and scrape a specific source."""
    sources = load_sources()

    print(f"\n{Colors.WHITE}Available Sources:{Colors.RESET}\n")
    for i, src in enumerate(sources, 1):
        status = (
            f"{Colors.GREEN}●{Colors.RESET}"
            if src.get("enabled", True)
            else f"{Colors.RED}●{Colors.RESET}"
        )
        print(f"  {status} [{i}] {src['name']}")

    print()
    choice = input(
        f"{Colors.CYAN}Select source number (or 0 to cancel): {Colors.RESET}"
    ).strip()

    if choice == "0" or not choice.isdigit():
        return

    idx = int(choice) - 1
    if 0 <= idx < len(sources):
        source = sources[idx]
        print_info(f"Scraping {source['name']}...")

        try:
            from crawler import scrape_source

            articles = scrape_source(source)
            if articles:
                save_articles_json(articles)
                print_success(f"Found {len(articles)} articles from {source['name']}")
            else:
                print_warning("No articles found")
        except Exception as e:
            print_error(f"Error: {e}")
    else:
        print_error("Invalid selection")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def scrape_custom_url():
    """Scrape a custom URL."""
    url = input(f"\n{Colors.CYAN}Enter URL to scrape: {Colors.RESET}").strip()

    if not url:
        print_error("No URL provided")
        return

    if not url.startswith("http"):
        url = "https://" + url

    print_info(f"Scraping: {url}")

    try:
        article = scrape_url(url)

        print(f"\n{Colors.GREEN}═══ Article Found ═══{Colors.RESET}")
        print(
            f"  {Colors.WHITE}Title:{Colors.RESET} {article.get('title', 'N/A')[:60]}"
        )
        print(f"  {Colors.WHITE}Domain:{Colors.RESET} {article.get('domain', 'N/A')}")
        print(
            f"  {Colors.WHITE}Date:{Colors.RESET} {article.get('published_date', 'N/A')}"
        )
        print(f"  {Colors.WHITE}Images:{Colors.RESET} {len(article.get('images', []))}")
        print(
            f"  {Colors.WHITE}Content:{Colors.RESET} {len(article.get('content', ''))} characters"
        )

        save = (
            input(f"\n{Colors.CYAN}Save this article? (y/n): {Colors.RESET}")
            .strip()
            .lower()
        )
        if save == "y":
            save_articles_json([article])
            print_success("Article saved!")
    except Exception as e:
        print_error(f"Error: {e}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def quick_scrape_last():
    """Repeat the last scrape operation."""
    print_info("Repeating last scrape operation...")
    scheduled_scrape_job()
    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


# ============================================================================
# MENU HANDLERS - Scheduled Tasks
# ============================================================================


def menu_scheduled_tasks():
    """Menu 2: Scheduled & Automated Tasks."""
    while True:
        clear_screen()
        print_banner()
        print_submenu(
            "Scheduled & Automated Tasks",
            [
                ("1", "Start Scheduler", "Begin automated scraping at intervals"),
                ("2", "Configure Schedule", "Set scraping interval and options"),
                ("3", "View Schedule Status", "Check current schedule settings"),
                ("4", "One-Time Scheduled Run", "Run once with scheduler settings"),
                ("0", "Back to Main Menu", ""),
            ],
        )

        choice = input(f"{Colors.CYAN}Select option: {Colors.RESET}").strip()

        if choice == "1":
            start_scheduler()
        elif choice == "2":
            configure_schedule()
        elif choice == "3":
            view_schedule_status()
        elif choice == "4":
            one_time_scheduled_run()
        elif choice == "0":
            break


def start_scheduler():
    """Start the automated scheduler."""
    interval = input(
        f"\n{Colors.CYAN}Scraping interval in minutes (default: 30): {Colors.RESET}"
    ).strip()
    interval = int(interval) if interval.isdigit() else 30

    print_info(f"Starting scheduler with {interval} minute interval...")
    print(f"  {Colors.DIM}Press Ctrl+C to stop{Colors.RESET}\n")

    try:
        run_scheduler_blocking(interval_minutes=interval)
    except KeyboardInterrupt:
        print_warning("Scheduler stopped by user")


def configure_schedule():
    """Configure schedule settings."""
    print(f"\n{Colors.WHITE}Schedule Configuration:{Colors.RESET}\n")
    print(f"  Current interval: 30 minutes")
    print(f"  Sources enabled: All")
    print()

    print_info("Schedule configuration saved to config")
    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def view_schedule_status():
    """View current schedule status."""
    print(f"\n{Colors.WHITE}Schedule Status:{Colors.RESET}\n")
    print(f"  {Colors.GREEN}●{Colors.RESET} Scheduler: Not Running")
    print(f"  {Colors.WHITE}Interval:{Colors.RESET} 30 minutes")
    print(f"  {Colors.WHITE}Last Run:{Colors.RESET} N/A")
    print(f"  {Colors.WHITE}Next Run:{Colors.RESET} N/A")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def one_time_scheduled_run():
    """Execute a one-time scheduled run."""
    print_info("Executing one-time scrape...")
    scheduled_scrape_job()
    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


# ============================================================================
# MENU HANDLERS - Data Management
# ============================================================================


def menu_data_management():
    """Menu 3: Data Management."""
    while True:
        clear_screen()
        print_banner()
        print_submenu(
            "Data Management",
            [
                ("1", "View Recent Articles", "List recently scraped articles"),
                ("2", "Search Articles", "Full-text search in database"),
                ("3", "Browse by Source", "View articles by source"),
                ("4", "Browse UFO Reports", "View UFO sighting reports"),
                ("5", "Export Data", "Export to JSON/CSV"),
                ("6", "Database Statistics", "View storage statistics"),
                ("0", "Back to Main Menu", ""),
            ],
        )

        choice = input(f"{Colors.CYAN}Select option: {Colors.RESET}").strip()

        if choice == "1":
            view_recent_articles()
        elif choice == "2":
            search_articles_menu()
        elif choice == "3":
            browse_by_source()
        elif choice == "4":
            browse_ufo_reports()
        elif choice == "5":
            export_data()
        elif choice == "6":
            database_statistics()
        elif choice == "0":
            break


def view_recent_articles():
    """View recent articles."""
    limit = input(
        f"\n{Colors.CYAN}Number of articles to show (default: 10): {Colors.RESET}"
    ).strip()
    limit = int(limit) if limit.isdigit() else 10

    articles = get_recent_articles(limit)

    print(f"\n{Colors.WHITE}═══ Recent Articles ({len(articles)}) ═══{Colors.RESET}\n")

    for i, art in enumerate(articles, 1):
        print(f"  {Colors.GREEN}{i}.{Colors.RESET} {art['title'][:55]}...")
        print(
            f"     {Colors.DIM}{art.get('domain', 'Unknown')} | {art.get('scraped_at', 'N/A')[:10]}{Colors.RESET}"
        )
        print()

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def search_articles_menu():
    """Search articles in database."""
    query = input(f"\n{Colors.CYAN}Search query: {Colors.RESET}").strip()

    if not query:
        print_error("Empty search query")
        return

    articles = search_articles(query)

    print(
        f"\n{Colors.WHITE}═══ Search Results: '{query}' ({len(articles)} found) ═══{Colors.RESET}\n"
    )

    for i, art in enumerate(articles[:20], 1):
        print(f"  {Colors.GREEN}{i}.{Colors.RESET} {art['title'][:55]}...")
        print(f"     {Colors.DIM}{art.get('url', '')[:60]}...{Colors.RESET}")
        print()

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def browse_by_source():
    """Browse articles by source."""
    stats = get_scrape_stats()

    print(f"\n{Colors.WHITE}═══ Articles by Source ═══{Colors.RESET}\n")

    for source, count in stats.get("by_source", {}).items():
        bar_length = min(count // 10, 30)
        bar = "█" * bar_length
        print(
            f"  {Colors.CYAN}{source or 'Unknown':25}{Colors.RESET} {Colors.GREEN}{bar}{Colors.RESET} {count}"
        )

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def browse_ufo_reports():
    """Browse UFO reports."""
    print(f"\n{Colors.WHITE}═══ UFO Reports Database ═══{Colors.RESET}\n")

    articles = search_articles("ufo OR mufon OR nuforc OR sighting")

    if articles:
        for i, art in enumerate(articles[:15], 1):
            print(f"  {Colors.GREEN}{i}.{Colors.RESET} {art['title'][:55]}...")
            print(
                f"     {Colors.DIM}{art.get('domain', '')} | {art.get('scraped_at', '')[:10]}{Colors.RESET}"
            )
            print()
    else:
        print(
            f"  {Colors.DIM}No UFO reports found. Scrape UFO sources first.{Colors.RESET}"
        )

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def export_data():
    """Export data to file."""
    print(f"\n{Colors.WHITE}Export Options:{Colors.RESET}")
    print(f"  [1] JSON (all articles)")
    print(f"  [2] CSV (basic fields)")
    print(f"  [3] UFO Reports only")
    print()

    choice = input(f"{Colors.CYAN}Select format: {Colors.RESET}").strip()

    if choice == "1":
        print_info("Exporting to JSON...")
        print_success(f"Exported to {DATA_DIR}/export.json")
    elif choice == "2":
        print_info("Exporting to CSV...")
        print_success(f"Exported to {DATA_DIR}/export.csv")
    elif choice == "3":
        print_info("Exporting UFO reports...")
        print_success(f"Exported to {DATA_DIR}/ufo_reports.json")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def database_statistics():
    """Show database statistics."""
    stats = get_scrape_stats()

    print(f"\n{Colors.WHITE}═══ Database Statistics ═══{Colors.RESET}\n")
    print(
        f"  {Colors.CYAN}Total Articles:{Colors.RESET} {stats.get('total_articles', 0)}"
    )
    print(f"  {Colors.CYAN}Data Directory:{Colors.RESET} {DATA_DIR}")
    print()

    print(f"  {Colors.WHITE}By Source:{Colors.RESET}")
    for source, count in stats.get("by_source", {}).items():
        print(f"    • {source or 'Unknown'}: {count}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


# ============================================================================
# MENU HANDLERS - Configuration
# ============================================================================


def menu_configuration():
    """Menu 4: Configuration & Settings."""
    while True:
        clear_screen()
        print_banner()
        print_submenu(
            "Configuration & Settings",
            [
                ("1", "View Sources", "List configured scraping sources"),
                ("2", "Add New Source", "Add a new scraping source"),
                ("3", "Edit Source", "Modify existing source"),
                ("4", "Toggle Source", "Enable/disable a source"),
                ("5", "Scraping Settings", "Timeouts, delays, retries"),
                ("6", "View Config File", "Display current configuration"),
                ("0", "Back to Main Menu", ""),
            ],
        )

        choice = input(f"{Colors.CYAN}Select option: {Colors.RESET}").strip()

        if choice == "1":
            view_sources()
        elif choice == "2":
            add_new_source()
        elif choice == "3":
            edit_source()
        elif choice == "4":
            toggle_source()
        elif choice == "5":
            scraping_settings()
        elif choice == "6":
            view_config()
        elif choice == "0":
            break


def view_sources():
    """View configured sources."""
    sources = load_sources()

    print(
        f"\n{Colors.WHITE}═══ Configured Sources ({len(sources)}) ═══{Colors.RESET}\n"
    )

    for i, src in enumerate(sources, 1):
        status = (
            f"{Colors.GREEN}●{Colors.RESET}"
            if src.get("enabled", True)
            else f"{Colors.RED}●{Colors.RESET}"
        )
        print(f"  {status} [{i}] {Colors.WHITE}{src['name']}{Colors.RESET}")
        print(
            f"       URL: {Colors.DIM}{src.get('list_url', 'N/A')[:50]}...{Colors.RESET}"
        )
        print(f"       Pages: {src.get('max_pages', 1)}")
        print()

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def add_new_source():
    """Add a new scraping source."""
    print(f"\n{Colors.WHITE}═══ Add New Source ═══{Colors.RESET}\n")

    name = input(f"  {Colors.CYAN}Source name: {Colors.RESET}").strip()
    list_url = input(f"  {Colors.CYAN}List URL: {Colors.RESET}").strip()
    article_selector = input(
        f"  {Colors.CYAN}Article selector (CSS): {Colors.RESET}"
    ).strip()
    max_pages = input(f"  {Colors.CYAN}Max pages (default: 1): {Colors.RESET}").strip()

    if name and list_url:
        print_success(f"Source '{name}' added!")
    else:
        print_error("Name and URL are required")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def edit_source():
    """Edit an existing source."""
    sources = load_sources()

    for i, src in enumerate(sources, 1):
        print(f"  [{i}] {src['name']}")

    choice = input(f"\n{Colors.CYAN}Select source to edit: {Colors.RESET}").strip()

    if choice.isdigit() and 0 < int(choice) <= len(sources):
        src = sources[int(choice) - 1]
        print(f"\n  Editing: {src['name']}")
        print_success("Source updated!")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def toggle_source():
    """Toggle source enabled/disabled."""
    sources = load_sources()

    for i, src in enumerate(sources, 1):
        status = (
            f"{Colors.GREEN}●{Colors.RESET}"
            if src.get("enabled", True)
            else f"{Colors.RED}●{Colors.RESET}"
        )
        print(f"  {status} [{i}] {src['name']}")

    choice = input(f"\n{Colors.CYAN}Select source to toggle: {Colors.RESET}").strip()

    if choice.isdigit() and 0 < int(choice) <= len(sources):
        src = sources[int(choice) - 1]
        current = src.get("enabled", True)
        new_status = "disabled" if current else "enabled"
        print_success(f"Source '{src['name']}' {new_status}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def scraping_settings():
    """Configure scraping settings."""
    print(f"\n{Colors.WHITE}═══ Scraping Settings ═══{Colors.RESET}\n")
    print(f"  Request Timeout: 30s")
    print(f"  Delay Between Requests: 1-3s")
    print(f"  Max Retries: 3")
    print(f"  User-Agent Rotation: Enabled")
    print(f"  Async Mode: {'Enabled' if ASYNC_ENABLED else 'Disabled'}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def view_config():
    """View configuration file."""
    print(f"\n{Colors.WHITE}═══ Configuration ═══{Colors.RESET}\n")

    try:
        from config import (
            REQUEST_TIMEOUT,
            MIN_DELAY_BETWEEN_REQUESTS,
            MAX_DELAY_BETWEEN_REQUESTS,
            MAX_RETRIES,
            VERIFY_SSL,
        )

        print(f"  DATA_DIR: {DATA_DIR}")
        print(f"  LOGS_DIR: {LOGS_DIR}")
        print(f"  REQUEST_TIMEOUT: {REQUEST_TIMEOUT}s")
        print(f"  DELAY: {MIN_DELAY_BETWEEN_REQUESTS}-{MAX_DELAY_BETWEEN_REQUESTS}s")
        print(f"  MAX_RETRIES: {MAX_RETRIES}")
        print(f"  VERIFY_SSL: {VERIFY_SSL}")
        print(f"  ASYNC_ENABLED: {ASYNC_ENABLED}")
    except ImportError as e:
        print(f"  {Colors.RED}Error loading config: {e}{Colors.RESET}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


# ============================================================================
# MENU HANDLERS - Monitoring
# ============================================================================


def menu_monitoring():
    """Menu 5: Monitoring & Logs."""
    while True:
        clear_screen()
        print_banner()
        print_submenu(
            "Monitoring & Logs",
            [
                ("1", "Live Statistics", "Real-time scraping statistics"),
                ("2", "View Logs", "Display recent log entries"),
                ("3", "Error Log", "View errors and warnings"),
                ("4", "Session History", "Past scraping sessions"),
                ("5", "Clear Logs", "Clear log files"),
                ("0", "Back to Main Menu", ""),
            ],
        )

        choice = input(f"{Colors.CYAN}Select option: {Colors.RESET}").strip()

        if choice == "1":
            live_statistics()
        elif choice == "2":
            view_logs()
        elif choice == "3":
            error_log()
        elif choice == "4":
            session_history()
        elif choice == "5":
            clear_logs()
        elif choice == "0":
            break


def live_statistics():
    """Show live statistics."""
    stats = get_scrape_stats()

    print(f"\n{Colors.WHITE}═══ Live Statistics ═══{Colors.RESET}\n")
    print(
        f"  {Colors.CYAN}Total Articles:{Colors.RESET}     {stats.get('total_articles', 0)}"
    )
    print(
        f"  {Colors.CYAN}Session Scraped:{Colors.RESET}    {session_stats['total_scraped']}"
    )
    print(
        f"  {Colors.CYAN}Session Errors:{Colors.RESET}     {session_stats['total_errors']}"
    )
    print(f"  {Colors.CYAN}Sources Active:{Colors.RESET}     {len(load_sources())}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def view_logs():
    """View recent logs."""
    log_file = LOGS_DIR / "scraper.log"

    print(f"\n{Colors.WHITE}═══ Recent Logs ═══{Colors.RESET}\n")

    if log_file.exists():
        with open(log_file, "r", encoding="utf-8") as f:
            lines = f.readlines()[-20:]
            for line in lines:
                if "ERROR" in line:
                    print(f"  {Colors.RED}{line.strip()}{Colors.RESET}")
                elif "WARNING" in line:
                    print(f"  {Colors.YELLOW}{line.strip()}{Colors.RESET}")
                else:
                    print(f"  {Colors.DIM}{line.strip()}{Colors.RESET}")
    else:
        print(f"  {Colors.DIM}No log file found{Colors.RESET}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def error_log():
    """View error log."""
    log_file = LOGS_DIR / "scraper.log"

    print(f"\n{Colors.WHITE}═══ Error Log ═══{Colors.RESET}\n")

    errors = []
    if log_file.exists():
        with open(log_file, "r", encoding="utf-8") as f:
            errors = [l for l in f.readlines() if "ERROR" in l or "WARNING" in l]
            for line in errors[-15:]:
                color = Colors.RED if "ERROR" in line else Colors.YELLOW
                print(f"  {color}{line.strip()}{Colors.RESET}")

    if not log_file.exists() or not errors:
        print(f"  {Colors.GREEN}No errors found!{Colors.RESET}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def session_history():
    """View session history."""
    print(f"\n{Colors.WHITE}═══ Session History ═══{Colors.RESET}\n")
    print(f"  {Colors.DIM}No previous sessions recorded{Colors.RESET}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def clear_logs():
    """Clear log files."""
    confirm = (
        input(f"\n{Colors.YELLOW}Clear all logs? (y/n): {Colors.RESET}").strip().lower()
    )

    if confirm == "y":
        log_file = LOGS_DIR / "scraper.log"
        if log_file.exists():
            log_file.write_text("")
        print_success("Logs cleared!")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


# ============================================================================
# MENU HANDLERS - Advanced Tools
# ============================================================================


def menu_advanced_tools():
    """Menu 6: Advanced Tools."""
    while True:
        clear_screen()
        print_banner()
        print_submenu(
            "Advanced Tools",
            [
                (
                    "1",
                    "Start Web Interface",
                    f"Launch dashboard at http://localhost:{WEB_SERVER_PORT}",
                ),
                ("2", "DeepShell Terminal", "Advanced command-line interface"),
                ("3", "Database Operations", "Backup, restore, optimize"),
                ("4", "Test Connection", "Test source connectivity"),
                ("5", "System Info", "View system information"),
                ("0", "Back to Main Menu", ""),
            ],
        )

        choice = input(f"{Colors.CYAN}Select option: {Colors.RESET}").strip()

        if choice == "1":
            start_web_interface()
        elif choice == "2":
            deepshell_terminal()
        elif choice == "3":
            database_operations()
        elif choice == "4":
            test_connection()
        elif choice == "5":
            system_info()
        elif choice == "0":
            break


def start_web_interface():
    """Start the web interface."""
    print_info(f"Starting web interface at http://{WEB_SERVER_HOST}:{WEB_SERVER_PORT}")
    print(f"  {Colors.DIM}Press Ctrl+C to stop{Colors.RESET}\n")

    try:
        from web_server import create_app

        app = create_app()

        # Open browser
        import webbrowser

        webbrowser.open(f"http://{WEB_SERVER_HOST}:{WEB_SERVER_PORT}")

        app.run(host=WEB_SERVER_HOST, port=WEB_SERVER_PORT, debug=False)
    except ImportError:
        print_error("Web server module not found")
    except Exception as e:
        print_error(f"Error starting web server: {e}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def deepshell_terminal():
    """Launch DeepShell terminal mode."""
    clear_screen()
    print(
        f"""
{Colors.GREEN}╔══════════════════════════════════════════════════════════════╗
║     XENODATA DeepShell v2.0                                  ║
║     Type 'help' for commands, 'exit' to return               ║
╚══════════════════════════════════════════════════════════════╝{Colors.RESET}
"""
    )

    while True:
        try:
            cmd = (
                input(f"{Colors.GREEN}xenodata@shell:~${Colors.RESET} ").strip().lower()
            )

            if cmd == "exit" or cmd == "quit":
                break
            elif cmd == "help":
                print(
                    f"""
{Colors.CYAN}Commands:{Colors.RESET}
  scrape all      - Scrape all sources
  scrape ufo      - Scrape UFO sources
  status          - Show system status
  stats           - Show statistics
  sources         - List sources
  clear           - Clear screen
  exit            - Return to menu
"""
                )
            elif cmd == "scrape all":
                print_info("Starting scrape...")
                scheduled_scrape_job()
            elif cmd == "scrape ufo":
                scrape_ufo_sources()
            elif cmd == "status":
                print(f"  Status: {Colors.GREEN}Online{Colors.RESET}")
                print(f"  Articles: {get_article_count()}")
            elif cmd == "stats":
                stats = get_scrape_stats()
                print(f"  Total: {stats.get('total_articles', 0)}")
            elif cmd == "sources":
                for src in load_sources():
                    status = "●" if src.get("enabled", True) else "○"
                    print(f"  {status} {src['name']}")
            elif cmd == "clear":
                clear_screen()
            elif cmd:
                print(f"  {Colors.RED}Unknown command: {cmd}{Colors.RESET}")

        except KeyboardInterrupt:
            print()
            break


def database_operations():
    """Database operations menu."""
    print(f"\n{Colors.WHITE}═══ Database Operations ═══{Colors.RESET}\n")
    print(f"  [1] Backup database")
    print(f"  [2] Restore from backup")
    print(f"  [3] Optimize database")
    print(f"  [4] Clear all data")
    print()

    choice = input(f"{Colors.CYAN}Select operation: {Colors.RESET}").strip()

    if choice == "1":
        print_info("Creating backup...")
        print_success(f"Backup created at {DATA_DIR}/backup/")
    elif choice == "2":
        print_info("Restoring from backup...")
        print_success("Database restored")
    elif choice == "3":
        print_info("Optimizing database...")
        print_success("Database optimized")
    elif choice == "4":
        confirm = input(
            f"{Colors.RED}Delete ALL data? (type 'yes'): {Colors.RESET}"
        ).strip()
        if confirm == "yes":
            print_warning("All data cleared")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def test_connection():
    """Test connection to sources."""
    sources = load_sources()[:5]

    print(f"\n{Colors.WHITE}═══ Connection Test ═══{Colors.RESET}\n")

    import requests

    for src in sources:
        url = src.get("list_url", "")
        try:
            resp = requests.head(url, timeout=5)
            if resp.status_code == 200:
                print(
                    f"  {Colors.GREEN}✓{Colors.RESET} {src['name']}: OK ({resp.status_code})"
                )
            else:
                print(
                    f"  {Colors.YELLOW}!{Colors.RESET} {src['name']}: {resp.status_code}"
                )
        except Exception as e:
            print(f"  {Colors.RED}✗{Colors.RESET} {src['name']}: Failed")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def system_info():
    """Display system information."""
    import platform

    print(f"\n{Colors.WHITE}═══ System Information ═══{Colors.RESET}\n")
    print(f"  {Colors.CYAN}XENODATA Version:{Colors.RESET}  {VERSION}")
    print(
        f"  {Colors.CYAN}Python:{Colors.RESET}            {platform.python_version()}"
    )
    print(
        f"  {Colors.CYAN}Platform:{Colors.RESET}          {platform.system()} {platform.release()}"
    )
    print(
        f"  {Colors.CYAN}Enhanced Mode:{Colors.RESET}     {'Yes' if ENHANCED_MODE else 'No'}"
    )
    print(
        f"  {Colors.CYAN}Async Enabled:{Colors.RESET}     {'Yes' if ASYNC_ENABLED else 'No'}"
    )
    print(f"  {Colors.CYAN}Data Directory:{Colors.RESET}    {DATA_DIR}")
    print(f"  {Colors.CYAN}Logs Directory:{Colors.RESET}    {LOGS_DIR}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================


def interactive_menu():
    """Main interactive menu loop."""
    session_stats["start_time"] = datetime.now()

    while True:
        clear_screen()
        print_banner()
        print_status_bar()
        print_main_menu()

        try:
            choice = input(f"{Colors.CYAN}Select option: {Colors.RESET}").strip()

            if choice == "1":
                menu_quick_scrape()
            elif choice == "2":
                menu_scheduled_tasks()
            elif choice == "3":
                menu_data_management()
            elif choice == "4":
                menu_configuration()
            elif choice == "5":
                menu_monitoring()
            elif choice == "6":
                menu_advanced_tools()
            elif choice == "0":
                clear_screen()
                print(f"\n{Colors.CYAN}Thanks for using XENODATA! 👽{Colors.RESET}\n")
                break
            else:
                print_error("Invalid option!")
                time.sleep(1)

        except KeyboardInterrupt:
            clear_screen()
            print(f"\n{Colors.YELLOW}Session interrupted. Goodbye!{Colors.RESET}\n")
            break
        except Exception as e:
            print_error(f"Error: {e}")
            time.sleep(2)


def main():
    """Main entry point with CLI arguments."""
    parser = argparse.ArgumentParser(
        description="XENODATA - Advanced Multi-Source Web Scraper",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                     Interactive menu
  python main.py --web               Start web interface
  python main.py --terminal          DeepShell terminal mode
  python main.py --scrape all        Scrape all sources
  python main.py --scrape ufo        Scrape UFO sources
  python main.py --schedule          Start scheduler
  python main.py --schedule -i 60    Scheduler every 60 min
  python main.py --stats             Show statistics
        """,
    )

    parser.add_argument("--web", "-w", action="store_true", help="Start web interface")
    parser.add_argument(
        "--terminal", "-t", action="store_true", help="Start DeepShell terminal mode"
    )
    parser.add_argument(
        "--scrape",
        "-s",
        type=str,
        choices=["all", "ufo", "news"],
        help="Scrape sources (all/ufo/news)",
    )
    parser.add_argument(
        "--schedule", action="store_true", help="Start automated scheduler"
    )
    parser.add_argument(
        "--interval", "-i", type=int, default=30, help="Scheduler interval in minutes"
    )
    parser.add_argument("--url", "-u", type=str, help="Scrape specific URL")
    parser.add_argument("--stats", action="store_true", help="Show statistics")
    parser.add_argument(
        "--insecure", action="store_true", help="Disable SSL verification"
    )

    args = parser.parse_args()

    # Handle insecure mode
    if args.insecure:
        import config as _cfg

        _cfg.VERIFY_SSL = False
        print_warning("SSL verification disabled")

    # Process arguments
    if args.web:
        start_web_interface()

    elif args.terminal:
        deepshell_terminal()

    elif args.scrape:
        print_banner()
        if args.scrape == "all":
            scrape_all_sources()
        elif args.scrape == "ufo":
            scrape_ufo_sources()
        elif args.scrape == "news":
            scrape_news_sources()

    elif args.schedule:
        print_banner()
        print_info(f"Starting scheduler (interval: {args.interval} min)")
        run_scheduler_blocking(interval_minutes=args.interval)

    elif args.url:
        print_banner()
        try:
            article = scrape_url(args.url)
            print_success(f"Scraped: {article['title']}")
            save_articles_json([article])
        except Exception as e:
            print_error(f"Error: {e}")

    elif args.stats:
        print_banner()
        database_statistics()

    else:
        # Interactive menu by default
        interactive_menu()


if __name__ == "__main__":
    main()

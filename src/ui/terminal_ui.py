"""
XENODATA SCRAPER - Terminal UI
==============================
Rich terminal interface with colors, progress bars, and statistics dashboard.
Enhanced with visual previews, sparklines, and intuitive navigation.
"""

import os
from datetime import datetime
from typing import List, Dict, Any, Optional, cast
import random

try:
    from rich.console import Console  # type: ignore
    from rich.table import Table  # type: ignore
    from rich.panel import Panel  # type: ignore
    from rich.progress import (  # type: ignore
        Progress,
        SpinnerColumn,
        TextColumn,
        BarColumn,
        TaskProgressColumn,
        TimeElapsedColumn,
    )
    from rich.text import Text  # type: ignore
    from rich.columns import Columns  # type: ignore
    from rich import box  # type: ignore
    from rich.align import Align  # type: ignore

    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False

try:
    from colorama import init, Fore, Back  # type: ignore
    from colorama import Style as ColoramaStyle  # type: ignore

    init(autoreset=True)
    COLORAMA_AVAILABLE = True
except ImportError:
    COLORAMA_AVAILABLE = False
    Fore = None  # type: ignore
    Back = None  # type: ignore
    ColoramaStyle = None  # type: ignore


# =============================================================================
# Console Setup
# =============================================================================

if RICH_AVAILABLE:
    console = Console()
else:
    console = None


# =============================================================================
# Color Definitions (Fallback)
# =============================================================================


class Colors:
    """Color codes for terminal output."""

    if COLORAMA_AVAILABLE:
        RESET = ColoramaStyle.RESET_ALL
        BOLD = ColoramaStyle.BRIGHT
        DIM = ColoramaStyle.DIM

        RED = Fore.RED
        GREEN = Fore.GREEN
        YELLOW = Fore.YELLOW
        BLUE = Fore.BLUE
        MAGENTA = Fore.MAGENTA
        CYAN = Fore.CYAN
        WHITE = Fore.WHITE

        BG_RED = Back.RED
        BG_GREEN = Back.GREEN
        BG_BLUE = Back.BLUE
    else:
        RESET = ""
        BOLD = ""
        DIM = ""
        RED = ""
        GREEN = ""
        YELLOW = ""
        BLUE = ""
        MAGENTA = ""
        CYAN = ""
        WHITE = ""
        BG_RED = ""
        BG_GREEN = ""
        BG_BLUE = ""


# =============================================================================
# ASCII Art Header
# =============================================================================

HEADER_ASCII = """  # noqa: E501
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║   ██╗  ██╗███████╗███╗   ██╗ ██████╗ ██████╗  █████╗ ████████╗ █████╗       ║
║   ╚██╗██╔╝██╔════╝████╗  ██║██╔═══██╗██╔══██╗██╔══██╗╚══██╔══╝██╔══██╗      ║
║    ╚███╔╝ █████╗  ██╔██╗ ██║██║   ██║██║  ██║███████║   ██║   ███████║      ║
║    ██╔██╗ ██╔══╝  ██║╚██╗██║██║   ██║██║  ██║██╔══██║   ██║   ██╔══██║      ║
║   ██╔╝ ██╗███████╗██║ ╚████║╚██████╔╝██████╔╝██║  ██║   ██║   ██║  ██║      ║
║   ╚═╝  ╚═╝╚══════╝╚═╝  ╚═══╝ ╚═════╝ ╚═════╝ ╚═╝  ╚═╝   ╚═╝   ╚═╝  ╚═╝      ║
║                                                                              ║
║              ╔═══════════════════════════════════════════╗                   ║
║              ║   ADVANCED WEB SCRAPER - COMMAND CENTER   ║                   ║
║              ╚═══════════════════════════════════════════╝                   ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

HEADER_SIMPLE = """  # noqa: E501
╔════════════════════════════════════════════════════════════════╗
║            XENODATA SCRAPER - COMMAND CENTER                   ║
╚════════════════════════════════════════════════════════════════╝
"""


# =============================================================================
# Enhanced Menu Definitions with Categories and Descriptions
# =============================================================================

MENU_CATEGORIES: dict[str, dict[str, Any]] = {
    "1": {
        "title": "🚀 Quick Scrape Operations",
        "icon": "🚀",
        "color": "green",
        "description": "Instantly scrape data from configured sources",
        "preview": "Start collecting articles, UFO reports, and images now",
        "options": [
            {
                "key": "1",
                "label": "Scrape All Sources",
                "icon": "🌐",
                "desc": "Full scrape of all enabled sources",
                "time": "~5-10 min",
            },
            {
                "key": "2",
                "label": "UFO Reports Only",
                "icon": "👽",
                "desc": "MUFON, NUFORC & sighting databases",
                "time": "~3 min",
            },
            {
                "key": "3",
                "label": "News Sources Only",
                "icon": "📰",
                "desc": "News articles and publications",
                "time": "~5 min",
            },
            {
                "key": "4",
                "label": "Choose Specific Source",
                "icon": "🎯",
                "desc": "Select individual sources to scrape",
                "time": "Varies",
            },
            {
                "key": "5",
                "label": "Custom URL",
                "icon": "🔗",
                "desc": "Enter any URL to scrape content",
                "time": "~30 sec",
            },
            {
                "key": "6",
                "label": "Quick Repeat",
                "icon": "🔄",
                "desc": "Repeat your last scrape operation",
                "time": "Varies",
            },
        ],
    },
    "2": {
        "title": "⏰ Scheduled & Automated Tasks",
        "icon": "⏰",
        "color": "yellow",
        "description": "Set up recurring scrapes that run automatically",
        "preview": "Never miss new content with automated scheduling",
        "options": [
            {
                "key": "1",
                "label": "Start Scheduler",
                "icon": "▶️",
                "desc": "Begin automated scraping daemon",
                "time": "Continuous",
            },
            {
                "key": "2",
                "label": "Configure Schedule",
                "icon": "⚙️",
                "desc": "Set intervals, times, and filters",
                "time": "Setup",
            },
            {
                "key": "3",
                "label": "View Schedule Status",
                "icon": "📋",
                "desc": "Check active schedules and next runs",
                "time": "Instant",
            },
            {
                "key": "4",
                "label": "One-Time Scheduled Run",
                "icon": "1️⃣",
                "desc": "Execute with scheduler settings once",
                "time": "~5 min",
            },
        ],
    },
    "3": {
        "title": "📊 Data Management",
        "icon": "📊",
        "color": "blue",
        "description": "Browse, search, and export your collected data",
        "preview": "Explore thousands of articles and reports",
        "options": [
            {
                "key": "1",
                "label": "Recent Articles",
                "icon": "📰",
                "desc": "View latest scraped content",
                "count_key": "recent",
            },
            {
                "key": "2",
                "label": "Search Database",
                "icon": "🔍",
                "desc": "Full-text search across all data",
                "count_key": "total",
            },
            {
                "key": "3",
                "label": "Browse by Source",
                "icon": "🗂️",
                "desc": "Explore articles per website",
                "count_key": "sources",
            },
            {
                "key": "4",
                "label": "UFO Reports Database",
                "icon": "🛸",
                "desc": "Dedicated UFO sighting browser",
                "count_key": "ufo",
            },
            {
                "key": "5",
                "label": "Export Data",
                "icon": "💾",
                "desc": "JSON, CSV, Excel exports",
                "time": "~1 min",
            },
            {
                "key": "6",
                "label": "Statistics Dashboard",
                "icon": "📈",
                "desc": "Comprehensive data analytics",
                "time": "Instant",
            },
        ],
    },
    "4": {
        "title": "⚙️ Configuration & Settings",
        "icon": "⚙️",
        "color": "cyan",
        "description": "Customize sources, timeouts, and behavior",
        "preview": "Fine-tune the scraper for optimal results",
        "options": [
            {
                "key": "1",
                "label": "View Sources",
                "icon": "📋",
                "desc": "List all configured sources",
                "count_key": "sources",
            },
            {
                "key": "2",
                "label": "Add New Source",
                "icon": "➕",
                "desc": "Configure a new scraping target",
                "time": "Setup",
            },
            {
                "key": "3",
                "label": "Edit Source",
                "icon": "✏️",
                "desc": "Modify existing source settings",
                "time": "Setup",
            },
            {
                "key": "4",
                "label": "Toggle Sources",
                "icon": "🔘",
                "desc": "Enable/disable sources quickly",
                "time": "Instant",
            },
            {
                "key": "5",
                "label": "Scraping Settings",
                "icon": "🛠️",
                "desc": "Timeouts, delays, retries",
                "time": "Setup",
            },
            {
                "key": "6",
                "label": "View Config File",
                "icon": "📄",
                "desc": "Display current configuration",
                "time": "Instant",
            },
        ],
    },
    "5": {
        "title": "📡 Monitoring & Logs",
        "icon": "📡",
        "color": "magenta",
        "description": "Real-time monitoring and diagnostic logs",
        "preview": "Track progress and troubleshoot issues",
        "options": [
            {
                "key": "1",
                "label": "Live Statistics",
                "icon": "📊",
                "desc": "Real-time scraping dashboard",
                "time": "Live",
            },
            {
                "key": "2",
                "label": "View Logs",
                "icon": "📜",
                "desc": "Recent log entries",
                "count_key": "logs",
            },
            {
                "key": "3",
                "label": "Error Log",
                "icon": "⚠️",
                "desc": "Errors and warnings only",
                "count_key": "errors",
            },
            {
                "key": "4",
                "label": "Session History",
                "icon": "📆",
                "desc": "Past scraping sessions",
                "count_key": "sessions",
            },
            {
                "key": "5",
                "label": "Clear Logs",
                "icon": "🗑️",
                "desc": "Remove old log files",
                "time": "Instant",
            },
        ],
    },
    "6": {
        "title": "🔧 Advanced Tools",
        "icon": "🔧",
        "color": "red",
        "description": "Power user features and system tools",
        "preview": "Web UI, DeepShell, database operations",
        "options": [
            {
                "key": "1",
                "label": "Web Interface",
                "icon": "🌐",
                "desc": "Launch visual dashboard in browser",
                "time": "Server",
            },
            {
                "key": "2",
                "label": "DeepShell Terminal",
                "icon": "💻",
                "desc": "Advanced command-line mode",
                "time": "Interactive",
            },
            {
                "key": "3",
                "label": "Database Operations",
                "icon": "🗄️",
                "desc": "Backup, restore, optimize",
                "time": "Varies",
            },
            {
                "key": "4",
                "label": "Test Connections",
                "icon": "🔌",
                "desc": "Verify source connectivity",
                "time": "~30 sec",
            },
            {
                "key": "5",
                "label": "System Information",
                "icon": "ℹ️",
                "desc": "Version, platform, status",
                "time": "Instant",
            },
        ],
    },
    "7": {
        "title": "🧠 Smart Analysis Tools",
        "icon": "🧠",
        "color": "yellow",
        "description": "AI-free text analysis, trends & collections",
        "preview": "Summarize, extract keywords, detect trends",
        "options": [
            {
                "key": "1",
                "label": "Article Summarizer",
                "icon": "📝",
                "desc": "Generate extractive summaries",
                "time": "Instant",
            },
            {
                "key": "2",
                "label": "Keyword Extractor",
                "icon": "🔑",
                "desc": "Extract key terms from content",
                "time": "Instant",
            },
            {
                "key": "3",
                "label": "Auto-Tagger",
                "icon": "🏷️",
                "desc": "Automatically tag articles",
                "time": "Instant",
            },
            {
                "key": "4",
                "label": "Trend Analysis",
                "icon": "📈",
                "desc": "Analyze trends over time",
                "time": "~10 sec",
            },
            {
                "key": "5",
                "label": "Topic Evolution",
                "icon": "📊",
                "desc": "Track how topics change",
                "time": "~10 sec",
            },
            {
                "key": "6",
                "label": "Manage Collections",
                "icon": "📁",
                "desc": "Bookmark and organize articles",
                "time": "Interactive",
            },
            {
                "key": "7",
                "label": "Advanced Search",
                "icon": "🔍",
                "desc": "Multi-criteria filtering",
                "time": "Instant",
            },
            {
                "key": "8",
                "label": "Batch Analysis",
                "icon": "📋",
                "desc": "Analyze multiple articles",
                "time": "~30 sec",
            },
            {
                "key": "9",
                "label": "Anomaly Detection",
                "icon": "📉",
                "desc": "Find unusual patterns",
                "time": "~10 sec",
            },
            {
                "key": "10",
                "label": "Related Articles",
                "icon": "🔎",
                "desc": "Find related articles",
                "time": "~5 sec",
            },
        ],
    },
}

# Legacy text menu for non-rich terminals
MAIN_MENU = """
[1] Quick Scrape Operations
    ├─ 1.1 Scrape All Standard Sources
    ├─ 1.2 Scrape Single URL
    ├─ 1.3 Scrape from URL List
    ├─ 1.4 Scrape UFO Reports (MUFON/NUFORC)
    └─ 1.5 Image-Only Mode

[2] Scheduled & Automated Tasks
    ├─ 2.1 Schedule Recurring Scrapes
    ├─ 2.2 View Active Schedules
    ├─ 2.3 Manage Scraping Queue
    └─ 2.4 Auto-Update Mode (daemon)

[3] Data Management
    ├─ 3.1 View Statistics Dashboard
    ├─ 3.2 Export Data (JSON/CSV/Excel/SQLite)
    ├─ 3.3 Deduplicate Content
    ├─ 3.4 Backup/Restore Database
    └─ 3.5 Clean Old Data

[4] Configuration & Settings
    ├─ 4.1 Source Management
    ├─ 4.2 Scraping Rules (robots.txt, delays)
    ├─ 4.3 Storage & Organization Settings
    ├─ 4.4 Notification Preferences
    └─ 4.5 Performance Tuning

[5] Monitoring & Logs
    ├─ 5.1 Real-Time Terminal View
    ├─ 5.2 Error Logs & Diagnostics
    ├─ 5.3 Performance Metrics
    ├─ 5.4 Success/Failure Statistics
    └─ 5.5 Download History

[6] Advanced Tools
    ├─ 6.1 Test Website Scrapeability
    ├─ 6.2 Generate Site Adapter
    ├─ 6.3 Image Processing Tools
    ├─ 6.4 Content Analysis & Tagging
    └─ 6.5 API Server Mode

[7] Web Interface
    └─ 7.1 Start Web Dashboard

[0] Exit
"""


# =============================================================================
# Sparkline Generator for Mini Charts
# =============================================================================


def generate_sparkline(data: List[int], width: int = 10) -> str:
    """Generate a sparkline chart from data."""
    if not data:
        return "─" * width

    blocks = " ▁▂▃▄▅▆▇█"
    min_val = min(data)
    max_val = max(data)

    if max_val == min_val:
        return blocks[4] * len(data)

    scale = (len(blocks) - 1) / (max_val - min_val)
    sparkline = ""
    for val in data[-width:]:
        idx = int((val - min_val) * scale)
        sparkline += blocks[idx]

    return sparkline


def generate_mini_bar(value: int, max_value: int, width: int = 15) -> str:
    """Generate a mini horizontal bar."""
    if max_value == 0:
        return "░" * width

    filled = int((value / max_value) * width)
    return "█" * filled + "░" * (width - filled)


def generate_trend_indicator(current: int, previous: int) -> str:
    """Generate trend indicator (up/down/stable)."""
    if current > previous:
        pct = ((current - previous) / max(previous, 1)) * 100
        return f"↑ +{pct:.1f}%"
    elif current < previous:
        pct = ((previous - current) / max(previous, 1)) * 100
        return f"↓ -{pct:.1f}%"
    else:
        return "→ stable"


# =============================================================================
# Rich Terminal UI Class
# =============================================================================


class TerminalUI:
    """Rich terminal UI for the scraper with enhanced menus."""

    def __init__(self):
        self.console = console if RICH_AVAILABLE else None
        self.use_rich = RICH_AVAILABLE
        self.session_start = datetime.now()
        self.session_stats = {
            "articles_scraped": 0,
            "images_downloaded": 0,
            "ufo_reports": 0,
            "errors": 0,
            "bytes_downloaded": 0,
            "sources_processed": 0,
            "last_scrape": None,
            "scrape_history": [],  # List of (timestamp, count) tuples
        }
        self.last_menu_choice = None
        self.quick_stats_cache = {}
        self.cache_time = None

    def clear_screen(self):
        """Clear terminal screen."""
        os.system("cls" if os.name == "nt" else "clear")

    def _get_quick_stats(self) -> Dict[str, Any]:
        """Get quick statistics with caching."""
        now = datetime.now()
        # Cache for 30 seconds
        if self.cache_time and (now - self.cache_time).seconds < 30:
            return self.quick_stats_cache

        try:
            from storage import get_scrape_stats
            from crawler import load_sources

            stats = get_scrape_stats()
            sources = load_sources()

            enabled = [s for s in sources if s.get("enabled", True)]
            self.quick_stats_cache = {
                "total_articles": stats.get("total_articles", 0),
                "total_sources": len(sources),
                "enabled_sources": len(enabled),
                "by_source": stats.get("by_source", {}),
                "recent": min(stats.get("total_articles", 0), 100),
                "ufo": sum(
                    1
                    for s, c in stats.get("by_source", {}).items()
                    if s
                    and (
                        "ufo" in s.lower()
                        or "mufon" in s.lower()
                        or "nuforc" in s.lower()
                    )
                ),
                "errors": 0,
                "sessions": 0,
                "logs": 0,
            }
            self.cache_time = now
        except Exception:
            self.quick_stats_cache = {
                "total_articles": 0,
                "total_sources": 0,
                "enabled_sources": 0,
                "by_source": {},
                "recent": 0,
                "ufo": 0,
                "errors": 0,
                "sessions": 0,
                "logs": 0,
            }

        return self.quick_stats_cache

    def print_header(self, stats: Optional[Dict[str, Any]] = None):
        """Print application header with live stats."""
        self.clear_screen()

        if self.use_rich:
            # Compact header
            self.console.print(HEADER_ASCII, style="bold cyan")

            # Enhanced status bar with more info
            quick_stats = self._get_quick_stats()
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            # Create status panels
            status_table = Table(show_header=False, box=None, padding=(0, 2))
            status_table.add_column("item", style="dim")

            # Build status row
            enabled = quick_stats["enabled_sources"]
            total = quick_stats["total_sources"]
            articles = quick_stats["total_articles"]
            ufo = quick_stats["ufo"]
            status_items = [
                f"📅 [dim]{now}[/dim]",
                f"📚 [green]{articles:,}[/green] articles",
                f"🌐 [cyan]{enabled}[/cyan]/{total} sources",
                f"👽 [magenta]{ufo}[/magenta] UFO reports",
                f"⏱️ [yellow]{self._format_uptime()}[/yellow] session",
            ]

            status_text = Text()
            status_text.append("  ")
            for i, _ in enumerate(status_items):
                if i > 0:
                    status_text.append(" │ ", style="dim")
                # Use markup
                self.console.print(
                    f"  {' │ '.join(status_items)}", markup=True, end="\n"
                )
                break

            self.console.print()
        else:
            print(HEADER_SIMPLE)
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            print(f"  Date: {now}")
            print()

    def print_enhanced_main_menu(self, stats: Optional[Dict[str, Any]] = None):
        """Print the enhanced main menu with previews and statistics."""
        if not self.use_rich:
            self.print_menu()
            return

        quick_stats = self._get_quick_stats()

        # Create main menu grid
        menu_panels = []

        for key, category in MENU_CATEGORIES.items():
            # Build option preview
            preview_lines = []
            options = cast(List[Dict[str, Any]], category["options"])
            for opt in options[:3]:  # Show first 3 options
                icon = opt.get("icon", "•")
                label = opt.get("label", "")
                preview_lines.append(f"  {icon} {label}")

            if len(options) > 3:
                more_count = len(options) - 3
                preview_lines.append(f"  [dim]... +{more_count} more[/dim]")

            preview_text = "\n".join(preview_lines)

            # Add stats if available
            stat_line = ""
            if key == "1":  # Scrape
                last = self.session_stats.get("last_scrape", "Never")
                stat_line = "\n\n" + f"[dim]Last run: {last}[/dim]"
            elif key == "3":  # Data
                cnt = quick_stats["total_articles"]
                count_str = f"{cnt:,}"
                part1 = "\n\n"
                part2 = f"[green]{count_str}[/green] "
                part3 = "[dim]total items[/dim]"
                stat_line = part1 + part2 + part3
            elif key == "4":  # Config
                ena = quick_stats["enabled_sources"]
                stat_line = f"\n\n[cyan]{ena}[/cyan] [dim]active sources[/dim]"
            elif key == "5":  # Monitoring
                err = self.session_stats["errors"]
                stat_line = f"\n\n[yellow]{err}[/yellow] [dim]errors[/dim]"

            clr = category["color"]
            desc = category["description"]
            content = f"[{clr}]{desc}[/{clr}]\n\n{preview_text}{stat_line}"

            ttl = category["title"]
            panel = Panel(
                content,
                title=f"[bold][{clr}][{key}] {ttl}[/{clr}][/bold]",
                border_style=category["color"],
                box=box.ROUNDED,
                width=38,
                height=12,
            )
            menu_panels.append(panel)

        # Add exit panel
        exit_text = (
            "[red]Exit XENODATA Scraper[/red]\n\n"
            "  Save session and quit\n  [dim]All data is preserved[/dim]"
        )
        exit_panel = Panel(
            exit_text,
            title="[bold red][0] 🚪 Exit[/bold red]",
            border_style="red",
            box=box.ROUNDED,
            width=38,
            height=12,
        )
        menu_panels.append(exit_panel)

        # Print in rows of 2
        self.console.print()
        for i in range(0, len(menu_panels), 2):
            row = menu_panels[i : i + 2]
            self.console.print(Columns(row, equal=True, expand=True))

        # Quick tips
        self.console.print()
        tip = "[dim]💡 Tip: Press number to select • 'q' to quit[/dim]"
        tips = [tip]
        self.console.print(Align.center(random.choice(tips)))
        self.console.print()

    def print_submenu_enhanced(
        self, menu_key: str, stats: Optional[Dict[str, Any]] = None
    ):
        """Print an enhanced submenu with full details."""
        if menu_key not in MENU_CATEGORIES:
            return

        category = MENU_CATEGORIES[menu_key]
        quick_stats = self._get_quick_stats()

        if self.use_rich:
            self.clear_screen()

            # Header
            self.console.print()
            clr = category["color"]
            prev = category["preview"]
            icon = category["icon"]
            ttl = category["title"]
            self.console.print(
                Panel(
                    f"[{clr}]{prev}[/{clr}]",
                    title=f"[bold {clr}]{icon} {ttl}[/bold {clr}]",
                    border_style=category["color"],
                    box=box.DOUBLE,
                ),
            )
            self.console.print()

            # Options table
            table = Table(
                show_header=True,
                header_style=f"bold {category['color']}",
                box=box.ROUNDED,
                expand=True,
                title="[bold]Available Options[/bold]",
            )

            table.add_column("#", style="bold", width=3, justify="center")
            table.add_column("", width=3)  # Icon
            table.add_column("Option", style="white")
            table.add_column("Description", style="dim")
            table.add_column("Info", justify="right", style="cyan")

            for opt in category["options"]:
                # Get stat value if applicable
                info = ""
                if "count_key" in opt:
                    count = quick_stats.get(opt["count_key"], 0)
                    if isinstance(count, int):
                        info = f"{count:,}"
                    else:
                        info = str(count)
                elif "time" in opt:
                    info = opt["time"]

                table.add_row(
                    f"[{clr}]{opt['key']}[/{clr}]",
                    opt.get("icon", ""),
                    opt["label"],
                    opt.get("desc", ""),
                    info,
                )

            # Back option
            table.add_row(
                "[red]0[/red]",
                "↩️",
                "Back to Main Menu",
                "Return to main navigation",
                "",
            )

            self.console.print(table)
            self.console.print()
        else:
            self.print_submenu(
                category["title"],
                [
                    {"key": o["key"], "label": o["label"]}
                    for o in cast(List[Dict[str, Any]], category["options"])
                ],
            )

    def print_menu(self):
        """Print main menu (fallback)."""
        if self.use_rich:
            self.console.print(
                Panel(
                    MAIN_MENU,
                    title="[bold]Main Menu[/bold]",
                    border_style="cyan",
                    box=box.ROUNDED,
                )
            )
        else:
            print(MAIN_MENU)

    def print_submenu(self, title: str, options: List[Dict[str, str]]):
        """Print a submenu."""
        if self.use_rich:
            menu_text = ""
            for opt in options:
                menu_text += f"\n  [{opt['key']}] {opt['label']}"
            menu_text += "\n\n  [0] Back to Main Menu"

            self.console.print(
                Panel(
                    menu_text,
                    title=f"[bold]{title}[/bold]",
                    border_style="green",
                    box=box.ROUNDED,
                )
            )
        else:
            print(f"\n{'='*50}")
            print(f"  {title}")
            print("=" * 50)
            for opt in options:
                print(f"  [{opt['key']}] {opt['label']}")
            print("  [0] Back to Main Menu")
            print()

    def get_input(self, prompt: str = "Choose option: ") -> str:
        """Get user input."""
        if self.use_rich:
            return self.console.input(f"[bold cyan]{prompt}[/bold cyan]")
        else:
            return input(f"{Colors.CYAN}{prompt}{Colors.RESET}")

    def print_success(self, message: str):
        """Print success message."""
        if self.use_rich:
            self.console.print(f"[bold green]✅ {message}[/bold green]")
        else:
            print(f"{Colors.GREEN}✅ {message}{Colors.RESET}")

    def print_error(self, message: str):
        """Print error message."""
        if self.use_rich:
            self.console.print(f"[bold red]❌ {message}[/bold red]")
        else:
            print(f"{Colors.RED}❌ {message}{Colors.RESET}")

    def print_warning(self, message: str):
        """Print warning message."""
        if self.use_rich:
            self.console.print(f"[bold yellow]⚠️ {message}[/bold yellow]")
        else:
            print(f"{Colors.YELLOW}⚠️ {message}{Colors.RESET}")

    def print_info(self, message: str):
        """Print info message."""
        if self.use_rich:
            self.console.print(f"[cyan]ℹ️ {message}[/cyan]")
        else:
            print(f"{Colors.CYAN}ℹ️ {message}{Colors.RESET}")

    def print_stats_dashboard(self, stats: Dict[str, Any]):
        """Print enhanced statistics dashboard with visualizations."""
        if self.use_rich:
            self.clear_screen()

            # Title
            self.console.print()
            self.console.print(
                Panel(
                    "[bold cyan]Data Analytics & Metrics[/bold cyan]",
                    title="[bold white]📊 STATISTICS DASHBOARD[/bold white]",
                    border_style="cyan",
                    box=box.DOUBLE,
                ),
            )
            self.console.print()

            # Quick Stats Cards Row
            quick_cards = []

            # Total Articles Card
            total = stats.get("total_articles", 0)
            session = self.session_stats["articles_scraped"]
            sparkline = generate_sparkline(
                self.session_stats.get("scrape_history", [0] * 10)[-10:]
            )
            art_content = (
                f"[bold green]{total:,}[/bold green]\n"
                f"[dim]Total in Database[/dim]\n\n"
                f"[yellow]+{session}[/yellow] [dim]this session[/dim]\n"
                f"[dim]{sparkline}[/dim]"
            )
            quick_cards.append(
                Panel(
                    art_content,
                    title="[bold]📚 Articles[/bold]",
                    border_style="green",
                    width=24,
                )
            )

            # Images Card
            images = stats.get("total_images", 0)
            img_dl = self.session_stats["images_downloaded"]
            bytes_dl = self.session_stats.get("bytes_downloaded", 0)
            img_content = (
                f"[bold blue]{images:,}[/bold blue]\n"
                f"[dim]Downloaded[/dim]\n\n"
                f"[yellow]+{img_dl}[/yellow] [dim]this session[/dim]\n"
                f"[dim]{self._format_bytes(bytes_dl)}[/dim]"
            )
            quick_cards.append(
                Panel(
                    img_content,
                    title="[bold]🖼️ Images[/bold]",
                    border_style="blue",
                    width=24,
                )
            )

            # UFO Reports Card
            ufo = stats.get("total_ufo_reports", 0)
            ufo_sess = self.session_stats["ufo_reports"]
            ufo_content = (
                f"[bold magenta]{ufo:,}[/bold magenta]\n"
                f"[dim]UFO Sightings[/dim]\n\n"
                f"[yellow]+{ufo_sess}[/yellow] [dim]this session[/dim]\n"
                f"[dim]MUFON + NUFORC[/dim]"
            )
            quick_cards.append(
                Panel(
                    ufo_content,
                    title="[bold]👽 UFO Reports[/bold]",
                    border_style="magenta",
                    width=24,
                )
            )

            # Errors Card
            errors = stats.get("total_errors", 0)
            sess_err = self.session_stats["errors"]
            err_clr = "red" if sess_err > 0 else "green"
            err_msg = "⚠️ Check logs" if sess_err > 0 else "✅ All good!"
            err_content = (
                f"[bold {err_clr}]{errors:,}[/bold {err_clr}]\n"
                f"[dim]Total Errors[/dim]\n\n"
                f"[{err_clr}]{sess_err}[/{err_clr}] [dim]this session[/dim]\n"
                f"[dim]{err_msg}[/dim]"
            )
            quick_cards.append(
                Panel(
                    err_content,
                    title="[bold]❌ Errors[/bold]",
                    border_style=err_clr,
                    width=24,
                )
            )

            self.console.print(Columns(quick_cards, equal=True))
            self.console.print()

            # Sources breakdown table
            if stats.get("by_source"):
                source_table = Table(
                    title="[bold]📰 Articles by Source[/bold]",
                    box=box.ROUNDED,
                    show_header=True,
                    header_style="bold magenta",
                    expand=True,
                )
                source_table.add_column("Source", style="cyan")
                source_table.add_column(
                    "Count",
                    justify="right",
                    style="green",
                )
                source_table.add_column("Distribution", justify="left")
                source_table.add_column("Type", style="dim")

                src_vals = stats["by_source"].values()
                max_count = max(src_vals) if stats["by_source"] else 1

                src_items = stats["by_source"].items()
                for source, count in sorted(
                    src_items, key=lambda x: x[1], reverse=True
                ):
                    source_name = source or "Unknown"
                    bar = generate_mini_bar(count, max_count, 20)

                    # Determine type
                    src_type = "📰 News"
                    if source_name:
                        lower = source_name.lower()
                        is_ufo = "mufon" in lower or "nuforc" in lower or "ufo" in lower
                        if is_ufo:
                            src_type = "👽 UFO"
                        elif "coast" in lower:
                            src_type = "🔮 Paranormal"

                    source_table.add_row(
                        source_name[:30],
                        f"{count:,}",
                        f"[green]{bar}[/green]",
                        src_type,
                    )

                self.console.print(source_table)
                self.console.print()

            # Performance metrics
            perf_table = Table(
                title="[bold]⚡ Performance Metrics[/bold]",
                box=box.ROUNDED,
                expand=True,
            )
            perf_table.add_column("Metric", style="cyan")
            perf_table.add_column("Value", justify="right", style="yellow")
            perf_table.add_column("Status", justify="center")

            # Calculate items per hour
            delta = datetime.now() - self.session_start
            uptime_seconds = delta.total_seconds()
            items_per_hour = (
                self.session_stats["articles_scraped"] / max(uptime_seconds, 1)
            ) * 3600

            perf_table.add_row(
                "Session Uptime",
                self._format_uptime(),
                "🟢 Active",
            )
            avg_time = stats.get("avg_scrape_time", 0)
            status = "🟢 Normal" if avg_time < 5 else "🟡 Slow"
            perf_table.add_row(
                "Avg Scrape Speed",
                f"{avg_time:.2f}s per article",
                status,
            )
            perf_table.add_row(
                "Throughput",
                f"{items_per_hour:.1f} items/hour",
                "🟢 Good" if items_per_hour > 10 else "🟡 Low",
            )
            perf_table.add_row(
                "Data Downloaded",
                self._format_bytes(stats.get("bytes_downloaded", 0)),
                "📊",
            )
            perf_table.add_row(
                "Sources Processed",
                str(self.session_stats.get("sources_processed", 0)),
                "🌐",
            )

            self.console.print(perf_table)

        else:
            print("\n" + "=" * 60)
            print("  📊 STATISTICS DASHBOARD")
            print("=" * 60)
            print(f"\n  Total Articles: {stats.get('total_articles', 0):,}")
            print(f"  Total Images: {stats.get('total_images', 0):,}")
            print(f"  UFO Reports: {stats.get('total_ufo_reports', 0):,}")
            sess_art = self.session_stats["articles_scraped"]
            print(f"\n  Session Articles: {sess_art}")
            print(f"  Session Errors: {self.session_stats['errors']}")
            print(f"  Uptime: {self._format_uptime()}")
            print()

    def print_article_preview(self, article: Dict[str, Any]):
        """Print a rich preview of an article."""
        if self.use_rich:
            # Create article preview panel
            content = []

            # Title
            title = article.get("title", "Untitled")
            content.append(f"[bold white]{title}[/bold white]")
            content.append("")

            # Metadata row
            meta = []
            if article.get("domain"):
                meta.append(f"🌐 [cyan]{article['domain']}[/cyan]")
            if article.get("published_date"):
                meta.append(f"📅 [dim]{article['published_date']}[/dim]")
            if article.get("author"):
                meta.append(f"✍️ [dim]{article['author']}[/dim]")
            content.append(" │ ".join(meta))
            content.append("")

            # Content preview
            text = article.get("content", "")[:500]
            if text:
                content.append(f"[dim]{text}...[/dim]")
            content.append("")

            # Stats
            stats_row = []
            if article.get("images"):
                stats_row.append(f"🖼️ {len(article['images'])} images")
            word_count = len(article.get("content", "").split())
            stats_row.append(f"📝 {word_count:,} words")
            if article.get("tags"):
                stats_row.append(f"🏷️ {len(article['tags'])} tags")
            content.append("[dim]" + " │ ".join(stats_row) + "[/dim]")

            self.console.print(
                Panel(
                    "\n".join(content),
                    title="[bold]📰 Article Preview[/bold]",
                    border_style="cyan",
                    box=box.ROUNDED,
                )
            )
        else:
            print(f"\n{'='*60}")
            print(f"  {article.get('title', 'Untitled')[:55]}")
            domain = article.get("domain", "")
            pub_date = article.get("published_date", "")
            print(f"  {domain} | {pub_date}")
            print(f"{'='*60}")
            print(f"  {article.get('content', '')[:200]}...")
            print()

    def print_source_card(self, source: Dict[str, Any], index: int = 1):
        """Print a source as a detailed card."""
        if self.use_rich:
            is_enabled = source.get("enabled", True)
            status = "✅ Enabled" if is_enabled else "❌ Disabled"
            status_color = "green" if is_enabled else "red"

            src_type = source.get("source_type", "news_site")
            content = [
                f"[{status_color}]{status}[/{status_color}]",
                "",
                f"🔗 [dim]{source.get('list_url', 'N/A')[:50]}...[/dim]",
                "",
                f"📄 Max Pages: [cyan]{source.get('max_pages', 1)}[/cyan]",
                f"📁 Type: [magenta]{src_type}[/magenta]",
            ]

            if source.get("selectors"):
                content.append("🎯 Selectors: [dim]Configured[/dim]")

            src_name = source.get("name", "Unknown")
            self.console.print(
                Panel(
                    "\n".join(content),
                    title=f"[bold cyan][{index}] {src_name}[/bold cyan]",
                    border_style="cyan",
                    box=box.ROUNDED,
                    width=50,
                )
            )
        else:
            status = "✓" if source.get("enabled", True) else "✗"
            print(f"  [{index}] {status} {source.get('name', 'Unknown')}")
            print(f"      URL: {source.get('list_url', 'N/A')[:50]}")
            print()

    def create_progress(
        self,
        description: str = "Processing",
    ) -> "ProgressTracker":
        """Create a progress tracker."""
        return ProgressTracker(self, description)

    def print_table(
        self,
        title: str,
        columns: List[str],
        rows: List[List[str]],
    ):
        """Print a table."""
        if self.use_rich:
            table = Table(
                title=title,
                box=box.ROUNDED,
                show_header=True,
                header_style="bold cyan",
            )

            for col in columns:
                table.add_column(col)

            for row in rows:
                table.add_row(*row)

            self.console.print(table)
        else:
            print(f"\n{title}")
            print("-" * 60)
            print("  ".join(columns))
            print("-" * 60)
            for row in rows:
                print("  ".join(str(cell) for cell in row))
            print()

    def print_sources_table(self, sources: List[Dict[str, Any]]):
        """Print sources configuration table."""
        if self.use_rich:
            table = Table(
                title="📋 Configured Sources",
                box=box.ROUNDED,
                show_header=True,
                header_style="bold cyan",
            )

            table.add_column("#", style="dim", width=3)
            table.add_column("Status", width=6)
            table.add_column("Name", style="cyan")
            table.add_column("Domain", style="dim")
            table.add_column("Pages", justify="right")
            table.add_column("Type", style="magenta")

            for i, src in enumerate(sources, 1):
                status = "✅" if src.get("enabled", True) else "❌"
                source_type = src.get("source_type", "news_site")

                table.add_row(
                    str(i),
                    status,
                    src.get("name", "Unknown"),
                    src.get("domain", ""),
                    str(src.get("max_pages", 1)),
                    source_type,
                )

            self.console.print(table)
        else:
            print("\n📋 Configured Sources:")
            print("-" * 60)
            for i, src in enumerate(sources, 1):
                status = "✅" if src.get("enabled", True) else "❌"
                print(f"  {i}. {status} {src.get('name', 'Unknown')}")
                print(f"     URL: {src.get('list_url', '')}")
                print(f"     Pages: {src.get('max_pages', 1)}")
            print()

    def print_recent_articles(self, articles: List[Dict[str, Any]]):
        """Print recent articles list."""
        if self.use_rich:
            table = Table(
                title="📰 Recent Articles",
                box=box.ROUNDED,
                show_header=True,
                header_style="bold cyan",
            )

            table.add_column("#", style="dim", width=3)
            table.add_column("Title", style="cyan", max_width=40)
            table.add_column("Source", style="magenta")
            table.add_column("Date", style="dim")

            for i, art in enumerate(articles, 1):
                title = art.get("title", "Untitled")[:40]
                if len(art.get("title", "")) > 40:
                    title += "..."

                table.add_row(
                    str(i),
                    title,
                    art.get("source_name", art.get("domain", "Unknown")),
                    art.get("scraped_at", "")[:10],
                )

            self.console.print(table)
        else:
            print("\n📰 Recent Articles:")
            print("-" * 60)
            for i, art in enumerate(articles, 1):
                title = art.get("title", "Untitled")[:50]
                print(f"  {i}. {title}")
                domain = art.get("domain", "")
                scraped = art.get("scraped_at", "")[:10]
                print(f"     {domain} | {scraped}")
            print()

    def confirm(self, message: str) -> bool:
        """Ask for confirmation."""
        response = self.get_input(f"{message} (y/n): ").strip().lower()
        return response in ("y", "yes", "s", "sim")

    def wait_for_key(self, message: str = "Press Enter to continue..."):
        """Wait for key press."""
        self.get_input(message)

    def _format_uptime(self) -> str:
        """Format session uptime."""
        delta = datetime.now() - self.session_start
        hours, remainder = divmod(int(delta.total_seconds()), 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    def _format_bytes(self, bytes_val: int) -> str:
        """Format bytes to human readable."""
        val: float = float(bytes_val)
        for unit in ["B", "KB", "MB", "GB"]:
            if val < 1024:
                return f"{val:.1f} {unit}"
            val /= 1024
        return f"{val:.1f} TB"


# =============================================================================
# Progress Tracker
# =============================================================================


class ProgressTracker:
    """Progress tracking with visual feedback."""

    def __init__(self, ui: TerminalUI, description: str = "Processing"):
        self.ui = ui
        self.description = description
        self.progress: Optional[Progress] = None
        self.task: Optional[int] = None
        self.total = 0
        self.current = 0
        self.started = False

    def start(self, total: int = 100):
        """Start progress tracking."""
        self.total = total
        self.current = 0
        self.started = True

        if RICH_AVAILABLE and self.ui.console:
            self.progress = Progress(
                SpinnerColumn(),
                TextColumn("[bold blue]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                TimeElapsedColumn(),
                console=self.ui.console,
            )
            self.progress.start()
            self.task = self.progress.add_task(self.description, total=total)
        else:
            print(f"\n{self.description}: 0/{total}")

    def update(self, advance: int = 1, description: Optional[str] = None):
        """Update progress."""
        self.current += advance

        if RICH_AVAILABLE and self.progress:
            if description:
                self.progress.update(
                    self.task, advance=advance, description=description
                )
            else:
                self.progress.update(self.task, advance=advance)
        else:
            pct = int((self.current / self.total) * 100) if self.total else 0
            bar = "█" * (pct // 5) + "░" * (20 - pct // 5)
            print(f"\r  [{bar}] {pct}% ({self.current}/{self.total})", end="")

    def finish(self, message: Optional[str] = None):
        """Finish progress tracking."""
        if RICH_AVAILABLE and self.progress:
            self.progress.stop()
        else:
            print()

        if message:
            self.ui.print_success(message)

        self.started = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.started:
            self.finish()


# =============================================================================
# Live Terminal Monitor
# =============================================================================


class LiveMonitor:
    """Real-time terminal monitoring."""

    def __init__(self, ui: TerminalUI):
        self.ui = ui
        self.running = False
        self.logs: List[Dict[str, Any]] = []
        self.max_logs = 50
        self.stats = {
            "current_task": None,
            "items_processed": 0,
            "errors": 0,
            "start_time": None,
        }

    def add_log(
        self,
        message: str,
        level: str = "INFO",
        source: Optional[str] = None,
    ):
        """Add log entry."""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "level": level,
            "message": message,
            "source": source,
        }
        self.logs.append(entry)

        # Keep only recent logs
        if len(self.logs) > self.max_logs:
            self.logs = self.logs[-self.max_logs :]

    def update_stats(self, **kwargs):
        """Update monitoring stats."""
        self.stats.update(kwargs)

    def get_display(self) -> str:
        """Get current display content."""
        lines = []
        lines.append("═" * 60)
        lines.append("  📡 REAL-TIME MONITOR")
        lines.append("═" * 60)

        # Current task
        task = self.stats.get("current_task", "Idle")
        lines.append(f"  Current Task: {task}")
        items = self.stats.get("items_processed", 0)
        lines.append(f"  Items Processed: {items}")
        lines.append(f"  Errors: {self.stats.get('errors', 0)}")

        lines.append("")
        lines.append("  Recent Logs:")
        lines.append("  " + "-" * 56)

        # Show last 10 logs
        for log in self.logs[-10:]:
            time_str = log["timestamp"].split("T")[1][:8]
            lvl = log["level"]
            msg = log["message"][:40]
            lines.append(f"  {time_str} [{lvl:7}] {msg}")

        return "\n".join(lines)


# =============================================================================
# Utility Functions
# =============================================================================


def print_banner():
    """Print startup banner."""
    ui = TerminalUI()
    ui.print_header()


def create_simple_progress(total: int, description: str = "Progress"):
    """Create a simple progress bar for non-interactive use."""
    return ProgressTracker(TerminalUI(), description)


# =============================================================================
# Global UI Instance
# =============================================================================

ui = TerminalUI()

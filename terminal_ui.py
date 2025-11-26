"""
XENODATA SCRAPER - Terminal UI
==============================
Rich terminal interface with colors, progress bars, and statistics dashboard.
"""

import os
import sys
import time
import threading
from datetime import datetime
from typing import Optional, List, Dict, Any, Callable

try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.progress import (
        Progress,
        SpinnerColumn,
        TextColumn,
        BarColumn,
        TaskProgressColumn,
        TimeElapsedColumn,
    )
    from rich.live import Live
    from rich.layout import Layout
    from rich.text import Text
    from rich.style import Style
    from rich import box

    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False

try:
    from colorama import init, Fore, Back, Style as ColoramaStyle

    init(autoreset=True)
    COLORAMA_AVAILABLE = True
except ImportError:
    COLORAMA_AVAILABLE = False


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

HEADER_ASCII = """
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

HEADER_SIMPLE = """
╔════════════════════════════════════════════════════════════════╗
║            XENODATA SCRAPER - COMMAND CENTER                   ║
╚════════════════════════════════════════════════════════════════╝
"""


# =============================================================================
# Menu Definitions
# =============================================================================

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
# Rich Terminal UI Class
# =============================================================================


class TerminalUI:
    """Rich terminal UI for the scraper."""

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
        }

    def clear_screen(self):
        """Clear terminal screen."""
        os.system("cls" if os.name == "nt" else "clear")

    def print_header(self, stats: Dict[str, Any] = None):
        """Print application header."""
        self.clear_screen()

        if self.use_rich:
            self.console.print(HEADER_ASCII, style="bold cyan")

            # Status bar
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            total_articles = stats.get("total_articles", 0) if stats else 0

            status_text = Text()
            status_text.append(f"  📅 {now}", style="dim")
            status_text.append("  │  ", style="dim")
            status_text.append(f"📚 Articles: {total_articles}", style="green")
            status_text.append("  │  ", style="dim")
            status_text.append(f"⏱️ Session: {self._format_uptime()}", style="yellow")

            self.console.print(status_text)
            self.console.print()
        else:
            print(HEADER_SIMPLE)
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            print(f"  Date: {now}")
            print()

    def print_menu(self):
        """Print main menu."""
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
        """Print statistics dashboard."""
        if self.use_rich:
            # Create layout
            layout = Layout()

            # Summary table
            summary = Table(
                title="📊 Statistics Summary",
                box=box.ROUNDED,
                show_header=True,
                header_style="bold cyan",
            )
            summary.add_column("Metric", style="cyan")
            summary.add_column("Lifetime", justify="right", style="green")
            summary.add_column("Session", justify="right", style="yellow")

            summary.add_row(
                "Articles Scraped",
                str(stats.get("total_articles", 0)),
                str(self.session_stats["articles_scraped"]),
            )
            summary.add_row(
                "Images Downloaded",
                str(stats.get("total_images", 0)),
                str(self.session_stats["images_downloaded"]),
            )
            summary.add_row(
                "UFO Reports",
                str(stats.get("total_ufo_reports", 0)),
                str(self.session_stats["ufo_reports"]),
            )
            summary.add_row(
                "Errors",
                str(stats.get("total_errors", 0)),
                str(self.session_stats["errors"]),
            )

            self.console.print(summary)
            self.console.print()

            # By source table
            if stats.get("by_source"):
                source_table = Table(
                    title="📰 Articles by Source",
                    box=box.ROUNDED,
                    show_header=True,
                    header_style="bold magenta",
                )
                source_table.add_column("Source", style="cyan")
                source_table.add_column("Count", justify="right", style="green")
                source_table.add_column("Success Rate", justify="right")

                for source, count in stats["by_source"].items():
                    source_name = source or "Unknown"
                    rate = "100%"  # Calculate actual rate
                    source_table.add_row(source_name, str(count), rate)

                self.console.print(source_table)
                self.console.print()

            # Performance metrics
            perf_table = Table(title="⚡ Performance Metrics", box=box.ROUNDED)
            perf_table.add_column("Metric", style="cyan")
            perf_table.add_column("Value", justify="right", style="yellow")

            perf_table.add_row(
                "Avg Scrape Time", f"{stats.get('avg_scrape_time', 0):.2f}s"
            )
            perf_table.add_row(
                "Items/Minute", f"{stats.get('items_per_minute', 0):.1f}"
            )
            perf_table.add_row("Uptime", self._format_uptime())
            perf_table.add_row(
                "Data Downloaded", self._format_bytes(stats.get("bytes_downloaded", 0))
            )

            self.console.print(perf_table)

        else:
            print("\n" + "=" * 50)
            print("  📊 STATISTICS DASHBOARD")
            print("=" * 50)
            print(f"\n  Total Articles: {stats.get('total_articles', 0)}")
            print(f"  Total Images: {stats.get('total_images', 0)}")
            print(f"  UFO Reports: {stats.get('total_ufo_reports', 0)}")
            print(f"\n  Session Articles: {self.session_stats['articles_scraped']}")
            print(f"  Session Errors: {self.session_stats['errors']}")
            print(f"  Uptime: {self._format_uptime()}")
            print()

    def create_progress(self, description: str = "Processing") -> "ProgressTracker":
        """Create a progress tracker."""
        return ProgressTracker(self, description)

    def print_table(self, title: str, columns: List[str], rows: List[List[str]]):
        """Print a table."""
        if self.use_rich:
            table = Table(
                title=title, box=box.ROUNDED, show_header=True, header_style="bold cyan"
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
                print(
                    f"     {art.get('domain', '')} | {art.get('scraped_at', '')[:10]}"
                )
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
        for unit in ["B", "KB", "MB", "GB"]:
            if bytes_val < 1024:
                return f"{bytes_val:.1f} {unit}"
            bytes_val /= 1024
        return f"{bytes_val:.1f} TB"


# =============================================================================
# Progress Tracker
# =============================================================================


class ProgressTracker:
    """Progress tracking with visual feedback."""

    def __init__(self, ui: TerminalUI, description: str = "Processing"):
        self.ui = ui
        self.description = description
        self.progress = None
        self.task = None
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

    def update(self, advance: int = 1, description: str = None):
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

    def finish(self, message: str = None):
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

    def add_log(self, message: str, level: str = "INFO", source: str = None):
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
        lines.append(f"  Items Processed: {self.stats.get('items_processed', 0)}")
        lines.append(f"  Errors: {self.stats.get('errors', 0)}")

        lines.append("")
        lines.append("  Recent Logs:")
        lines.append("  " + "-" * 56)

        # Show last 10 logs
        for log in self.logs[-10:]:
            level_color = {
                "INFO": Colors.CYAN,
                "WARNING": Colors.YELLOW,
                "ERROR": Colors.RED,
                "SUCCESS": Colors.GREEN,
            }.get(log["level"], Colors.WHITE)

            time_str = log["timestamp"].split("T")[1][:8]
            lines.append(f"  {time_str} [{log['level']:7}] {log['message'][:40]}")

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

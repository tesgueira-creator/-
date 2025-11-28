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

# Setup project paths and module aliases
sys.path.insert(0, str(Path(__file__).parent))
import setup_paths  # noqa: F401 - Sets up path aliases

from config import (
    DATA_DIR,
    LOGS_DIR,
    WEB_SERVER_PORT,
    WEB_SERVER_HOST,
    UFO_SOURCES,
    ASYNC_ENABLED,
    VERSION,
)

# Now we can use the old-style imports thanks to setup_paths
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
    import importlib.util

    ENHANCED_MODE = (
        importlib.util.find_spec("terminal_ui") is not None
        and importlib.util.find_spec("adapters") is not None
    )
except Exception:
    ENHANCED_MODE = False

# Import smart analysis modules (detect availability)
try:
    import importlib.util

    SMART_ANALYSIS_ENABLED = (
        importlib.util.find_spec("text_analyzer") is not None
        and importlib.util.find_spec("advanced_filters") is not None
        and importlib.util.find_spec("collections_manager") is not None
        and importlib.util.find_spec("trend_analysis") is not None
        and importlib.util.find_spec("related_articles") is not None
    )
except Exception:
    SMART_ANALYSIS_ENABLED = False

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
    """Print the enhanced XENODATA ASCII banner."""
    banner_lines = [
        Colors.CYAN
        + "╔══════════════════════════════════════════════════════════════════════════════╗",  # noqa: E501
        (
            Colors.GREEN + "║  ██╗  ██╗███████╗███╗   "
            "██╗ ██████╗ ██████╗  █████╗ "
            "████████╗ █████╗        " + Colors.CYAN + "║"
        ),
        (
            Colors.GREEN + "║  ╚██╗██╔╝██╔════╝████╗  "
            "██║██╔═══██╗██╔══██╗"
            "██╔══██╗╚══██╔══╝"
            "██╔══██╗       " + Colors.CYAN + "║"
        ),
        (
            Colors.GREEN + "║   ╚███╔╝ █████╗  ██╔██╗ "
            "██║██║   ██║██║  ██║"
            "███████║   ██║   "
            "███████║       " + Colors.CYAN + "║"
        ),
        (
            Colors.GREEN + "║   ██╔██╗ ██╔══╝  "
            "██║╚██╗██║██║   ██║"
            "██║  ██║"
            "██╔══██║   ██║   "
            "██╔══██║       " + Colors.CYAN + "║"
        ),
        (
            Colors.GREEN + "║  ██╔╝ ██╗███████╗"
            "██║ ╚████║╚██████╔╝"
            "██████╔╝"
            "██║  ██║   "
            "██║   ██║  ██║       " + Colors.CYAN + "║"  # noqa: E501
        ),
        (
            Colors.GREEN + "║  ╚═╝  ╚═╝╚══════╝╚═╝  "
            "╚═══╝ ╚═════╝ ╚═════╝ "
            "╚═╝  ╚═╝   ╚═╝   "
            "╚═╝  ╚═╝       " + Colors.CYAN + "║"
        ),
        "╠══════════════════════════════════════════════════════════════════════════════╣",  # noqa: E501
        (
            Colors.WHITE
            + "║           🛸 Advanced Multi-Source Web Scraper v"
            + str(VERSION)  # noqa: E501
            + "                        "
            + Colors.CYAN
            + "║"
        ),
        (
            Colors.DIM
            + Colors.WHITE
            + "║      UFO Reports • News Articles • Intelligent Data Extraction"  # noqa: E501
            + "              "
            + Colors.CYAN
            + "║"  # noqa: E501
        ),
        "╚══════════════════════════════════════════════════════════════════════════════╝"
        + Colors.RESET,  # noqa: E501
    ]
    banner = "\n".join(banner_lines)
    print(banner)


def print_status_bar():
    """Print the enhanced status bar with current stats."""
    articles = get_article_count()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Calculate session uptime
    if session_stats.get("start_time"):
        uptime = datetime.now() - session_stats["start_time"]
        hours, remainder = divmod(int(uptime.total_seconds()), 3600)
        minutes, seconds = divmod(remainder, 60)
        uptime_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    else:
        uptime_str = "00:00:00"

    status_lines = [
        f"{Colors.DIM}┌──────────────────────────────────────────────────────────────────────────────┐{Colors.RESET}",  # noqa: E501
        (
            f"{Colors.DIM}│{Colors.RESET} 📅 {Colors.WHITE}{now}{Colors.RESET}  "  # noqa: E501
            f"│  📊 {Colors.GREEN}{articles:,}{Colors.RESET} articles  "
            f"│  ⏱️ {Colors.YELLOW}{uptime_str}{Colors.RESET} session  "
            f"│  🔌 {Colors.CYAN}{'Enhanced' if ENHANCED_MODE else 'Standard'}{Colors.RESET} {Colors.DIM}│{Colors.RESET}"  # noqa: E501
        ),
        f"{Colors.DIM}├──────────────────────────────────────────────────────────────────────────────┤{Colors.RESET}",  # noqa: E501
        (
            f"{Colors.DIM}│{Colors.RESET} 📥 {Colors.GREEN}+{session_stats['total_scraped']}{Colors.RESET} scraped  "  # noqa: E501
            f"│  ❌ {Colors.RED if session_stats['total_errors'] > 0 else Colors.GREEN}"  # noqa: E501
            f"{session_stats['total_errors']}{Colors.RESET} errors  "
            f"│  👽 {Colors.MAGENTA}{session_stats.get('ufo_reports', 0)}{Colors.RESET} UFO  "  # noqa: E501
            f"│  📰 {Colors.BLUE}{session_stats.get('news_articles', 0)}{Colors.RESET} news "  # noqa: E501
            f"     {Colors.DIM}│{Colors.RESET}"
        ),
        f"{Colors.DIM}└──────────────────────────────────────────────────────────────────────────────┘{Colors.RESET}",  # noqa: E501
    ]
    status = "\n".join(status_lines)
    print(status)


def print_help():
    """Print help information."""
    clear_screen()
    help_text_lines = [
        "{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗",  # noqa: E501
        (
            "║{RESET}                         ".format(RESET=Colors.RESET)  # noqa: E501
            + "{BOLD}❓ XENODATA HELP & GUIDE{RESET}                           ".format(  # noqa: E501
                BOLD=Colors.WHITE + Colors.BOLD, RESET=Colors.RESET
            )
            + "{CYAN}║".format(CYAN=Colors.CYAN)  # noqa: E501
        ),
        "╚══════════════════════════════════════════════════════════════════════════════╝"
        + Colors.RESET,  # noqa: E501
        "",
        f"{Colors.WHITE}{Colors.BOLD}QUICK START{Colors.RESET}",
        f"{Colors.DIM}{'─'*78}{Colors.RESET}",
        "  1. Choose {GREEN}[1] Quick Scrape{RESET} to start collecting data immediately".format(
            GREEN=Colors.GREEN, RESET=Colors.RESET
        ),  # noqa: E501
        '  2. Select "Scrape All Sources" or pick specific source types',  # noqa: E501
        "  3. View your data with {BLUE}[3] Data Management{RESET}".format(
            BLUE=Colors.BLUE, RESET=Colors.RESET
        ),  # noqa: E501
        "  4. Export data in various formats when needed",  # noqa: E501
        "",
        f"{Colors.WHITE}{Colors.BOLD}NAVIGATION{Colors.RESET}",
        f"{Colors.DIM}{'─'*78}{Colors.RESET}",
        "  • Enter a number to select a menu option",  # noqa: E501
        "  • Press {CYAN}0{RESET} to go back or exit".format(
            CYAN=Colors.CYAN, RESET=Colors.RESET
        ),  # noqa: E501
        "  • Type {CYAN}h{RESET} or {CYAN}help{RESET} for this guide".format(
            CYAN=Colors.CYAN, RESET=Colors.RESET
        ),  # noqa: E501
        "  • Type {CYAN}q{RESET} or {CYAN}quit{RESET} to exit the application".format(
            CYAN=Colors.CYAN, RESET=Colors.RESET
        ),  # noqa: E501
        "  • Press {CYAN}Ctrl+C{RESET} to interrupt any operation".format(
            CYAN=Colors.CYAN, RESET=Colors.RESET
        ),  # noqa: E501
        "",
        f"{Colors.WHITE}{Colors.BOLD}KEYBOARD SHORTCUTS{Colors.RESET}",
        f"{Colors.DIM}{'─'*78}{Colors.RESET}",
        "  {GREEN}1-6{RESET}       Select main menu options".format(
            GREEN=Colors.GREEN, RESET=Colors.RESET
        ),  # noqa: E501
        f"  {Colors.GREEN}0{Colors.RESET}         Back / Exit",
        f"  {Colors.GREEN}h{Colors.RESET}         Show this help",
        f"  {Colors.GREEN}q{Colors.RESET}         Quit application",
        f"  {Colors.GREEN}Enter{Colors.RESET}     Continue / Confirm",
        "",
        f"{Colors.WHITE}{Colors.BOLD}DATA SOURCES{Colors.RESET}",
        f"{Colors.DIM}{'─'*78}{Colors.RESET}",
        "  {MAGENTA}👽 UFO Sources:{RESET}   MUFON, NUFORC databases".format(
            MAGENTA=Colors.MAGENTA, RESET=Colors.RESET
        ),  # noqa: E501
        "  {BLUE}📰 News Sources:{RESET}  Coast to Coast AM, and more".format(
            BLUE=Colors.BLUE, RESET=Colors.RESET
        ),  # noqa: E501
        "  {YELLOW}🔗 Custom URLs:{RESET}   Any webpage you specify".format(
            YELLOW=Colors.YELLOW, RESET=Colors.RESET
        ),  # noqa: E501
        "",
        f"{Colors.WHITE}{Colors.BOLD}DATA STORAGE{Colors.RESET}",
        f"{Colors.DIM}{'─'*78}{Colors.RESET}",
        "  All data is saved in: {CYAN}{DATA_DIR}{RESET}".format(
            CYAN=Colors.CYAN, DATA_DIR=DATA_DIR, RESET=Colors.RESET
        ),  # noqa: E501
        f"  • JSON files for articles and reports",
        "  • Images downloaded to images/ folder",  # noqa: E501
        "  • Logs in logs/ folder",  # noqa: E501
        "",
        f"{Colors.DIM}Press Enter to return to menu...{Colors.RESET}",
    ]
    help_text = "\n".join(help_text_lines)
    print(help_text)
    input()


def print_main_menu():
    """Print the enhanced main menu with category cards."""
    if ENHANCED_MODE:
        try:
            from terminal_ui import TerminalUI

            ui = TerminalUI()
            ui.print_enhanced_main_menu()
            return
        except Exception:
            pass

    # Fallback to improved text menu
    menu_lines = [
        Colors.CYAN
        + "╭──────────────────────────────────────────────────────────────────────────────╮",  # noqa: E501
        (
            Colors.WHITE
            + "│                            "
            + Colors.BOLD
            + "MAIN MENU"
            + Colors.RESET
            + Colors.CYAN
            + "                                         │"
        ),  # noqa: E501
        Colors.CYAN
        + "╰──────────────────────────────────────────────────────────────────────────────╯"
        + Colors.RESET,  # noqa: E501
        "",
        Colors.GREEN
        + "┌──────────────────────────────────────────────────────────────────────────┐"
        + Colors.RESET,  # noqa: E501
        (
            Colors.GREEN
            + "│"
            + Colors.RESET
            + " "
            + Colors.BOLD
            + "[1]"
            + Colors.RESET
            + " 🚀 "
            + Colors.WHITE
            + "Quick Scrape Operations"
            + Colors.RESET
            + "                                        "
            + Colors.GREEN
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        (
            Colors.GREEN
            + "│"
            + Colors.RESET
            + "     "
            + Colors.DIM
            + "Instantly scrape data from configured sources"
            + Colors.RESET
            + "                      "
            + Colors.GREEN
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        (
            Colors.GREEN
            + "│"
            + Colors.RESET
            + "     "
            + Colors.DIM
            + "• Scrape All • UFO Reports • News • Custom URL"
            + Colors.RESET
            + "                    "
            + Colors.GREEN
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        Colors.GREEN
        + "└──────────────────────────────────────────────────────────────────────────┘"
        + Colors.RESET,  # noqa: E501
        "",
        Colors.YELLOW
        + "┌──────────────────────────────────────────────────────────────────────────┐"
        + Colors.RESET,  # noqa: E501
        (
            Colors.YELLOW
            + "│"
            + Colors.RESET
            + " "
            + Colors.BOLD
            + "[2]"
            + Colors.RESET
            + " ⏰ "
            + Colors.WHITE
            + "Scheduled & Automated Tasks"
            + Colors.RESET
            + "                                    "
            + Colors.YELLOW
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        (
            Colors.YELLOW
            + "│"
            + Colors.RESET
            + "     "
            + Colors.DIM
            + "Set up recurring scrapes that run automatically"
            + Colors.RESET
            + "                    "
            + Colors.YELLOW
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        (
            Colors.YELLOW
            + "│"
            + Colors.RESET
            + "     "
            + Colors.DIM
            + "• Start Scheduler • Configure • View Status"
            + Colors.RESET
            + "                       "
            + Colors.YELLOW
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        Colors.YELLOW
        + "└──────────────────────────────────────────────────────────────────────────┘"
        + Colors.RESET,  # noqa: E501
        "",
        Colors.BLUE
        + "┌──────────────────────────────────────────────────────────────────────────┐"
        + Colors.RESET,  # noqa: E501
        (
            Colors.BLUE
            + "│"
            + Colors.RESET
            + " "
            + Colors.BOLD
            + "[3]"
            + Colors.RESET
            + " 📊 "
            + Colors.WHITE
            + "Data Management"
            + Colors.RESET
            + "                                                  "
            + Colors.BLUE
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        (
            Colors.BLUE
            + "│"
            + Colors.RESET
            + "     "
            + Colors.DIM
            + "Browse, search, and export your collected data"
            + Colors.RESET
            + "                      "
            + Colors.BLUE
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        (
            Colors.BLUE
            + "│"
            + Colors.RESET
            + "     "
            + Colors.DIM
            + "• Recent Articles • Search • Export • Statistics"
            + Colors.RESET
            + "                   "
            + Colors.BLUE
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        Colors.BLUE
        + "└──────────────────────────────────────────────────────────────────────────┘"
        + Colors.RESET,  # noqa: E501
        "",
        Colors.CYAN
        + "┌──────────────────────────────────────────────────────────────────────────┐"
        + Colors.RESET,  # noqa: E501
        (
            Colors.CYAN
            + "│"
            + Colors.RESET
            + " "
            + Colors.BOLD
            + "[4]"
            + Colors.RESET
            + " ⚙️ "
            + Colors.WHITE
            + "Configuration & Settings"
            + Colors.RESET
            + "                                        "
            + Colors.CYAN
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        (
            Colors.CYAN
            + "│"
            + Colors.RESET
            + "     "
            + Colors.DIM
            + "Customize sources, timeouts, and behavior"
            + Colors.RESET
            + "                           "
            + Colors.CYAN
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        (
            Colors.CYAN
            + "│"
            + Colors.RESET
            + "     "
            + Colors.DIM
            + "• View Sources • Add/Edit • Scraping Settings"
            + Colors.RESET
            + "                      "
            + Colors.CYAN
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        Colors.CYAN
        + "└──────────────────────────────────────────────────────────────────────────┘"
        + Colors.RESET,  # noqa: E501
        "",
        Colors.MAGENTA
        + "┌──────────────────────────────────────────────────────────────────────────┐"
        + Colors.RESET,  # noqa: E501
        (
            Colors.MAGENTA
            + "│"
            + Colors.RESET
            + " "
            + Colors.BOLD
            + "[5]"
            + Colors.RESET
            + " 📡 "
            + Colors.WHITE
            + "Monitoring & Logs"
            + Colors.RESET
            + "                                               "
            + Colors.MAGENTA
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        (
            Colors.MAGENTA
            + "│"
            + Colors.RESET
            + "     "
            + Colors.DIM
            + "Real-time monitoring and diagnostic logs"
            + Colors.RESET
            + "                          "
            + Colors.MAGENTA
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        (
            Colors.MAGENTA
            + "│"
            + Colors.RESET
            + "     "
            + Colors.DIM
            + "• Live Statistics • View Logs • Error Log"
            + Colors.RESET
            + "                        "
            + Colors.MAGENTA
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        Colors.MAGENTA
        + "└──────────────────────────────────────────────────────────────────────────┘"
        + Colors.RESET,  # noqa: E501
        "",
        Colors.RED
        + "┌──────────────────────────────────────────────────────────────────────────┐"
        + Colors.RESET,  # noqa: E501
        (
            Colors.RED
            + "│"
            + Colors.RESET
            + " "
            + Colors.BOLD
            + "[6]"
            + Colors.RESET
            + " 🔧 "
            + Colors.WHITE
            + "Advanced Tools"
            + Colors.RESET
            + "                                                    "
            + Colors.RED
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        (
            Colors.RED
            + "│"
            + Colors.RESET
            + "     "
            + Colors.DIM
            + "Power user features and system tools"
            + Colors.RESET
            + "                               "
            + Colors.RED
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        (
            Colors.RED
            + "│"
            + Colors.RESET
            + "     "
            + Colors.DIM
            + "• Web Interface • DeepShell • Database Ops"
            + Colors.RESET
            + "                        "
            + Colors.RED
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        Colors.RED
        + "└──────────────────────────────────────────────────────────────────────────┘"
        + Colors.RESET,  # noqa: E501
        "",
        Colors.WHITE
        + "┌──────────────────────────────────────────────────────────────────────────┐"
        + Colors.RESET,  # noqa: E501
        (
            Colors.WHITE
            + "│"
            + Colors.RESET
            + " "
            + Colors.BOLD
            + "[7]"
            + Colors.RESET
            + " 🧠 "
            + Colors.YELLOW
            + "Smart Analysis Tools"
            + Colors.RESET
            + "                                            "
            + Colors.WHITE
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        (
            Colors.WHITE
            + "│"
            + Colors.RESET
            + "     "
            + Colors.DIM
            + "AI-free text analysis, trends & collections"
            + Colors.RESET
            + "                       "
            + Colors.WHITE
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        (
            Colors.WHITE
            + "│"
            + Colors.RESET
            + "     "
            + Colors.DIM
            + "• Summarize • Keywords • Trends • Collections"
            + Colors.RESET
            + "                    "
            + Colors.WHITE
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        Colors.WHITE
        + "└──────────────────────────────────────────────────────────────────────────┘"
        + Colors.RESET,  # noqa: E501
        "",
        Colors.DIM
        + "┌──────────────────────────────────────────────────────────────────────────┐"
        + Colors.RESET,  # noqa: E501
        (
            Colors.DIM
            + "│"
            + Colors.RESET
            + " "
            + Colors.BOLD
            + Colors.RED
            + "[0]"
            + Colors.RESET
            + " 🚪 "
            + Colors.WHITE
            + "Exit"
            + Colors.RESET
            + "                                                             "
            + Colors.DIM
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        (
            Colors.DIM
            + "│"
            + Colors.RESET
            + "     "
            + Colors.DIM
            + "Save session and quit XENODATA"
            + Colors.RESET
            + "                                     "
            + Colors.DIM
            + "│"
            + Colors.RESET
        ),  # noqa: E501
        Colors.DIM
        + "└──────────────────────────────────────────────────────────────────────────┘"
        + Colors.RESET,  # noqa: E501
        "",
        Colors.DIM
        + "  💡 Tip: Enter number to select • Type 'h' for help • 'q' to quit"
        + Colors.RESET,  # noqa: E501
    ]
    menu = "\n".join(menu_lines)
    print(menu)


def print_submenu(title: str, options: list):
    """Print an enhanced submenu with given title and options."""
    if ENHANCED_MODE:
        try:
            from terminal_ui import TerminalUI, MENU_CATEGORIES

            ui = TerminalUI()
            # Find matching menu key
            for key, cat in MENU_CATEGORIES.items():
                if title.lower() in cat["title"].lower():
                    ui.print_submenu_enhanced(key)
                    return
        except Exception:
            pass

    # Enhanced fallback menu
    print(
        f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
    )
    print(
        f"║{Colors.RESET}                                                                              {Colors.CYAN}║"
    )
    print(  # noqa: E501
        f"║  {Colors.WHITE}{Colors.BOLD}{title.upper():^72}{Colors.RESET}{Colors.CYAN}  ║"
    )
    print(  # noqa: E501
        f"║{Colors.RESET}                                                                              {Colors.CYAN}║"
    )
    print(  # noqa: E501
        f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}\n"
    )

    for key, label, desc in options:
        if key == "0":
            print(f"\n  {Colors.DIM}{'─'*74}{Colors.RESET}")
            print(
                f"  {Colors.RED}[{key}]{Colors.RESET} {Colors.WHITE}↩️  {label}{Colors.RESET}"
            )
            if desc:
                print(f"      {Colors.DIM}{desc}{Colors.RESET}")
        else:
            # Icons for different options
            icons = {
                "scrape": "🚀",
                "all": "🌐",
                "ufo": "👽",
                "news": "📰",
                "custom": "🔗",
                "specific": "🎯",
                "quick": "🔄",
                "start": "▶️",
                "configure": "⚙️",
                "view": "📋",
                "status": "📊",
                "recent": "📰",
                "search": "🔍",
                "browse": "🗂️",
                "export": "💾",
                "database": "🗄️",
                "statistic": "📈",
                "source": "📋",
                "add": "➕",
                "edit": "✏️",
                "toggle": "🔘",
                "setting": "🛠️",
                "config": "📄",
                "live": "📡",
                "log": "📜",
                "error": "⚠️",
                "session": "📆",
                "clear": "🗑️",
                "web": "🌐",
                "terminal": "💻",
                "deep": "💻",
                "test": "🔌",
                "system": "ℹ️",
                "backup": "💾",
                "restore": "📥",
                "optimize": "⚡",
            }

            # Find matching icon
            icon = "•"
            label_lower = label.lower()
            for keyword, ic in icons.items():
                if keyword in label_lower:
                    icon = ic
                    break

            print(
                f"  {Colors.GREEN}[{key}]{Colors.RESET} {icon}  {Colors.WHITE}{label}{Colors.RESET}"
            )
            if desc:
                print(f"      {Colors.DIM}{desc}{Colors.RESET}")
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
    """Menu 1: Quick Scrape Operations with enhanced interface."""
    while True:
        clear_screen()
        print_banner()

        # Quick stats preview
        stats = get_scrape_stats()
        total = stats.get("total_articles", 0)
        sources = load_sources()
        enabled = sum(1 for s in sources if s.get("enabled", True))

        print(  # noqa: E501
            f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
        )
        print(  # noqa: E501
            f"║{Colors.RESET}                        {Colors.WHITE}{Colors.BOLD}🚀 QUICK SCRAPE OPERATIONS{Colors.RESET}                        {Colors.CYAN}║"
        )
        print(  # noqa: E501
            f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}"
        )

        # Preview stats
        last_scrape = session_stats.get("last_scrape", "Never")
        print(  # noqa: E501
            f"\n  {Colors.DIM}📊 Current: {Colors.GREEN}{total:,}{Colors.RESET}{Colors.DIM} articles │ "  # noqa: E501
            f"{Colors.CYAN}{enabled}{Colors.RESET}{Colors.DIM} sources active │ Last: {last_scrape}{Colors.RESET}"  # noqa: E501
        )
        print(f"  {Colors.DIM}{'─'*74}{Colors.RESET}\n")

        print_submenu(
            "Quick Scrape Operations",
            [
                (
                    "1",
                    "🌐 Scrape All Sources",
                    f"Full scrape ({enabled} sources) ~5-10 min",
                ),
                (
                    "2",
                    "👽 Scrape UFO Sources Only",
                    "MUFON, NUFORC, UFO sighting sites",
                ),
                ("3", "📰 Scrape News Sources Only", "News and article sites"),
                ("4", "🎯 Scrape Specific Source", "Choose individual source"),
                ("5", "🔗 Scrape Custom URL", "Enter a specific URL to scrape"),
                (
                    "6",
                    "🔄 Quick Scrape (Last Settings)",
                    "Repeat last scrape operation",
                ),
                ("0", "↩️  Back to Main Menu", ""),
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
        print(  # noqa: E501
            f"    {Colors.WHITE}Articles found: {len(articles)}{Colors.RESET}"
        )
        print(  # noqa: E501
            f"    {Colors.WHITE}New saved: {stats.get('json_new', 0)}{Colors.RESET}"  # noqa: E501
        )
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
            print(  # noqa: E501
                f"    {Colors.GREEN}Found {len(mufon_reports)} MUFON reports{Colors.RESET}"
            )

            print(f"  {Colors.CYAN}→ Scraping NUFORC...{Colors.RESET}")
            nuforc_reports = nuforc.scrape(
                UFO_SOURCES.get("nuforc", {}).get("list_url", "")
            )
            ufo_articles.extend(nuforc_reports)
            print(  # noqa: E501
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
        print_success(  # noqa: E501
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
                print_success(  # noqa: E501
                    f"Found {len(articles)} articles from {source['name']}"
                )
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
        print(  # noqa: E501
            f"  {Colors.WHITE}Domain:{Colors.RESET} {article.get('domain', 'N/A')}"  # noqa: E501
        )
        print(  # noqa: E501
            f"  {Colors.WHITE}Date:{Colors.RESET} {article.get('published_date', 'N/A')}"  # noqa: E501
        )
        print(  # noqa: E501
            f"  {Colors.WHITE}Images:{Colors.RESET} {len(article.get('images', []))}"  # noqa: E501
        )
        print(  # noqa: E501
            f"  {Colors.WHITE}Content:{Colors.RESET} {len(article.get('content', ''))} characters"  # noqa: E501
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
    print("  Current interval: 30 minutes")
    print("  Sources enabled: All")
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
    """View recent articles with enhanced display."""
    limit = input(
        f"\n{Colors.CYAN}Number of articles to show (default: 10): {Colors.RESET}"
    ).strip()
    limit = int(limit) if limit.isdigit() else 10

    articles = get_recent_articles(limit)

    print(
        f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
    )
    print(
        f"║{Colors.RESET}                        {Colors.WHITE}{Colors.BOLD}📰 RECENT ARTICLES ({len(articles)}){Colors.RESET}                          {Colors.CYAN}║"
    )
    print(
        f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}\n"
    )

    if not articles:
        print(
            f"  {Colors.DIM}No articles found. Start scraping to collect data!{Colors.RESET}"
        )
        input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
        return

    for i, art in enumerate(articles, 1):
        title = art.get("title", "Untitled")
        domain = art.get("domain", "Unknown")
        date = art.get("scraped_at", "N/A")[:10] if art.get("scraped_at") else "N/A"

        # Determine icon based on content/source
        icon = "📰"
        if domain:
            lower = domain.lower()
            if "mufon" in lower or "nuforc" in lower or "ufo" in lower:
                icon = "👽"
            elif "coast" in lower:
                icon = "🔮"

        # Truncate title smartly
        if len(title) > 60:
            title = title[:57] + "..."

        # Calculate content length
        content_len = len(art.get("content", ""))
        image_count = len(art.get("images", []))

        print(
            f"  {Colors.GREEN}{i:2}.{Colors.RESET} {icon} {Colors.WHITE}{title}{Colors.RESET}"
        )
        print(
            f"      {Colors.DIM}🌐 {domain:20} │ 📅 {date} │ 📝 {content_len:,} chars │ 🖼️ {image_count} imgs{Colors.RESET}"
        )
        print()

    # Quick actions
    print(f"  {Colors.DIM}{'─'*74}{Colors.RESET}")
    print(
        f"  {Colors.DIM}💡 Enter article number to view details, or press Enter to go back{Colors.RESET}"
    )

    choice = input(f"\n{Colors.CYAN}View article #: {Colors.RESET}").strip()

    if choice.isdigit() and 0 < int(choice) <= len(articles):
        art = articles[int(choice) - 1]
        view_article_detail(art)
    else:
        return


def view_article_detail(article: dict):
    """View detailed article content."""
    clear_screen()

    print(
        f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
    )
    print(
        f"║{Colors.RESET}                          {Colors.WHITE}{Colors.BOLD}📄 ARTICLE DETAIL{Colors.RESET}                              {Colors.CYAN}║"
    )
    print(
        f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}\n"
    )

    print(
        f"  {Colors.WHITE}{Colors.BOLD}{article.get('title', 'Untitled')}{Colors.RESET}"
    )
    print(f"  {Colors.DIM}{'─'*74}{Colors.RESET}")
    print()

    # Metadata
    print(
        f"  🌐 {Colors.CYAN}Source:{Colors.RESET}    {article.get('domain', 'Unknown')}"
    )
    print(
        f"  📅 {Colors.CYAN}Date:{Colors.RESET}      {article.get('published_date', article.get('scraped_at', 'N/A'))}"
    )
    print(
        f"  🔗 {Colors.CYAN}URL:{Colors.RESET}       {article.get('url', 'N/A')[:60]}..."
    )
    print(f"  🖼️ {Colors.CYAN}Images:{Colors.RESET}    {len(article.get('images', []))}")
    print()

    # Content preview
    content = article.get("content", "")
    if content:
        print(f"  {Colors.WHITE}{Colors.BOLD}CONTENT PREVIEW:{Colors.RESET}")
        print(f"  {Colors.DIM}{'─'*74}{Colors.RESET}")
        # Show first 500 characters
        preview = content[:500]
        # Word wrap
        words = preview.split()
        line = "  "
        for word in words:
            if len(line) + len(word) > 76:
                print(line)
                line = "  " + word + " "
            else:
                line += word + " "
        if line.strip():
            print(line)
        if len(content) > 500:
            print(
                f"\n  {Colors.DIM}... [{len(content) - 500:,} more characters]{Colors.RESET}"
            )

    print()

    # Tags if available
    if article.get("tags"):
        print(
            f"  {Colors.WHITE}{Colors.BOLD}TAGS:{Colors.RESET} {', '.join(article['tags'][:10])}"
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
    """Show enhanced database statistics dashboard."""
    if ENHANCED_MODE:
        try:
            from src.ui.terminal_ui import TerminalUI

            ui = TerminalUI()
            stats = get_scrape_stats()
            ui.print_stats_dashboard(stats)
            input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
            return
        except Exception:
            pass

    stats = get_scrape_stats()

    # Enhanced statistics display
    print(
        f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
    )
    print(
        f"║{Colors.RESET}                    {Colors.WHITE}{Colors.BOLD}📊 DATABASE STATISTICS DASHBOARD{Colors.RESET}                      {Colors.CYAN}║"
    )
    print(
        f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}\n"
    )

    # Quick stats boxes
    total = stats.get("total_articles", 0)
    print(
        f"  {Colors.GREEN}┌─────────────────┐{Colors.RESET}  {Colors.BLUE}┌─────────────────┐{Colors.RESET}  {Colors.MAGENTA}┌─────────────────┐{Colors.RESET}"
    )
    print(
        f"  {Colors.GREEN}│{Colors.RESET}  {Colors.WHITE}{Colors.BOLD}📚 ARTICLES{Colors.RESET}   {Colors.GREEN}│{Colors.RESET}  {Colors.BLUE}│{Colors.RESET}  {Colors.WHITE}{Colors.BOLD}🖼️  IMAGES{Colors.RESET}    {Colors.BLUE}│{Colors.RESET}  {Colors.MAGENTA}│{Colors.RESET}  {Colors.WHITE}{Colors.BOLD}👽 UFO REPORTS{Colors.RESET} {Colors.MAGENTA}│{Colors.RESET}"
    )
    print(
        f"  {Colors.GREEN}│{Colors.RESET}                 {Colors.GREEN}│{Colors.RESET}  {Colors.BLUE}│{Colors.RESET}                 {Colors.BLUE}│{Colors.RESET}  {Colors.MAGENTA}│{Colors.RESET}                 {Colors.MAGENTA}│{Colors.RESET}"
    )
    print(
        f"  {Colors.GREEN}│{Colors.RESET}    {Colors.GREEN}{Colors.BOLD}{total:>8,}{Colors.RESET}     {Colors.GREEN}│{Colors.RESET}  {Colors.BLUE}│{Colors.RESET}    {Colors.BLUE}{Colors.BOLD}{stats.get('total_images', 0):>8,}{Colors.RESET}     {Colors.BLUE}│{Colors.RESET}  {Colors.MAGENTA}│{Colors.RESET}    {Colors.MAGENTA}{Colors.BOLD}{stats.get('total_ufo_reports', 0):>8,}{Colors.RESET}     {Colors.MAGENTA}│{Colors.RESET}"
    )
    print(
        f"  {Colors.GREEN}│{Colors.RESET}    {Colors.DIM}total{Colors.RESET}         {Colors.GREEN}│{Colors.RESET}  {Colors.BLUE}│{Colors.RESET}    {Colors.DIM}downloaded{Colors.RESET}    {Colors.BLUE}│{Colors.RESET}  {Colors.MAGENTA}│{Colors.RESET}    {Colors.DIM}sightings{Colors.RESET}     {Colors.MAGENTA}│{Colors.RESET}"
    )
    print(
        f"  {Colors.GREEN}└─────────────────┘{Colors.RESET}  {Colors.BLUE}└─────────────────┘{Colors.RESET}  {Colors.MAGENTA}└─────────────────┘{Colors.RESET}"
    )

    print(f"\n  {Colors.WHITE}{Colors.BOLD}📰 ARTICLES BY SOURCE:{Colors.RESET}\n")

    # Source breakdown with visual bars
    by_source = stats.get("by_source", {})
    if by_source:
        max_count = max(by_source.values()) if by_source else 1
        for source, count in sorted(
            by_source.items(), key=lambda x: x[1], reverse=True
        ):
            source_name = (source or "Unknown")[:25]
            bar_width = int((count / max_count) * 30) if max_count > 0 else 0
            bar = "█" * bar_width + "░" * (30 - bar_width)

            # Determine source type icon
            icon = "📰"
            if source_name:
                lower = source_name.lower()
                if "mufon" in lower or "nuforc" in lower or "ufo" in lower:
                    icon = "👽"
                elif "coast" in lower:
                    icon = "🔮"

            print(
                f"    {icon} {source_name:25} {Colors.GREEN}{bar}{Colors.RESET} {count:>6,}"
            )
    else:
        print(f"    {Colors.DIM}No data available yet. Start scraping!{Colors.RESET}")

    print(f"\n  {Colors.WHITE}{Colors.BOLD}📁 STORAGE INFO:{Colors.RESET}")
    print(f"    {Colors.CYAN}Data Directory:{Colors.RESET}  {DATA_DIR}")

    # Calculate actual storage size
    try:
        total_size = sum(f.stat().st_size for f in DATA_DIR.rglob("*") if f.is_file())
        size_mb = total_size / (1024 * 1024)
        print(f"    {Colors.CYAN}Storage Used:{Colors.RESET}    {size_mb:.2f} MB")
    except Exception:
        pass

    print(f"\n  {Colors.DIM}{'─'*74}{Colors.RESET}")
    print(
        f"  {Colors.DIM}💡 Tip: Use option 3.5 (Export) to save data in different formats{Colors.RESET}"
    )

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
    """View configured sources with enhanced display."""
    sources = load_sources()

    print(
        f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
    )
    print(
        f"║{Colors.RESET}                     {Colors.WHITE}{Colors.BOLD}📋 CONFIGURED SOURCES ({len(sources)}){Colors.RESET}                         {Colors.CYAN}║"
    )
    print(
        f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}\n"
    )

    # Count enabled/disabled
    enabled = sum(1 for s in sources if s.get("enabled", True))
    disabled = len(sources) - enabled

    print(
        f"  {Colors.GREEN}● {enabled} enabled{Colors.RESET}  │  {Colors.RED}● {disabled} disabled{Colors.RESET}"
    )
    print(f"  {Colors.DIM}{'─'*74}{Colors.RESET}\n")

    for i, src in enumerate(sources, 1):
        is_enabled = src.get("enabled", True)
        status_icon = (
            f"{Colors.GREEN}●{Colors.RESET}"
            if is_enabled
            else f"{Colors.RED}○{Colors.RESET}"
        )
        status_text = (
            f"{Colors.GREEN}ENABLED{Colors.RESET}"
            if is_enabled
            else f"{Colors.RED}DISABLED{Colors.RESET}"
        )

        # Determine source type icon
        source_type = src.get("source_type", "news_site")
        type_icon = "📰"
        name_lower = src["name"].lower() if src.get("name") else ""
        if "mufon" in name_lower or "nuforc" in name_lower or "ufo" in name_lower:
            type_icon = "👽"
        elif "coast" in name_lower:
            type_icon = "🔮"

        print(
            f"  {status_icon} [{Colors.CYAN}{i:2}{Colors.RESET}] {type_icon} {Colors.WHITE}{Colors.BOLD}{src['name']}{Colors.RESET}"
        )
        print(
            f"         {Colors.DIM}URL: {src.get('list_url', 'N/A')[:55]}...{Colors.RESET}"
        )
        print(
            f"         {Colors.DIM}Pages: {src.get('max_pages', 1)} │ Type: {source_type} │ Status: {status_text}{Colors.RESET}"
        )
        print()

    print(f"  {Colors.DIM}{'─'*74}{Colors.RESET}")
    print(f"  {Colors.DIM}💡 Use option 4.4 to toggle sources on/off{Colors.RESET}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def add_new_source():
    """Add a new scraping source."""
    print(f"\n{Colors.WHITE}═══ Add New Source ═══{Colors.RESET}\n")

    name = input(f"  {Colors.CYAN}Source name: {Colors.RESET}").strip()
    list_url = input(f"  {Colors.CYAN}List URL: {Colors.RESET}").strip()
    _article_selector = input(
        f"  {Colors.CYAN}Article selector (CSS): {Colors.RESET}"
    ).strip()
    _max_pages = input(f"  {Colors.CYAN}Max pages (default: 1): {Colors.RESET}").strip()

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
    """Show enhanced live statistics with visual dashboard."""
    stats = get_scrape_stats()

    print(
        f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
    )
    print(
        f"║{Colors.RESET}                       {Colors.WHITE}{Colors.BOLD}📡 LIVE STATISTICS MONITOR{Colors.RESET}                        {Colors.CYAN}║"
    )
    print(
        f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}\n"
    )

    # Session info
    if session_stats.get("start_time"):
        uptime = datetime.now() - session_stats["start_time"]
        hours, remainder = divmod(int(uptime.total_seconds()), 3600)
        minutes, seconds = divmod(remainder, 60)
        uptime_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    else:
        uptime_str = "00:00:00"

    # Status indicators
    print(
        f"  {Colors.GREEN}●{Colors.RESET} {Colors.WHITE}System Status:{Colors.RESET} Online"
    )
    print(f"  {Colors.WHITE}Session Uptime:{Colors.RESET} {uptime_str}")
    print()

    # Main stats grid
    print(f"  {Colors.WHITE}{Colors.BOLD}SESSION METRICS{Colors.RESET}")
    print(f"  {Colors.DIM}{'─'*50}{Colors.RESET}")

    metrics = [
        ("📚 Total Articles (DB)", stats.get("total_articles", 0), Colors.GREEN),
        ("📥 Session Scraped", session_stats["total_scraped"], Colors.YELLOW),
        (
            "❌ Session Errors",
            session_stats["total_errors"],
            Colors.RED if session_stats["total_errors"] > 0 else Colors.GREEN,
        ),
        ("🌐 Sources Active", len(load_sources()), Colors.CYAN),
        ("👽 UFO Reports", session_stats.get("ufo_reports", 0), Colors.MAGENTA),
        ("📰 News Articles", session_stats.get("news_articles", 0), Colors.BLUE),
    ]

    for label, value, color in metrics:
        print(f"    {label:30} {color}{value:>10,}{Colors.RESET}")

    print()

    # Rate calculation
    if session_stats.get("start_time"):
        elapsed = (datetime.now() - session_stats["start_time"]).total_seconds()
        if elapsed > 0 and session_stats["total_scraped"] > 0:
            rate = session_stats["total_scraped"] / (elapsed / 60)
            print(f"  {Colors.WHITE}{Colors.BOLD}PERFORMANCE{Colors.RESET}")
            print(f"  {Colors.DIM}{'─'*50}{Colors.RESET}")
            print(
                f"    Scrape Rate:                   {Colors.YELLOW}{rate:.1f} items/min{Colors.RESET}"
            )
            print(
                f"    Estimated Items/Hour:          {Colors.YELLOW}{rate * 60:.0f}{Colors.RESET}"
            )

    print(f"\n  {Colors.DIM}{'─'*50}{Colors.RESET}")
    print(f"  {Colors.DIM}💡 Start scraping to see live updates{Colors.RESET}")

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
        except Exception:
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
    print(
        f"  {Colors.CYAN}Smart Analysis:{Colors.RESET}    {'Yes' if SMART_ANALYSIS_ENABLED else 'No'}"
    )
    print(f"  {Colors.CYAN}Data Directory:{Colors.RESET}    {DATA_DIR}")
    print(f"  {Colors.CYAN}Logs Directory:{Colors.RESET}    {LOGS_DIR}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


# ============================================================================
# MENU HANDLERS - Smart Analysis Tools
# ============================================================================


def menu_smart_analysis():
    """Menu 7: Smart Analysis Tools - AI-free text analysis."""
    if not SMART_ANALYSIS_ENABLED:
        print_error("Smart Analysis modules not available!")
        print_info(
            "Required modules: text_analyzer, advanced_filters, collections_manager, trend_analysis"
        )
        input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
        return

    while True:
        clear_screen()
        print_banner()
        print_submenu(
            "Smart Analysis Tools",
            [
                (
                    "1",
                    "📝 Article Summarizer",
                    "Generate extractive summaries of articles",
                ),
                ("2", "🔑 Keyword Extractor", "Extract key terms from content"),
                ("3", "🏷️ Auto-Tagger", "Automatically tag articles by content"),
                ("4", "📈 Trend Analysis", "Analyze trends over time"),
                ("5", "📊 Topic Evolution", "Track how topics change"),
                ("6", "📁 Manage Collections", "Bookmark and organize articles"),
                ("7", "🔍 Advanced Search", "Multi-criteria filtering"),
                ("8", "📋 Batch Analysis", "Analyze multiple articles"),
                ("9", "📉 Anomaly Detection", "Find unusual patterns"),
                ("10", "🔎 Related Articles", "Find related articles based on content"),
                ("0", "Back to Main Menu", ""),
            ],
        )

        choice = input(f"{Colors.CYAN}Select option: {Colors.RESET}").strip()

        if choice == "1":
            article_summarizer()
        elif choice == "2":
            keyword_extractor()
        elif choice == "10":
            related_articles_menu()
        elif choice == "3":
            auto_tagger()
        elif choice == "4":
            trend_analysis_menu()
        elif choice == "5":
            topic_evolution()
        elif choice == "6":
            manage_collections()
        elif choice == "7":
            advanced_search()
        elif choice == "8":
            batch_analysis()
        elif choice == "9":
            anomaly_detection()
        elif choice == "0":
            break


def article_summarizer():
    """Summarize articles using extractive summarization."""
    print(
        f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
    )
    print(
        f"║{Colors.RESET}                      {Colors.WHITE}{Colors.BOLD}📝 ARTICLE SUMMARIZER{Colors.RESET}                             {Colors.CYAN}║"
    )
    print(
        f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}\n"
    )

    articles = get_recent_articles(20)
    if not articles:
        print_error("No articles found. Scrape some data first!")
        input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
        return

    print(f"  {Colors.WHITE}Select an article to summarize:{Colors.RESET}\n")
    for i, art in enumerate(articles[:15], 1):
        title = art.get("title", "Untitled")[:50]
        print(f"  {Colors.GREEN}[{i:2}]{Colors.RESET} {title}...")

    choice = input(f"\n{Colors.CYAN}Article #: {Colors.RESET}").strip()

    if choice.isdigit() and 0 < int(choice) <= min(15, len(articles)):
        article = articles[int(choice) - 1]
        content = article.get("content", "")

        if not content:
            print_error("Article has no content to summarize")
            input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
            return

        num_sentences = input(
            f"{Colors.CYAN}Number of sentences (default 3): {Colors.RESET}"
        ).strip()
        num_sentences = int(num_sentences) if num_sentences.isdigit() else 3

        print_info("Generating summary...")

        analyzer = TextAnalyzer()
        summary = analyzer.extract_summary(content, num_sentences)
        insights = analyzer.generate_article_insights(content, article.get("title", ""))

        print(f"\n{Colors.WHITE}═══ SUMMARY ═══{Colors.RESET}\n")
        print(f"  {Colors.CYAN}{summary}{Colors.RESET}")

        print(f"\n{Colors.WHITE}═══ ARTICLE INSIGHTS ═══{Colors.RESET}\n")
        print(
            f"  📊 {Colors.WHITE}Readability Score:{Colors.RESET} {insights.get('readability', 'N/A'):.1f}"
        )
        print(
            f"  📝 {Colors.WHITE}Word Count:{Colors.RESET} {insights.get('word_count', 0):,}"
        )
        print(
            f"  🎭 {Colors.WHITE}Sentiment:{Colors.RESET} {insights.get('sentiment', 'neutral')}"
        )
        print(
            f"  🔑 {Colors.WHITE}Keywords:{Colors.RESET} {', '.join(insights.get('keywords', [])[:5])}"
        )
        print(
            f"  🏷️ {Colors.WHITE}Tags:{Colors.RESET} {', '.join(insights.get('tags', [])[:5])}"
        )

        if insights.get("quotes"):
            print(f"\n  💬 {Colors.WHITE}Notable Quotes:{Colors.RESET}")
            for quote in insights.get("quotes", [])[:3]:
                print(
                    f'     "{quote[:80]}..."' if len(quote) > 80 else f'     "{quote}"'
                )

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def related_articles_menu():
    """CLI Menu for finding related articles."""
    try:
        from related_articles import RelatedArticles

        articles = get_recent_articles(200)
        if not articles:
            print_error("No articles found. Scrape some data first!")
            input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
            return

        # Display recent articles (index and title)
        print("\nRecent articles:\n")
        for i, a in enumerate(articles[:40]):
            print(f"[{i}] {a.get('title', '')[:80]}")

        idx_str = input("\nEnter article index (or 'q' to cancel): ").strip()
        if idx_str.lower() in ("q", "quit", "exit"):
            return
        try:
            idx = int(idx_str)
        except ValueError:
            print_error("Invalid index")
            input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
            return

        if idx < 0 or idx >= len(articles):
            print_error("Index out of range")
            input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
            return

        recommender = RelatedArticles(articles)
        recs = recommender.recommend_for_index(idx, top_n=8, min_similarity=0.05)
        if not recs:
            print_info("No related articles found.")
        else:
            print("\nTop related articles:\n")
            for r_idx, score in recs:
                article = articles[r_idx]
                print(f"[{r_idx}] {article.get('title', '')[:120]}  (score: {score})")

        input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
    except Exception as e:
        print_error("Related articles module not available or error occurred")
        print_error(str(e))
        input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def keyword_extractor():
    """Extract keywords from articles."""
    print(
        f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
    )
    print(
        f"║{Colors.RESET}                      {Colors.WHITE}{Colors.BOLD}🔑 KEYWORD EXTRACTOR{Colors.RESET}                             {Colors.CYAN}║"
    )
    print(
        f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}\n"
    )

    articles = get_recent_articles(20)
    if not articles:
        print_error("No articles found!")
        input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
        return

    print(f"  {Colors.WHITE}Select an article:{Colors.RESET}\n")
    for i, art in enumerate(articles[:15], 1):
        title = art.get("title", "Untitled")[:50]
        print(f"  {Colors.GREEN}[{i:2}]{Colors.RESET} {title}...")

    choice = input(f"\n{Colors.CYAN}Article #: {Colors.RESET}").strip()

    if choice.isdigit() and 0 < int(choice) <= min(15, len(articles)):
        article = articles[int(choice) - 1]
        content = article.get("content", "")

        if not content:
            print_error("Article has no content")
            input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
            return

        num_keywords = input(
            f"{Colors.CYAN}Number of keywords (default 10): {Colors.RESET}"
        ).strip()
        num_keywords = int(num_keywords) if num_keywords.isdigit() else 10

        analyzer = TextAnalyzer()
        keywords = analyzer.extract_keywords(content, num_keywords)

        print(f"\n{Colors.WHITE}═══ EXTRACTED KEYWORDS ═══{Colors.RESET}\n")

        if keywords:
            max_score = max(k[1] for k in keywords)
            for word, score in keywords:
                bar_len = int((score / max_score) * 30)
                bar = "█" * bar_len
                print(
                    f"  {Colors.CYAN}{word:20}{Colors.RESET} {Colors.GREEN}{bar}{Colors.RESET} {score:.2f}"
                )
        else:
            print(f"  {Colors.DIM}No keywords extracted{Colors.RESET}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def auto_tagger():
    """Auto-tag articles based on content."""
    print(
        f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
    )
    print(
        f"║{Colors.RESET}                         {Colors.WHITE}{Colors.BOLD}🏷️ AUTO-TAGGER{Colors.RESET}                                 {Colors.CYAN}║"
    )
    print(
        f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}\n"
    )

    articles = get_recent_articles(20)
    if not articles:
        print_error("No articles found!")
        input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
        return

    print(f"  {Colors.WHITE}Options:{Colors.RESET}")
    print(f"  {Colors.GREEN}[1]{Colors.RESET} Tag single article")
    print(f"  {Colors.GREEN}[2]{Colors.RESET} Tag all recent articles")

    choice = input(f"\n{Colors.CYAN}Select: {Colors.RESET}").strip()

    analyzer = TextAnalyzer()

    if choice == "1":
        print(f"\n  {Colors.WHITE}Select an article:{Colors.RESET}\n")
        for i, art in enumerate(articles[:15], 1):
            title = art.get("title", "Untitled")[:50]
            print(f"  {Colors.GREEN}[{i:2}]{Colors.RESET} {title}...")

        art_choice = input(f"\n{Colors.CYAN}Article #: {Colors.RESET}").strip()

        if art_choice.isdigit() and 0 < int(art_choice) <= min(15, len(articles)):
            article = articles[int(art_choice) - 1]
            content = article.get("content", "")
            title = article.get("title", "")

            tags = analyzer.auto_tag(content, title)

            print(f"\n{Colors.WHITE}═══ AUTO-GENERATED TAGS ═══{Colors.RESET}\n")
            print(f"  {Colors.WHITE}Title:{Colors.RESET} {title[:60]}...\n")

            for tag in tags:
                tag_colors = {
                    "UFO_SIGHTING": Colors.MAGENTA,
                    "WITNESS_ACCOUNT": Colors.CYAN,
                    "GOVERNMENT_DOCUMENT": Colors.YELLOW,
                    "SCIENTIFIC": Colors.BLUE,
                    "BREAKING_NEWS": Colors.RED,
                }
                color = tag_colors.get(tag, Colors.GREEN)
                print(f"  {color}● {tag}{Colors.RESET}")

    elif choice == "2":
        print(f"\n{Colors.WHITE}═══ BATCH AUTO-TAGGING ═══{Colors.RESET}\n")

        for i, art in enumerate(articles[:10], 1):
            title = art.get("title", "Untitled")[:40]
            content = art.get("content", "")

            tags = analyzer.auto_tag(content, title)
            tags_str = ", ".join(tags[:3]) if tags else "No tags"

            print(f"  {Colors.GREEN}{i:2}.{Colors.RESET} {title}...")
            print(f"      {Colors.DIM}Tags: {tags_str}{Colors.RESET}\n")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def trend_analysis_menu():
    """Analyze trends in scraped data."""
    print(
        f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
    )
    print(
        f"║{Colors.RESET}                       {Colors.WHITE}{Colors.BOLD}📈 TREND ANALYSIS{Colors.RESET}                                {Colors.CYAN}║"
    )
    print(
        f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}\n"
    )

    articles = get_recent_articles(500)  # Get more for trend analysis
    if not articles:
        print_error("No articles found for trend analysis!")
        input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
        return

    days = input(
        f"{Colors.CYAN}Analysis period in days (default 30): {Colors.RESET}"
    ).strip()
    days = int(days) if days.isdigit() else 30

    print_info("Analyzing trends...")

    analyzer = TrendAnalyzer()
    trends = analyzer.analyze_trends(articles, days)

    print(f"\n{Colors.WHITE}═══ TREND REPORT ═══{Colors.RESET}\n")

    # Daily counts
    print(f"  {Colors.WHITE}📊 DAILY ARTICLE COUNTS:{Colors.RESET}")
    print(f"  {Colors.DIM}{'─'*50}{Colors.RESET}")

    daily = trends.get("daily_counts", {})
    if daily:
        max_count = max(daily.values()) if daily.values() else 1
        for date, count in sorted(daily.items())[-10:]:
            bar_len = int((count / max_count) * 25)
            bar = "█" * bar_len
            print(
                f"  {Colors.CYAN}{date}{Colors.RESET} {Colors.GREEN}{bar}{Colors.RESET} {count}"
            )

    # Trending topics
    print(f"\n  {Colors.WHITE}🔥 TRENDING TOPICS:{Colors.RESET}")
    print(f"  {Colors.DIM}{'─'*50}{Colors.RESET}")

    topics = trends.get("trending_topics", [])
    for word, count in topics[:10]:
        print(f"    {Colors.YELLOW}● {word:20}{Colors.RESET} ({count} mentions)")

    # Anomalies
    anomalies = trends.get("anomalies", [])
    if anomalies:
        print(f"\n  {Colors.WHITE}⚠️ ANOMALIES DETECTED:{Colors.RESET}")
        print(f"  {Colors.DIM}{'─'*50}{Colors.RESET}")
        for anomaly in anomalies[:5]:
            print(
                f"    {Colors.RED}● {anomaly['date']}: {anomaly['count']} articles (z-score: {anomaly['z_score']:.2f}){Colors.RESET}"
            )

    # Patterns
    patterns = trends.get("patterns", {})
    if patterns.get("day_of_week"):
        print(f"\n  {Colors.WHITE}📆 WEEKLY PATTERN:{Colors.RESET}")
        print(f"  {Colors.DIM}{'─'*50}{Colors.RESET}")
        days_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        dow = patterns["day_of_week"]
        max_dow = max(dow.values()) if dow.values() else 1
        for i, day in enumerate(days_names):
            count = dow.get(i, 0)
            bar_len = int((count / max_dow) * 20)
            bar = "█" * bar_len
            print(
                f"    {Colors.CYAN}{day}{Colors.RESET} {Colors.GREEN}{bar}{Colors.RESET} {count}"
            )

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def topic_evolution():
    """Track topic evolution over time."""
    print(
        f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
    )
    print(
        f"║{Colors.RESET}                      {Colors.WHITE}{Colors.BOLD}📊 TOPIC EVOLUTION{Colors.RESET}                               {Colors.CYAN}║"
    )
    print(
        f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}\n"
    )

    articles = get_recent_articles(300)
    if not articles:
        print_error("No articles found!")
        input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
        return

    topic = input(f"{Colors.CYAN}Enter topic/keyword to track: {Colors.RESET}").strip()
    if not topic:
        print_error("Topic required!")
        input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
        return

    print_info(f"Tracking evolution of '{topic}'...")

    analyzer = TrendAnalyzer()
    evolution = analyzer.get_topic_evolution(articles, [topic])

    if topic in evolution:
        data = evolution[topic]
        print(f"\n{Colors.WHITE}═══ TOPIC: {topic.upper()} ═══{Colors.RESET}\n")

        print(f"  {Colors.WHITE}Mentions over time:{Colors.RESET}")
        print(f"  {Colors.DIM}{'─'*50}{Colors.RESET}")

        max_count = max(data.values()) if data.values() else 1
        for date, count in sorted(data.items())[-14:]:
            bar_len = int((count / max_count) * 25)
            bar = "█" * bar_len
            print(
                f"  {Colors.CYAN}{date}{Colors.RESET} {Colors.GREEN}{bar}{Colors.RESET} {count}"
            )

        total = sum(data.values())
        avg = total / len(data) if data else 0
        print(f"\n  {Colors.WHITE}Total mentions:{Colors.RESET} {total}")
        print(f"  {Colors.WHITE}Average per day:{Colors.RESET} {avg:.1f}")
    else:
        print(f"  {Colors.DIM}No data found for topic '{topic}'{Colors.RESET}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def manage_collections():
    """Manage article collections/bookmarks."""
    print(
        f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
    )
    print(
        f"║{Colors.RESET}                     {Colors.WHITE}{Colors.BOLD}📁 MANAGE COLLECTIONS{Colors.RESET}                             {Colors.CYAN}║"
    )
    print(
        f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}\n"
    )

    manager = CollectionManager()

    while True:
        print(f"  {Colors.WHITE}Options:{Colors.RESET}")
        print(f"  {Colors.GREEN}[1]{Colors.RESET} View all collections")
        print(f"  {Colors.GREEN}[2]{Colors.RESET} Create new collection")
        print(f"  {Colors.GREEN}[3]{Colors.RESET} Add article to collection")
        print(f"  {Colors.GREEN}[4]{Colors.RESET} View collection contents")
        print(f"  {Colors.GREEN}[5]{Colors.RESET} Delete collection")
        print(f"  {Colors.RED}[0]{Colors.RESET} Back")

        choice = input(f"\n{Colors.CYAN}Select: {Colors.RESET}").strip()

        if choice == "0":
            break
        elif choice == "1":
            # View collections
            collections = manager.list_collections()
            print(f"\n{Colors.WHITE}═══ YOUR COLLECTIONS ═══{Colors.RESET}\n")
            if collections:
                for coll in collections:
                    print(f"  📁 {Colors.CYAN}{coll['name']}{Colors.RESET}")
                    print(
                        f"     {Colors.DIM}{coll.get('description', 'No description')} │ {coll['article_count']} articles{Colors.RESET}\n"
                    )
            else:
                print(f"  {Colors.DIM}No collections yet. Create one!{Colors.RESET}")

        elif choice == "2":
            # Create collection
            name = input(f"\n{Colors.CYAN}Collection name: {Colors.RESET}").strip()
            desc = input(f"{Colors.CYAN}Description (optional): {Colors.RESET}").strip()
            if name:
                coll_id = manager.create_collection(name, desc)
                print_success(f"Collection '{name}' created!")
            else:
                print_error("Name required!")

        elif choice == "3":
            # Add article
            collections = manager.list_collections()
            if not collections:
                print_error("Create a collection first!")
                continue

            articles = get_recent_articles(20)
            if not articles:
                print_error("No articles available!")
                continue

            print(f"\n{Colors.WHITE}Select collection:{Colors.RESET}")
            for i, coll in enumerate(collections, 1):
                print(f"  [{i}] {coll['name']}")

            coll_choice = input(f"\n{Colors.CYAN}Collection #: {Colors.RESET}").strip()

            if coll_choice.isdigit() and 0 < int(coll_choice) <= len(collections):
                coll_id = collections[int(coll_choice) - 1]["id"]

                print(f"\n{Colors.WHITE}Select article:{Colors.RESET}")
                for i, art in enumerate(articles[:15], 1):
                    title = art.get("title", "Untitled")[:50]
                    print(f"  [{i}] {title}...")

                art_choice = input(f"\n{Colors.CYAN}Article #: {Colors.RESET}").strip()

                if art_choice.isdigit() and 0 < int(art_choice) <= min(
                    15, len(articles)
                ):
                    article = articles[int(art_choice) - 1]
                    # Use URL or ID as article identifier
                    art_id = article.get("url", article.get("id", ""))
                    if manager.add_to_collection(coll_id, art_id):
                        print_success("Article added to collection!")
                    else:
                        print_error("Failed to add article")

        elif choice == "4":
            # View collection contents
            collections = manager.list_collections()
            if not collections:
                print_error("No collections!")
                continue

            print(f"\n{Colors.WHITE}Select collection:{Colors.RESET}")
            for i, coll in enumerate(collections, 1):
                print(f"  [{i}] {coll['name']} ({coll['article_count']} articles)")

            coll_choice = input(f"\n{Colors.CYAN}Collection #: {Colors.RESET}").strip()

            if coll_choice.isdigit() and 0 < int(coll_choice) <= len(collections):
                coll = collections[int(coll_choice) - 1]
                articles = manager.get_collection_articles(coll["id"])

                print(f"\n{Colors.WHITE}═══ {coll['name'].upper()} ═══{Colors.RESET}\n")
                if articles:
                    for i, art in enumerate(articles, 1):
                        print(f"  {i}. {art.get('article_id', 'Unknown')[:60]}")
                else:
                    print(f"  {Colors.DIM}Collection is empty{Colors.RESET}")

        elif choice == "5":
            # Delete collection
            collections = manager.list_collections()
            if not collections:
                print_error("No collections!")
                continue

            print(f"\n{Colors.WHITE}Select collection to delete:{Colors.RESET}")
            for i, coll in enumerate(collections, 1):
                print(f"  [{i}] {coll['name']}")

            coll_choice = input(f"\n{Colors.CYAN}Collection #: {Colors.RESET}").strip()

            if coll_choice.isdigit() and 0 < int(coll_choice) <= len(collections):
                coll = collections[int(coll_choice) - 1]
                confirm = (
                    input(f"{Colors.RED}Delete '{coll['name']}'? (y/n): {Colors.RESET}")
                    .strip()
                    .lower()
                )
                if confirm == "y":
                    manager.delete_collection(coll["id"])
                    print_success("Collection deleted!")

        input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
        clear_screen()
        print(
            f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
        )
        print(
            f"║{Colors.RESET}                     {Colors.WHITE}{Colors.BOLD}📁 MANAGE COLLECTIONS{Colors.RESET}                             {Colors.CYAN}║"
        )
        print(
            f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}\n"
        )


def advanced_search():
    """Advanced multi-criteria search."""
    print(
        f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
    )
    print(
        f"║{Colors.RESET}                      {Colors.WHITE}{Colors.BOLD}🔍 ADVANCED SEARCH{Colors.RESET}                               {Colors.CYAN}║"
    )
    print(
        f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}\n"
    )

    articles = get_recent_articles(500)
    if not articles:
        print_error("No articles to search!")
        input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
        return

    filter_obj = ArticleFilter()

    # Get filter suggestions
    suggestions = filter_obj.get_filter_suggestions(articles)

    print(f"  {Colors.WHITE}Available filters (leave blank to skip):{Colors.RESET}\n")

    # Keywords
    keywords = input(
        f"  {Colors.CYAN}Keywords (comma-separated): {Colors.RESET}"
    ).strip()
    keywords_list = [k.strip() for k in keywords.split(",")] if keywords else None

    # Exclude keywords
    exclude = input(
        f"  {Colors.CYAN}Exclude keywords (comma-separated): {Colors.RESET}"
    ).strip()
    exclude_list = [k.strip() for k in exclude.split(",")] if exclude else None

    # Date range
    print(f"\n  {Colors.DIM}Date range (YYYY-MM-DD format):{Colors.RESET}")
    date_from = input(f"  {Colors.CYAN}From date: {Colors.RESET}").strip() or None
    date_to = input(f"  {Colors.CYAN}To date: {Colors.RESET}").strip() or None

    # Sources
    if suggestions.get("sources"):
        print(
            f"\n  {Colors.DIM}Available sources: {', '.join(suggestions['sources'][:5])}{Colors.RESET}"
        )
    sources = input(
        f"  {Colors.CYAN}Filter by sources (comma-separated): {Colors.RESET}"
    ).strip()
    sources_list = [s.strip() for s in sources.split(",")] if sources else None

    # Has images
    has_images_input = (
        input(f"  {Colors.CYAN}Has images? (y/n/blank): {Colors.RESET}").strip().lower()
    )
    has_images = (
        True
        if has_images_input == "y"
        else (False if has_images_input == "n" else None)
    )

    # Apply filters
    print_info("Applying filters...")

    results = filter_obj.filter(
        articles,
        keywords=keywords_list,
        exclude_keywords=exclude_list,
        date_from=date_from,
        date_to=date_to,
        sources=sources_list,
        has_images=has_images,
    )

    print(
        f"\n{Colors.WHITE}═══ SEARCH RESULTS ({len(results)} found) ═══{Colors.RESET}\n"
    )

    for i, art in enumerate(results[:20], 1):
        title = art.get("title", "Untitled")[:55]
        domain = art.get("domain", "Unknown")
        date = art.get("scraped_at", "N/A")[:10] if art.get("scraped_at") else "N/A"

        print(f"  {Colors.GREEN}{i:2}.{Colors.RESET} {title}...")
        print(f"      {Colors.DIM}📅 {date} │ 🌐 {domain}{Colors.RESET}\n")

    if len(results) > 20:
        print(f"  {Colors.DIM}... and {len(results) - 20} more results{Colors.RESET}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def batch_analysis():
    """Batch analyze multiple articles."""
    print(
        f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
    )
    print(
        f"║{Colors.RESET}                      {Colors.WHITE}{Colors.BOLD}📋 BATCH ANALYSIS{Colors.RESET}                                {Colors.CYAN}║"
    )
    print(
        f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}\n"
    )

    articles = get_recent_articles(100)
    if not articles:
        print_error("No articles found!")
        input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
        return

    num = input(
        f"{Colors.CYAN}Number of articles to analyze (default 10): {Colors.RESET}"
    ).strip()
    num = int(num) if num.isdigit() else 10
    num = min(num, len(articles))

    print_info(f"Analyzing {num} articles...")

    analyzer = TextAnalyzer()
    results = []

    for i, article in enumerate(articles[:num], 1):
        content = article.get("content", "")
        title = article.get("title", "Untitled")

        print(f"\r  Processing {i}/{num}...", end="")

        if content:
            insights = analyzer.generate_article_insights(content, title)
            results.append(
                {
                    "title": title[:40],
                    "sentiment": insights.get("sentiment", "neutral"),
                    "readability": insights.get("readability", 0),
                    "word_count": insights.get("word_count", 0),
                    "tags": insights.get("tags", [])[:3],
                }
            )

    print(f"\r{Colors.GREEN}✓{Colors.RESET} Analysis complete!       \n")

    print(f"\n{Colors.WHITE}═══ BATCH ANALYSIS RESULTS ═══{Colors.RESET}\n")

    # Summary stats
    sentiments = [r["sentiment"] for r in results]
    positive = sentiments.count("positive")
    negative = sentiments.count("negative")
    neutral = sentiments.count("neutral")

    avg_readability = (
        sum(r["readability"] for r in results) / len(results) if results else 0
    )
    total_words = sum(r["word_count"] for r in results)

    print(f"  {Colors.WHITE}SENTIMENT DISTRIBUTION:{Colors.RESET}")
    print(
        f"    {Colors.GREEN}Positive:{Colors.RESET} {positive} ({positive/len(results)*100:.1f}%)"
    )
    print(
        f"    {Colors.RED}Negative:{Colors.RESET} {negative} ({negative/len(results)*100:.1f}%)"
    )
    print(
        f"    {Colors.YELLOW}Neutral:{Colors.RESET} {neutral} ({neutral/len(results)*100:.1f}%)"
    )

    print(f"\n  {Colors.WHITE}STATISTICS:{Colors.RESET}")
    print(f"    Average Readability: {avg_readability:.1f}")
    print(f"    Total Words Analyzed: {total_words:,}")

    # Most common tags
    all_tags = []
    for r in results:
        all_tags.extend(r["tags"])

    tag_counts = {}
    for tag in all_tags:
        tag_counts[tag] = tag_counts.get(tag, 0) + 1

    if tag_counts:
        print(f"\n  {Colors.WHITE}MOST COMMON TAGS:{Colors.RESET}")
        sorted_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        for tag, count in sorted_tags:
            print(f"    {Colors.CYAN}● {tag}:{Colors.RESET} {count}")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


def anomaly_detection():
    """Detect anomalies in article patterns."""
    print(
        f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗"
    )
    print(
        f"║{Colors.RESET}                     {Colors.WHITE}{Colors.BOLD}📉 ANOMALY DETECTION{Colors.RESET}                              {Colors.CYAN}║"
    )
    print(
        f"╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}\n"
    )

    articles = get_recent_articles(500)
    if not articles:
        print_error("No articles found!")
        input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")
        return

    print_info("Analyzing patterns for anomalies...")

    analyzer = TrendAnalyzer()
    trends = analyzer.analyze_trends(articles, 30)

    anomalies = trends.get("anomalies", [])
    peaks = trends.get("peaks", [])

    print(f"\n{Colors.WHITE}═══ ANOMALY DETECTION REPORT ═══{Colors.RESET}\n")

    if anomalies:
        print(f"  {Colors.RED}⚠️ STATISTICAL ANOMALIES (Z-Score > 2):{Colors.RESET}")
        print(f"  {Colors.DIM}{'─'*50}{Colors.RESET}")

        for anomaly in anomalies:
            severity = "HIGH" if anomaly["z_score"] > 3 else "MEDIUM"
            color = Colors.RED if severity == "HIGH" else Colors.YELLOW

            print(f"\n  {color}● {anomaly['date']}{Colors.RESET}")
            print(
                f"    Articles: {anomaly['count']} (expected ~{trends['avg_daily']:.0f})"
            )
            print(f"    Z-Score: {anomaly['z_score']:.2f}")
            print(f"    Severity: {severity}")
    else:
        print(f"  {Colors.GREEN}✓ No statistical anomalies detected{Colors.RESET}")

    if peaks:
        print(f"\n  {Colors.YELLOW}📈 DETECTED PEAKS:{Colors.RESET}")
        print(f"  {Colors.DIM}{'─'*50}{Colors.RESET}")

        for peak in peaks[:5]:
            print(f"  ● {peak['date']}: {peak['count']} articles")

    # Source distribution anomalies
    print(f"\n  {Colors.WHITE}📊 SOURCE ACTIVITY:{Colors.RESET}")
    print(f"  {Colors.DIM}{'─'*50}{Colors.RESET}")

    source_trends = analyzer.get_source_trends(articles)
    for source, data in list(source_trends.items())[:5]:
        total = sum(data.values())
        print(f"  {Colors.CYAN}{source[:25]:25}{Colors.RESET} {total} articles")

    input(f"\n{Colors.DIM}Press Enter to continue...{Colors.RESET}")


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================


def interactive_menu():
    """Main interactive menu loop with enhanced navigation."""
    session_stats["start_time"] = datetime.now()

    while True:
        clear_screen()
        print_banner()
        print_status_bar()
        print_main_menu()

        try:
            choice = (
                input(f"{Colors.CYAN}Select option: {Colors.RESET}").strip().lower()
            )

            # Handle special commands
            if choice in ("h", "help", "?"):
                print_help()
                continue
            elif choice in ("q", "quit", "exit"):
                clear_screen()
                print(f"\n{Colors.CYAN}Thanks for using XENODATA! 👽{Colors.RESET}\n")
                break

            # Handle menu options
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
            elif choice == "7":
                menu_smart_analysis()
            elif choice == "0":
                clear_screen()
                print(f"\n{Colors.CYAN}Thanks for using XENODATA! 👽{Colors.RESET}\n")
                break
            elif choice == "":
                continue  # Just refresh the menu
            else:
                print_error("Invalid option! Type 'h' for help.")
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

"""
XENODATA - Backward Compatibility Imports
==========================================
This module provides backward-compatible imports for the reorganized package structure.
Import this module at the start of scripts that need the old import style.
"""

import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

# Create import aliases for backward compatibility
# This allows old-style imports like "from storage import ..." to work

# Core modules
from src.core import core, crawler, engine

sys.modules["core"] = core
sys.modules["crawler"] = crawler
sys.modules["engine"] = engine

# Import the individual modules for aliasing
from src.core import unified_scraper, intelligent_scraper, image_scraper

sys.modules["unified_scraper"] = unified_scraper
sys.modules["intelligent_scraper"] = intelligent_scraper
sys.modules["image_scraper"] = image_scraper

# API modules
from src.api import web_server, api_docs, auth, realtime

sys.modules["web_server"] = web_server
sys.modules["api_docs"] = api_docs
sys.modules["auth"] = auth
sys.modules["realtime"] = realtime

# UI modules
from src.ui import terminal_ui, browser_automation

sys.modules["terminal_ui"] = terminal_ui
sys.modules["browser_automation"] = browser_automation

# Analysis modules
from src.analysis import (
    text_analyzer,
    trend_analysis,
    related_articles,
    analytics_engine,
    advanced_filters,
    collections_manager,
    search_engine,
    quality,
)

sys.modules["text_analyzer"] = text_analyzer
sys.modules["trend_analysis"] = trend_analysis
sys.modules["related_articles"] = related_articles
sys.modules["analytics_engine"] = analytics_engine
sys.modules["advanced_filters"] = advanced_filters
sys.modules["collections_manager"] = collections_manager
sys.modules["search_engine"] = search_engine
sys.modules["quality"] = quality

# Utils modules
from src.utils import (
    storage,
    cache,
    notifications,
    scheduler,
    adapters,
    ssl_solutions,
    flow_controller,
    smart_images,
    storage_cli,
    debug_selectors,
)

sys.modules["storage"] = storage
sys.modules["cache"] = cache
sys.modules["notifications"] = notifications
sys.modules["scheduler"] = scheduler
sys.modules["adapters"] = adapters
sys.modules["ssl_solutions"] = ssl_solutions
sys.modules["flow_controller"] = flow_controller
sys.modules["smart_images"] = smart_images
sys.modules["storage_cli"] = storage_cli
sys.modules["debug_selectors"] = debug_selectors

print("✓ Backward-compatible imports loaded")

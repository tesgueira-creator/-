"""
XENODATA - Path Setup
=====================
Import this module first to set up paths for the reorganized project structure.
This provides backward-compatible module aliases.
"""

import sys
from pathlib import Path

# Project root is the same directory as this file
PROJECT_ROOT = Path(__file__).parent
SRC_DIR = PROJECT_ROOT / "src"

# Add paths
for path in [str(PROJECT_ROOT), str(SRC_DIR)]:
    if path not in sys.path:
        sys.path.insert(0, path)

# Module alias mappings (old name -> new location)
_ALIASES = {
    # Core modules
    "core": "src.core.core",
    "crawler": "src.core.crawler",
    "engine": "src.core.engine",
    "unified_scraper": "src.core.unified_scraper",
    "intelligent_scraper": "src.core.intelligent_scraper",
    "image_scraper": "src.core.image_scraper",
    # API modules
    "web_server": "src.api.web_server",
    "api_docs": "src.api.api_docs",
    "auth": "src.api.auth",
    "realtime": "src.api.realtime",
    # UI modules
    "terminal_ui": "src.ui.terminal_ui",
    "browser_automation": "src.ui.browser_automation",
    # Analysis modules
    "text_analyzer": "src.analysis.text_analyzer",
    "trend_analysis": "src.analysis.trend_analysis",
    "related_articles": "src.analysis.related_articles",
    "analytics_engine": "src.analysis.analytics_engine",
    "advanced_filters": "src.analysis.advanced_filters",
    "collections_manager": "src.analysis.collections_manager",
    "search_engine": "src.analysis.search_engine",
    "quality": "src.analysis.quality",
    # Utils modules
    "storage": "src.utils.storage",
    "cache": "src.utils.cache",
    "notifications": "src.utils.notifications",
    "scheduler": "src.utils.scheduler",
    "adapters": "src.utils.adapters",
    "ssl_solutions": "src.utils.ssl_solutions",
    "flow_controller": "src.utils.flow_controller",
    "smart_images": "src.utils.smart_images",
    "storage_cli": "src.utils.storage_cli",
    "debug_selectors": "src.utils.debug_selectors",
}


def setup_aliases():
    """Set up module aliases for backward compatibility."""
    import importlib

    for old_name, new_path in _ALIASES.items():
        if old_name not in sys.modules:
            try:
                module = importlib.import_module(new_path)
                sys.modules[old_name] = module
            except ImportError:
                pass  # Module not available


# Auto-setup when imported
setup_aliases()

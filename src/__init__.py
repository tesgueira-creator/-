"""
XENODATA SCRAPER - Source Package
=================================
Organized modules for enterprise web scraping.
"""

from pathlib import Path

# Package root
PACKAGE_ROOT = Path(__file__).parent

__version__ = "2.0.0"
__all__ = ["core", "api", "ui", "analysis", "utils"]

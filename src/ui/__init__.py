"""
XENODATA UI - Terminal & Browser UI
====================================
Enhanced terminal interface and browser automation.
"""

# Terminal UI imports
try:
    from .terminal_ui import (
        TerminalUI,
        MENU_CATEGORIES,
        print_enhanced_main_menu,
        print_submenu_enhanced,
    )

    TERMINAL_UI_AVAILABLE = True
except ImportError:
    TERMINAL_UI_AVAILABLE = False

# Browser automation imports
try:
    from .browser_automation import BrowserAutomation

    BROWSER_AUTOMATION_AVAILABLE = True
except ImportError:
    BROWSER_AUTOMATION_AVAILABLE = False

__all__ = [
    "TerminalUI",
    "MENU_CATEGORIES",
    "print_enhanced_main_menu",
    "print_submenu_enhanced",
    "BrowserAutomation",
    "TERMINAL_UI_AVAILABLE",
    "BROWSER_AUTOMATION_AVAILABLE",
]

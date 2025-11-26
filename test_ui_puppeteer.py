"""
XENODATA UI Test Suite using Playwright (Python Puppeteer alternative)
=====================================================================
Tests all sections, buttons, and functionality of the web interface.
"""

import asyncio
import sys
import time
from datetime import datetime
from playwright.async_api import async_playwright

# Test configuration
BASE_URL = "http://127.0.0.1:5000"
TIMEOUT = 10000  # 10 seconds

# Test results storage
test_results = []


def log_result(test_name: str, passed: bool, details: str = ""):
    """Log test result"""
    status = "✅ PASS" if passed else "❌ FAIL"
    result = {"test": test_name, "passed": passed, "details": details}
    test_results.append(result)
    print(f"{status} | {test_name}" + (f" - {details}" if details else ""))


async def test_page_loads(page, name: str, url: str, expected_title: str = None):
    """Test that a page loads successfully"""
    try:
        response = await page.goto(url, wait_until="domcontentloaded", timeout=TIMEOUT)
        if response and response.status == 200:
            if expected_title:
                title = await page.title()
                if expected_title.lower() in title.lower():
                    log_result(f"Page Load: {name}", True, f"Status 200, Title OK")
                else:
                    log_result(f"Page Load: {name}", False, f"Title mismatch: {title}")
            else:
                log_result(f"Page Load: {name}", True, f"Status {response.status}")
            return True
        else:
            log_result(
                f"Page Load: {name}",
                False,
                f"Status {response.status if response else 'No response'}",
            )
            return False
    except Exception as e:
        log_result(f"Page Load: {name}", False, str(e)[:100])
        return False


async def test_element_exists(page, name: str, selector: str):
    """Test that an element exists on the page"""
    try:
        element = await page.query_selector(selector)
        if element:
            log_result(f"Element: {name}", True)
            return True
        else:
            log_result(f"Element: {name}", False, "Not found")
            return False
    except Exception as e:
        log_result(f"Element: {name}", False, str(e)[:100])
        return False


async def test_button_click(
    page, name: str, selector: str, expect_navigation: bool = False
):
    """Test that a button is clickable"""
    try:
        button = await page.query_selector(selector)
        if not button:
            log_result(f"Button: {name}", False, "Not found")
            return False

        is_visible = await button.is_visible()
        is_enabled = await button.is_enabled()

        if is_visible and is_enabled:
            if expect_navigation:
                await button.click()
                await page.wait_for_load_state("domcontentloaded", timeout=TIMEOUT)
            log_result(f"Button: {name}", True, "Visible & Enabled")
            return True
        else:
            log_result(
                f"Button: {name}", False, f"Visible={is_visible}, Enabled={is_enabled}"
            )
            return False
    except Exception as e:
        log_result(f"Button: {name}", False, str(e)[:100])
        return False


async def test_navigation_links(page, name: str, selector: str, expected_url: str):
    """Test navigation link works"""
    try:
        link = await page.query_selector(selector)
        if not link:
            log_result(f"Nav Link: {name}", False, "Not found")
            return False

        await link.click()
        await page.wait_for_load_state("domcontentloaded", timeout=TIMEOUT)

        current_url = page.url
        if expected_url in current_url:
            log_result(f"Nav Link: {name}", True, f"Navigated to {current_url}")
            return True
        else:
            log_result(
                f"Nav Link: {name}",
                False,
                f"Expected {expected_url}, got {current_url}",
            )
            return False
    except Exception as e:
        log_result(f"Nav Link: {name}", False, str(e)[:100])
        return False


async def run_all_tests():
    """Run all UI tests"""
    print("\n" + "=" * 60)
    print("XENODATA UI TEST SUITE - Playwright/Puppeteer")
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60 + "\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1920, "height": 1080})
        page = await context.new_page()

        # ============================================================
        # SECTION 1: PAGE LOAD TESTS
        # ============================================================
        print("\n--- SECTION 1: PAGE LOAD TESTS ---\n")

        pages_to_test = [
            ("Dashboard", "/", "XENODATA"),
            ("Sources", "/sources", None),
            ("Logs", "/logs", None),
            ("Articles", "/articles", None),
            ("UFO Reports", "/ufo-reports", None),
            ("Images", "/images", None),
            ("Admin", "/admin", None),
            ("Analytics", "/analytics", None),
            ("SSL Health", "/ssl-health", None),
            ("Settings", "/settings", None),
        ]

        for name, path, title in pages_to_test:
            await test_page_loads(page, name, f"{BASE_URL}{path}", title)

        # ============================================================
        # SECTION 2: DASHBOARD TESTS
        # ============================================================
        print("\n--- SECTION 2: DASHBOARD TESTS ---\n")

        await page.goto(f"{BASE_URL}/", wait_until="domcontentloaded")

        # Test dashboard elements
        dashboard_elements = [
            ("Header/Navbar", "nav, .navbar, header"),
            ("Sidebar Navigation", ".sidebar, nav.sidebar, #sidebar, .nav-sidebar"),
            ("Stats Cards", ".card, .stat-card, .stats-card"),
            ("Main Content Area", "main, .main-content, .content, #main"),
        ]

        for name, selector in dashboard_elements:
            await test_element_exists(page, f"Dashboard {name}", selector)

        # Test navigation buttons/links
        nav_items = [
            ("Dashboard Link", "a[href='/'], a[href='#dashboard']"),
            ("Sources Link", "a[href='/sources']"),
            ("Logs Link", "a[href='/logs']"),
            ("Admin Link", "a[href='/admin']"),
            ("Analytics Link", "a[href='/analytics']"),
        ]

        for name, selector in nav_items:
            await test_element_exists(page, name, selector)

        # ============================================================
        # SECTION 3: ADMIN PAGE TESTS
        # ============================================================
        print("\n--- SECTION 3: ADMIN PAGE TESTS ---\n")

        await page.goto(f"{BASE_URL}/admin", wait_until="domcontentloaded")

        admin_elements = [
            ("Admin Header", "h1, h2, .admin-header, .page-title"),
            ("Database Section", ".database, #database, [data-section='database']"),
            ("System Controls", ".system-controls, .controls, .admin-controls, button"),
            ("Configuration Options", ".config, .configuration, form, .settings"),
        ]

        for name, selector in admin_elements:
            await test_element_exists(page, f"Admin {name}", selector)

        # Test admin buttons
        admin_buttons = [
            (
                "Clear Cache Button",
                "button:has-text('Clear'), button:has-text('Cache'), .btn-clear-cache",
            ),
            ("Backup Button", "button:has-text('Backup'), .btn-backup"),
            ("Refresh Button", "button:has-text('Refresh'), .btn-refresh"),
        ]

        for name, selector in admin_buttons:
            await test_element_exists(page, f"Admin {name}", selector)

        # ============================================================
        # SECTION 4: ANALYTICS PAGE TESTS
        # ============================================================
        print("\n--- SECTION 4: ANALYTICS PAGE TESTS ---\n")

        await page.goto(f"{BASE_URL}/analytics", wait_until="domcontentloaded")

        analytics_elements = [
            ("Analytics Header", "h1, h2, .analytics-header"),
            ("Charts Container", "canvas, .chart, .chart-container, #chart"),
            ("Statistics Section", ".stats, .statistics, .metrics"),
            ("Time Period Selector", "select, .date-range, .time-selector, button"),
        ]

        for name, selector in analytics_elements:
            await test_element_exists(page, f"Analytics {name}", selector)

        # ============================================================
        # SECTION 5: IMAGES PAGE TESTS
        # ============================================================
        print("\n--- SECTION 5: IMAGES PAGE TESTS ---\n")

        await page.goto(f"{BASE_URL}/images", wait_until="domcontentloaded")

        images_elements = [
            ("Images Header", "h1, h2, .images-header"),
            ("Image Gallery/Grid", ".gallery, .image-grid, .images-container, .card"),
            ("Loading Options", ".loading-options, select, .smart-load"),
            ("Filter Controls", ".filters, .filter-controls, select, input"),
        ]

        for name, selector in images_elements:
            await test_element_exists(page, f"Images {name}", selector)

        # ============================================================
        # SECTION 6: UFO REPORTS PAGE TESTS
        # ============================================================
        print("\n--- SECTION 6: UFO REPORTS PAGE TESTS ---\n")

        await page.goto(f"{BASE_URL}/ufo-reports", wait_until="domcontentloaded")

        ufo_elements = [
            ("UFO Reports Header", "h1, h2, .ufo-header"),
            ("Reports List/Table", "table, .reports-list, .report-cards, .card"),
            ("Source Filter", "select, .source-filter, .filter"),
            ("Search Box", "input[type='search'], input[type='text'], .search"),
        ]

        for name, selector in ufo_elements:
            await test_element_exists(page, f"UFO Reports {name}", selector)

        # ============================================================
        # SECTION 7: ARTICLES PAGE TESTS
        # ============================================================
        print("\n--- SECTION 7: ARTICLES PAGE TESTS ---\n")

        await page.goto(f"{BASE_URL}/articles", wait_until="domcontentloaded")

        articles_elements = [
            ("Articles Header", "h1, h2, .articles-header"),
            ("Articles List", ".articles-list, .article-cards, .card, table"),
            ("Category Filter", "select, .category-filter"),
            ("Pagination", ".pagination, nav[aria-label*='pagination'], .page-nav"),
        ]

        for name, selector in articles_elements:
            await test_element_exists(page, f"Articles {name}", selector)

        # ============================================================
        # SECTION 8: SSL HEALTH PAGE TESTS
        # ============================================================
        print("\n--- SECTION 8: SSL HEALTH PAGE TESTS ---\n")

        await page.goto(f"{BASE_URL}/ssl-health", wait_until="domcontentloaded")

        ssl_elements = [
            ("SSL Header", "h1, h2, .ssl-header"),
            ("Certificate Status", ".cert-status, .ssl-status, .status, .card"),
            ("Test URL Input", "input[type='text'], input[type='url'], .url-input"),
            (
                "Test Button",
                "button:has-text('Test'), button:has-text('Check'), .btn-test",
            ),
        ]

        for name, selector in ssl_elements:
            await test_element_exists(page, f"SSL {name}", selector)

        # ============================================================
        # SECTION 9: SOURCES PAGE TESTS
        # ============================================================
        print("\n--- SECTION 9: SOURCES PAGE TESTS ---\n")

        await page.goto(f"{BASE_URL}/sources", wait_until="domcontentloaded")

        sources_elements = [
            ("Sources Header", "h1, h2, .sources-header"),
            ("Sources Table/List", "table, .sources-list, .source-cards, .card"),
            ("Enable/Disable Toggle", "input[type='checkbox'], .toggle, .switch"),
            (
                "Scrape Button",
                "button:has-text('Scrape'), button:has-text('Run'), .btn-scrape",
            ),
        ]

        for name, selector in sources_elements:
            await test_element_exists(page, f"Sources {name}", selector)

        # ============================================================
        # SECTION 10: LOGS PAGE TESTS
        # ============================================================
        print("\n--- SECTION 10: LOGS PAGE TESTS ---\n")

        await page.goto(f"{BASE_URL}/logs", wait_until="domcontentloaded")

        logs_elements = [
            ("Logs Header", "h1, h2, .logs-header"),
            ("Logs Display", ".logs, .log-entries, pre, code, table, .card"),
            ("Log Level Filter", "select, .level-filter"),
            ("Clear Logs Button", "button:has-text('Clear'), .btn-clear"),
        ]

        for name, selector in logs_elements:
            await test_element_exists(page, f"Logs {name}", selector)

        # ============================================================
        # SECTION 11: API ENDPOINT TESTS
        # ============================================================
        print("\n--- SECTION 11: API ENDPOINT TESTS ---\n")

        api_endpoints = [
            ("/api/v1/stats", "Stats API"),
            ("/api/v1/sources", "Sources API"),
            ("/api/v1/articles", "Articles API"),
            ("/api/v1/logs", "Logs API"),
            ("/api/v1/config", "Config API"),
            ("/api/v1/images", "Images API"),
            ("/api/v1/analytics", "Analytics API"),
            ("/api/v1/ssl/status", "SSL Status API"),
            ("/api/v1/admin/database/stats", "Admin DB Stats API"),
        ]

        for endpoint, name in api_endpoints:
            await test_page_loads(page, f"API: {name}", f"{BASE_URL}{endpoint}")

        # ============================================================
        # SECTION 12: INTERACTIVE BUTTON TESTS
        # ============================================================
        print("\n--- SECTION 12: INTERACTIVE BUTTON TESTS ---\n")

        # Go back to dashboard for button tests
        await page.goto(f"{BASE_URL}/", wait_until="domcontentloaded")

        # Test all clickable buttons
        all_buttons = await page.query_selector_all("button, .btn, [role='button']")
        button_count = len(all_buttons)
        clickable_count = 0

        for i, btn in enumerate(all_buttons[:20]):  # Test first 20 buttons
            try:
                is_visible = await btn.is_visible()
                is_enabled = await btn.is_enabled()
                if is_visible and is_enabled:
                    clickable_count += 1
            except:
                pass

        log_result(
            "Dashboard Buttons Clickable",
            clickable_count > 0,
            f"{clickable_count}/{min(button_count, 20)} buttons are clickable",
        )

        # ============================================================
        # SECTION 13: RESPONSIVE DESIGN TESTS
        # ============================================================
        print("\n--- SECTION 13: RESPONSIVE DESIGN TESTS ---\n")

        viewports = [
            ("Desktop (1920x1080)", 1920, 1080),
            ("Laptop (1366x768)", 1366, 768),
            ("Tablet (768x1024)", 768, 1024),
            ("Mobile (375x667)", 375, 667),
        ]

        for name, width, height in viewports:
            try:
                await page.set_viewport_size({"width": width, "height": height})
                await page.goto(f"{BASE_URL}/", wait_until="domcontentloaded")
                # Check if main content is visible
                main = await page.query_selector("main, .main-content, .content, body")
                if main and await main.is_visible():
                    log_result(f"Responsive: {name}", True)
                else:
                    log_result(f"Responsive: {name}", False, "Main content not visible")
            except Exception as e:
                log_result(f"Responsive: {name}", False, str(e)[:50])

        # Reset viewport
        await page.set_viewport_size({"width": 1920, "height": 1080})

        # ============================================================
        # SECTION 14: FORM INPUT TESTS
        # ============================================================
        print("\n--- SECTION 14: FORM INPUT TESTS ---\n")

        # Test SSL page URL input
        await page.goto(f"{BASE_URL}/ssl-health", wait_until="domcontentloaded")

        try:
            url_input = await page.query_selector(
                "input[type='text'], input[type='url'], #url-input, .url-input"
            )
            if url_input:
                await url_input.fill("https://example.com")
                value = await url_input.input_value()
                log_result(
                    "Form Input: SSL URL Field",
                    value == "https://example.com",
                    f"Value: {value}",
                )
            else:
                log_result("Form Input: SSL URL Field", False, "Input not found")
        except Exception as e:
            log_result("Form Input: SSL URL Field", False, str(e)[:50])

        # ============================================================
        # CLOSE BROWSER
        # ============================================================
        await browser.close()

    # ============================================================
    # FINAL SUMMARY
    # ============================================================
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    passed = sum(1 for r in test_results if r["passed"])
    failed = sum(1 for r in test_results if not r["passed"])
    total = len(test_results)

    print(f"\n✅ Passed: {passed}")
    print(f"❌ Failed: {failed}")
    print(f"📊 Total:  {total}")
    print(f"📈 Success Rate: {(passed/total*100):.1f}%\n")

    if failed > 0:
        print("Failed Tests:")
        for r in test_results:
            if not r["passed"]:
                print(f"  - {r['test']}: {r['details']}")

    print("\n" + "=" * 60)
    print(f"Completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60 + "\n")

    return passed, failed, total


if __name__ == "__main__":
    print("\n🚀 Starting XENODATA UI Tests with Playwright...\n")
    print("Make sure the web server is running on http://127.0.0.1:5000")
    print("-" * 60)

    try:
        passed, failed, total = asyncio.run(run_all_tests())
        sys.exit(0 if failed == 0 else 1)
    except Exception as e:
        print(f"\n❌ Test suite failed with error: {e}")
        sys.exit(1)

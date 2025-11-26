#!/usr/bin/env python3
"""Test script for verifying source configurations."""

import json
import requests
from bs4 import BeautifulSoup
import re
import time
from urllib.parse import urljoin
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def test_source(source):
    """Test a single source configuration."""
    name = source["name"]
    url = source["list_url"]
    selector = source["article_link_selector"]
    pattern = source.get("article_pattern", "")
    filter_pattern = source.get("link_filter_pattern", "")
    filter_exclude = source.get("link_filter_exclude", False)
    verify_ssl = source.get("verify_ssl", True)

    print(f"Testing: {name}")
    print(f"  URL: {url}")

    headers = HEADERS.copy()
    if source.get("anti_bot"):
        headers["Referer"] = url

    try:
        session = requests.Session()
        try:
            resp = session.get(
                url,
                headers=headers,
                timeout=15,
                verify=verify_ssl,
                allow_redirects=True,
            )
        except requests.exceptions.SSLError:
            print("  SSL error, retrying with verify=False")
            resp = session.get(
                url, headers=headers, timeout=15, verify=False, allow_redirects=True
            )

        print(f"  Status: {resp.status_code}")

        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            links = soup.select(selector)

            urls = set()
            for link in links:
                href = link.get("href", "")
                if not href or href.startswith("#"):
                    continue

                # Resolve relative URLs
                if not href.startswith("http"):
                    href = urljoin(url, href)

                # Apply pattern filter (if set)
                if pattern:
                    if not re.search(pattern, href):
                        continue

                # Apply exclusion filter (if set)
                if filter_pattern:
                    matches = bool(re.search(filter_pattern, href, re.I))
                    if filter_exclude:
                        # Exclude if matches
                        if matches:
                            continue
                    else:
                        # Include only if matches
                        if not matches:
                            continue

                urls.add(href)

            print(f"  Links found: {len(urls)}")
            for u in list(urls)[:5]:
                short = u[:75] + "..." if len(u) > 75 else u
                print(f"    - {short}")
            if len(urls) > 5:
                print(f"    ... and {len(urls)-5} more")

            return len(urls) > 0, len(urls)
        else:
            print(f"  ERROR: HTTP {resp.status_code}")
            return False, 0

    except Exception as e:
        print(f"  ERROR: {e}")
        return False, 0


def main():
    import sys

    # Load sources
    with open("sources.json") as f:
        sources = json.load(f)

    # Test all enabled sources or specific ones
    if len(sys.argv) > 1 and sys.argv[1] == "--all":
        test_sources = [s for s in sources if s.get("enabled", True)]
    else:
        # Test specific sources or default to new ones
        test_names = ["The Debrief", "Liberation Times"]
        test_sources = [s for s in sources if s["name"] in test_names]

    results = []
    for src in test_sources:
        success, count = test_source(src)
        results.append((src["name"], success, count))
        print()
        time.sleep(1.5)

    # Summary
    print("=" * 50)
    print("SUMMARY")
    print("=" * 50)
    ok_count = 0
    fail_count = 0
    for name, success, count in results:
        status = "OK" if success else "FAIL"
        if success:
            ok_count += 1
        else:
            fail_count += 1
        print(f"{status}: {name} - {count} links")

    print(f"\nTotal: {ok_count} OK, {fail_count} FAIL")


if __name__ == "__main__":
    main()

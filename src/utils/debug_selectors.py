#!/usr/bin/env python3
"""Debug test for CSS selectors."""

import requests
from bs4 import BeautifulSoup
import urllib3

urllib3.disable_warnings()


def test_selector(url, selector, name):
    print(f"\n=== Testing {name} ===")
    print(f"URL: {url}")
    print(f"Selector: {selector}")

    try:
        r = requests.get(
            url, headers={"User-Agent": "Mozilla/5.0"}, verify=False, timeout=15
        )
        soup = BeautifulSoup(r.text, "html.parser")

        # Try the selector
        links = soup.select(selector)
        print(f"Links found with selector: {len(links)}")

        if links:
            for link in links[:5]:
                href = link.get("href", "")
                print(f"  - {href[:70]}...")
        else:
            # Debug: show all links
            all_links = soup.find_all("a", href=True)
            print(f"Total links on page: {len(all_links)}")

    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    # Test Mysterious Universe
    test_selector(
        "https://mysteriousuniverse.org/read/",
        "a[href*='/2025/'], a[href*='/2024/']",
        "Mysterious Universe",
    )

    # Test The Anomalist
    test_selector(
        "https://anomalist.com/", "div.description a[href^='http']", "The Anomalist"
    )

    # Test Latest UFO Sightings
    test_selector(
        "https://www.latest-ufo-sightings.net/",
        "h2 a, .entry-title a, article a[href*='latest-ufo-sightings.net']",
        "Latest UFO Sightings",
    )

    # Test NUFORC
    test_selector(
        "https://nuforc.org/subndx/?id=all",
        "table a[href*='/sighting/'], td a[href*='/sighting/']",
        "NUFORC Reports",
    )

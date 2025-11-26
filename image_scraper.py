"""
XENODATA Image Scraper Module
=============================
Smart image extraction from UFO report sites (NUFORC, MUFON, etc.)
"""

import os
import re
import json
import hashlib
import logging
import time
import mimetypes
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from urllib.parse import urljoin, urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from bs4 import BeautifulSoup

from config import IMAGES_DIR, UFO_REPORTS_DIR, NUFORC_DIR, MUFON_DIR, REQUEST_TIMEOUT

logger = logging.getLogger(__name__)

# Default browser headers for image scraping - pool of different user agents
BROWSER_HEADERS_POOL = [
    {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.google.com/",
    },
    {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
        "Accept": "image/avif,image/webp,*/*",
        "Accept-Language": "en-US,en;q=0.5",
        "Referer": "https://www.google.com/",
    },
    {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
        "Accept": "image/webp,image/png,image/svg+xml,image/*;q=0.8,video/*;q=0.8,*/*;q=0.5",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.google.com/",
    },
]


# =============================================================================
# Image Metadata Schema
# =============================================================================


def create_image_metadata(
    url: str,
    source: str,
    report_id: Optional[str] = None,
    report_url: Optional[str] = None,
    caption: Optional[str] = None,
    alt_text: Optional[str] = None,
) -> Dict[str, Any]:
    """Create standardized image metadata."""
    return {
        "id": hashlib.md5(url.encode()).hexdigest()[:12],
        "url": url,
        "source": source,
        "report_id": report_id,
        "report_url": report_url,
        "caption": caption,
        "alt_text": alt_text,
        "filename": None,
        "local_path": None,
        "file_size": None,
        "mime_type": None,
        "width": None,
        "height": None,
        "downloaded": False,
        "download_date": None,
        "error": None,
    }


# =============================================================================
# Smart Image Downloader
# =============================================================================


class SmartImageDownloader:
    """Downloads images with retry logic and metadata extraction."""

    ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}
    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB

    def __init__(
        self, output_dir: str = IMAGES_DIR, max_concurrent: int = 5, timeout: int = 30
    ):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.max_concurrent = max_concurrent
        self.timeout = timeout
        self.session = self._create_session()
        self.stats = {
            "total": 0,
            "downloaded": 0,
            "skipped": 0,
            "failed": 0,
            "bytes_downloaded": 0,
        }

    def _create_session(self) -> requests.Session:
        """Create HTTP session with retries."""
        session = requests.Session()
        import random

        headers = random.choice(BROWSER_HEADERS_POOL)
        session.headers.update(headers)
        return session

    def _get_filename(self, url: str, content_type: str = None) -> str:
        """Generate filename from URL or content type."""
        parsed = urlparse(url)
        path = parsed.path

        # Try to get extension from URL
        _, ext = os.path.splitext(path)

        if not ext or ext.lower() not in self.ALLOWED_EXTENSIONS:
            # Try from content type
            if content_type:
                ext = mimetypes.guess_extension(content_type.split(";")[0])
                if not ext:
                    ext = ".jpg"
            else:
                ext = ".jpg"

        # Generate unique filename
        url_hash = hashlib.md5(url.encode()).hexdigest()[:8]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"img_{timestamp}_{url_hash}{ext}"

    def _is_valid_image_url(self, url: str) -> bool:
        """Check if URL looks like an image."""
        parsed = urlparse(url)
        path = parsed.path.lower()

        # Check extension
        _, ext = os.path.splitext(path)
        if ext in self.ALLOWED_EXTENSIONS:
            return True

        # Check common image patterns
        image_patterns = [
            r"/images?/",
            r"/photos?/",
            r"/pics?/",
            r"/uploads?/",
            r"/media/",
            r"/files?/",
            r"\.(jpg|jpeg|png|gif|webp)",
        ]
        for pattern in image_patterns:
            if re.search(pattern, path):
                return True

        return False

    def download_image(
        self, metadata: Dict[str, Any], subdir: str = None
    ) -> Dict[str, Any]:
        """Download single image with metadata."""
        url = metadata["url"]

        self.stats["total"] += 1

        try:
            # Determine output directory
            if subdir:
                output_dir = self.output_dir / subdir
            else:
                output_dir = self.output_dir
            output_dir.mkdir(parents=True, exist_ok=True)

            # Download with streaming
            response = self.session.get(
                url, timeout=self.timeout, stream=True, verify=False
            )
            response.raise_for_status()

            # Check content type
            content_type = response.headers.get("Content-Type", "")
            if not content_type.startswith("image/"):
                metadata["error"] = f"Not an image: {content_type}"
                self.stats["skipped"] += 1
                return metadata

            # Check file size
            content_length = response.headers.get("Content-Length")
            if content_length and int(content_length) > self.MAX_FILE_SIZE:
                metadata["error"] = "File too large"
                self.stats["skipped"] += 1
                return metadata

            # Generate filename and save
            filename = self._get_filename(url, content_type)
            filepath = output_dir / filename

            # Download in chunks
            total_size = 0
            with open(filepath, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        total_size += len(chunk)

                        if total_size > self.MAX_FILE_SIZE:
                            f.close()
                            filepath.unlink()
                            metadata["error"] = "File exceeded max size"
                            self.stats["skipped"] += 1
                            return metadata

            # Update metadata
            metadata["filename"] = filename
            metadata["local_path"] = str(filepath)
            metadata["file_size"] = total_size
            metadata["mime_type"] = content_type.split(";")[0]
            metadata["downloaded"] = True
            metadata["download_date"] = datetime.utcnow().isoformat()

            self.stats["downloaded"] += 1
            self.stats["bytes_downloaded"] += total_size

            logger.info(f"Downloaded: {filename} ({total_size} bytes)")

        except requests.RequestException as e:
            metadata["error"] = str(e)[:200]
            self.stats["failed"] += 1
            logger.warning(f"Failed to download {url}: {e}")

        except Exception as e:
            metadata["error"] = str(e)[:200]
            self.stats["failed"] += 1
            logger.error(f"Error downloading {url}: {e}")

        return metadata

    def download_batch(
        self, images: List[Dict[str, Any]], subdir: str = None, progress_callback=None
    ) -> List[Dict[str, Any]]:
        """Download multiple images concurrently."""
        results = []

        with ThreadPoolExecutor(max_workers=self.max_concurrent) as executor:
            futures = {
                executor.submit(self.download_image, img, subdir): img for img in images
            }

            for i, future in enumerate(as_completed(futures)):
                result = future.result()
                results.append(result)

                if progress_callback:
                    progress = (i + 1) / len(images) * 100
                    progress_callback(progress, result)

        return results

    def get_stats(self) -> Dict[str, Any]:
        """Get download statistics."""
        return {
            **self.stats,
            "success_rate": (
                self.stats["downloaded"] / self.stats["total"] * 100
                if self.stats["total"] > 0
                else 0
            ),
            "bytes_formatted": self._format_bytes(self.stats["bytes_downloaded"]),
        }

    def _format_bytes(self, size: int) -> str:
        """Format bytes to human readable."""
        for unit in ["B", "KB", "MB", "GB"]:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"


# =============================================================================
# UFO Report Image Scrapers
# =============================================================================


class NUFORCImageScraper:
    """Scrape images from NUFORC sighting reports."""

    BASE_URL = "https://nuforc.org"
    REPORT_URL_PATTERN = r"/webreports/ndx"

    def __init__(self, output_dir: str = None):
        self.output_dir = output_dir or str(NUFORC_DIR / "images")
        self.downloader = SmartImageDownloader(output_dir=self.output_dir)
        self.session = requests.Session()
        import random

        self.session.headers.update(random.choice(BROWSER_HEADERS_POOL))

    def scrape_report_page(self, url: str) -> List[Dict[str, Any]]:
        """Extract images from a NUFORC report page."""
        images = []

        try:
            response = self.session.get(url, timeout=REQUEST_TIMEOUT, verify=False)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")

            # Extract report ID from URL
            report_id = url.split("/")[-1].replace(".html", "")

            # Find all images in report
            for img in soup.find_all("img"):
                src = img.get("src", "")
                if not src or "logo" in src.lower() or "icon" in src.lower():
                    continue

                img_url = urljoin(url, src)

                metadata = create_image_metadata(
                    url=img_url,
                    source="nuforc",
                    report_id=report_id,
                    report_url=url,
                    alt_text=img.get("alt"),
                    caption=self._extract_caption(img),
                )
                images.append(metadata)

            # Also check for linked images
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if any(ext in href.lower() for ext in [".jpg", ".png", ".gif"]):
                    img_url = urljoin(url, href)
                    if not any(i["url"] == img_url for i in images):
                        metadata = create_image_metadata(
                            url=img_url,
                            source="nuforc",
                            report_id=report_id,
                            report_url=url,
                        )
                        images.append(metadata)

        except Exception as e:
            logger.error(f"Error scraping NUFORC report {url}: {e}")

        return images

    def _extract_caption(self, img_tag) -> Optional[str]:
        """Try to extract image caption from surrounding elements."""
        # Check for figcaption
        parent = img_tag.parent
        if parent.name == "figure":
            caption = parent.find("figcaption")
            if caption:
                return caption.get_text(strip=True)

        # Check for adjacent text
        next_sib = img_tag.find_next_sibling()
        if next_sib and next_sib.name in ["p", "span", "em"]:
            text = next_sib.get_text(strip=True)
            if len(text) < 200:
                return text

        return None

    def scrape_multiple_reports(
        self, report_urls: List[str], download: bool = True, progress_callback=None
    ) -> Dict[str, Any]:
        """Scrape images from multiple NUFORC reports."""
        all_images = []

        for i, url in enumerate(report_urls):
            images = self.scrape_report_page(url)
            all_images.extend(images)

            if progress_callback:
                progress = (i + 1) / len(report_urls) * 50  # First 50%
                progress_callback(progress, f"Scraped {url}")

            time.sleep(0.5)  # Rate limiting

        # Download if requested
        if download and all_images:
            all_images = self.downloader.download_batch(
                all_images,
                subdir="nuforc",
                progress_callback=lambda p, r: (
                    progress_callback(50 + p / 2, f"Downloaded {r.get('filename', '')}")
                    if progress_callback
                    else None
                ),
            )

        return {
            "source": "nuforc",
            "reports_scraped": len(report_urls),
            "images_found": len(all_images),
            "images_downloaded": sum(1 for i in all_images if i.get("downloaded")),
            "images": all_images,
            "stats": self.downloader.get_stats(),
        }


class MUFONImageScraper:
    """Scrape images from MUFON sighting reports."""

    BASE_URL = "https://mufon.com"

    def __init__(self, output_dir: str = None):
        self.output_dir = output_dir or str(MUFON_DIR / "images")
        self.downloader = SmartImageDownloader(output_dir=self.output_dir)
        self.session = requests.Session()
        import random

        self.session.headers.update(random.choice(BROWSER_HEADERS_POOL))

    def scrape_report_page(self, url: str) -> List[Dict[str, Any]]:
        """Extract images from a MUFON report page."""
        images = []

        try:
            response = self.session.get(url, timeout=REQUEST_TIMEOUT, verify=False)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")

            # Extract case number from URL or page
            report_id = self._extract_case_number(url, soup)

            # Find images in report content
            content_selectors = [
                ".case-report img",
                ".report-content img",
                ".case-details img",
                "article img",
                ".entry-content img",
                ".post-content img",
            ]

            for selector in content_selectors:
                for img in soup.select(selector):
                    src = img.get("src", "") or img.get("data-src", "")
                    if not src:
                        continue

                    # Skip UI elements
                    if any(
                        x in src.lower()
                        for x in ["logo", "icon", "avatar", "button", "banner"]
                    ):
                        continue

                    img_url = urljoin(url, src)

                    metadata = create_image_metadata(
                        url=img_url,
                        source="mufon",
                        report_id=report_id,
                        report_url=url,
                        alt_text=img.get("alt"),
                        caption=self._extract_caption(img),
                    )

                    # Avoid duplicates
                    if not any(i["url"] == img_url for i in images):
                        images.append(metadata)

            # Check for gallery/lightbox images
            for a in soup.select('a[href*=".jpg"], a[href*=".png"]'):
                href = a.get("href", "")
                if href:
                    img_url = urljoin(url, href)
                    if not any(i["url"] == img_url for i in images):
                        metadata = create_image_metadata(
                            url=img_url,
                            source="mufon",
                            report_id=report_id,
                            report_url=url,
                        )
                        images.append(metadata)

        except Exception as e:
            logger.error(f"Error scraping MUFON report {url}: {e}")

        return images

    def _extract_case_number(self, url: str, soup: BeautifulSoup) -> Optional[str]:
        """Extract MUFON case number."""
        # From URL
        match = re.search(r"case[_-]?(\d+)", url, re.I)
        if match:
            return f"MUFON-{match.group(1)}"

        # From page content
        case_patterns = [
            r"Case\s*#?\s*(\d+)",
            r"Case\s*Number[:\s]*(\d+)",
            r"MUFON\s*Case\s*(\d+)",
        ]

        text = soup.get_text()
        for pattern in case_patterns:
            match = re.search(pattern, text, re.I)
            if match:
                return f"MUFON-{match.group(1)}"

        return None

    def _extract_caption(self, img_tag) -> Optional[str]:
        """Try to extract image caption."""
        parent = img_tag.parent

        if parent.name == "figure":
            caption = parent.find("figcaption")
            if caption:
                return caption.get_text(strip=True)

        # Check title attribute
        title = img_tag.get("title")
        if title:
            return title

        return None

    def scrape_multiple_reports(
        self, report_urls: List[str], download: bool = True, progress_callback=None
    ) -> Dict[str, Any]:
        """Scrape images from multiple MUFON reports."""
        all_images = []

        for i, url in enumerate(report_urls):
            images = self.scrape_report_page(url)
            all_images.extend(images)

            if progress_callback:
                progress = (i + 1) / len(report_urls) * 50
                progress_callback(progress, f"Scraped {url}")

            time.sleep(0.5)

        if download and all_images:
            all_images = self.downloader.download_batch(
                all_images,
                subdir="mufon",
                progress_callback=lambda p, r: (
                    progress_callback(50 + p / 2, f"Downloaded {r.get('filename')}")
                    if progress_callback
                    else None
                ),
            )

        return {
            "source": "mufon",
            "reports_scraped": len(report_urls),
            "images_found": len(all_images),
            "images_downloaded": sum(1 for i in all_images if i.get("downloaded")),
            "images": all_images,
            "stats": self.downloader.get_stats(),
        }


class GenericUFOImageScraper:
    """Generic scraper for UFO-related sites with images."""

    def __init__(self, output_dir: str = IMAGES_DIR):
        self.output_dir = output_dir
        self.downloader = SmartImageDownloader(output_dir=output_dir)
        self.session = requests.Session()
        import random

        self.session.headers.update(random.choice(BROWSER_HEADERS_POOL))

    def scrape_page(
        self, url: str, source_name: str, min_size: Tuple[int, int] = (100, 100)
    ) -> List[Dict[str, Any]]:
        """Extract images from any UFO-related page."""
        images = []

        try:
            response = self.session.get(url, timeout=REQUEST_TIMEOUT, verify=False)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")

            # Find all images
            for img in soup.find_all("img"):
                src = img.get("src", "") or img.get("data-src", "")
                if not src:
                    continue

                # Skip small images/icons
                width = img.get("width", "")
                height = img.get("height", "")
                try:
                    if width and int(width) < min_size[0]:
                        continue
                    if height and int(height) < min_size[1]:
                        continue
                except ValueError:
                    pass

                # Skip UI elements
                skip_patterns = [
                    "logo",
                    "icon",
                    "avatar",
                    "button",
                    "banner",
                    "sprite",
                    "pixel",
                    "tracking",
                    "ads",
                    "advertisement",
                ]
                if any(p in src.lower() for p in skip_patterns):
                    continue

                img_url = urljoin(url, src)

                metadata = create_image_metadata(
                    url=img_url,
                    source=source_name,
                    report_url=url,
                    alt_text=img.get("alt"),
                    caption=img.get("title"),
                )

                if not any(i["url"] == img_url for i in images):
                    images.append(metadata)

        except Exception as e:
            logger.error(f"Error scraping {url}: {e}")

        return images


# =============================================================================
# Image Index Manager
# =============================================================================


class ImageIndexManager:
    """Manages the image index and metadata."""

    def __init__(self, index_file: str = None):
        self.index_file = Path(index_file or IMAGES_DIR / "index.json")
        self.index_file.parent.mkdir(parents=True, exist_ok=True)
        self.index = self._load_index()

    def _load_index(self) -> Dict[str, Any]:
        """Load existing index or create new."""
        if self.index_file.exists():
            try:
                with open(self.index_file, "r") as f:
                    return json.load(f)
            except Exception:
                pass

        return {
            "version": "1.0",
            "created": datetime.utcnow().isoformat(),
            "updated": datetime.utcnow().isoformat(),
            "total_images": 0,
            "by_source": {},
            "images": {},
        }

    def save(self):
        """Save index to file."""
        self.index["updated"] = datetime.utcnow().isoformat()

        with open(self.index_file, "w") as f:
            json.dump(self.index, f, indent=2)

    def add_images(self, images: List[Dict[str, Any]]):
        """Add images to index."""
        for img in images:
            img_id = img["id"]
            self.index["images"][img_id] = img

            source = img.get("source", "unknown")
            if source not in self.index["by_source"]:
                self.index["by_source"][source] = []

            if img_id not in self.index["by_source"][source]:
                self.index["by_source"][source].append(img_id)

        self.index["total_images"] = len(self.index["images"])
        self.save()

    def get_image(self, image_id: str) -> Optional[Dict[str, Any]]:
        """Get image by ID."""
        return self.index["images"].get(image_id)

    def get_by_source(self, source: str) -> List[Dict[str, Any]]:
        """Get all images from a source."""
        ids = self.index["by_source"].get(source, [])
        return [self.index["images"][i] for i in ids if i in self.index["images"]]

    def get_by_report(self, report_id: str) -> List[Dict[str, Any]]:
        """Get all images for a report."""
        return [
            img
            for img in self.index["images"].values()
            if img.get("report_id") == report_id
        ]

    def get_stats(self) -> Dict[str, Any]:
        """Get image statistics."""
        downloaded = sum(
            1 for img in self.index["images"].values() if img.get("downloaded")
        )

        total_size = sum(
            img.get("file_size", 0) or 0 for img in self.index["images"].values()
        )

        return {
            "total_images": self.index["total_images"],
            "downloaded": downloaded,
            "pending": self.index["total_images"] - downloaded,
            "total_size_bytes": total_size,
            "by_source": {k: len(v) for k, v in self.index["by_source"].items()},
        }


# =============================================================================
# CLI Interface
# =============================================================================

if __name__ == "__main__":
    import argparse

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
    )

    parser = argparse.ArgumentParser(description="UFO Image Scraper")
    parser.add_argument(
        "--source",
        "-s",
        choices=["nuforc", "mufon", "generic"],
        default="generic",
        help="Image source",
    )
    parser.add_argument("--url", "-u", help="URL to scrape")
    parser.add_argument("--download", "-d", action="store_true")
    parser.add_argument("--output", "-o", help="Output directory")
    parser.add_argument("--stats", action="store_true", help="Show stats")

    args = parser.parse_args()

    if args.stats:
        manager = ImageIndexManager()
        print(json.dumps(manager.get_stats(), indent=2))

    elif args.url:
        if args.source == "nuforc":
            scraper = NUFORCImageScraper(output_dir=args.output)
            result = scraper.scrape_multiple_reports([args.url], download=args.download)
        elif args.source == "mufon":
            scraper = MUFONImageScraper(output_dir=args.output)
            result = scraper.scrape_multiple_reports([args.url], download=args.download)
        else:
            scraper = GenericUFOImageScraper(output_dir=args.output or IMAGES_DIR)
            images = scraper.scrape_page(args.url, "generic")
            if args.download:
                images = scraper.downloader.download_batch(images)
            result = {"images": images}

        print(json.dumps(result, indent=2, default=str))

    else:
        parser.print_help()

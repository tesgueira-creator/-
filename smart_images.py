"""
XENODATA SCRAPER - Smart Image Processing
==========================================
AI categorization, OCR support, duplicate detection using perceptual hashing.
"""

import hashlib
import io
import logging
import os
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple, Set
from urllib.parse import urlparse
import struct
import math

logger = logging.getLogger(__name__)


# =============================================================================
# Configuration
# =============================================================================


class ImageCategory(Enum):
    """Image categories for AI classification."""

    UFO = "ufo"
    AERIAL = "aerial"
    DOCUMENT = "document"
    PHOTO = "photo"
    SCREENSHOT = "screenshot"
    DIAGRAM = "diagram"
    MAP = "map"
    CHART = "chart"
    PERSON = "person"
    LANDSCAPE = "landscape"
    NIGHT_SKY = "night_sky"
    OTHER = "other"
    UNKNOWN = "unknown"


@dataclass
class ImageMetadata:
    """Metadata for a processed image."""

    id: str
    url: str
    local_path: Optional[str] = None
    thumbnail_path: Optional[str] = None
    filename: str = ""

    # Dimensions
    width: int = 0
    height: int = 0
    file_size: int = 0
    format: str = ""

    # Hashes for duplicate detection
    md5_hash: str = ""
    phash: str = ""  # Perceptual hash
    dhash: str = ""  # Difference hash

    # AI categorization
    category: ImageCategory = ImageCategory.UNKNOWN
    confidence: float = 0.0
    tags: List[str] = field(default_factory=list)

    # OCR
    ocr_text: Optional[str] = None
    has_text: bool = False

    # Quality metrics
    quality_score: float = 0.0
    is_blurry: bool = False
    is_duplicate: bool = False
    duplicate_of: Optional[str] = None

    # Relations
    article_id: Optional[str] = None
    source: Optional[str] = None

    # Timestamps
    downloaded_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    processed_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "url": self.url,
            "local_path": self.local_path,
            "thumbnail_path": self.thumbnail_path,
            "filename": self.filename,
            "width": self.width,
            "height": self.height,
            "file_size": self.file_size,
            "format": self.format,
            "md5_hash": self.md5_hash,
            "phash": self.phash,
            "dhash": self.dhash,
            "category": self.category.value,
            "confidence": self.confidence,
            "tags": self.tags,
            "ocr_text": self.ocr_text,
            "has_text": self.has_text,
            "quality_score": self.quality_score,
            "is_blurry": self.is_blurry,
            "is_duplicate": self.is_duplicate,
            "duplicate_of": self.duplicate_of,
            "article_id": self.article_id,
            "source": self.source,
            "downloaded_at": self.downloaded_at,
            "processed_at": self.processed_at,
        }


# =============================================================================
# Perceptual Hashing (No external dependencies)
# =============================================================================


class PerceptualHasher:
    """Generate perceptual hashes for images without external dependencies."""

    @staticmethod
    def _resize_simple(pixels: List[List[Tuple]], size: int) -> List[List[Tuple]]:
        """Simple nearest-neighbor resize."""
        h = len(pixels)
        w = len(pixels[0]) if h > 0 else 0

        new_pixels = []
        for y in range(size):
            row = []
            src_y = int(y * h / size)
            for x in range(size):
                src_x = int(x * w / size)
                row.append(pixels[src_y][src_x])
            new_pixels.append(row)
        return new_pixels

    @staticmethod
    def _to_grayscale(pixel: Tuple) -> int:
        """Convert RGB(A) pixel to grayscale."""
        if len(pixel) >= 3:
            r, g, b = pixel[0], pixel[1], pixel[2]
            return int(0.299 * r + 0.587 * g + 0.114 * b)
        return pixel[0] if pixel else 0

    @classmethod
    def compute_dhash(cls, image_data: bytes, hash_size: int = 8) -> str:
        """
        Compute difference hash (dHash).
        Works by comparing adjacent pixels.
        """
        try:
            from PIL import Image

            img = Image.open(io.BytesIO(image_data))

            # Resize to hash_size+1 x hash_size
            img = img.resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
            img = img.convert("L")  # Grayscale

            # Compute differences
            bits = []
            for y in range(hash_size):
                for x in range(hash_size):
                    left = img.getpixel((x, y))
                    right = img.getpixel((x + 1, y))
                    bits.append(1 if left > right else 0)

            # Convert to hex
            hash_int = sum(bit << i for i, bit in enumerate(bits))
            return format(hash_int, f"0{hash_size * hash_size // 4}x")

        except ImportError:
            # Fallback: use MD5 of image data
            return hashlib.md5(image_data).hexdigest()[:16]
        except Exception as e:
            logger.error(f"dHash error: {e}")
            return ""

    @classmethod
    def compute_phash(cls, image_data: bytes, hash_size: int = 8) -> str:
        """
        Compute perceptual hash (pHash).
        Uses DCT (Discrete Cosine Transform).
        """
        try:
            from PIL import Image

            img = Image.open(io.BytesIO(image_data))

            # Resize to 32x32 for DCT
            img = img.resize((32, 32), Image.Resampling.LANCZOS)
            img = img.convert("L")

            # Get pixels
            pixels = list(img.getdata())

            # Simple DCT approximation
            # Take top-left 8x8 of DCT (excluding DC component)
            dct_values = []
            for u in range(hash_size):
                for v in range(hash_size):
                    if u == 0 and v == 0:
                        continue
                    total = 0.0
                    for y in range(32):
                        for x in range(32):
                            pixel = pixels[y * 32 + x]
                            total += (
                                pixel
                                * math.cos(math.pi * u * (2 * x + 1) / 64)
                                * math.cos(math.pi * v * (2 * y + 1) / 64)
                            )
                    dct_values.append(total)

            # Get median
            median = sorted(dct_values)[len(dct_values) // 2]

            # Create hash
            bits = [1 if v > median else 0 for v in dct_values]
            hash_int = sum(bit << i for i, bit in enumerate(bits))

            return format(hash_int, f"0{len(bits) // 4}x")

        except ImportError:
            return cls.compute_dhash(image_data, hash_size)
        except Exception as e:
            logger.error(f"pHash error: {e}")
            return ""

    @classmethod
    def hamming_distance(cls, hash1: str, hash2: str) -> int:
        """Calculate Hamming distance between two hashes."""
        if len(hash1) != len(hash2):
            return -1

        try:
            int1 = int(hash1, 16)
            int2 = int(hash2, 16)
            xor = int1 ^ int2
            return bin(xor).count("1")
        except ValueError:
            return -1

    @classmethod
    def is_similar(cls, hash1: str, hash2: str, threshold: int = 10) -> bool:
        """Check if two hashes are similar within threshold."""
        distance = cls.hamming_distance(hash1, hash2)
        return 0 <= distance <= threshold


# =============================================================================
# Image Quality Analysis
# =============================================================================


class ImageQualityAnalyzer:
    """Analyze image quality metrics."""

    @staticmethod
    def analyze_quality(image_data: bytes) -> Dict[str, Any]:
        """Analyze image quality."""
        result = {
            "score": 0.5,
            "is_blurry": False,
            "is_too_small": False,
            "is_too_large": False,
            "issues": [],
        }

        try:
            from PIL import Image

            img = Image.open(io.BytesIO(image_data))

            width, height = img.size

            # Size checks
            if width < 100 or height < 100:
                result["is_too_small"] = True
                result["issues"].append("Image too small")
                result["score"] -= 0.3
            elif width > 4000 or height > 4000:
                result["is_too_large"] = True
                result["issues"].append("Image very large")

            # Aspect ratio check
            aspect = width / height if height > 0 else 0
            if aspect < 0.1 or aspect > 10:
                result["issues"].append("Unusual aspect ratio")
                result["score"] -= 0.1

            # Basic blur detection using variance of Laplacian
            if img.mode != "L":
                gray = img.convert("L")
            else:
                gray = img

            # Simple variance calculation as blur indicator
            pixels = list(gray.getdata())
            mean = sum(pixels) / len(pixels)
            variance = sum((p - mean) ** 2 for p in pixels) / len(pixels)

            # Low variance often indicates blur
            if variance < 500:
                result["is_blurry"] = True
                result["issues"].append("Possibly blurry")
                result["score"] -= 0.2

            # Format bonus
            if img.format in ["PNG", "JPEG", "WEBP"]:
                result["score"] += 0.1

            result["score"] = max(0.0, min(1.0, result["score"]))
            result["width"] = width
            result["height"] = height
            result["format"] = img.format or "UNKNOWN"

        except Exception as e:
            logger.error(f"Quality analysis error: {e}")
            result["issues"].append(f"Analysis failed: {e}")

        return result


# =============================================================================
# Simple AI Categorization (Rule-based without ML)
# =============================================================================


class ImageCategorizer:
    """Categorize images using rule-based heuristics."""

    # Keywords for each category
    CATEGORY_KEYWORDS = {
        ImageCategory.UFO: [
            "ufo",
            "unidentified",
            "flying",
            "saucer",
            "craft",
            "alien",
            "extraterrestrial",
            "encounter",
            "sighting",
            "anomaly",
        ],
        ImageCategory.AERIAL: [
            "aerial",
            "sky",
            "cloud",
            "airplane",
            "aircraft",
            "drone",
            "helicopter",
            "aviation",
        ],
        ImageCategory.DOCUMENT: [
            "document",
            "report",
            "official",
            "foia",
            "classified",
            "memo",
            "letter",
            "file",
        ],
        ImageCategory.NIGHT_SKY: ["night", "star", "moon", "dark", "lights", "orb"],
        ImageCategory.MAP: [
            "map",
            "location",
            "coordinates",
            "geographic",
            "satellite",
        ],
        ImageCategory.DIAGRAM: [
            "diagram",
            "illustration",
            "drawing",
            "sketch",
            "technical",
        ],
        ImageCategory.SCREENSHOT: ["screenshot", "screen", "capture", "video"],
    }

    @classmethod
    def categorize(
        cls,
        filename: str = "",
        url: str = "",
        alt_text: str = "",
        context: str = "",
        image_data: Optional[bytes] = None,
    ) -> Tuple[ImageCategory, float, List[str]]:
        """
        Categorize an image based on available information.

        Returns:
            Tuple of (category, confidence, tags)
        """
        # Combine all text for analysis
        text = f"{filename} {url} {alt_text} {context}".lower()

        scores = {cat: 0.0 for cat in ImageCategory}
        matched_tags = []

        # Score based on keyword matches
        for category, keywords in cls.CATEGORY_KEYWORDS.items():
            for keyword in keywords:
                if keyword in text:
                    scores[category] += 1.0
                    matched_tags.append(keyword)

        # Filename patterns
        if any(ext in filename.lower() for ext in [".pdf", ".doc"]):
            scores[ImageCategory.DOCUMENT] += 2.0

        if "screenshot" in filename.lower() or "_ss" in filename.lower():
            scores[ImageCategory.SCREENSHOT] += 2.0

        # URL patterns
        if "mufon" in url.lower() or "nuforc" in url.lower():
            scores[ImageCategory.UFO] += 1.5

        # Find best category
        best_category = max(scores, key=scores.get)
        best_score = scores[best_category]

        if best_score == 0:
            return ImageCategory.UNKNOWN, 0.0, []

        # Calculate confidence (normalize)
        total = sum(scores.values())
        confidence = best_score / total if total > 0 else 0.0

        # Clean up tags
        matched_tags = list(set(matched_tags))[:10]

        return best_category, confidence, matched_tags

    @classmethod
    def detect_text_in_image(cls, image_data: bytes) -> Tuple[bool, Optional[str]]:
        """
        Detect if image contains text using OCR.
        Returns (has_text, extracted_text).
        """
        try:
            import pytesseract
            from PIL import Image

            img = Image.open(io.BytesIO(image_data))
            text = pytesseract.image_to_string(img)

            # Clean up text
            text = text.strip()

            if len(text) > 20:  # Meaningful text
                return True, text
            return False, None

        except ImportError:
            logger.debug("pytesseract not installed, skipping OCR")
            return False, None
        except Exception as e:
            logger.error(f"OCR error: {e}")
            return False, None


# =============================================================================
# Duplicate Detector
# =============================================================================


class DuplicateDetector:
    """Detect duplicate images using perceptual hashing."""

    def __init__(self, db_path: Optional[Path] = None):
        from config import DATABASES_DIR

        self.db_path = db_path or DATABASES_DIR / "image_hashes.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        self._hash_cache: Dict[str, Set[str]] = {}

    def _init_db(self):
        """Initialize hash database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS image_hashes (
                id TEXT PRIMARY KEY,
                md5 TEXT NOT NULL,
                phash TEXT,
                dhash TEXT,
                file_size INTEGER,
                width INTEGER,
                height INTEGER,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """
        )

        cursor.execute("CREATE INDEX IF NOT EXISTS idx_md5 ON image_hashes(md5)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_phash ON image_hashes(phash)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_dhash ON image_hashes(dhash)")

        conn.commit()
        conn.close()

    def add_hash(
        self,
        image_id: str,
        md5: str,
        phash: str = "",
        dhash: str = "",
        file_size: int = 0,
        width: int = 0,
        height: int = 0,
    ):
        """Add a hash to the database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT OR REPLACE INTO image_hashes 
            (id, md5, phash, dhash, file_size, width, height)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
            (image_id, md5, phash, dhash, file_size, width, height),
        )

        conn.commit()
        conn.close()

    def find_duplicate(
        self, md5: str = "", phash: str = "", dhash: str = "", threshold: int = 10
    ) -> Optional[str]:
        """
        Find duplicate image by hash.
        Returns image_id of duplicate or None.
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # Exact MD5 match
        if md5:
            cursor.execute("SELECT id FROM image_hashes WHERE md5 = ?", (md5,))
            row = cursor.fetchone()
            if row:
                conn.close()
                return row["id"]

        # Perceptual hash match
        if phash:
            cursor.execute("SELECT id, phash FROM image_hashes WHERE phash IS NOT NULL")
            for row in cursor.fetchall():
                if PerceptualHasher.is_similar(phash, row["phash"], threshold):
                    conn.close()
                    return row["id"]

        # dHash match (fallback)
        if dhash:
            cursor.execute("SELECT id, dhash FROM image_hashes WHERE dhash IS NOT NULL")
            for row in cursor.fetchall():
                if PerceptualHasher.is_similar(dhash, row["dhash"], threshold):
                    conn.close()
                    return row["id"]

        conn.close()
        return None

    def get_stats(self) -> Dict[str, int]:
        """Get duplicate detection stats."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM image_hashes")
        total = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(DISTINCT md5) FROM image_hashes")
        unique_md5 = cursor.fetchone()[0]

        conn.close()

        return {
            "total_images": total,
            "unique_md5": unique_md5,
            "potential_duplicates": total - unique_md5,
        }


# =============================================================================
# Smart Image Processor
# =============================================================================


class SmartImageProcessor:
    """Main image processing pipeline."""

    def __init__(self, images_dir: Optional[Path] = None):
        from config import IMAGES_DIR, THUMBNAILS_DIR

        self.images_dir = images_dir or IMAGES_DIR
        self.thumbnails_dir = THUMBNAILS_DIR
        self.duplicate_detector = DuplicateDetector()
        self.quality_analyzer = ImageQualityAnalyzer()

    def process_image(
        self,
        image_data: bytes,
        url: str,
        filename: str = "",
        article_id: Optional[str] = None,
        source: Optional[str] = None,
        context: str = "",
        skip_duplicate_check: bool = False,
    ) -> ImageMetadata:
        """
        Process an image through the full pipeline.

        Args:
            image_data: Raw image bytes
            url: Original image URL
            filename: Optional filename
            article_id: Associated article ID
            source: Source name
            context: Surrounding text context
            skip_duplicate_check: Skip duplicate detection

        Returns:
            ImageMetadata with all analysis results
        """
        # Generate ID
        image_id = hashlib.md5(f"{url}{len(image_data)}".encode()).hexdigest()[:16]

        if not filename:
            filename = urlparse(url).path.split("/")[-1] or f"image_{image_id}"

        metadata = ImageMetadata(
            id=image_id,
            url=url,
            filename=filename,
            article_id=article_id,
            source=source,
            file_size=len(image_data),
        )

        # Calculate hashes
        metadata.md5_hash = hashlib.md5(image_data).hexdigest()
        metadata.dhash = PerceptualHasher.compute_dhash(image_data)
        metadata.phash = PerceptualHasher.compute_phash(image_data)

        # Check for duplicates
        if not skip_duplicate_check:
            duplicate = self.duplicate_detector.find_duplicate(
                md5=metadata.md5_hash, phash=metadata.phash, dhash=metadata.dhash
            )
            if duplicate:
                metadata.is_duplicate = True
                metadata.duplicate_of = duplicate
                logger.info(f"Duplicate image found: {image_id} -> {duplicate}")

        # Quality analysis
        quality = self.quality_analyzer.analyze_quality(image_data)
        metadata.quality_score = quality["score"]
        metadata.is_blurry = quality.get("is_blurry", False)
        metadata.width = quality.get("width", 0)
        metadata.height = quality.get("height", 0)
        metadata.format = quality.get("format", "")

        # AI categorization
        category, confidence, tags = ImageCategorizer.categorize(
            filename=filename, url=url, context=context, image_data=image_data
        )
        metadata.category = category
        metadata.confidence = confidence
        metadata.tags = tags

        # OCR if likely to contain text
        if category in [ImageCategory.DOCUMENT, ImageCategory.SCREENSHOT]:
            has_text, ocr_text = ImageCategorizer.detect_text_in_image(image_data)
            metadata.has_text = has_text
            metadata.ocr_text = ocr_text

        # Add to hash database
        if not metadata.is_duplicate:
            self.duplicate_detector.add_hash(
                image_id=metadata.id,
                md5=metadata.md5_hash,
                phash=metadata.phash,
                dhash=metadata.dhash,
                file_size=metadata.file_size,
                width=metadata.width,
                height=metadata.height,
            )

        metadata.processed_at = datetime.utcnow().isoformat()

        return metadata

    def save_image(
        self,
        image_data: bytes,
        metadata: ImageMetadata,
        generate_thumbnail: bool = True,
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Save image and optionally generate thumbnail.

        Returns:
            Tuple of (image_path, thumbnail_path)
        """
        try:
            from PIL import Image

            # Determine save directory
            source_dir = self.images_dir / (metadata.source or "general")
            source_dir.mkdir(parents=True, exist_ok=True)

            # Save main image
            ext = metadata.format.lower() if metadata.format else "jpg"
            if ext not in ["jpg", "jpeg", "png", "gif", "webp"]:
                ext = "jpg"

            image_path = source_dir / f"{metadata.id}.{ext}"

            with open(image_path, "wb") as f:
                f.write(image_data)

            metadata.local_path = str(image_path)

            # Generate thumbnail
            thumb_path = None
            if generate_thumbnail:
                try:
                    img = Image.open(io.BytesIO(image_data))
                    img.thumbnail((300, 300), Image.Resampling.LANCZOS)

                    thumb_dir = self.thumbnails_dir
                    thumb_dir.mkdir(parents=True, exist_ok=True)

                    thumb_path = thumb_dir / f"{metadata.id}_thumb.jpg"
                    img.save(thumb_path, "JPEG", quality=85)

                    metadata.thumbnail_path = str(thumb_path)
                except Exception as e:
                    logger.error(f"Thumbnail generation failed: {e}")

            return str(image_path), str(thumb_path) if thumb_path else None

        except Exception as e:
            logger.error(f"Error saving image: {e}")
            return None, None

    def batch_process(
        self, images: List[Dict[str, Any]], save: bool = True
    ) -> List[ImageMetadata]:
        """
        Process multiple images.

        Args:
            images: List of dicts with 'data', 'url', 'filename', etc.
            save: Whether to save images to disk

        Returns:
            List of ImageMetadata
        """
        results = []

        for img_info in images:
            try:
                metadata = self.process_image(
                    image_data=img_info.get("data", b""),
                    url=img_info.get("url", ""),
                    filename=img_info.get("filename", ""),
                    article_id=img_info.get("article_id"),
                    source=img_info.get("source"),
                    context=img_info.get("context", ""),
                )

                if save and not metadata.is_duplicate:
                    self.save_image(img_info["data"], metadata)

                results.append(metadata)

            except Exception as e:
                logger.error(f"Error processing image: {e}")

        return results

    def find_similar_images(
        self, image_data: bytes, threshold: int = 10, limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Find images similar to the given image.

        Returns:
            List of similar image info with distance scores
        """
        phash = PerceptualHasher.compute_phash(image_data)
        dhash = PerceptualHasher.compute_dhash(image_data)

        conn = sqlite3.connect(self.duplicate_detector.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM image_hashes")

        similar = []
        for row in cursor.fetchall():
            p_dist = (
                PerceptualHasher.hamming_distance(phash, row["phash"])
                if row["phash"]
                else 999
            )
            d_dist = (
                PerceptualHasher.hamming_distance(dhash, row["dhash"])
                if row["dhash"]
                else 999
            )

            min_dist = min(p_dist, d_dist)

            if 0 <= min_dist <= threshold:
                similar.append(
                    {
                        "id": row["id"],
                        "distance": min_dist,
                        "match_type": "phash" if p_dist < d_dist else "dhash",
                    }
                )

        conn.close()

        # Sort by distance
        similar.sort(key=lambda x: x["distance"])

        return similar[:limit]


# =============================================================================
# Convenience Functions
# =============================================================================

_processor: Optional[SmartImageProcessor] = None


def get_image_processor() -> SmartImageProcessor:
    """Get singleton image processor."""
    global _processor
    if _processor is None:
        _processor = SmartImageProcessor()
    return _processor


def process_image(image_data: bytes, url: str, **kwargs) -> ImageMetadata:
    """Process a single image."""
    return get_image_processor().process_image(image_data, url, **kwargs)


def find_duplicates(image_data: bytes) -> List[Dict[str, Any]]:
    """Find images similar to the given image."""
    return get_image_processor().find_similar_images(image_data)


def get_duplicate_stats() -> Dict[str, int]:
    """Get duplicate detection statistics."""
    return get_image_processor().duplicate_detector.get_stats()

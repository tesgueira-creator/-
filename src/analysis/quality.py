"""
XENODATA SCRAPER - Data Quality Scoring System
==============================================
Automatic quality scoring for scraped content.
"""

import logging
import re
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional, List, Dict, Any
from urllib.parse import urlparse

from config import DATABASES_DIR

logger = logging.getLogger(__name__)


# =============================================================================
# Configuration
# =============================================================================

QUALITY_DB_PATH = DATABASES_DIR / "quality_scores.db"


class QualityLevel(Enum):
    """Quality classification levels."""

    EXCELLENT = "excellent"  # 90-100
    GOOD = "good"  # 70-89
    ACCEPTABLE = "acceptable"  # 50-69
    POOR = "poor"  # 30-49
    UNUSABLE = "unusable"  # 0-29


class ContentType(Enum):
    """Content types for quality scoring."""

    ARTICLE = "article"
    UFO_REPORT = "ufo_report"
    IMAGE = "image"
    SOURCE = "source"


@dataclass
class QualityScore:
    """Quality score result."""

    content_id: str
    content_type: ContentType
    overall_score: float  # 0-100
    level: QualityLevel

    # Component scores
    completeness_score: float = 0
    accuracy_score: float = 0
    readability_score: float = 0
    freshness_score: float = 0
    uniqueness_score: float = 0

    # Details
    issues: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)

    # Metadata
    scored_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    version: str = "1.0"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "content_id": self.content_id,
            "content_type": self.content_type.value,
            "overall_score": round(self.overall_score, 1),
            "level": self.level.value,
            "components": {
                "completeness": round(self.completeness_score, 1),
                "accuracy": round(self.accuracy_score, 1),
                "readability": round(self.readability_score, 1),
                "freshness": round(self.freshness_score, 1),
                "uniqueness": round(self.uniqueness_score, 1),
            },
            "issues": self.issues,
            "warnings": self.warnings,
            "suggestions": self.suggestions,
            "scored_at": self.scored_at,
        }


@dataclass
class ArticleData:
    """Article data for quality scoring."""

    id: str
    title: str
    content: str
    url: str
    source: str
    date: Optional[str] = None
    author: Optional[str] = None
    images: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)


@dataclass
class UFOReportData:
    """UFO report data for quality scoring."""

    id: str
    title: str
    description: str
    location: str
    date: Optional[str] = None
    time: Optional[str] = None
    shape: Optional[str] = None
    duration: Optional[str] = None
    witnesses: int = 0
    images: List[str] = field(default_factory=list)
    source: str = ""


@dataclass
class ImageData:
    """Image data for quality scoring."""

    id: str
    url: str
    alt_text: str = ""
    width: int = 0
    height: int = 0
    file_size: int = 0
    format: str = ""
    source_url: str = ""


# =============================================================================
# Quality Scorers
# =============================================================================


class ArticleQualityScorer:
    """Score article content quality."""

    # Minimum requirements
    MIN_TITLE_LENGTH = 10
    MIN_CONTENT_LENGTH = 200
    IDEAL_CONTENT_LENGTH = 1000

    # Weight factors
    WEIGHTS = {
        "completeness": 0.25,
        "accuracy": 0.20,
        "readability": 0.20,
        "freshness": 0.15,
        "uniqueness": 0.20,
    }

    def __init__(self, known_hashes: Optional[set] = None):
        self.known_hashes = known_hashes or set()

    def score(self, article: ArticleData) -> QualityScore:
        """Score an article."""
        issues: List[str] = []
        warnings: List[str] = []
        suggestions: List[str] = []

        # Score components
        completeness = self._score_completeness(article, issues, warnings, suggestions)
        accuracy = self._score_accuracy(article, issues, warnings, suggestions)
        readability = self._score_readability(article, issues, warnings, suggestions)
        freshness = self._score_freshness(article, issues, warnings, suggestions)
        uniqueness = self._score_uniqueness(article, issues, warnings, suggestions)

        # Calculate weighted overall score
        overall = (
            completeness * self.WEIGHTS["completeness"]
            + accuracy * self.WEIGHTS["accuracy"]
            + readability * self.WEIGHTS["readability"]
            + freshness * self.WEIGHTS["freshness"]
            + uniqueness * self.WEIGHTS["uniqueness"]
        )

        # Determine level
        level = self._get_level(overall)

        return QualityScore(
            content_id=article.id,
            content_type=ContentType.ARTICLE,
            overall_score=overall,
            level=level,
            completeness_score=completeness,
            accuracy_score=accuracy,
            readability_score=readability,
            freshness_score=freshness,
            uniqueness_score=uniqueness,
            issues=issues,
            warnings=warnings,
            suggestions=suggestions,
        )

    def _score_completeness(
        self,
        article: ArticleData,
        issues: List[str],
        warnings: List[str],
        suggestions: List[str],
    ) -> float:
        """Score content completeness."""
        score = 100.0

        # Title check
        if not article.title:
            issues.append("Missing title")
            score -= 30
        elif len(article.title) < self.MIN_TITLE_LENGTH:
            warnings.append(f"Short title ({len(article.title)} chars)")
            score -= 10

        # Content check
        content_len = len(article.content or "")
        if content_len == 0:
            issues.append("Missing content")
            score -= 40
        elif content_len < self.MIN_CONTENT_LENGTH:
            warnings.append(f"Short content ({content_len} chars)")
            score -= 20
        elif content_len < self.IDEAL_CONTENT_LENGTH:
            suggestions.append("Content could be more detailed")
            score -= 5

        # URL check
        if not article.url:
            issues.append("Missing URL")
            score -= 10

        # Source check
        if not article.source:
            warnings.append("Missing source attribution")
            score -= 10

        # Date check
        if not article.date:
            warnings.append("Missing publication date")
            score -= 5

        # Author check
        if not article.author:
            suggestions.append("Consider adding author information")
            score -= 2

        # Images
        if not article.images:
            suggestions.append("Article has no images")
            score -= 3

        return max(0, score)

    def _score_accuracy(
        self,
        article: ArticleData,
        issues: List[str],
        warnings: List[str],
        suggestions: List[str],
    ) -> float:
        """Score content accuracy indicators."""
        score = 100.0

        content = (article.content or "").lower()
        title = (article.title or "").lower()

        # Check for clickbait patterns
        clickbait_patterns = [
            r"you won't believe",
            r"shocking",
            r"amazing",
            r"unbelievable",
            r"\d+\s*(things|reasons|ways)",
            r"this\s+will\s+(change|blow)",
        ]

        for pattern in clickbait_patterns:
            if re.search(pattern, title):
                warnings.append(f"Potential clickbait in title")
                score -= 5
                break

        # Check for excessive caps
        caps_ratio = sum(1 for c in article.title if c.isupper()) / max(
            len(article.title), 1
        )
        if caps_ratio > 0.5:
            warnings.append("Excessive capitalization in title")
            score -= 5

        # Check for unreliable source patterns
        unreliable_markers = [
            "according to anonymous",
            "sources say",
            "some say",
            "reportedly",
        ]

        for marker in unreliable_markers:
            if marker in content:
                suggestions.append(f"Contains vague attribution: '{marker}'")
                score -= 2

        # Check URL validity
        if article.url:
            parsed = urlparse(article.url)
            if not parsed.scheme or not parsed.netloc:
                issues.append("Invalid URL format")
                score -= 10

        return max(0, score)

    def _score_readability(
        self,
        article: ArticleData,
        issues: List[str],
        warnings: List[str],
        suggestions: List[str],
    ) -> float:
        """Score content readability."""
        score = 100.0
        content = article.content or ""

        if not content:
            return 0

        # Sentence analysis
        sentences = re.split(r"[.!?]+", content)
        sentences = [s.strip() for s in sentences if s.strip()]

        if sentences:
            avg_sentence_length = sum(len(s.split()) for s in sentences) / len(
                sentences
            )

            if avg_sentence_length > 30:
                warnings.append("Very long sentences (avg > 30 words)")
                score -= 15
            elif avg_sentence_length > 25:
                suggestions.append("Consider shorter sentences")
                score -= 5
            elif avg_sentence_length < 5:
                warnings.append("Very short sentences")
                score -= 10

        # Paragraph analysis
        paragraphs = content.split("\n\n")
        if len(paragraphs) == 1 and len(content) > 500:
            warnings.append("No paragraph breaks in long content")
            score -= 10

        # Check for formatting issues
        if "  " * 5 in content:
            warnings.append("Excessive whitespace")
            score -= 5

        # Check for HTML remnants
        if re.search(r"<[a-z]+[^>]*>", content):
            warnings.append("Contains HTML tags")
            score -= 10

        return max(0, score)

    def _score_freshness(
        self,
        article: ArticleData,
        issues: List[str],
        warnings: List[str],
        suggestions: List[str],
    ) -> float:
        """Score content freshness."""
        if not article.date:
            return 50  # Unknown freshness

        try:
            # Try to parse date
            date_formats = [
                "%Y-%m-%d",
                "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d %H:%M:%S",
                "%B %d, %Y",
                "%d %B %Y",
            ]

            article_date = None
            for fmt in date_formats:
                try:
                    article_date = datetime.strptime(article.date[:19], fmt)
                    break
                except ValueError:
                    continue

            if not article_date:
                return 50

            # Calculate age in days
            age_days = (datetime.utcnow() - article_date).days

            if age_days < 0:
                warnings.append("Article date is in the future")
                return 50
            elif age_days <= 1:
                return 100
            elif age_days <= 7:
                return 90
            elif age_days <= 30:
                return 80
            elif age_days <= 90:
                return 70
            elif age_days <= 365:
                return 50
            else:
                suggestions.append(f"Article is {age_days // 365} years old")
                return max(20, 50 - (age_days - 365) // 30)

        except Exception:
            return 50

    def _score_uniqueness(
        self,
        article: ArticleData,
        issues: List[str],
        warnings: List[str],
        suggestions: List[str],
    ) -> float:
        """Score content uniqueness."""
        import hashlib

        # Create content hash
        content_hash = hashlib.md5((article.content or "").encode()).hexdigest()

        if content_hash in self.known_hashes:
            issues.append("Duplicate content detected")
            return 0

        self.known_hashes.add(content_hash)

        # Check for boilerplate patterns
        boilerplate_patterns = [
            r"click here to subscribe",
            r"share this article",
            r"follow us on",
            r"sign up for our newsletter",
            r"all rights reserved",
        ]

        score = 100.0
        content_lower = (article.content or "").lower()

        for pattern in boilerplate_patterns:
            if pattern in content_lower:
                warnings.append(f"Contains boilerplate: '{pattern}'")
                score -= 3

        return max(0, score)

    def _get_level(self, score: float) -> QualityLevel:
        """Get quality level from score."""
        if score >= 90:
            return QualityLevel.EXCELLENT
        elif score >= 70:
            return QualityLevel.GOOD
        elif score >= 50:
            return QualityLevel.ACCEPTABLE
        elif score >= 30:
            return QualityLevel.POOR
        else:
            return QualityLevel.UNUSABLE


class UFOReportQualityScorer:
    """Score UFO report quality."""

    WEIGHTS = {
        "completeness": 0.30,
        "detail": 0.25,
        "credibility": 0.25,
        "freshness": 0.20,
    }

    def score(self, report: UFOReportData) -> QualityScore:
        """Score a UFO report."""
        issues: List[str] = []
        warnings: List[str] = []
        suggestions: List[str] = []

        completeness = self._score_completeness(report, issues, warnings, suggestions)
        detail = self._score_detail(report, issues, warnings, suggestions)
        credibility = self._score_credibility(report, issues, warnings, suggestions)
        freshness = self._score_freshness(report, issues, warnings, suggestions)

        overall = (
            completeness * self.WEIGHTS["completeness"]
            + detail * self.WEIGHTS["detail"]
            + credibility * self.WEIGHTS["credibility"]
            + freshness * self.WEIGHTS["freshness"]
        )

        level = self._get_level(overall)

        return QualityScore(
            content_id=report.id,
            content_type=ContentType.UFO_REPORT,
            overall_score=overall,
            level=level,
            completeness_score=completeness,
            accuracy_score=credibility,
            readability_score=detail,
            freshness_score=freshness,
            issues=issues,
            warnings=warnings,
            suggestions=suggestions,
        )

    def _score_completeness(
        self,
        report: UFOReportData,
        issues: List[str],
        warnings: List[str],
        suggestions: List[str],
    ) -> float:
        """Score report completeness."""
        score = 100.0

        # Required fields
        if not report.description:
            issues.append("Missing description")
            score -= 40

        if not report.location:
            issues.append("Missing location")
            score -= 20

        if not report.date:
            warnings.append("Missing date")
            score -= 10

        # Optional but important
        if not report.time:
            suggestions.append("Time of sighting not specified")
            score -= 5

        if not report.shape:
            suggestions.append("Object shape not described")
            score -= 5

        if not report.duration:
            suggestions.append("Duration not specified")
            score -= 5

        return max(0, score)

    def _score_detail(
        self,
        report: UFOReportData,
        issues: List[str],
        warnings: List[str],
        suggestions: List[str],
    ) -> float:
        """Score report detail level."""
        score = 100.0
        description = report.description or ""

        # Length check
        word_count = len(description.split())

        if word_count < 20:
            warnings.append("Very brief description")
            score -= 30
        elif word_count < 50:
            suggestions.append("Description could be more detailed")
            score -= 10
        elif word_count > 500:
            score += 5  # Bonus for detailed reports

        # Check for specifics
        specifics = {
            "color": r"\b(red|blue|green|orange|white|yellow|silver|metallic)\b",
            "size": r"\b(small|large|huge|massive|tiny|size of|feet|meters)\b",
            "movement": r"\b(hovering|moving|flying|darting|zigzag|fast|slow)\b",
            "sound": r"\b(silent|quiet|noise|hum|buzz|roar)\b",
        }

        description_lower = description.lower()
        mentioned_specifics = []

        for specific, pattern in specifics.items():
            if re.search(pattern, description_lower):
                mentioned_specifics.append(specific)

        if len(mentioned_specifics) < 2:
            suggestions.append(
                "Consider adding more descriptive details (color, size, movement)"
            )
            score -= 10

        # Has images?
        if report.images:
            score += 10  # Bonus for visual evidence

        return min(100, max(0, score))

    def _score_credibility(
        self,
        report: UFOReportData,
        issues: List[str],
        warnings: List[str],
        suggestions: List[str],
    ) -> float:
        """Score report credibility indicators."""
        score = 100.0
        description = (report.description or "").lower()

        # Multiple witnesses
        if report.witnesses > 1:
            score += min(10, report.witnesses * 2)

        # Credibility concerns
        concern_patterns = [
            (r"alien.*abduct", "Contains abduction claims", -15),
            (r"communicated.*telepat", "Contains telepathy claims", -10),
            (r"dream|asleep|woke up", "May be dream-related", -10),
            (r"drunk|intoxicated|high", "Witness may have been impaired", -20),
        ]

        for pattern, message, penalty in concern_patterns:
            if re.search(pattern, description):
                warnings.append(message)
                score += penalty

        # Location specificity
        location = (report.location or "").lower()
        if location in ["unknown", "somewhere", "n/a", ""]:
            warnings.append("Vague location")
            score -= 15

        return max(0, min(100, score))

    def _score_freshness(
        self,
        report: UFOReportData,
        issues: List[str],
        warnings: List[str],
        suggestions: List[str],
    ) -> float:
        """Score report freshness (how recent)."""
        if not report.date:
            return 50

        try:
            date_formats = [
                "%Y-%m-%d",
                "%Y-%m-%dT%H:%M:%S",
                "%m/%d/%Y",
                "%d/%m/%Y",
            ]

            report_date = None
            for fmt in date_formats:
                try:
                    report_date = datetime.strptime(report.date[:10], fmt)
                    break
                except ValueError:
                    continue

            if not report_date:
                return 50

            age_days = (datetime.utcnow() - report_date).days

            if age_days <= 7:
                return 100
            elif age_days <= 30:
                return 85
            elif age_days <= 90:
                return 70
            elif age_days <= 365:
                return 50
            else:
                return max(20, 50 - age_days // 365 * 5)

        except Exception:
            return 50

    def _get_level(self, score: float) -> QualityLevel:
        if score >= 90:
            return QualityLevel.EXCELLENT
        elif score >= 70:
            return QualityLevel.GOOD
        elif score >= 50:
            return QualityLevel.ACCEPTABLE
        elif score >= 30:
            return QualityLevel.POOR
        else:
            return QualityLevel.UNUSABLE


class ImageQualityScorer:
    """Score image quality."""

    MIN_WIDTH = 200
    MIN_HEIGHT = 200
    IDEAL_WIDTH = 800
    IDEAL_HEIGHT = 600
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

    def score(self, image: ImageData) -> QualityScore:
        """Score an image."""
        issues = []
        warnings = []
        suggestions = []

        score = 100.0

        # URL check
        if not image.url:
            issues.append("Missing URL")
            score -= 30

        # Dimension checks
        if image.width > 0 and image.height > 0:
            if image.width < self.MIN_WIDTH or image.height < self.MIN_HEIGHT:
                warnings.append(f"Small image ({image.width}x{image.height})")
                score -= 20
            elif image.width < self.IDEAL_WIDTH or image.height < self.IDEAL_HEIGHT:
                suggestions.append("Image could be higher resolution")
                score -= 5

            # Aspect ratio check
            ratio = image.width / image.height
            if ratio > 4 or ratio < 0.25:
                warnings.append("Unusual aspect ratio")
                score -= 10
        else:
            warnings.append("Unknown image dimensions")
            score -= 10

        # File size
        if image.file_size > 0:
            if image.file_size > self.MAX_FILE_SIZE:
                warnings.append(f"Large file ({image.file_size // 1024 // 1024}MB)")
                score -= 10
            elif image.file_size < 1000:
                warnings.append("Very small file (possibly placeholder)")
                score -= 15

        # Alt text
        if not image.alt_text:
            suggestions.append("Missing alt text")
            score -= 5

        # Format check
        valid_formats = ["jpg", "jpeg", "png", "gif", "webp"]
        if image.format and image.format.lower() not in valid_formats:
            warnings.append(f"Unusual format: {image.format}")
            score -= 5

        level = self._get_level(score)

        return QualityScore(
            content_id=image.id,
            content_type=ContentType.IMAGE,
            overall_score=max(0, score),
            level=level,
            completeness_score=score,
            issues=issues,
            warnings=warnings,
            suggestions=suggestions,
        )

    def _get_level(self, score: float) -> QualityLevel:
        if score >= 90:
            return QualityLevel.EXCELLENT
        elif score >= 70:
            return QualityLevel.GOOD
        elif score >= 50:
            return QualityLevel.ACCEPTABLE
        elif score >= 30:
            return QualityLevel.POOR
        else:
            return QualityLevel.UNUSABLE


# =============================================================================
# Quality Manager
# =============================================================================


class QualityManager:
    """Central quality management system."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or QUALITY_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self.article_scorer = ArticleQualityScorer()
        self.ufo_scorer = UFOReportQualityScorer()
        self.image_scorer = ImageQualityScorer()

        self._init_database()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_database(self):
        """Initialize quality database."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS quality_scores (
                content_id TEXT NOT NULL,
                content_type TEXT NOT NULL,
                overall_score REAL NOT NULL,
                level TEXT NOT NULL,
                completeness_score REAL,
                accuracy_score REAL,
                readability_score REAL,
                freshness_score REAL,
                uniqueness_score REAL,
                issues TEXT DEFAULT '[]',
                warnings TEXT DEFAULT '[]',
                suggestions TEXT DEFAULT '[]',
                scored_at TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (content_id, content_type)
            )
        """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_quality_type 
            ON quality_scores(content_type)
        """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_quality_level 
            ON quality_scores(level)
        """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_quality_score 
            ON quality_scores(overall_score)
        """
        )

        conn.commit()
        conn.close()

    def score_article(self, article: ArticleData) -> QualityScore:
        """Score an article and save to database."""
        score = self.article_scorer.score(article)
        self._save_score(score)
        return score

    def score_ufo_report(self, report: UFOReportData) -> QualityScore:
        """Score a UFO report and save to database."""
        score = self.ufo_scorer.score(report)
        self._save_score(score)
        return score

    def score_image(self, image: ImageData) -> QualityScore:
        """Score an image and save to database."""
        score = self.image_scorer.score(image)
        self._save_score(score)
        return score

    def _save_score(self, score: QualityScore):
        """Save quality score to database."""
        import json

        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT OR REPLACE INTO quality_scores
            (content_id, content_type, overall_score, level, 
             completeness_score, accuracy_score, readability_score,
             freshness_score, uniqueness_score, issues, warnings, suggestions, scored_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                score.content_id,
                score.content_type.value,
                score.overall_score,
                score.level.value,
                score.completeness_score,
                score.accuracy_score,
                score.readability_score,
                score.freshness_score,
                score.uniqueness_score,
                json.dumps(score.issues),
                json.dumps(score.warnings),
                json.dumps(score.suggestions),
                score.scored_at,
            ),
        )

        conn.commit()
        conn.close()

    def get_score(
        self, content_id: str, content_type: ContentType
    ) -> Optional[QualityScore]:
        """Get quality score for content."""
        import json

        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT * FROM quality_scores 
            WHERE content_id = ? AND content_type = ?
        """,
            (content_id, content_type.value),
        )

        row = cursor.fetchone()
        conn.close()

        if not row:
            return None

        return QualityScore(
            content_id=row["content_id"],
            content_type=ContentType(row["content_type"]),
            overall_score=row["overall_score"],
            level=QualityLevel(row["level"]),
            completeness_score=row["completeness_score"] or 0,
            accuracy_score=row["accuracy_score"] or 0,
            readability_score=row["readability_score"] or 0,
            freshness_score=row["freshness_score"] or 0,
            uniqueness_score=row["uniqueness_score"] or 0,
            issues=json.loads(row["issues"]),
            warnings=json.loads(row["warnings"]),
            suggestions=json.loads(row["suggestions"]),
            scored_at=row["scored_at"],
        )

    def get_quality_stats(
        self, content_type: Optional[ContentType] = None
    ) -> Dict[str, Any]:
        """Get quality statistics."""
        conn = self._get_connection()
        cursor = conn.cursor()

        if content_type:
            cursor.execute(
                """
                SELECT 
                    COUNT(*) as total,
                    AVG(overall_score) as avg_score,
                    MIN(overall_score) as min_score,
                    MAX(overall_score) as max_score,
                    SUM(CASE WHEN level = 'excellent' THEN 1 ELSE 0 END) as excellent,
                    SUM(CASE WHEN level = 'good' THEN 1 ELSE 0 END) as good,
                    SUM(CASE WHEN level = 'acceptable' THEN 1 ELSE 0 END) as acceptable,
                    SUM(CASE WHEN level = 'poor' THEN 1 ELSE 0 END) as poor,
                    SUM(CASE WHEN level = 'unusable' THEN 1 ELSE 0 END) as unusable
                FROM quality_scores WHERE content_type = ?
            """,
                (content_type.value,),
            )
        else:
            cursor.execute(
                """
                SELECT 
                    COUNT(*) as total,
                    AVG(overall_score) as avg_score,
                    MIN(overall_score) as min_score,
                    MAX(overall_score) as max_score,
                    SUM(CASE WHEN level = 'excellent' THEN 1 ELSE 0 END) as excellent,
                    SUM(CASE WHEN level = 'good' THEN 1 ELSE 0 END) as good,
                    SUM(CASE WHEN level = 'acceptable' THEN 1 ELSE 0 END) as acceptable,
                    SUM(CASE WHEN level = 'poor' THEN 1 ELSE 0 END) as poor,
                    SUM(CASE WHEN level = 'unusable' THEN 1 ELSE 0 END) as unusable
                FROM quality_scores
            """
            )

        row = cursor.fetchone()
        conn.close()

        if not row or row["total"] == 0:
            return {"total": 0, "avg_score": 0, "distribution": {}}

        return {
            "total": row["total"],
            "avg_score": round(row["avg_score"], 1),
            "min_score": round(row["min_score"], 1),
            "max_score": round(row["max_score"], 1),
            "distribution": {
                "excellent": row["excellent"],
                "good": row["good"],
                "acceptable": row["acceptable"],
                "poor": row["poor"],
                "unusable": row["unusable"],
            },
        }

    def get_low_quality_content(
        self,
        content_type: Optional[ContentType] = None,
        threshold: float = 50,
        limit: int = 100,
    ) -> List[QualityScore]:
        """Get content with low quality scores."""
        import json

        conn = self._get_connection()
        cursor = conn.cursor()

        if content_type:
            cursor.execute(
                """
                SELECT * FROM quality_scores 
                WHERE content_type = ? AND overall_score < ?
                ORDER BY overall_score ASC LIMIT ?
            """,
                (content_type.value, threshold, limit),
            )
        else:
            cursor.execute(
                """
                SELECT * FROM quality_scores 
                WHERE overall_score < ?
                ORDER BY overall_score ASC LIMIT ?
            """,
                (threshold, limit),
            )

        rows = cursor.fetchall()
        conn.close()

        return [
            QualityScore(
                content_id=row["content_id"],
                content_type=ContentType(row["content_type"]),
                overall_score=row["overall_score"],
                level=QualityLevel(row["level"]),
                completeness_score=row["completeness_score"] or 0,
                accuracy_score=row["accuracy_score"] or 0,
                readability_score=row["readability_score"] or 0,
                freshness_score=row["freshness_score"] or 0,
                uniqueness_score=row["uniqueness_score"] or 0,
                issues=json.loads(row["issues"]),
                warnings=json.loads(row["warnings"]),
                suggestions=json.loads(row["suggestions"]),
                scored_at=row["scored_at"],
            )
            for row in rows
        ]


# =============================================================================
# Convenience Functions
# =============================================================================

_quality_manager: Optional[QualityManager] = None


def get_quality_manager() -> QualityManager:
    """Get singleton quality manager."""
    global _quality_manager
    if _quality_manager is None:
        _quality_manager = QualityManager()
    return _quality_manager


def score_article(
    article_id: str, title: str, content: str, url: str, source: str, **kwargs
) -> QualityScore:
    """Convenience function to score an article."""
    manager = get_quality_manager()
    article = ArticleData(
        id=article_id, title=title, content=content, url=url, source=source, **kwargs
    )
    return manager.score_article(article)


def score_ufo_report(
    report_id: str, title: str, description: str, location: str, **kwargs
) -> QualityScore:
    """Convenience function to score a UFO report."""
    manager = get_quality_manager()
    report = UFOReportData(
        id=report_id, title=title, description=description, location=location, **kwargs
    )
    return manager.score_ufo_report(report)

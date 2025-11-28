"""
XENODATA SCRAPER - Text Analyzer Module
========================================
Extractive summarization and content analysis WITHOUT AI APIs.
Pure Python implementation using statistics and heuristics.
"""

import re
import string
from collections import Counter
from typing import List, Dict, Any, Tuple
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


# =============================================================================
# STOP WORDS (Common words to ignore)
# =============================================================================

STOP_WORDS = {
    "a",
    "an",
    "the",
    "and",
    "or",
    "but",
    "in",
    "on",
    "at",
    "to",
    "for",
    "of",
    "with",
    "by",
    "from",
    "as",
    "is",
    "was",
    "are",
    "were",
    "been",
    "be",
    "have",
    "has",
    "had",
    "do",
    "does",
    "did",
    "will",
    "would",
    "could",
    "should",
    "may",
    "might",
    "must",
    "shall",
    "can",
    "need",
    "dare",
    "ought",
    "used",
    "this",
    "that",
    "these",
    "those",
    "i",
    "you",
    "he",
    "she",
    "it",
    "we",
    "they",
    "what",
    "which",
    "who",
    "whom",
    "when",
    "where",
    "why",
    "how",
    "all",
    "each",
    "every",
    "both",
    "few",
    "more",
    "most",
    "other",
    "some",
    "such",
    "no",
    "nor",
    "not",
    "only",
    "own",
    "same",
    "so",
    "than",
    "too",
    "very",
    "just",
    "also",
    "now",
    "then",
    "here",
    "there",
    "if",
    "about",
    "into",
    "through",
    "during",
    "before",
    "after",
    "above",
    "below",
    "between",
    "under",
    "again",
    "further",
    "once",
    "up",
    "down",
    "out",
    "off",
    "over",
    "any",
    "because",
    "until",
    "while",
    "its",
    "said",
    "says",
    "say",
    "told",
    "according",
    "reported",
    "reports",
    "report",
    "one",
    "two",
    "three",
    "first",
    "second",
    "third",
    "new",
    "old",
    "many",
    "get",
    "got",
    "make",
    "made",
    "take",
    "took",
    "see",
    "saw",
    "go",
    "went",
    "come",
    "came",
    "know",
    "knew",
    "think",
    "thought",
    "look",
    "looked",
    "want",
    "wanted",
    "give",
    "gave",
    "use",
    "used",
    "find",
    "found",
    "tell",
    "become",
    "became",
    "leave",
    "left",
    "put",
    "mean",
    "keep",
    "let",
    "begin",
    "seem",
    "help",
    "show",
    "hear",
    "play",
    "run",
    "move",
    "live",
    "believe",
}

# UFO-specific important terms (boost these)
UFO_IMPORTANT_TERMS = {
    "ufo",
    "ufos",
    "alien",
    "aliens",
    "extraterrestrial",
    "spacecraft",
    "craft",
    "sighting",
    "sightings",
    "encounter",
    "abduction",
    "light",
    "lights",
    "orb",
    "orbs",
    "triangle",
    "triangular",
    "disk",
    "disc",
    "sphere",
    "cigar",
    "oval",
    "hovering",
    "flying",
    "sky",
    "night",
    "witness",
    "witnesses",
    "military",
    "air force",
    "navy",
    "pilot",
    "radar",
    "photo",
    "video",
    "footage",
    "mufon",
    "nuforc",
    "disclosure",
    "government",
    "classified",
    "pentagon",
    "phenomenon",
    "phenomena",
    "paranormal",
    "unexplained",
    "mysterious",
    "bright",
    "glowing",
    "pulsating",
    "silent",
    "fast",
    "speed",
    "maneuver",
}


# =============================================================================
# TEXT CLEANING UTILITIES
# =============================================================================


def clean_text(text: str) -> str:
    """Clean text for analysis."""
    if not text:
        return ""

    # Remove HTML tags
    text = re.sub(r"<[^>]+>", " ", text)

    # Remove URLs
    text = re.sub(r"https?://\S+", " ", text)

    # Normalize whitespace
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def split_sentences(text: str) -> List[str]:
    """Split text into sentences."""
    if not text:
        return []

    # Clean the text first
    text = clean_text(text)

    # Split on sentence-ending punctuation
    sentences = re.split(r"(?<=[.!?])\s+", text)

    # Filter out very short sentences (noise)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 20]

    return sentences


def tokenize(text: str) -> List[str]:
    """Tokenize text into words."""
    if not text:
        return []

    text = clean_text(text).lower()

    # Remove punctuation and split
    translator = str.maketrans("", "", string.punctuation)
    text = text.translate(translator)

    words = text.split()

    return words


def get_keywords(text: str, top_n: int = 10) -> List[Tuple[str, int]]:
    """Extract top keywords from text."""
    words = tokenize(text)

    # Filter stop words and short words
    filtered = [w for w in words if w not in STOP_WORDS and len(w) > 2]

    # Count frequencies
    counter = Counter(filtered)

    return counter.most_common(top_n)


# =============================================================================
# EXTRACTIVE SUMMARIZATION
# =============================================================================


class TextSummarizer:
    """
    Extractive text summarizer without AI dependencies.
    Uses statistical methods to identify important sentences.
    """

    def __init__(self):
        self.boost_terms = UFO_IMPORTANT_TERMS

    def _score_sentence(
        self,
        sentence: str,
        word_freq: Dict[str, float],
        position: int,
        total_sentences: int,
    ) -> float:
        """
        Score a sentence based on multiple factors:
        1. Word frequency (TF)
        2. Sentence position (first/last are important)
        3. Length (medium-length sentences are preferred)
        4. Special terms boost
        5. Numbers/statistics presence
        """
        words = tokenize(sentence)
        if not words:
            return 0.0

        # Word frequency score
        freq_score = sum(word_freq.get(w, 0) for w in words) / len(words)

        # Position score (first and last sentences are more important)
        if position < 3:  # First 3 sentences
            position_score = 1.5 - (position * 0.2)
        elif position >= total_sentences - 2:  # Last 2 sentences
            position_score = 1.0
        else:
            position_score = 0.5

        # Length score (prefer 10-30 words)
        length = len(words)
        if 10 <= length <= 30:
            length_score = 1.0
        elif 5 <= length < 10 or 30 < length <= 50:
            length_score = 0.7
        else:
            length_score = 0.4

        # Special terms boost
        boost_count = sum(1 for w in words if w.lower() in self.boost_terms)
        boost_score = 1.0 + (boost_count * 0.2)

        # Numbers presence (statistics are informative)
        has_numbers = bool(re.search(r"\d", sentence))
        number_score = 1.2 if has_numbers else 1.0

        # Combine scores
        total_score = (
            (freq_score * 2 + position_score + length_score)
            * boost_score
            * number_score
        )

        return total_score

    def summarize(self, text: str, num_sentences: int = 3) -> str:
        """
        Generate extractive summary.

        Args:
            text: Full text to summarize
            num_sentences: Number of sentences in summary

        Returns:
            Summary string
        """
        sentences = split_sentences(text)

        if len(sentences) <= num_sentences:
            return " ".join(sentences)

        # Build word frequency map
        all_words = tokenize(text)
        filtered_words = [w for w in all_words if w not in STOP_WORDS]
        word_freq = Counter(filtered_words)

        # Normalize frequencies
        max_freq = max(word_freq.values()) if word_freq else 1
        word_freq = {w: f / max_freq for w, f in word_freq.items()}

        # Score sentences
        scored = []
        for i, sentence in enumerate(sentences):
            score = self._score_sentence(sentence, word_freq, i, len(sentences))
            scored.append((score, i, sentence))

        # Sort by score and pick top N
        scored.sort(reverse=True)
        top_sentences = scored[:num_sentences]

        # Re-order by original position for coherence
        top_sentences.sort(key=lambda x: x[1])

        summary = " ".join(s[2] for s in top_sentences)

        return summary

    def get_key_points(self, text: str, num_points: int = 5) -> List[str]:
        """
        Extract key points as bullet items.

        Args:
            text: Full text
            num_points: Number of key points

        Returns:
            List of key point strings
        """
        sentences = split_sentences(text)

        if len(sentences) <= num_points:
            return sentences

        # Build word frequency map
        all_words = tokenize(text)
        filtered_words = [w for w in all_words if w not in STOP_WORDS]
        word_freq = Counter(filtered_words)
        max_freq = max(word_freq.values()) if word_freq else 1
        word_freq = {w: f / max_freq for w, f in word_freq.items()}

        # Score and rank
        scored = []
        for i, sentence in enumerate(sentences):
            score = self._score_sentence(sentence, word_freq, i, len(sentences))
            scored.append((score, sentence))

        scored.sort(reverse=True)

        # Truncate long sentences for bullets
        points = []
        for _, sentence in scored[:num_points]:
            if len(sentence) > 100:
                sentence = sentence[:97] + "..."
            points.append(sentence)

        return points


# =============================================================================
# CONTENT ANALYZER
# =============================================================================


class ContentAnalyzer:
    """
    Analyze content for various metrics without AI.
    """

    def __init__(self):
        self.summarizer = TextSummarizer()

    def analyze(self, text: str, title: str = "") -> Dict[str, Any]:
        """
        Comprehensive content analysis.

        Returns dict with:
        - summary: 2-3 sentence extractive summary
        - key_points: Top 5 key sentences
        - keywords: Top 10 keywords with counts
        - statistics: Numbers/stats found in text
        - quotes: Quoted text found
        - word_count: Total words
        - reading_time: Estimated reading time
        - content_type: Detected content type
        - credibility_indicators: Signs of credibility
        """
        text = clean_text(text)

        result = {
            "timestamp": datetime.utcnow().isoformat(),
            "title": title,
        }

        # Basic metrics
        words = text.split()
        result["word_count"] = len(words)
        result["char_count"] = len(text)
        result["reading_time_minutes"] = round(len(words) / 200, 1)  # ~200 wpm average

        # Summary
        result["summary"] = self.summarizer.summarize(text, num_sentences=3)

        # Key points
        result["key_points"] = self.summarizer.get_key_points(text, num_points=5)

        # Keywords
        keywords = get_keywords(text, top_n=10)
        result["keywords"] = [{"word": w, "count": c} for w, c in keywords]

        # Extract statistics/numbers
        result["statistics"] = self._extract_statistics(text)

        # Extract quotes
        result["quotes"] = self._extract_quotes(text)

        # Detect content type
        result["content_type"] = self._detect_content_type(text, title)

        # Credibility indicators
        result["credibility"] = self._analyze_credibility(text)

        # UFO-specific analysis
        result["ufo_analysis"] = self._analyze_ufo_content(text)

        return result

    def _extract_statistics(self, text: str) -> List[Dict[str, Any]]:
        """Extract numbers and statistics from text."""
        stats = []

        # Percentages
        for match in re.finditer(r"(\d+(?:\.\d+)?)\s*%", text):
            start_idx = max(0, match.start() - 30)
            end_idx = match.end() + 30
            stats.append(
                {
                    "type": "percentage",
                    "value": match.group(0),
                    "context": text[start_idx:end_idx],
                }
            )

        # Large numbers with context
        for match in re.finditer(
            r"\b(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?\s*(?:million|billion|thousand))\b",
            text,
            re.I,
        ):
            start_idx = max(0, match.start() - 30)
            end_idx = match.end() + 30
            stats.append(
                {
                    "type": "large_number",
                    "value": match.group(0),
                    "context": text[start_idx:end_idx],
                }
            )

        # Dates
        date_patterns = [
            r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4}\b",
            r"\b\d{1,2}/\d{1,2}/\d{2,4}\b",
            r"\b\d{4}-\d{2}-\d{2}\b",
        ]
        for pattern in date_patterns:
            for match in re.finditer(pattern, text, re.I):
                start_idx = max(0, match.start() - 20)
                end_idx = match.end() + 20
                stats.append(
                    {
                        "type": "date",
                        "value": match.group(0),
                        "context": text[start_idx:end_idx],
                    }
                )

        # Times
        for match in re.finditer(r"\b\d{1,2}:\d{2}\s*(?:AM|PM|am|pm)?\b", text):
            start_idx = max(0, match.start() - 20)
            end_idx = match.end() + 20
            stats.append(
                {
                    "type": "time",
                    "value": match.group(0),
                    "context": text[start_idx:end_idx],
                }
            )

        # Distances/measurements (UFO-relevant)
        for match in re.finditer(
            r"\b(\d+(?:\.\d+)?)\s*(feet|ft|meters|m|miles|km|yards|inches)\b",
            text,
            re.I,
        ):
            start_idx = max(0, match.start() - 30)
            end_idx = match.end() + 30
            stats.append(
                {
                    "type": "measurement",
                    "value": match.group(0),
                    "context": text[start_idx:end_idx],
                }
            )

        return stats[:20]  # Limit to 20 stats

    def _extract_quotes(self, text: str) -> List[str]:
        """Extract quoted text."""
        quotes = []

        # Double quotes
        for match in re.finditer(r'"([^"]{10,200})"', text):
            quotes.append(match.group(1))

        # Single quotes (careful with apostrophes)
        for match in re.finditer(r"'([^']{20,200})'", text):
            quotes.append(match.group(1))

        return quotes[:10]  # Limit to 10 quotes

    def _detect_content_type(self, text: str, title: str = "") -> str:
        """Detect the type of content."""
        combined = (title + " " + text).lower()

        # UFO/Paranormal indicators
        ufo_score = sum(1 for term in UFO_IMPORTANT_TERMS if term in combined)

        # News indicators
        news_words = [
            "reported",
            "according to",
            "officials",
            "statement",
            "announced",
            "breaking",
        ]
        news_score = sum(1 for w in news_words if w in combined)

        # Report/Document indicators
        report_words = [
            "case",
            "report",
            "investigation",
            "witness",
            "testimony",
            "evidence",
        ]
        report_score = sum(1 for w in report_words if w in combined)

        # Scientific indicators
        science_words = [
            "study",
            "research",
            "scientists",
            "analysis",
            "data",
            "experiment",
        ]
        science_score = sum(1 for w in science_words if w in combined)

        # Determine type
        scores = {
            "ufo_sighting": ufo_score,
            "news_article": news_score,
            "investigation_report": report_score,
            "scientific_analysis": science_score,
        }

        max_type = max(scores, key=scores.get)
        if scores[max_type] < 3:
            return "general_article"

        return max_type

    def _analyze_credibility(self, text: str) -> Dict[str, Any]:
        """Analyze credibility indicators."""
        text_lower = text.lower()

        positive_indicators = []
        negative_indicators = []

        # Positive: Sources cited
        if re.search(r"according to|source|official|statement|confirmed", text_lower):
            positive_indicators.append("Sources cited")

        # Positive: Specific details
        if re.search(r"\d+:\d+|[A-Z][a-z]+ \d{1,2},? \d{4}", text):
            positive_indicators.append("Specific dates/times")

        # Positive: Multiple witnesses
        if re.search(r"witnesses|multiple|several people|others also", text_lower):
            positive_indicators.append("Multiple witnesses mentioned")

        # Positive: Expert involvement
        if re.search(r"expert|scientist|investigator|researcher|official", text_lower):
            positive_indicators.append("Expert involvement")

        # Negative: Sensational language
        sensational = [
            "shocking",
            "unbelievable",
            "you won't believe",
            "amazing",
            "incredible",
        ]
        if any(w in text_lower for w in sensational):
            negative_indicators.append("Sensational language")

        # Negative: Lack of specifics
        if len(self._extract_statistics(text)) < 2:
            negative_indicators.append("Few specific details")

        # Calculate score (0-100)
        score = 50  # Base score
        score += len(positive_indicators) * 10
        score -= len(negative_indicators) * 15
        score = max(0, min(100, score))

        return {
            "score": score,
            "level": "HIGH" if score >= 70 else "MEDIUM" if score >= 40 else "LOW",
            "positive_indicators": positive_indicators,
            "negative_indicators": negative_indicators,
        }

    def _analyze_ufo_content(self, text: str) -> Dict[str, Any]:
        """UFO-specific content analysis."""
        text_lower = text.lower()

        # Shape detection
        shapes = {
            "triangular": ["triangle", "triangular", "three-sided", "pyramid"],
            "disc": ["disc", "disk", "saucer", "flying saucer"],
            "sphere": ["sphere", "spherical", "ball", "orb", "round"],
            "cigar": ["cigar", "cigar-shaped", "cylinder", "cylindrical"],
            "chevron": ["chevron", "v-shaped", "boomerang"],
            "light": ["light", "lights", "glowing", "bright"],
            "other": ["craft", "object", "ufo"],
        }

        detected_shapes = []
        for shape, keywords in shapes.items():
            if any(kw in text_lower for kw in keywords):
                detected_shapes.append(shape)

        # Color detection
        colors = [
            "red",
            "green",
            "blue",
            "white",
            "orange",
            "yellow",
            "silver",
            "metallic",
        ]
        detected_colors = [c for c in colors if c in text_lower]

        # Behavior detection
        behaviors = {
            "hovering": ["hover", "hovering", "stationary", "still"],
            "fast_movement": ["fast", "rapid", "speed", "instant", "disappeared"],
            "erratic": ["erratic", "zig-zag", "sudden", "changed direction"],
            "silent": ["silent", "no sound", "soundless", "quiet"],
            "pulsating": ["pulsating", "pulsing", "blinking", "flashing"],
        }

        detected_behaviors = []
        for behavior, keywords in behaviors.items():
            if any(kw in text_lower for kw in keywords):
                detected_behaviors.append(behavior)

        # Location extraction (basic)
        location_patterns = [
            r"(?:in|near|over|above)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)",
            r"([A-Z][a-z]+,\s*[A-Z]{2})",  # City, State
        ]

        locations = []
        for pattern in location_patterns:
            matches = re.findall(pattern, text)
            locations.extend(matches[:3])

        return {
            "shapes": detected_shapes,
            "colors": detected_colors,
            "behaviors": detected_behaviors,
            "locations": locations[:5],
            "is_ufo_content": len(detected_shapes) > 0 or "ufo" in text_lower,
        }


# =============================================================================
# DUPLICATE DETECTION
# =============================================================================


class DuplicateDetector:
    """Detect similar/duplicate articles without ML."""

    def __init__(self, threshold: float = 0.7):
        self.threshold = threshold

    def get_fingerprint(self, text: str) -> set:
        """Generate a set-based fingerprint for quick comparison."""
        words = tokenize(text)
        # Use 3-grams for fingerprinting
        ngrams = set()
        for i in range(len(words) - 2):
            ngram = " ".join(words[i : i + 3])
            ngrams.add(ngram)
        return ngrams

    def similarity(self, text1: str, text2: str) -> float:
        """Calculate Jaccard similarity between two texts."""
        fp1 = self.get_fingerprint(text1)
        fp2 = self.get_fingerprint(text2)

        if not fp1 or not fp2:
            return 0.0

        intersection = len(fp1 & fp2)
        union = len(fp1 | fp2)

        return intersection / union if union > 0 else 0.0

    def title_similarity(self, title1: str, title2: str) -> float:
        """Calculate similarity between titles."""
        words1 = set(tokenize(title1))
        words2 = set(tokenize(title2))

        if not words1 or not words2:
            return 0.0

        intersection = len(words1 & words2)
        union = len(words1 | words2)

        return intersection / union if union > 0 else 0.0

    def is_duplicate(self, article1: Dict, article2: Dict) -> Tuple[bool, float]:
        """
        Check if two articles are duplicates.

        Returns:
            Tuple of (is_duplicate: bool, similarity_score: float)
        """
        # Check URL first (exact match) - but only if both articles have urls
        url1 = article1.get("url")
        url2 = article2.get("url")
        if url1 and url2 and url1 == url2:
            return True, 1.0

        # Check title similarity
        title_sim = self.title_similarity(
            article1.get("title", ""), article2.get("title", "")
        )

        # If titles are very similar, likely duplicate
        if title_sim > 0.8:
            return True, title_sim

        # Check content similarity
        content_sim = self.similarity(
            article1.get("content", ""), article2.get("content", "")
        )

        # Combined score (title has higher weight)
        combined = (title_sim * 0.4) + (content_sim * 0.6)

        return combined >= self.threshold, combined

    def find_duplicates(self, articles: List[Dict]) -> List[Tuple[int, int, float]]:
        """
        Find all duplicate pairs in a list of articles.

        Returns:
            List of (index1, index2, similarity_score) tuples
        """
        duplicates = []

        for i in range(len(articles)):
            for j in range(i + 1, len(articles)):
                is_dup, score = self.is_duplicate(articles[i], articles[j])
                if is_dup:
                    duplicates.append((i, j, score))

        return duplicates


# =============================================================================
# CONTENT CLASSIFIER (Rule-Based)
# =============================================================================


class ContentClassifier:
    """Rule-based content classification without ML."""

    # Classification rules
    RULES = {
        "UFO_SIGHTING": {
            "required": ["ufo", "sighting", "saw", "spotted", "witnessed"],
            "optional": ["light", "sky", "night", "object", "craft"],
            "min_required": 1,
            "min_optional": 2,
        },
        "GOVERNMENT_DOCUMENT": {
            "required": [
                "government",
                "official",
                "document",
                "classified",
                "pentagon",
                "military",
            ],
            "optional": [
                "released",
                "declassified",
                "report",
                "investigation",
                "congress",
            ],
            "min_required": 1,
            "min_optional": 1,
        },
        "SCIENTIFIC_ANALYSIS": {
            "required": ["study", "research", "scientist", "analysis", "data"],
            "optional": [
                "evidence",
                "hypothesis",
                "experiment",
                "findings",
                "conclusion",
            ],
            "min_required": 1,
            "min_optional": 2,
        },
        "WITNESS_TESTIMONY": {
            "required": ["witness", "testimony", "account", "story", "experience"],
            "optional": ["saw", "describe", "reported", "claim", "believe"],
            "min_required": 1,
            "min_optional": 1,
        },
        "NEWS_ARTICLE": {
            "required": [
                "reported",
                "according",
                "statement",
                "announced",
                "confirmed",
            ],
            "optional": ["source", "official", "spokesperson", "press", "media"],
            "min_required": 1,
            "min_optional": 1,
        },
        "PARANORMAL": {
            "required": ["ghost", "paranormal", "supernatural", "psychic", "spirit"],
            "optional": ["haunted", "mysterious", "unexplained", "phenomenon"],
            "min_required": 1,
            "min_optional": 1,
        },
    }

    def classify(self, text: str, title: str = "") -> List[Dict[str, Any]]:
        """
        Classify content into categories.

        Returns:
            List of matched categories with confidence scores
        """
        combined = (title + " " + text).lower()
        _words = set(tokenize(combined))

        matches = []

        for category, rules in self.RULES.items():
            required_matches = sum(1 for w in rules["required"] if w in combined)
            optional_matches = sum(1 for w in rules["optional"] if w in combined)

            if (
                required_matches >= rules["min_required"]
                and optional_matches >= rules["min_optional"]
            ):

                # Calculate confidence
                max_required = len(rules["required"])
                max_optional = len(rules["optional"])

                confidence = (
                    (required_matches / max_required * 0.6)
                    + (optional_matches / max_optional * 0.4)
                ) * 100

                matches.append(
                    {
                        "category": category,
                        "confidence": round(min(confidence, 100), 1),
                        "required_matches": required_matches,
                        "optional_matches": optional_matches,
                    }
                )

        # Sort by confidence
        matches.sort(key=lambda x: x["confidence"], reverse=True)

        return matches

    def get_tags(self, text: str, title: str = "") -> List[str]:
        """Get simple tags for content."""
        classifications = self.classify(text, title)

        tags = []
        for c in classifications:
            if c["confidence"] >= 30:
                tags.append(c["category"])

        # Add UFO-specific tags
        text_lower = text.lower()

        shape_tags = {
            "TRIANGLE": ["triangle", "triangular"],
            "DISC": ["disc", "disk", "saucer"],
            "SPHERE": ["sphere", "orb", "ball"],
            "CIGAR": ["cigar", "cylinder"],
            "LIGHT": ["light", "lights", "glowing"],
        }

        for tag, keywords in shape_tags.items():
            if any(kw in text_lower for kw in keywords):
                tags.append(f"SHAPE_{tag}")

        return list(set(tags))


# =============================================================================
# TREND ANALYZER (Without ML)
# =============================================================================


class TrendAnalyzer:
    """Analyze trends in articles over time."""

    def analyze_keyword_trends(
        self, articles: List[Dict], time_field: str = "scraped_at"
    ) -> Dict[str, Any]:
        """
        Analyze keyword frequency over time.

        Args:
            articles: List of article dicts
            time_field: Field containing timestamp

        Returns:
            Dict with trend data
        """
        # Group articles by date
        by_date = {}
        for article in articles:
            date_str = article.get(time_field, "")[:10]  # YYYY-MM-DD
            if not date_str:
                continue

            if date_str not in by_date:
                by_date[date_str] = []
            by_date[date_str].append(article)

        # Track keyword counts per date
        keyword_trends = {}

        for date, date_articles in sorted(by_date.items()):
            all_text = " ".join(
                a.get("content", "") + " " + a.get("title", "") for a in date_articles
            )
            keywords = get_keywords(all_text, top_n=20)

            for word, count in keywords:
                if word not in keyword_trends:
                    keyword_trends[word] = {}
                keyword_trends[word][date] = count

        # Find trending keywords (increasing frequency)
        trending = []
        for word, dates in keyword_trends.items():
            if len(dates) >= 2:
                sorted_dates = sorted(dates.items())
                recent = sum(v for k, v in sorted_dates[-3:])  # Last 3 days
                older = (
                    sum(v for k, v in sorted_dates[:-3]) if len(sorted_dates) > 3 else 0
                )

                if recent > older * 1.5:  # 50% increase
                    trending.append(
                        {
                            "keyword": word,
                            "recent_count": recent,
                            "older_count": older,
                            "trend": "RISING",
                        }
                    )

        return {
            "articles_by_date": {d: len(a) for d, a in by_date.items()},
            "trending_keywords": sorted(
                trending, key=lambda x: x["recent_count"], reverse=True
            )[:10],
            "total_dates": len(by_date),
            "total_articles": len(articles),
        }


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================


def summarize_article(article: Dict) -> Dict[str, Any]:
    """Quick summarization of a single article."""
    analyzer = ContentAnalyzer()
    return analyzer.analyze(article.get("content", ""), article.get("title", ""))


def detect_duplicates(
    articles: List[Dict], threshold: float = 0.7
) -> List[Tuple[int, int, float]]:
    """Quick duplicate detection."""
    detector = DuplicateDetector(threshold=threshold)
    return detector.find_duplicates(articles)


def classify_article(article: Dict) -> List[Dict[str, Any]]:
    """Quick classification of a single article."""
    classifier = ContentClassifier()
    return classifier.classify(article.get("content", ""), article.get("title", ""))


def get_article_tags(article: Dict) -> List[str]:
    """Get tags for a single article."""
    classifier = ContentClassifier()
    return classifier.get_tags(article.get("content", ""), article.get("title", ""))


# =============================================================================
# MAIN (Testing)
# =============================================================================
# UNIFIED TEXT ANALYZER API
# =============================================================================


class TextAnalyzer:
    """
    Unified interface for all text analysis capabilities.
    Combines TextSummarizer, ContentAnalyzer, and ContentClassifier.
    """

    def __init__(self):
        self.summarizer = TextSummarizer()
        self.content_analyzer = ContentAnalyzer()
        self.classifier = ContentClassifier()

    def extract_summary(self, text: str, num_sentences: int = 3) -> str:
        """Generate extractive summary."""
        return self.summarizer.summarize(text, num_sentences)

    def extract_keywords(
        self, text: str, num_keywords: int = 10
    ) -> List[Tuple[str, float]]:
        """
        Extract keywords with TF-IDF-like scoring.

        Returns:
            List of (word, score) tuples
        """
        words = tokenize(text)
        filtered = [w for w in words if w not in STOP_WORDS and len(w) > 2]

        if not filtered:
            return []

        # Calculate term frequency
        word_counts = Counter(filtered)
        total_words = len(filtered)

        # Score = TF * length bonus * domain relevance
        scored = []
        for word, count in word_counts.items():
            tf = count / total_words

            # Length bonus (longer words often more meaningful)
            length_bonus = min(len(word) / 8, 1.5)

            # Domain relevance boost
            domain_boost = 2.0 if word.lower() in UFO_IMPORTANT_TERMS else 1.0

            score = tf * length_bonus * domain_boost * 100
            scored.append((word, score))

        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:num_keywords]

    def auto_tag(self, text: str, title: str = "") -> List[str]:
        """
        Automatically generate tags based on content.

        Returns:
            List of tag strings
        """
        return self.classifier.get_tags(f"{title} {text}")

    def extract_statistics(self, text: str) -> List[str]:
        """Extract numbers and statistics from text."""
        analysis = self.content_analyzer.analyze(text)
        return analysis.get("statistics", [])

    def extract_quotes(self, text: str) -> List[str]:
        """Extract quoted text."""
        analysis = self.content_analyzer.analyze(text)
        return analysis.get("quotes", [])

    def calculate_readability(self, text: str) -> float:
        """
        Calculate Flesch-Kincaid readability score.
        Higher = easier to read.
        """
        sentences = split_sentences(text)
        words = tokenize(text)

        if not sentences or not words:
            return 0.0

        # Count syllables (approximation)
        def count_syllables(word):
            word = word.lower()
            count = 0
            vowels = "aeiou"
            prev_vowel = False
            for char in word:
                is_vowel = char in vowels
                if is_vowel and not prev_vowel:
                    count += 1
                prev_vowel = is_vowel
            return max(1, count)

        total_syllables = sum(count_syllables(w) for w in words)

        # Flesch Reading Ease
        avg_sentence_length = len(words) / len(sentences)
        avg_syllables_per_word = total_syllables / len(words)

        score = (
            206.835 - (1.015 * avg_sentence_length) - (84.6 * avg_syllables_per_word)
        )
        return max(0, min(100, score))

    def detect_sentiment(self, text: str) -> str:
        """
        Simple keyword-based sentiment detection.

        Returns:
            'positive', 'negative', or 'neutral'
        """
        text_lower = text.lower()

        positive_words = {
            "good",
            "great",
            "excellent",
            "amazing",
            "wonderful",
            "positive",
            "successful",
            "confirmed",
            "verified",
            "breakthrough",
            "discovery",
            "exciting",
            "incredible",
            "remarkable",
            "evidence",
            "proof",
        }

        negative_words = {
            "bad",
            "terrible",
            "hoax",
            "fake",
            "debunked",
            "false",
            "failed",
            "denied",
            "dismissed",
            "skeptical",
            "doubt",
            "unlikely",
            "impossible",
            "fraud",
            "lie",
            "mistake",
            "error",
        }

        words = set(tokenize(text_lower))

        positive_count = len(words & positive_words)
        negative_count = len(words & negative_words)

        if positive_count > negative_count + 1:
            return "positive"
        elif negative_count > positive_count + 1:
            return "negative"
        return "neutral"

    def generate_article_insights(self, text: str, title: str = "") -> Dict[str, Any]:
        """
        Generate comprehensive insights for an article.

        Returns dict with:
        - summary
        - keywords
        - tags
        - readability
        - sentiment
        - word_count
        - quotes
        - statistics
        """
        full_analysis = self.content_analyzer.analyze(text, title)

        keywords = self.extract_keywords(text, 10)
        tags = self.auto_tag(text, title)
        readability = self.calculate_readability(text)
        sentiment = self.detect_sentiment(text)

        return {
            "summary": full_analysis.get("summary", ""),
            "keywords": [k[0] for k in keywords],
            "keyword_scores": keywords,
            "tags": tags,
            "readability": readability,
            "sentiment": sentiment,
            "word_count": full_analysis.get("word_count", 0),
            "quotes": full_analysis.get("quotes", []),
            "statistics": full_analysis.get("statistics", []),
            "content_type": full_analysis.get("content_type", "unknown"),
            "credibility": full_analysis.get("credibility", {}),
            "ufo_analysis": full_analysis.get("ufo_analysis", {}),
        }


# =============================================================================

if __name__ == "__main__":
    # Test with sample text
    sample_text = """
    On the night of November 15, 2023, multiple witnesses in Phoenix, Arizona reported 
    seeing a large triangular object hovering silently over the city. The object was 
    described as having three bright lights at each corner and moved slowly before 
    accelerating at incredible speed and disappearing. According to MUFON investigators, 
    this sighting matches patterns observed in previous Phoenix Lights incidents.
    
    Witness John Smith, 45, reported: "I've never seen anything like it. The object was 
    completely silent and just hung there for about 5 minutes before shooting off."
    
    Local authorities have not confirmed any military activity in the area at the time 
    of the sighting. The FAA reported no unusual aircraft in the vicinity.
    """

    print("=" * 60)
    print("TEXT ANALYZER TEST")
    print("=" * 60)

    analyzer = ContentAnalyzer()
    result = analyzer.analyze(sample_text, "Phoenix Triangle UFO Sighting")

    print(f"\n📊 ANALYSIS RESULTS:")
    print(f"  Word Count: {result['word_count']}")
    print(f"  Reading Time: {result['reading_time_minutes']} min")
    print(f"  Content Type: {result['content_type']}")

    print(f"\n📝 SUMMARY:")
    print(f"  {result['summary']}")

    print(f"\n🔑 KEY POINTS:")
    for i, point in enumerate(result["key_points"], 1):
        print(f"  {i}. {point}")

    print(f"\n🏷️ KEYWORDS:")
    for kw in result["keywords"][:5]:
        print(f"  - {kw['word']}: {kw['count']}")

    print(f"\n👽 UFO ANALYSIS:")
    ufo = result["ufo_analysis"]
    print(f"  Shapes: {', '.join(ufo['shapes']) or 'None detected'}")
    print(f"  Colors: {', '.join(ufo['colors']) or 'None detected'}")
    print(f"  Behaviors: {', '.join(ufo['behaviors']) or 'None detected'}")

    print(f"\n✅ CREDIBILITY:")
    cred = result["credibility"]
    print(f"  Score: {cred['score']}/100 ({cred['level']})")
    print(f"  + {', '.join(cred['positive_indicators']) or 'None'}")
    print(f"  - {', '.join(cred['negative_indicators']) or 'None'}")

    # Classification test
    print(f"\n🏷️ CLASSIFICATION:")
    classifier = ContentClassifier()
    classes = classifier.classify(sample_text)
    for c in classes:
        print(f"  {c['category']}: {c['confidence']}% confidence")

    tags = classifier.get_tags(sample_text)
    print(f"\n🔖 TAGS: {', '.join(tags)}")

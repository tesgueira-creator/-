"""
Related Articles Recommendation Engine
=====================================
Compute content similarity (TF-IDF + cosine) without external ML.
"""

import sys
from collections import Counter
from pathlib import Path
from typing import List, Dict, Tuple
import math

# Add project root to path
_project_root = Path(__file__).parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

# Reuse tokenizer and STOP_WORDS from text_analyzer for consistency
from src.analysis.text_analyzer import tokenize, STOP_WORDS


def build_vocabulary(docs_tokens: List[List[str]]) -> List[str]:
    vocab = set()
    for tokens in docs_tokens:
        vocab.update(tokens)
    return sorted(vocab)


def compute_idf(docs_tokens: List[List[str]]) -> Dict[str, float]:
    N = len(docs_tokens)
    df: Counter = Counter()
    for tokens in docs_tokens:
        unique = set(tokens)
        for w in unique:
            df[w] += 1

    idf = {}
    for w, freq in df.items():
        idf[w] = math.log((N + 1) / (freq + 1)) + 1.0  # smooth idf
    return idf


def compute_tfidf_vectors(
    docs_tokens: List[List[str]], idf: Dict[str, float]
) -> List[Dict[str, float]]:
    vectors = []
    for tokens in docs_tokens:
        tf = Counter(tokens)
        total = len(tokens) if tokens else 1
        vec = {}
        for term, count in tf.items():
            vec[term] = (count / total) * idf.get(term, 1.0)
        vectors.append(vec)
    return vectors


def cosine_similarity(vec1: Dict[str, float], vec2: Dict[str, float]) -> float:
    # Dot product
    common = set(vec1.keys()) & set(vec2.keys())
    if not common:
        return 0.0
    dot = sum(vec1[k] * vec2[k] for k in common)
    norm1 = math.sqrt(sum(v * v for v in vec1.values()))
    norm2 = math.sqrt(sum(v * v for v in vec2.values()))
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return dot / (norm1 * norm2)


class RelatedArticles:
    """Simple TF-IDF based recommender for articles."""

    def __init__(self, articles: List[Dict]):
        """
        Args:
            articles: List of article dicts with fields: 'id', 'title', 'content' (or a composite)
        """
        self.articles = articles
        # Build tokens for each article
        self.docs_tokens = []
        for a in articles:
            text = (a.get("title", "") + " " + a.get("content", "")).strip()
            tokens = [w for w in tokenize(text) if w not in STOP_WORDS and len(w) > 2]
            self.docs_tokens.append(tokens)

        self.idf = compute_idf(self.docs_tokens) if self.docs_tokens else {}
        self.vectors = compute_tfidf_vectors(self.docs_tokens, self.idf)

    def recommend_for_index(
        self, index: int, top_n: int = 5, min_similarity: float = 0.1
    ) -> List[Tuple[int, float]]:
        """
        Recommend related articles for a given index in the provided articles list.
        Returns a list of (index, similarity) sorted by similarity desc.
        """
        if index < 0 or index >= len(self.vectors):
            return []
        target = self.vectors[index]
        sims = []
        for i, vec in enumerate(self.vectors):
            if i == index:
                continue
            sim = cosine_similarity(target, vec)
            if sim >= min_similarity:
                sims.append((i, round(sim, 4)))
        sims.sort(key=lambda x: x[1], reverse=True)
        return sims[:top_n]

    def recommend_for_article_id(
        self, article_id: str, top_n: int = 5, min_similarity: float = 0.1
    ) -> List[Tuple[str, float]]:
        """
        Recommend by article id; returns a list of tuples (article_id, sim)
        """
        id_to_index = {
            (a.get("id") or a.get("url")): i for i, a in enumerate(self.articles)
        }
        idx = id_to_index.get(article_id)
        if idx is None:
            return []
        sims_idx = self.recommend_for_index(
            idx, top_n=top_n, min_similarity=min_similarity
        )
        results: List[Tuple[str, float]] = []
        for i, score in sims_idx:
            id_val = self.articles[i].get("id") or self.articles[i].get("url")
            results.append((str(id_val or ""), score))
        return results


# Convenience helper


def find_related_articles(
    articles: List[Dict], index: int, top_n: int = 5, min_similarity: float = 0.1
) -> List[Tuple[int, float]]:
    recommender = RelatedArticles(articles)
    return recommender.recommend_for_index(
        index, top_n=top_n, min_similarity=min_similarity
    )

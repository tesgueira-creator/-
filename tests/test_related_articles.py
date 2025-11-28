import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.analysis.related_articles import RelatedArticles


def test_related_basic():
    articles = [
        {
            "id": "a1",
            "title": "Space craft sighting",
            "content": "Bright orb in the sky. Strange lights over the city.",
        },
        {
            "id": "a2",
            "title": "Orb seen last night",
            "content": "Many people saw a bright orb. It was hovering and pulsating.",
        },
        {
            "id": "a3",
            "title": "Weather report",
            "content": "It rained and the clouds were heavy. No sightings.",
        },
        {
            "id": "a4",
            "title": "Flying object",
            "content": "Strange flying object seen by witnesses. Lights and fast movement.",
        },
    ]

    ra = RelatedArticles(articles)
    # Ensure vectors and tokens were built
    assert len(ra.docs_tokens) == 4
    assert len(ra.vectors) == 4

    # Recommend for index 0 (should include index 1 as top related)
    recs = ra.recommend_for_index(0, top_n=3, min_similarity=0.01)
    assert isinstance(recs, list)
    assert any(idx == 1 for idx, score in recs)

    # Recommend by article id
    recs_id = ra.recommend_for_article_id("a1", top_n=3, min_similarity=0.01)
    assert any(rid == "a2" for rid, score in recs_id)

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from related_articles import RelatedArticles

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
print("Tokens per doc:", [len(t) for t in ra.docs_tokens])
print("Computed IDF size:", len(ra.idf))
recs = ra.recommend_for_index(0, top_n=5, min_similarity=0.01)
print("Recs for 0:", recs)

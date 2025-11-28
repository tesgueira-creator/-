import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from related_articles import RelatedArticles

# Small corpus of 4 short articles with overlap
articles = [
    {"id": "a1", "title": "Space craft sighting", "content": "Bright orb in the sky. Strange lights over the city."},
    {"id": "a2", "title": "Orb seen last night", "content": "Many people saw a bright orb. It was hovering and pulsating."},
    {"id": "a3", "title": "Weather report", "content": "It rained and the clouds were heavy. No sightings."},
    {"id": "a4", "title": "Flying object", "content": "Strange flying object seen by witnesses. Lights and fast movement."},
]

ra = RelatedArticles(articles)
print('Tokens per doc:', [len(t) for t in ra.docs_tokens])
print('Computed IDF size:', len(ra.idf))

# Recommend for index 0 (a1). Expect a2 and a4 to be top.
recs = ra.recommend_for_index(0, top_n=3, min_similarity=0.01)
print('Recs for 0:', recs)

# By article id
recs_id = ra.recommend_for_article_id('a1', top_n=3, min_similarity=0.01)
print('Recs for a1:', recs_id)

# Basic checks
assert len(ra.docs_tokens) == 4
assert len(ra.vectors) == 4
assert any(r[0] in (1, 3) for r in recs), 'Expected a2 or a4 in recommendations'
print('RelatedArticles small test passed.')

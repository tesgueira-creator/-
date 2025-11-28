import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import json
from pathlib import Path
from related_articles import RelatedArticles

data_path = Path(__file__).parent.parent / "data" / "output.json"
articles = []
if data_path.exists():
    j = json.loads(data_path.read_text(encoding="utf-8"))
    articles = j.get("articles", [])
print(f"Loaded {len(articles)} articles")
if len(articles) >= 1:
    ra = RelatedArticles(articles)
    recs = ra.recommend_for_index(0, top_n=5, min_similarity=0.01)
    print("Recommendations for index 0:")
    for i, score in recs:
        print(i, articles[i].get("title"), score)
else:
    print("No articles to test")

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
    print("Docs tokens:", len(ra.docs_tokens))
    if ra.docs_tokens:
        print("Tokens for 0:", ra.docs_tokens[0][:20])
    print("Vectors length:", len(ra.vectors))
    # For debug: print top 5 similarity scores even if low
    sims = []
    for i in range(len(ra.vectors)):
        if i == 0:
            continue
        from related_articles import cosine_similarity

        s = cosine_similarity(ra.vectors[0], ra.vectors[i])
        sims.append((i, round(s, 6)))
    sims.sort(key=lambda x: x[1], reverse=True)
    print("Top similarities (0 -> others):")
    for i, s in sims[:8]:
        print(i, s, articles[i].get("title"))
else:
    print("No articles to test")

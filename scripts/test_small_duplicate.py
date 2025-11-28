import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from text_analyzer import DuplicateDetector, tokenize

# Small tests for duplicate detection
articles = [
    {
        "id": "b1",
        "title": "UFO sighting in town",
        "content": "I saw a bright orb in the sky at night. It hovered for minutes.",
    },
    {
        "id": "b2",
        "title": "Bright orb sighted near town",
        "content": "A bright orb hovered over town at night. Many witnesses described it.",
    },
    {
        "id": "b3",
        "title": "Weather summary",
        "content": "Clear skies and calm winds. No sightings here.",
    },
]

# Use threshold that considers partial similarity
detector = DuplicateDetector(threshold=0.07)
print("Testing DuplicateDetector on small corpus")
print(
    "DuplicateDetector class:",
    detector.__class__,
    "module:",
    detector.__class__.__module__,
)

pairs = detector.find_duplicates(articles)
print("Duplicates found (indexes and scores):", pairs)
assert any(
    p[0] == 0 and p[1] == 1 for p in pairs
), "Expected article 0 and 1 to be duplicates (threshold 0.07)"
print("DuplicateDetector small test passed.")
print("\n==== Debugging fingerprints and tokens ===")
for i, art in enumerate(articles):
    print(f"Article {i} id:{art['id']} title: {art['title']}")
    tokens = tokenize(art["content"])
    print("Tokens:", tokens)
    fp = detector.get_fingerprint(art["content"])
    print("Fingerprint len:", len(fp), "sample:", list(fp)[:5])

print("\n==== Pairwise similarity breakdown (title_sim, content_sim, combined) ===")
for i in range(len(articles)):
    for j in range(i + 1, len(articles)):
        t_sim = detector.title_similarity(
            articles[i].get("title", ""), articles[j].get("title", "")
        )
        c_sim = detector.similarity(
            articles[i].get("content", ""), articles[j].get("content", "")
        )
        combined = t_sim * 0.4 + c_sim * 0.6
        print(
            f"Pair ({i},{j}) title_sim={t_sim:.4f} content_sim={c_sim:.4f} combined={combined:.4f}"
        )
        is_dup, score = detector.is_duplicate(articles[i], articles[j])
        print(f"-> is_duplicate returns: {is_dup}, score:{score}")

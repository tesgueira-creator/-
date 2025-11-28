import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.analysis.text_analyzer import DuplicateDetector


def test_duplicate_basic():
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

    det = DuplicateDetector(threshold=0.07)
    pairs = det.find_duplicates(articles)

    # Expect at least pair (0,1)
    assert any(p[0] == 0 and p[1] == 1 for p in pairs)
    # And ensure non similar pair not included
    assert not any(p[0] == 0 and p[1] == 2 for p in pairs)

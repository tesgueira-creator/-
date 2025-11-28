import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.analysis.text_analyzer import TextSummarizer


def test_summarizer_basic():
    text = (
        "This is the first sentence. The bright orb was seen in the sky and people reported it. "
        "Witnesses reported a silent, hovering object. The last sentence mentions more details: sightings continue."
    )

    summ = TextSummarizer()
    result = summ.summarize(text, num_sentences=2)
    assert isinstance(result, str)
    assert len(result) > 0

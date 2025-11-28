import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from text_analyzer import TextSummarizer

text = (
    "This is the first sentence. The bright orb was seen in the sky and people reported it. "
    "Witnesses reported a silent, hovering object. The last sentence mentions more details: sightings continue."
)

summ = TextSummarizer()
result = summ.summarize(text, num_sentences=2)
print("Summary:")
print(result)
assert isinstance(result, str) and len(result) > 0
print("TextSummarizer small test passed.")

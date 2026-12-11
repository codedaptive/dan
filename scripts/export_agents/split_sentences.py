"""split_sentences: cuts a block's text after each `.`, `!` or `?` followed by whitespace. Closing Markdown or
punctuation right after the stop (`.**`, `."`, `.)`) stays with its sentence."""
import re

from export_agents.tracked_text import TrackedText

BREAK = re.compile(r"(?<=[.!?])[*_\"')\]]*(\s+)")


def split_sentences(content: TrackedText) -> list[TrackedText]:
    sentences, start = [], 0
    for match in BREAK.finditer(content.text):
        sentences.append(content.piece(start, match.start(1)))
        start = match.end()
    sentences.append(content.piece(start, len(content.text)))
    return [s for s in sentences if s.text]

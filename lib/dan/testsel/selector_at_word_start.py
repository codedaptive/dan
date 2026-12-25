"""Find a test selector at a word start."""
import re


def selector_at_word_start(text: str, selector: str) -> bool:
    """True when `selector` occurs literally in `text`, not preceded by a letter, digit or underscore (ASCII)."""
    return re.search(r"(?<![A-Za-z0-9_])" + re.escape(selector), text) is not None

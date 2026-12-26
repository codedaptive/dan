import re


def selector_at_word_start(text: str, selector: str) -> bool:
    """True when `text` holds `selector`, read literally, with no ASCII letter, digit or underscore before it."""
    return re.search(r"(?<![A-Za-z0-9_])" + re.escape(selector), text) is not None

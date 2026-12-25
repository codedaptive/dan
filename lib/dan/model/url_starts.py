"""Where each URL in a text begins: the first letter of the 32 scheme characters before each "://"."""
from string import ascii_letters, digits


def _scheme_start(text: str, separator: int) -> int:
    start = -1
    for position in range(separator - 1, max(separator - 33, -1), -1):
        if text[position] in ascii_letters:
            start = position
        elif text[position] not in digits + "+.-":
            break
    return start


def url_starts(text: str) -> list[int]:
    starts = []
    separator = text.find("://")
    while separator >= 0:
        start = _scheme_start(text, separator)
        if start >= 0:
            starts.append(start)
        separator = text.find("://", separator + 3)
    return starts

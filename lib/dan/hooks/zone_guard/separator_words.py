from itertools import takewhile

from dan.hooks.zone_guard.segments import segments


def separator_words(toks: list[str], start: int) -> list[str]:
    """The words of `toks` from index `start` up to the first separator, a token segments() drops."""
    return list(takewhile(lambda t: segments([t]), toks[start:]))

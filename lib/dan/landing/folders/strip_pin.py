from __future__ import annotations


def strip_pin(word: str) -> str:
    """A partner word without its cut-time pin: "core@abc" is "core", "core/wo" stays "core/wo"."""
    return word.partition("@")[0]

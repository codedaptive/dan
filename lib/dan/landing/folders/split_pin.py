from __future__ import annotations


def split_pin(word: str) -> tuple[str, str | None]:
    """A partner word without its cut-time pin, and the pin: "core@abc" is ("core", "abc"), "core" is ("core", None)."""
    bare, pinned, pin = word.partition("@")
    return bare, pin if pinned else None

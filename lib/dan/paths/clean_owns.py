import string
from collections.abc import Iterable


def clean_owns(entries: Iterable[str]) -> tuple[str, ...]:
    """Trim surrounding ASCII whitespace and slashes, dropping empty entries."""
    return tuple(path for entry in entries if (path := entry.strip(string.whitespace + "/")))

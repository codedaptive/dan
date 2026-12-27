"""Whether a path lies in a fixtures folder."""

from collections.abc import Iterable


def is_fixtures_path(parts: Iterable[str]) -> bool:
    """True when any part is named fixtures, in any letter case."""
    return any(part.casefold() == "fixtures" for part in parts)

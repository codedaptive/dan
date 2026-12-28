from __future__ import annotations

from collections.abc import Iterable


def marked_zones(previous: dict, published: str | None, owed: Iterable[str]) -> set[str]:
    """Return the newly published zone, zones owed a publish move and zones still marked in the previous record."""
    from dan.landing.moves.records import unmoved_published

    return {zone for zone in (published, *owed, *unmoved_published(previous)) if zone is not None}

from __future__ import annotations


def move_zone_name(key: str | None) -> str | None:
    """The published zone a publish's or a retry's moves name to move_zones_onto for a published row's key: None for a
    `docs:<request>` key (a docs-seat publish names no zone, and its zone moves plainly with the rest) or for None, the
    key itself otherwise."""
    return None if key is None or key.startswith("docs:") else key

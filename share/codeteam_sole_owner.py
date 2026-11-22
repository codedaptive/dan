"""The one zone that owns a path, or None when zones tie for it or none holds it (moot fact 65ce5221).

A path that two or more zones hold at the longest owned entry has no owner: none of them is more specific than the
others, so picking one by manifest order would mark it changed and leave the rest running only their RITs. A path a
single whole-repo (".") lane holds keeps that lane as owner. owning_zone itself keeps its first-zone-on-a-tie answer
because codeteam-land calls it (bin/codeteam-land, bin/land_v55/*) and relies on that answer, so the tie rule lives
here.
"""
from collections.abc import Callable

from codeteam_owning_zone import owning_zone


def sole_owner(zones: dict[str, list[str]], path: str, in_scope: Callable[[str, str], bool]) -> str | None:
    """owning_zone's answer, except None when two or more distinct zones hold the path at the longest entry length
    ("." and "" count 0, so two dot lanes tie). owning_zone keeps the first zone at the longest length, so asking it
    over the zones in reverse order gives the last one: the two answers differ exactly when distinct zones tie."""
    first = owning_zone(zones, path, in_scope)
    return first if first == owning_zone(dict(reversed(zones.items())), path, in_scope) else None

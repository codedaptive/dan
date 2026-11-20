from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def path_owner(team: Team, path: str) -> str | None:
    """The zone with the longest owned entry holding path (in_scope; "." and "" count 0), as owning_zone finds it;
    "orc" when two or more zones tie at that length; None when no entry holds the path.

    owning_zone keeps the first zone at the longest length, so asking it over the zones in reverse order gives the
    last one: the two differ exactly when distinct zones tie."""
    first = host.owning_zone(team.zones, path, host.in_scope)
    last = host.owning_zone(dict(reversed(team.zones.items())), path, host.in_scope)
    return first if first == last else "orc"

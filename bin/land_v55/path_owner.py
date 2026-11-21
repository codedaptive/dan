from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def path_owner(team: Team, *paths: str) -> str | None:
    """The zone with the longest owned entry holding any of paths (in_scope; "." and "" count 0), as owning_zone finds
    it; "orc" when two or more zones tie at that length; None when no entry holds any of them.

    owning_zone keeps the first zone at the longest length, so asking it over the zones in reverse order gives the
    last one: the two differ exactly when distinct zones tie. Its matcher ignores the path it is given and tests every
    one of paths, so one entry length ranks all of them together."""
    def holds(_path: str, entry: str) -> bool:
        return any(host.in_scope(path, entry) for path in paths)
    first = host.owning_zone(team.zones, paths[0], holds)
    last = host.owning_zone(dict(reversed(team.zones.items())), paths[0], holds)
    return first if first == last else "orc"

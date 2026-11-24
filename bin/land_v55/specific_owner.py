from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def specific_owner(team: Team, path: str) -> str | None:
    """The zone whose longest owned entry holding path (in_scope) is neither "." nor ""; None when only such entries
    hold it, when two or more zones tie at that length, or when no entry holds it.

    A whole-repo entry names no zone in particular: with several whole-repo zones it would pick the first in the
    manifest. owning_zone keeps the first zone at the longest length, so asking it over the zones in reverse order
    gives the last one: the two differ exactly when distinct zones tie."""
    def specific(candidate: str, entry: str) -> bool:
        return entry not in (".", "") and host.in_scope(candidate, entry)
    first = host.owning_zone(team.zones, path, specific)
    last = host.owning_zone(dict(reversed(team.zones.items())), path, specific)
    return first if first == last else None

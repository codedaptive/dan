"""Every zone that owns a path, for zone_steps' test selection (moot fact 23bfaa91, SPEC v5.1:222-224).

A changed file two or more zones hold at the longest owned entry makes every tied zone run its ZIT group: none of them
is more specific than the others. owning_zone keeps its first-zone-on-a-tie answer for its callers in bin/land_v55.
"""
from collections.abc import Callable


def longest_owners(zones: dict[str, list[str]], path: str, in_scope: Callable[[str, str], bool]) -> set[str]:
    """The zones with an owned entry for which in_scope(path, entry) holds, at the longest such length
    ("." and "" count 0); an empty set when no entry holds the path."""
    owners, longest = set(), -1
    for zone, entries in zones.items():
        for entry in entries:
            length = 0 if entry in (".", "") else len(entry)
            if length < longest or not in_scope(path, entry):
                continue
            if length > longest:
                owners, longest = set(), length
            owners.add(zone)
    return owners

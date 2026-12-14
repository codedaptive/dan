"""Most specific owners, retaining manifest order for callers that need a single winner."""
from collections.abc import Callable


def _owners(zones, path, in_scope):
    owners, longest = {}, -1
    for zone, entries in zones.items():
        for entry in entries:
            length = 0 if entry in (".", "") else len(entry)
            if length < longest or not in_scope(path, entry):
                continue
            if length > longest:
                owners, longest = {}, length
            owners[zone] = None
    return owners


def owning_zone(zones: dict[str, list[str]], path: str, in_scope: Callable[[str, str], bool]) -> str | None:
    """The zone whose owned entry d with in_scope(path, d) is longest ("." and "" count 0); on a tie the first zone
    in `zones`' order; None when no entry holds the path."""
    return next(iter(_owners(zones, path, in_scope)), None)


def longest_owners(zones: dict[str, list[str]], path: str, in_scope: Callable[[str, str], bool]) -> set[str]:
    """The zones with an owned entry for which in_scope(path, entry) holds, at the longest such length
    ("." and "" count 0); an empty set when no entry holds the path."""
    return set(_owners(zones, path, in_scope))

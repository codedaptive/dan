"""The zones that own a changed non-doc file."""
from collections.abc import Callable, Iterable

from dan.paths.owners import longest_owners


def changed_zones(zones: dict[str, list[str]], files: Iterable[str], docs: tuple[str, ...],
                  in_scope: Callable[[str, str], bool]) -> set[str]:
    return {zone for f in files if not f.endswith(docs) for zone in longest_owners(zones, f, in_scope)}

"""The part of a root's scope a document reaches it through (D509, Orc-Moot #4458).

A document reaches a root only through the root's own folder and the scope entries that are no other package; a
document inside a package the root depends on is that package's. codeteam_reached_roots imports doc_entries from here.
"""
from collections.abc import Callable


def doc_entries(root: str, entries: list[str] | None, is_package: Callable[[str], bool]) -> list[str] | None:
    """The part of root's scope a document reaches it through (D509, Orc-Moot #4458): the root's own folder and every
    entry that is not another package (a folder its sources read by path, the test runner's scripts). A document
    inside a package the root depends on is that package's, not the root's (D486: a document beside code must not
    widen the run; a crate's doc tests read its own README). None, the whole tree, stays None."""
    if entries is None:
        return None
    own = root.strip("/")
    keep = []
    for entry in entries:
        base = entry.split("!")[0]
        if base == own or base.startswith(own + "/") or not is_package(base):
            keep.append(entry)
    return keep

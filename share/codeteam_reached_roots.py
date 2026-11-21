"""Which of a reached zone's test roots a change reaches (D491, creator #4379 Q-stage2-reach2).

A zone is reached when a changed file is in the scope of one of its packages, but most zones own several test roots
and only some depend on the change: tessera's zones each own a crate and its folders under the test crate. A reached
zone runs only the roots whose own dependency scope (zone-tool's scope_dirs) holds a changed file. A scope entry
"a!b" is folder a without its child b (a Swift package's own Rust port, which has a root of its own).
A document reaches a root through only part of its scope: doc_entries, in codeteam_doc_entries.
"""
from collections.abc import Callable
from fnmatch import fnmatchcase

from codeteam_doc_entries import doc_entries  # a root's document scope, re-exported for its callers


def _holds(entry: str, path: str) -> bool:
    base, *left_out = entry.split("!")
    if base in (".", ""):
        return True

    def under(folder):
        return path == folder or path.startswith(folder + "/")
    inside = fnmatchcase(path, base) if any(ch in base for ch in "*?[") else under(base)
    return inside and not any(under(f"{base}/{child}") for child in left_out)


def reached_roots(roots: list[str], files: list[str], scope: Callable[[str], list[str] | None]) -> list[str]:
    """The roots, in their order, whose scope holds a file in `files`. scope(root) is the root's scope_dirs list;
    None is the whole tree, which holds every file. No files: none."""
    if not files:
        return []
    reached = []
    for root in roots:
        entries = scope(root)
        if entries is None or any(_holds(entry, path) for entry in entries for path in files):
            reached.append(root)
    return reached

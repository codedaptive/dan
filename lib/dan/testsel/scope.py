"""Determine the test roots reached by source and documentation changes."""
from collections.abc import Callable, Iterable
from fnmatch import fnmatchcase
from pathlib import PurePosixPath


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


def _holds(entry: str, path: str) -> bool:
    base, *left_out = entry.split("!")
    if base in (".", ""):
        return True

    def under(folder):
        return path == folder or path.startswith(folder + "/")
    inside = fnmatchcase(path, base) if any(ch in base for ch in "*?[") else under(base)
    return inside and not any(under(f"{base}/{child}") for child in left_out)


def reached_roots(roots: list[str], files: list[str], scope: Callable[[str], list[str] | None],
                  crates: list[str]) -> list[str]:
    """Keep roots in order when their scope holds a changed file or they lie at or below one of crates, the
    tree-relative folders of the crates a changed Cargo.toml or Cargo.lock names. A None scope holds every file.
    No files: none."""
    if not files:
        return []
    named = [PurePosixPath(folder) for folder in crates]
    reached = []
    for root in roots:
        entries = scope(root)
        if (entries is None
                or any(PurePosixPath(root.strip("/")).is_relative_to(folder) for folder in named)
                or any(_holds(entry, path) for entry in entries for path in files)):
            reached.append(root)
    return reached


def documents_only(entry: str, path, suffixes: tuple[str, ...], is_file: Callable[[object], bool],
                   walk: Callable[[object], Iterable[tuple[str, list[str], list[str]]]]) -> list[str]:
    """The scope of zone entry `entry`, found at `path`, with no package manifest: [entry] when it is a file whose
    name ends with one of `suffixes`, or a folder whose every file (outside .git) does, an empty folder included;
    else ["."], the whole tree. The tree root ("." or "") is never inspected."""
    if entry in (".", ""):
        return ["."]
    if is_file(path):
        return [entry] if PurePosixPath(entry).name.endswith(suffixes) else ["."]
    for _, subdirs, names in walk(path):
        subdirs[:] = [x for x in subdirs if x != ".git"]
        if not all(n.endswith(suffixes) for n in names if n != ".git"):
            return ["."]
    return [entry]


def declared_seed(seed: dict, kinds, marks) -> bool:
    """seed's kind is in kinds, it is not a whole file, and no test mark is in its path."""
    return (seed.get("kind") in kinds and not seed.get("wholeFile")
            and not any(m in seed["path"] for m in marks))


def json_paths(obj):
    """Yield, in document order, each string value of a "path", "file" or "filePath" key anywhere in obj."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("path", "file", "filePath") and isinstance(v, str):
                yield v
            else:
                yield from json_paths(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from json_paths(v)

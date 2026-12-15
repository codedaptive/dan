"""Paths in test output and in the lane ownership summary."""
import os
import re
from collections import Counter
from pathlib import Path, PurePosixPath


def safe(name: str) -> str:
    """The stem shared by land's review writer and the deck's review reader."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)


def lane_rel_path(path: str, root: Path, *, canonical) -> str:
    """path relative to root when under root or root resolved (macOS's /var is /private/var), else normalised."""
    p = os.path.normpath(path)
    if not os.path.isabs(p):
        return p
    for base in (os.path.normpath(str(root)), os.path.normpath(str(canonical(root)))):
        if p == base:
            return "."
        if p.startswith(base.rstrip("/") + "/"):
            return p[len(base.rstrip("/")) + 1:]
    return p


def lane_tail_paths(lines: list[str], root: Path, *, canonical) -> set[str]:
    """Every word matching [\\w./-]+ in lines, through lane_rel_path."""
    return {lane_rel_path(word, root, canonical=canonical) for line in lines for word in re.findall(r"[\w./-]+", line)}


LIST_ALL_UP_TO = 12     # entries; a list this short renders whole
CROWDED_OVER = 3        # files in one folder; more than this collapses into one item


def _is_file(entry: str) -> bool:
    # Told from the text, not the disk, so the render does not depend on the lane's tree; a glob or an entry ending
    # in "/" is never a file (PurePosixPath drops the slash, so `src/v1.2/` would otherwise have a suffix).
    return bool(PurePosixPath(entry).suffix) and not entry.endswith("/") and not any(c in entry for c in "*?[")


def walls_owns(owns: list[str], manifest) -> str:
    """The owned entries as backticked items joined with ", ", with crowded folders collapsed past 12 entries."""
    if len(owns) <= LIST_ALL_UP_TO:
        return ", ".join(f"`{x}`" for x in owns)
    folder = {x: str(PurePosixPath(x).parent) for x in owns if _is_file(x)}
    counts = Counter(folder.values())
    items, done = [], set()
    for x in owns:
        parent = folder.get(x)
        if parent is None or counts[parent] <= CROWDED_OVER:
            items.append(f"`{x}`")
        elif parent not in done:
            done.add(parent)
            items.append(f"`{parent}/`: {counts[parent]} files (the lane's `owns` in {manifest})")
    return ", ".join(items)


def find_tool(name: str, *, which, local_bin: str) -> tuple[str | None, tuple[str, str]]:
    """(path, places) for the tool: path is its first hit on this process's PATH, else in ~/.local/bin (expanded),
    else None; places is ("PATH", <second place>), the two places to look, for the caller's refusal text
    (e.g. f"not on {places[0]} nor in {places[1]}").

    Never raises. expanduser leaves "~" as it is when no home is known, where Path.home() would raise. The local
    dir is searched only when it expands to an absolute path, since a relative dir would be searched under the
    current folder. The second place is that expanded dir whenever it is absolute (it is searched only when PATH has
    no hit), and "~/.local/bin (not searched: no home known)" when it is not (a relative home gives the same text)."""
    if not os.path.isabs(local_bin):
        return which(name), ("PATH", "~/.local/bin (not searched: no home known)")
    return which(name) or which(name, path=local_bin), ("PATH", local_bin)

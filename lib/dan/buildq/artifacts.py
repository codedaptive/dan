"""Discover worktrees and identify superseded Cargo outputs."""
import itertools
import json
import re
import shlex
from pathlib import Path


# Entries listed per folder (a deps folder holds thousands). Only the top two levels are read, LIST_CAP entries per
# folder: a write deeper down is seen only when it changes an entry at those levels (adding or removing a file
# updates its folder's mtime).
LIST_CAP = 200


def empty_trash(root, proc):
    proc.spawn_detached(["sh", "-c", f"rm -rf {shlex.quote(str(root / '.trash'))}/*"])


def directory(folder, files):
    try:
        return files.info(folder).is_dir
    except OSError:
        return False


def real_dir(folder, files):
    return directory(folder, files) and not (files.is_link(folder))


def children(folder, files):
    return files.glob(folder, "*")


def _listing(folder, files):
    """Up to LIST_CAP entries of folder; none when it is not a real folder or cannot be listed."""
    if not real_dir(folder, files):
        return []
    try:
        return list(itertools.islice(children(folder, files), LIST_CAP))
    except OSError:
        return []


def newest_write(t, files) -> float:
    """The newest lstat mtime of t, its entries and their entries (LIST_CAP listed per folder): a build running
    outside the queue writes there. float("inf") when none can be stat'ed (t vanished): an unknown write time counts
    as now, the safe side for both callers, which then keep t."""
    entries = _listing(t, files)
    times = []
    for p in [t, *entries, *(e for d in entries for e in _listing(d, files))]:
        try:
            times.append(files.info(p, follow=False).mtime)
        except OSError:
            pass
    return max(times, default=float("inf"))


# <lib><name>-<16 hex>[.<ext>]: cargo's metadata hash. A name that does not match is never returned.
ENTRY = re.compile(r"^(lib)?(?P<name>.+)-(?P<hash>[0-9a-f]{16})(?P<ext>\..+)?$")
LIB_EXTS = (".rlib", ".rmeta", ".dylib", ".so", ".a")


def _copies(deps, files):
    """{hash: [(name, path, ext, lstat)]} for the matching entries of deps; {} when it cannot be listed. Keyed by the
    hash alone: a crate named libc writes liblibc-<hash>.rlib beside libc-<hash>.d. Only lstat: opening a file to look
    at it would update its atime and make every copy look in use."""
    try:
        entries = list(children(deps, files))
    except OSError:
        return {}
    copies = {}
    for path in entries:
        match = ENTRY.match(path.name)
        if match is None:
            continue
        try:
            st = files.info(path, follow=False)
        except OSError:
            continue
        copies.setdefault(match["hash"], []).append((match["name"], path, match["ext"], st))
    return copies


def _kind(entries):
    """"lib" when an entry is a library, else "exe" when one has no extension, else "other": a crate's binary and its
    library share a name but are different artifacts, and one never supersedes the other."""
    exts = [ext for _, _, ext, _ in entries]
    if any(ext in LIB_EXTS for ext in exts):
        return "lib"
    return "exe" if None in exts else "other"


def stale_copies(deps: Path, cutoff: float, files) -> list[list[Path]]:
    """Every entry of each copy in deps that is not its artifact's newest (by mtime) and whose newest mtime and newest
    atime are both at or before cutoff, one list per copy. [] when deps is missing, not a real folder or unlistable."""
    if not real_dir(deps, files):
        return []
    artifacts = {}
    for _, entries in sorted(_copies(deps, files).items()):
        # The artifact's name from its library or executable, not its .d file (libc-<hash>.d reads as "c").
        name = min((n for n, _, ext, _ in entries if ext != ".d"), default=entries[0][0])
        newest = (max(st.mtime for *_, st in entries),
                  max(st.atime for *_, st in entries))
        artifacts.setdefault((name, _kind(entries)), []).append((newest, sorted(p for _, p, _, _ in entries)))
    stale = []
    for copies in artifacts.values():
        kept = max(copies, key=lambda c: c[0][0])
        stale += [c[1] for c in copies if c is not kept and max(c[0]) <= cutoff]
    return stale


def order_trees(root: Path, *, files) -> set[Path]:
    """The trees named by root/land/wo's records that are not landed or retired (a record that cannot be read, is not
    a JSON object, or whose tree is not a string is skipped), plus every root/wo/*/* folder with a .git file or
    folder."""
    trees = set()
    glob = files.glob
    for f in glob(root / "land" / "wo", "*.json"):
        if f.name.endswith((".landed.json", ".retired.json")):
            continue
        try:
            rec = json.loads(files.read_text(f))
        except (OSError, ValueError):
            continue
        if isinstance(rec, dict) and isinstance(rec.get("tree"), str):
            trees.add(Path(rec["tree"]))
    for p in glob(root / "wo", "*/*"):
        directory = (files.exists(p) and files.info(p).is_dir)
        if directory and (files.exists(p / ".git")):
            trees.add(p)
    return trees

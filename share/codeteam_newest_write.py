"""newest_write: the newest write time in a folder's top two levels, read by the watchdog's stale-target sweep and its
prune of reused landing clones."""
import itertools

# Entries listed per folder (a deps folder holds thousands). Only the top two levels are read, LIST_CAP entries per
# folder: a write deeper down is seen only when it changes an entry at those levels (adding or removing a file
# updates its folder's mtime).
LIST_CAP = 200


def directory(folder, files=None):
    if files is None:
        return folder.is_dir()
    try:
        return files.info(folder).is_dir
    except OSError:
        return False


def real_dir(folder, files=None):
    return directory(folder, files) and not (files.is_link(folder) if files else folder.is_symlink())


def children(folder, files=None):
    return files.glob(folder, "*") if files else folder.iterdir()


def _listing(folder, files=None):
    """Up to LIST_CAP entries of folder; none when it is not a real folder or cannot be listed."""
    if not real_dir(folder, files):
        return []
    try:
        return list(itertools.islice(children(folder, files), LIST_CAP))
    except OSError:
        return []


def newest_write(t, files=None) -> float:
    """The newest lstat mtime of t, its entries and their entries (LIST_CAP listed per folder): a build running
    outside the queue writes there. float("inf") when none can be stat'ed (t vanished): an unknown write time counts
    as now, the safe side for both callers, which then keep t."""
    entries = _listing(t, files)
    times = []
    for p in [t, *entries, *(e for d in entries for e in _listing(d, files))]:
        try:
            times.append(files.info(p, follow=False).mtime if files else p.lstat().st_mtime)
        except OSError:
            pass
    return max(times, default=float("inf"))

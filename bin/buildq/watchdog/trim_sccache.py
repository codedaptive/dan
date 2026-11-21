import os

from buildq.watchdog.constants import SCCACHE_DIR


def trim_sccache(cap, cache=None):
    """Removes sccache's files, oldest modification first, until its folder holds no more than cap bytes. Returns
    (files removed, bytes freed)."""
    files, total = [], 0
    for folder, _, names in os.walk(cache or SCCACHE_DIR):
        for name in names:
            path = os.path.join(folder, name)
            try:
                st = os.lstat(path)
            except OSError:
                continue
            files.append((st.st_mtime, st.st_size, path))
            total += st.st_size
    removed = freed = 0
    for _, size, path in sorted(files):
        if total - freed <= cap:
            break
        try:
            os.unlink(path)
        except OSError:
            continue
        removed += 1
        freed += size
    return removed, freed

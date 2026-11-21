from pathlib import Path

from buildq.watchdog.constants import COMPILE_CACHE, GENERATION


def old_generations(cache=None):
    """The compile cache's generation folders (v<major>.<minor>) other than the newest by version. Files (its lock,
    v1.validation) and folders by any other name are never returned."""
    root = Path(cache or COMPILE_CACHE)
    found = []
    for p in root.iterdir() if root.is_dir() else ():
        m = GENERATION.fullmatch(p.name)
        if m and p.is_dir() and not p.is_symlink():
            found.append(((int(m[1]), int(m[2])), p))
    return [p for _, p in sorted(found)[:-1]]

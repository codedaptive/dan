from dan.buildq.folders import real_folder
from dan.buildq.watchdog.constants import GENERATION


def old_generations(files, root):
    """The compile cache's generation folders (v<major>.<minor>) other than the newest by version. Files (its lock,
    v1.validation) and folders by any other name are never returned."""
    found = []
    for p in files.glob(root, "*"):
        m = GENERATION.fullmatch(p.name)
        if m and real_folder(files, p):
            found.append(((int(m[1]), int(m[2])), p))
    return [p for _, p in sorted(found)[:-1]]

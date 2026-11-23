import os


def discovered_git_dir(where):
    """The git directory git discovers when it runs in `where`, an absolute folder: walking up from `where` to `/`, the
    first folder holding `.git` decides. A `.git` directory is the git directory; a `.git` file reading `gitdir: X`
    gives X, a relative X taken from that folder. With no `.git` found, or a `.git` file that cannot be read as
    `gitdir: X`, it is `where/.git`."""
    folder = where
    while True:
        dot_git = os.path.join(folder, ".git")
        if os.path.isdir(dot_git):
            return dot_git
        if os.path.lexists(dot_git):
            return _gitdir_line(dot_git) or os.path.join(where, ".git")
        if os.path.dirname(folder) == folder:
            return os.path.join(where, ".git")
        folder = os.path.dirname(folder)


def _gitdir_line(dot_git):
    """The git directory a `.git` file names on its `gitdir: X` line, a relative X joined onto the file's folder; None
    when the file cannot be read or does not start with that line."""
    try:
        with open(dot_git, encoding="utf-8") as file:
            key, colon, path = file.readline().partition(":")
    except (OSError, ValueError):
        return None
    if not (colon and key == "gitdir" and path.strip()):
        return None
    return os.path.join(os.path.dirname(dot_git), path.strip())

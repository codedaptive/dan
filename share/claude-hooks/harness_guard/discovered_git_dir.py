import os


def discovered_git_dir(where):
    """The git directory git discovers when it runs in `where`, an absolute folder: walking up from `where` to `/`, the
    first folder whose `.git` is a git directory or a file decides. A `.git` directory counts only when it holds a
    HEAD file and objects/ and refs/ directories (git also reads HEAD's content; this check does not); any other
    `.git` directory is passed over and the walk goes on to the parent. A `.git` file reading `gitdir: X` gives X, a
    relative X taken from that folder. With no git directory found, or a `.git` file that cannot be read as
    `gitdir: X`, it is `where/.git`."""
    folder = where
    while True:
        dot_git = os.path.join(folder, ".git")
        if os.path.isdir(dot_git):
            if _is_git_directory(dot_git):
                return dot_git
        elif os.path.lexists(dot_git):
            return _gitdir_line(dot_git) or os.path.join(where, ".git")
        if os.path.dirname(folder) == folder:
            return os.path.join(where, ".git")
        folder = os.path.dirname(folder)


def _is_git_directory(dot_git):
    """True when `dot_git` holds a HEAD file and objects/ and refs/ directories."""
    return (os.path.isfile(os.path.join(dot_git, "HEAD"))
            and os.path.isdir(os.path.join(dot_git, "objects"))
            and os.path.isdir(os.path.join(dot_git, "refs")))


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

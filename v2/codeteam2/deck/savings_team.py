"""Which team a savings line belongs to, from the folder the tool ran in."""
import os.path


def savings_team(folder: str, roots: list[tuple[str, str]]) -> str:
    """The name of the deepest root (team name, worktree root) that is folder or holds it by whole path parts,
    else "other"; of equal roots the first listed wins. Paths are compared after os.path.normpath only: no
    filesystem calls, symlinks not resolved."""
    parts = _parts(folder)
    best, best_len = "other", -1
    for name, root in roots:
        root_parts = _parts(root)
        if len(root_parts) > best_len and parts[:len(root_parts)] == root_parts:
            best, best_len = name, len(root_parts)
    return best


def _parts(path):
    """path's normalized parts, with empty parts dropped except an absolute path's leading one, so "/" is [""]
    and is a prefix of every absolute path's parts."""
    return [p for i, p in enumerate(os.path.normpath(path).split(os.sep)) if p or i == 0]

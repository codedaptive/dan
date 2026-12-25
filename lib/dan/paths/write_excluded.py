"""Add lines to a repository's own exclude file."""
from collections.abc import Iterable
from pathlib import Path

from dan.paths.excluded_text import excluded_text


def write_excluded(files, git, root: str | Path, lines: Iterable[str], mark: str | None = None) -> bool:
    """Append the missing lines to the info/exclude Git reads for root, and say whether the file changed."""
    path = Path(root) / git.git_path(str(root), "info/exclude")
    old = files.read_text(path) if files.exists(path) else ""
    new = excluded_text(old, lines, mark)
    if new is None:
        return False
    files.ensure_folder(path.parent)
    files.append(path, new[len(old):])
    return True

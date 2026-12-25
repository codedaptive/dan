import posixpath
from collections.abc import Callable
from fnmatch import fnmatchcase

from dan.paths.sparse import in_sparse


def deleted_in_paths(
    git: Callable[..., str | None], tree: str, base: str, changed: list[str], cut_paths: object
) -> set[str] | None:
    """The changed files inside cut_paths that base..HEAD deletes, or None when git fails. A cut_paths that is not a
    list covers nothing; git runs only when a changed file is inside."""
    words = [word for word in cut_paths if isinstance(word, str) and word] if isinstance(cut_paths, list) else []
    inside = {name for name in changed if any(_matches(name, word) for word in words)}
    if not inside:
        return set()
    deleted = git(
        tree, "diff", "-z", "--name-only", "--no-renames", "--no-relative", "--no-ext-diff",
        "--diff-filter=D", base, "HEAD", "--",
    )
    return None if deleted is None else inside.intersection(deleted.split("\0"))


def _matches(name: str, word: str) -> bool:
    if any(char in word for char in "*?["):
        return fnmatchcase(name, word)
    return in_sparse(name, [posixpath.normpath(word)])

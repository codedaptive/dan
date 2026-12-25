import posixpath
from pathlib import PurePosixPath


def in_paths(name: str, paths: object) -> bool:
    """Whether the posix path name is, or is under, an entry of paths; a paths that is not a list covers nothing."""
    return isinstance(paths, list) and any(
        PurePosixPath(name).is_relative_to(posixpath.normpath(entry)) for entry in paths if isinstance(entry, str) and entry
    )

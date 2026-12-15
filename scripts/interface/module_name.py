"""The dotted name other code imports a tracked Python file by."""
from pathlib import PurePosixPath

from interface.module_file import PACKAGE_ROOTS


def module_name(rel: str) -> str:
    """A file of a package root is its dotted path from the root's
    name, a package being its folder; anything else is its own dotted path, so the name is the same however the
    file was imported (absolute or relative)."""
    path = PurePosixPath(rel)
    parts = list(path.with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    for name, root in PACKAGE_ROOTS.items():
        if rel.startswith(root + "/"):
            return ".".join([name, *parts[len(PurePosixPath(root).parts):]])
    return ".".join(parts)

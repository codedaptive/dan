"""Path selection shared by the session and patrol readers."""
from __future__ import annotations

from fnmatch import fnmatchcase
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.ports.files import Files


def entries(files: Files, folder: Path, pattern: str):
    """Like a single-directory glob, leave an inaccessible directory empty."""
    try:
        names = files.list_folder(folder)
    except OSError:
        return []
    return [folder / name for name in names if fnmatchcase(name, pattern)]


def directory(files: Files, path: Path) -> bool:
    try:
        return files.info(path).is_dir
    except OSError:
        return False


def regular(files: Files, path: Path) -> bool:
    try:
        return files.info(path).is_file
    except OSError:
        return False

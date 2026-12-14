"""Directory predicates used when selecting rebuildable output."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.ports.files import Files


COMPILATION_CACHE = Path("Library/Developer/moot-compilation-cache")


def real_folder(files: Files, path) -> bool:
    try:
        return files.info(path, follow=False).is_dir and not files.is_link(path)
    except OSError:
        return False

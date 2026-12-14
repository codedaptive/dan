from __future__ import annotations


def record_mtime(files, path) -> float | None:
    try:
        return files.info(path).mtime
    except (OSError, TypeError):
        return None

from __future__ import annotations

import os


def record_mtime(path) -> float | None:
    try:
        return os.stat(path).st_mtime
    except (OSError, TypeError):
        return None

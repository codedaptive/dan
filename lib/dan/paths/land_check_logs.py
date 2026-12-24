from __future__ import annotations

import posixpath

from .home import expand_home


def land_check_logs(root: str, home: str, host: str | None = None) -> str:
    home_dir = posixpath.normpath(home)
    folder = posixpath.normpath(expand_home(root, home_dir, lambda user: None)) if root else ""
    devlop = posixpath.join(home_dir, "devlop")
    if not folder or folder == devlop or devlop.startswith(folder.rstrip("/") + "/"):
        raise ValueError(f"land-check logs root {root!r} is not a team folder below {devlop}")
    logs = posixpath.join(folder, "creator", "land-check-logs")
    shown = "~/" + logs[len(home_dir) + 1:] if logs.startswith(home_dir + "/") else logs
    return f"{host}:{shown}" if host else shown

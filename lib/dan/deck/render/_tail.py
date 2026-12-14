"""A path's last part, its start cut with `…` past n characters."""


def _tail(path, n=40):
    path = str(path or "?").rstrip("/").rsplit("/", 1)[-1]
    return path if len(path) <= n else "…" + path[-(n - 1):]

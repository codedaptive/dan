from __future__ import annotations


def _quoted(text: str) -> str:
    return "'" + text.replace("'", "'\"'\"'") + "'"


def shell_path(path: str) -> str:
    if path.startswith("~/"):
        return '"$HOME"/' + _quoted(path[2:])
    return _quoted(path)

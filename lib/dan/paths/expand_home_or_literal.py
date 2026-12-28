from __future__ import annotations

from collections.abc import Callable

from .home import expand_home


def expand_home_or_literal(path: str, home: str, named_user: Callable[[str], str | None]) -> str:
    if "\0" in path:
        return path
    try:
        return expand_home(path, home, named_user)
    except ValueError:
        return path

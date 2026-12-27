import re

_EXPANSION = re.compile(r"[$`]")


def glob_closable(text: str, start: int, rest: str) -> bool:
    return bool(rest or _EXPANSION.search(text, start))

import re

_EXPANSION = re.compile(r"[$`]")
_SPACE = re.compile(r"\s")


def glob_closable(text: str, start: int, rest: str, delimiter: str = "") -> bool:
    if rest and delimiter:
        return True
    expansion = _EXPANSION.search(text, start)
    if not expansion and not rest:
        return False
    if delimiter and not delimiter.isalnum():
        return True
    return not _SPACE.search(text, start, expansion.start() if expansion else len(text))

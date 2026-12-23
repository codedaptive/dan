import re
from functools import lru_cache


_TOKEN = re.compile(
    r"(?P<recursive>(?<![^/])\*\*(?:/|\Z))|\*+|(?P<bracket>\[[!^]?\]?[^\]]+\])|.",
    re.DOTALL,
)


def _character_class(token: str) -> str:
    members = token[1:-1]
    negative = members.startswith(("!", "^"))
    if negative:
        members = members[1:]
    if not members:
        return re.escape(token)
    body = "".join(c if c == "-" else re.escape(c) for c in members)
    return "(?!/)[" + ("^" if negative else "") + body + "]"


@lru_cache(maxsize=512)
def _compile(pattern: str) -> re.Pattern[str]:
    parts = []
    for match in _TOKEN.finditer(pattern):
        token = match.group()
        if match.lastgroup == "recursive":
            parts.append("(?:[^/]+/)*" if token == "**/" else ".*")
        elif token.startswith("*"):
            parts.append("[^/]*")
        elif token == "?":
            parts.append("[^/]")
        elif match.lastgroup == "bracket":
            parts.append(_character_class(token))
        else:
            parts.append(re.escape(token))
    try:
        return re.compile("".join(parts), re.DOTALL)
    except re.error:
        return re.compile("(?!)")


def glob_match(pattern: str, path: str) -> bool:
    return _compile(pattern).fullmatch(path) is not None

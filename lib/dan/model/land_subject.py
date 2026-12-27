import re

_LAND = re.compile(r"land (\S+) \(([^\s/()]+)(?:/rwt-([^\s()]+))?\)")


def land_subject(subject: str) -> tuple[str, str, str | None] | None:
    found = _LAND.fullmatch(subject)
    return (found[1], found[2], found[3]) if found else None

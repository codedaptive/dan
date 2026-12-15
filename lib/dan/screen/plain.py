"""plain: one ANSI line with its escapes removed."""
from .constants import OTHER_ESC, SGR


def plain(line):
    return OTHER_ESC.sub("", SGR.sub("", line))


def bare(line: str) -> str:
    """The line with its escapes, box borders (│) and surrounding spaces removed."""
    return plain(line).strip().strip("│").strip()

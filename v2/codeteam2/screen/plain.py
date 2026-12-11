"""plain: one ANSI line with its escapes removed."""
from .constants import OTHER_ESC, SGR


def plain(line):
    return OTHER_ESC.sub("", SGR.sub("", line))

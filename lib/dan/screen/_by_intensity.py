"""_by_intensity: an ANSI line split by intensity (typed_text)."""
import re

from .constants import OTHER_ESC, SGR

COLOUR = re.compile(r"(?<![\d:])(?:38|48|58);(?:5(?:;\d*)?|2(?:;\d*){0,3})(?!\d)")


def _by_intensity(line):
    """(normal, faint): the characters of one ANSI line drawn at normal intensity, and those drawn faint. A colour's
    own parameters (38, 48 or 58, then 5;n or 2;r;g;b, or either with colons) say nothing about intensity."""
    out, dim, faint, pos = [], [], False, 0
    line = OTHER_ESC.sub("", line)
    for m in SGR.finditer(line):
        (dim if faint else out).append(line[pos:m.start()])
        for p in COLOUR.sub("38", m.group(1) or "0").split(";"):
            if p in ("", "0", "22"):
                faint = False
            elif p == "2":
                faint = True
        pos = m.end()
    (dim if faint else out).append(line[pos:])
    return "".join(out), "".join(dim)

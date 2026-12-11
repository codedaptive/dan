"""_by_intensity: an ANSI line split by intensity (typed_text, agent_view)."""
from .constants import OTHER_ESC, SGR


def _by_intensity(line):
    """(normal, faint): the characters of one ANSI line drawn at normal intensity, and those drawn faint."""
    out, dim, faint, pos = [], [], False, 0
    line = OTHER_ESC.sub("", line)
    for m in SGR.finditer(line):
        (dim if faint else out).append(line[pos:m.start()])
        for p in (m.group(1) or "0").replace(":", ";").split(";"):
            if p in ("", "0", "22"):
                faint = False
            elif p == "2":
                faint = True
        pos = m.end()
    (dim if faint else out).append(line[pos:])
    return "".join(out), "".join(dim)

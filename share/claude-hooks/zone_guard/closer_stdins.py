from itertools import takewhile

from zone_guard.segments import segments
from zone_guard.stdin_file import stdin_file


def closer_stdins(toks, cwd):
    """Every stdin the command line `toks` gives with a redirect after a closing-bracket token, without matching
    brackets: after a `}` token wherever it stands, or a separator token whose last character is `)` (not `)|`),
    the tokens up to the next separator are read with stdin_file against `cwd`, the folder the line starts in. Each
    such stdin (a path or UNREAD) is listed once, in order. A separator is a token segments() drops."""
    found = []
    for i, t in enumerate(toks):
        if t != "}" and (segments([t]) or not t.endswith(")")):
            continue
        sin = stdin_file(list(takewhile(lambda u: segments([u]), toks[i + 1:])), cwd)
        if sin is not None and sin not in found:
            found.append(sin)
    return found

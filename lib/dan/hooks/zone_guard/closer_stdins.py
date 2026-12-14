from itertools import takewhile

from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.stdin_file import stdin_file


def closer_stdins(ctx, toks, cwd):
    """Every stdin the command line `toks` gives with a redirect after a closer, without matching brackets: after
    each `}` or `)` token wherever it stands, the tokens up to the next separator are read with stdin_file against
    `cwd`, the folder the line starts in. Each such stdin (a path or UNREAD) is listed once, in order. A separator is
    a token segments() drops."""
    found = []
    for i, t in enumerate(toks):
        if t not in ("}", ")"):
            continue
        sin = stdin_file(ctx, list(takewhile(lambda u: segments([u]), toks[i + 1:])), cwd)
        if sin is not None and sin not in found:
            found.append(sin)
    return found

"""A list cut to its room with a closing `+n more`."""
from ._c import _c


def _more(rows, room, keep=0):
    """Return all rows if they fit; otherwise replace the last shown row with `+n more` (dim).
    Return [] when a truncated list cannot hold the keep leading rows and that line."""
    if len(rows) <= room:
        return rows
    if room <= keep:
        return []
    return rows[:room - 1] + [_c(f"+{len(rows) - room + 1} more", "dim")]

"""A row cut to width with a closing `…`."""
from ._c import _c
from ._clip import _clip
from ._len import _len


def _cut(row, width):
    """The row whole when it fits, else cut to width with a closing `…`."""
    if _len(row) <= width:
        return row
    return _clip(row, width - 1) + _c("…", "dim") if width > 0 else []

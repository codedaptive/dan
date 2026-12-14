"""A row cut or space-padded to exactly width cells."""
from ._c import _c
from ._cut import _cut
from ._len import _len


def _pad(row, width):
    if width <= 0:
        return []
    row = _cut(row, width)
    return row + _c(" " * (width - _len(row)))

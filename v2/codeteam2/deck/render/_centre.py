"""A row centred in width cells."""
from ._c import _c
from ._len import _len
from ._pad import _pad


def _centre(row, width):
    return _pad(_c(" " * max(0, (width - _len(row)) // 2)) + row, width)

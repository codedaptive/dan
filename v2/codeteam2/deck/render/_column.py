"""A fixed-width column with a one-cell gap after it."""
from ._cut import _cut
from ._pad import _pad


def _column(row, width):
    """A fixed column that always leaves a one-cell gap before the next field."""
    return _pad(_cut(row, width - 1), width)

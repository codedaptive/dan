"""Dollars to the cent, `$?` when unread."""
from ._num import _num


def _usd(x):
    return "$?" if _num(x) is None else f"${x:.2f}"

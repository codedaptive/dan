"""Gigabytes to one decimal with a `G`, `?` when unread."""
from ._num import _num


def _gb(x):
    return "?" if _num(x) is None else f"{x:.1f}G"

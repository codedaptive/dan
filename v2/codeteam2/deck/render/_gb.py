"""GiB (as parse_du measures them) to one decimal with the compact column suffix `G`, `?` when unread."""
from ._num import _num


def _gb(x):
    return "?" if _num(x) is None else f"{x:.1f}G"

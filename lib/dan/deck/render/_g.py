"""A number in its shortest form (`%g`), `?` when unread."""
from ._num import _num


def _g(x):
    return "?" if _num(x) is None else f"{x:g}"

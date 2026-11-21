"""Items laid out in order, each whole or left out, behind a gap."""
from ._c import _c
from ._fit import _fit


def _listed(items, width, gap="   "):
    """Items in order, each whole or left out; every item after the first carries a leading gap."""
    return _fit([((_c(gap, "dim") if i else []) + item, i + 1) for i, item in enumerate(items)], width)

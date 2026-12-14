"""The field layout's wrap mode: required parts onto continuation rows."""
from ._c import _c
from ._cut import _cut
from ._len import _len


def _wrap(prefix, parts, width, separator=" "):
    """The field layout's wrap mode, for rows whose parts are all required: each part whole, in order, after the
    prefix; a part that does not fit starts a continuation row indented past the prefix, the indent shrinking
    down to 2 so the widest part fits. A part wider than width - 2 is the one case cut with `…`."""
    indent = max(2, min(_len(prefix), width - max(map(_len, parts), default=0)))
    rows, row, placed = [], list(prefix), False
    for part in parts:
        gap = _c(separator, "dim") if placed else []
        if _len(row) + _len(gap) + _len(part) > width and (placed or _len(prefix) > indent):
            rows.append(row)
            row, gap = _c(" " * indent), []
        row += gap + _cut(part, width - _len(row))
        placed = True
    return rows + [row]

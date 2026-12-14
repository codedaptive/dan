"""The field layout: required and optional fields budgeted against a width."""
from ._len import _len


def _fit(fields, width):
    """Budget fields against width in display order. A field is (row, rank): rank 0 is required and always
    kept; the others are tried lowest rank first, each kept whole or left out, and a field after a left-out one is
    still tried. Required fields that alone overflow are cut at the row's end by the caller's padding.
    Selected rows use _wrap instead to put required parts on continuation lines."""
    used = sum(_len(row) for row, rank in fields if not rank)
    kept = [not rank for _, rank in fields]
    for i in sorted((i for i, (_, rank) in enumerate(fields) if rank), key=lambda i: fields[i][1]):
        if used + _len(fields[i][0]) <= width:
            kept[i], used = True, used + _len(fields[i][0])
    return [segment for (row, _), keep in zip(fields, kept) if keep for segment in row]

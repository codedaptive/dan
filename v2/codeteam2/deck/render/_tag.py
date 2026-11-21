"""Motion words added to a row's segment colours."""


def _tag(row, word):
    """row with word added after each non-empty segment's colour; word None leaves the row as it is. Empty
    segments (a fitted row's zero-width padding) stay untagged, since they sit at the next field's column."""
    if not word:
        return row
    return [(text, (f"{colour} {word}" if colour else word) if text else colour) for text, colour in row]

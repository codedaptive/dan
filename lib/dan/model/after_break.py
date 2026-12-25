"""The position just after the last break mark before an end, or 0 when there is none."""

_BREAKS = ":([{="


def after_break(piece: str, end: int) -> int:
    return max(piece.rfind(mark, 0, end) for mark in _BREAKS) + 1

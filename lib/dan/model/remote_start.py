from dan.model.after_break import after_break
from dan.model.query_marks import QUERY_MARKS
from dan.model.user_colon import user_colon

_REFLOG_NAMES = frozenset({"upstream", "u", "push"})


def remote_start(piece: str) -> int:
    at = piece.rfind("@")
    if at < 0:
        return -1
    start = after_break(piece, piece.find("@"))
    if ":" in piece[:at]:
        colon = user_colon(piece, at)
        return min(start, piece.index(":") if colon < 0 else after_break(piece, colon))
    host = piece[at + 1:]
    if any(mark in host[:-1] for mark in ":" + QUERY_MARKS):
        return start
    return -1 if _is_reflog(host) else start


def _is_reflog(host: str) -> bool:
    mark, brace, _ = host[1:].partition("}")
    if not host.startswith("{") or not brace:
        return False
    number = mark.removeprefix("-")
    return mark in _REFLOG_NAMES or (number.isascii() and number.isdigit())

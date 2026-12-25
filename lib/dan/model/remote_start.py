"""Where the remote to rewrite begins in a piece of text holding an "@", or -1 when the piece names no remote."""
from dan.model.after_break import after_break
from dan.model.query_marks import QUERY_MARKS
from dan.model.user_colon import user_colon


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
    return start if host and host[0] != "{" else -1

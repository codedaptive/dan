"""Where the remote to rewrite begins in a piece of text, or -1 when the piece is shown as it is."""
from dan.model.after_break import after_break
from dan.model.is_local_slice import is_local_slice
from dan.model.kept_user import kept_user
from dan.model.user_colon import user_colon


def remote_start(piece: str) -> int:
    at = piece.rfind("@")
    if at < 0:
        return -1
    start = after_break(piece, piece.find("@"))
    if ":" in piece[:at]:
        colon = user_colon(piece, at)
        return min(start, piece.index(":") if colon < 0 else after_break(piece, colon))
    user, host = piece[start:at], piece[at + 1:]
    if any(mark in host[:-1] for mark in ":?#"):
        return start
    if is_local_slice(piece[start:]) and any(mark in piece[start:-1] for mark in "?#"):
        return start
    dropped = user and host and host[0] != "{" and not kept_user(user) and not is_local_slice(piece[start:])
    return start if dropped else -1

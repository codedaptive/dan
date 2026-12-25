"""The first colon before an end that has a user in front of it, or -1."""
from dan.model.after_break import after_break


def user_colon(piece: str, end: int) -> int:
    colon = piece.find(":", 0, end)
    while colon >= 0 and after_break(piece, colon) == colon:
        colon = piece.find(":", colon + 1, end)
    return colon

"""Whether a word holds a user, a colon and the start of a password, and is not a local path."""
from dan.model.after_break import after_break
from dan.model.is_local_slice import is_local_slice
from dan.model.user_colon import user_colon


def opens_password(word: str, end: int) -> bool:
    colon = user_colon(word, end)
    return 0 <= colon < len(word) - 1 and not is_local_slice(word[after_break(word, colon):])

"""Whether a word holds a user, a colon and the start of a password; with no @ following, unless both user and password begin as paths."""
from dan.model.after_break import after_break
from dan.model.is_path_word import is_path_word
from dan.model.user_colon import user_colon


def opens_password(word: str, end: int, at_follows: bool = False) -> bool:
    colon = user_colon(word, end)
    return 0 <= colon < len(word) - 1 and (at_follows or not (
        is_path_word(word[after_break(word, colon):]) and is_path_word(word[colon + 1:])))

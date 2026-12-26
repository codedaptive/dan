from dan.model.word_delimiters import WORD_DELIMITERS


def word_end(text: str, position: int, limit: int, stops: str = "") -> int:
    while position < limit and not text[position].isspace() and text[position] not in WORD_DELIMITERS + stops:
        position += 1
    return position

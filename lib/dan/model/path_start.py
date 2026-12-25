"""Where a path begins in a word, at its start or just after a break mark, or -1 when it holds none."""
from dan.model.break_marks import BREAK_MARKS
from dan.model.is_path_word import is_path_word


def path_start(word: str) -> int:
    starts = [0] + [position + 1 for position, mark in enumerate(word) if mark in BREAK_MARKS]
    return next((start for start in starts if is_path_word(word[start:])), -1)

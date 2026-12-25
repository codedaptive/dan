"""Where the URL scheme that ends at a "://" begins: the first letter of the 32 scheme characters before it, or -1."""
from string import ascii_letters, digits


def scheme_start(text: str, separator: int) -> int:
    start = -1
    for position in range(separator - 1, max(separator - 33, -1), -1):
        if text[position] in ascii_letters:
            start = position
        elif text[position] not in digits + "+.-":
            break
    return start

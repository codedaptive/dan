from dan.hooks.words.expands import expands
from dan.hooks.words.tokens import tokens


def literal_words(text: str, words: list[str]) -> frozenset[str]:
    """Words whose dollar signs and backticks are protected in every occurrence."""
    candidates = frozenset(word for word in words if expands(word, frozenset()))
    if not candidates:
        return frozenset()
    try:
        read = tokens(text)
        masked = tokens(text, literal=True)
    except ValueError:
        return frozenset()
    if len(read) != len(masked):
        return frozenset()
    return candidates.intersection(read).difference(
        word for word, piece in zip(read, masked) if expands(piece, frozenset())
    )

def expands(word: str, literal: frozenset[str]) -> bool:
    return ("$" in word or "`" in word) and word not in literal

def names_protected_doc(name: str, prefixes: tuple[str, ...]) -> bool:
    """Whether a file name starts with a prefix exactly, or in any case where the prefix ends as a whole word."""
    if name.startswith(prefixes):
        return True
    folded = name.casefold()
    for prefix in prefixes:
        start = prefix.casefold()
        following = folded[len(start):len(start) + 1]
        if folded.startswith(start) and not following.isalnum() and following != "_":
            return True
    return False

def names_protected_doc(name: str, prefixes: tuple[str, ...]) -> bool:
    """Whether a file name starts with a prefix exactly, or in any case unless an underscore follows the prefix."""
    if name.startswith(prefixes):
        return True
    folded = name.casefold()
    for prefix in prefixes:
        start = prefix.casefold()
        if folded.startswith(start) and folded[len(start):len(start) + 1] != "_":
            return True
    return False

def without_c_folders(given: list[str]) -> list[str]:
    """Return the global git options without each -C and the word after it."""
    return [w for k, w in enumerate(given) if w != "-C" and (k == 0 or given[k - 1] != "-C")]

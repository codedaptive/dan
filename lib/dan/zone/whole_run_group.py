from collections.abc import Iterable


def whole_run_group(words: Iterable[str]) -> str:
    """Return the key's test-group= value, else its group= value, else unit."""
    group = None
    for word in words:
        if word.startswith("test-group="):
            return word.removeprefix("test-group=")
        if group is None and word.startswith("group="):
            group = word.removeprefix("group=")
    return "unit" if group is None else group

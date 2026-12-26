def short_value(arg: str, letters: str) -> tuple[str | None, str | None]:
    """The first letter of `arg`, a cluster of short options, that is in `letters` (those that take a value), and the
    value glued to it (None when the value is the next word). (None, None) when the cluster holds none of `letters`, or
    when `arg` is no such cluster."""
    if arg.startswith("-") and not arg.startswith("--"):
        for index, letter in enumerate(arg[1:], 2):
            if letter in letters:
                return letter, arg[index:] or None
    return None, None

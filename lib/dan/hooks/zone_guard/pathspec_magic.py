SHORT_MAGIC = {"/": "top", "!": "exclude", "^": "exclude"}


def pathspec_magic(arg: str) -> tuple[set[str], str]:
    """The magic words of arg and the path after them."""
    if not arg.startswith(":"):
        return set(), arg
    if arg.startswith(":("):
        words, _, path = arg[2:].partition(")")
        return {w.split(":", 1)[0].strip() for w in words.split(",")}, path
    i = 1
    while i < len(arg) and arg[i] in SHORT_MAGIC:
        i += 1
    path = arg[i + 1:] if arg[i:i + 1] == ":" else arg[i:]
    return {SHORT_MAGIC[c] for c in arg[1:i]}, path

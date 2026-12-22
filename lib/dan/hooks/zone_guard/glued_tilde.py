def glued_tilde(value: str) -> str:
    """An option value glued to its option (`--opt=~/x`, `-d~/x`) as the program reads it: no shell expands a `~`
    there, so a value starting with `~` is the relative folder `./~...`."""
    return "./" + value if value.startswith("~") else value

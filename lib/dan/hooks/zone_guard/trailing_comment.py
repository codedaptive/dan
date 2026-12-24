from collections.abc import Iterator


def trailing_comment(cmd: str) -> bool:
    """Whether an unreadable line has an unquoted `#` at the start of a shell word."""
    chars = iter(cmd)
    previous = " "
    for char in chars:
        if char == "#" and previous in " \t\n;&|()<>`":
            return True
        if char == "\\":
            next(chars, None)
        elif char in "'\"":
            _skip_quoted(chars, char, escapes=char == '"' or previous == "$")
        previous = char
    return False


def _skip_quoted(chars: Iterator[str], quote: str, escapes: bool) -> None:
    """Consume through the closing quote, or the rest of the line if it never closes."""
    for char in chars:
        if char == quote:
            return
        if escapes and char == "\\":
            next(chars, None)

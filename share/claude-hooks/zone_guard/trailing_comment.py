from zone_guard.drop_comments import _WORD_BREAKS


def trailing_comment(cmd: str) -> bool:
    """True when `cmd` holds a `#` at a word start outside quotes: the start of the text, or right after an unquoted,
    unescaped space, tab, newline, `;` or `&` (drop_comments' word breaks). The scan tracks single and double quotes,
    and a backslash outside single quotes escapes the next character. It does not model `$(`, backticks, `${` or
    here-docs, so a `#` inside one counts too; check_command asks only about a line tokens() could not read, where
    counting more only refuses more."""
    quote, word_start, i = "", True, 0
    while i < len(cmd):
        c = cmd[i]
        if word_start and c == "#":
            return True
        if c == "\\" and quote != "'":
            word_start, i = False, i + 2
            continue
        if c in ("'", '"') and quote in ("", c):
            quote = "" if quote else c
        word_start = not quote and c in _WORD_BREAKS
        i += 1
    return False

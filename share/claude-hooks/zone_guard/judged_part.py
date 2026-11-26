from zone_guard.tokens import tokens


def judged_part(line, filler):
    """The part of inner_git's re-fed argument `line` judged as a line, or None when none is: all of it when tokens()
    reads it, or when it holds a `$'`, `#` or backslash, with which bash may read a line where tokens() fails
    (`$'a\\'b'`), so check_command judges it whole, and refuses it when tokens() cannot read it. Else, with a quote
    that never closes, it is data when it holds no ` ; ` (no newline; a typed ` ; ` is judged too): the shell fails
    to parse that line before it runs any of it (`echo first; echo "a`).
    With a newline, which the outer tokens() made ` ; `, the shell runs the lines before the one it cannot parse
    (`git branch -D zone/x` then `echo "a`), so the text before that quote is judged, the word `filler` (inner_git's
    INPUT) appended; a typed ` ; ` is judged so too."""
    if "$'" in line or "#" in line or "\\" in line:
        return line
    try:
        tokens(line)
        return line
    except ValueError:
        if " ; " not in line:
            return None
    start = None
    for i, c in enumerate(line):
        if start is None and c in "'\"":
            start = i
        elif start is not None and c == line[start]:
            start = None
    return line if start is None else f"{line[:start]} {filler}"
